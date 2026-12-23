#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
settle128 — 多源校正 + 定档下载
===============================================
给「要纯正发行原版 + 指定码率」的音乐库任务用（128k / 320k 都支持）。

三方互校：
  ① 酷我（HotDownloader）：搜索候选 + 专辑详情（发行日期 / 曲目表）
  ② QQ音乐（HotDownloader）：专辑检索 → 发行日期交叉确认
  ③ 网易云（musicdl，独立第三方）：候选专辑 + 时长做第三票

判据（得分越高越可信）：
  +6 专辑发行年 == 目标年         +3 |差 1 年|
  -4 专辑像精选/合辑   -3 专辑名为空
  +2 该曲确实在这张专辑的曲目表里（专辑收录确认）
  +2 时长与网易云候选一致(±4s)
  QQ 专辑检索到同名 + 同发行年 → 记录 qq_album_ok

用法：
  python settle128.py --list /mnt/d/win9x/yuki98/data/music.json                 # 只出判定表
  python settle128.py --list ... --only 1,11,29                                  # 只跑指定编号(1-based)
  python settle128.py --list ... --download --quality 128kmp3 --dir /downloads/128k --out p128.json
  python settle128.py --list ... --download --quality 320kmp3 --dir /downloads/320k --out p320.json

环境：
  HotDownloader 凭据来自 HOTDL_URL/HOTDL_USER/HOTDL_PASSWORD 或私有配置文件
  musicdl 装在同目录 .venv-md，用那个解释器跑本脚本
"""
import argparse, json, os, re, time
import requests

from hotdl_config import credentials, run_cli

BAD_TITLE = re.compile(r'live|现场|演唱会|音乐会|encore|不插电|伴奏|卡拉ok|铃声|试听|串烧|dj版|广场舞|清唱|片段|remix|重制|纪念版|纯音乐|instrumental|acoustic|cover', re.I)
COMP_ALBUM = re.compile(r'精选|金曲|合辑|纪念|珍藏|典藏|年度|top\s*\d+|billboard|best\s*of|greatest|collection|hits|荟萃|一人一首|特辑|黄金|至尊|怀旧|歌单|同款|新歌\+|杂锦|拾|金选', re.I)

def norm(s):
    return re.sub(r'[\s·・\-—–_《》<>「」()（）\[\]【】,，.。、!！?？\'"“”~～/|]', '', (s or '')).lower()

def tmatch(a, b):
    a, b = norm(a), norm(b)
    return bool(a) and bool(b) and (a == b or a in b or b in a)

def dclose(a, b, tol=4):
    try:
        return abs(float(a) - float(b)) <= tol
    except Exception:
        return False

class HotDL:
    def __init__(self, url, user, pw):
        self.b = url.rstrip('/')
        self.s = requests.Session(); self.s.auth = (user, pw)

    def call(self, action, **kw):
        r = self.s.post(f'{self.b}/api/music/{action}', json=kw, timeout=45)
        if r.status_code != 200:
            raise RuntimeError(f'{action} http={r.status_code}')
        return r.json()

    def songs(self, platform, kw, limit=8):
        return (self.call('songs/search', platform=platform, keyword=kw, page=1, limit=limit) or {}).get('songs') or []

    def albums(self, platform, kw, limit=6):
        return (self.call('albums/search', platform=platform, keyword=kw, page=1, limit=limit) or {}).get('albums') or []

    def album(self, platform, aid):
        return self.call('albums/fetch', platform=platform, id=str(aid)) or {}

    def task(self, chosen, quality):
        payload = {'song': {'platform': chosen['platform'], 'id': chosen['id'], 'mid': chosen.get('mid', ''),
                            'title': chosen['title'], 'artist': chosen['artist'], 'album': chosen.get('album', ''),
                            'coverUrl': chosen.get('coverUrl', ''), 'mediaMid': chosen.get('mediaMid', ''),
                            'qualities': chosen.get('qualities', [])},
                   'desiredQuality': quality, 'duplicateAction': None}
        return self.s.post(f'{self.b}/api/tasks', json=payload, timeout=45).json()

    def patch_settings(self, changes, expected):
        cur = self.s.get(f'{self.b}/api/settings', timeout=20).json()
        return self.s.patch(f'{self.b}/api/settings',
                            json={'changes': changes, 'expected': expected, 'revision': cur.get('revision', 0)},
                            timeout=20).json()

    def tasks(self):
        return self.s.get(f'{self.b}/api/tasks', timeout=20).json()

_NE = None
def netease_candidates(title, artist):
    global _NE
    if _NE is None:
        from musicdl import musicdl
        _NE = musicdl.MusicClient(music_sources=['NeteaseMusicClient'])
    res = _NE.search(keyword=f'{title} {artist}')
    out = []
    for it in ((res or {}).get('NeteaseMusicClient') or [])[:8]:
        out.append({'name': it.song_name, 'artist': it.singers, 'album': it.album, 'dur': int(it.duration_s or 0)})
    return out

def best_netease(cands, title, artist):
    for c in cands:
        if not tmatch(c['name'], title):
            continue
        if artist and not tmatch(c['artist'], artist):
            continue
        if COMP_ALBUM.search(c['album'] or ''):
            continue
        return c
    return cands[0] if cands else None

def settle(hd, row, ne_cache, top=6):
    title, artist, want = row['title'], row['artist'], row.get('year')
    kw = f'{title} {artist}'
    raw = {}
    for p in ('kuwo', 'qqmusic'):
        try:
            raw[p] = hd.songs(p, kw, limit=8)
        except Exception:
            raw[p] = []
    cands = [s for s in raw['kuwo']
             if tmatch(s.get('title', ''), title) and tmatch(s.get('artist') or '', artist)
             and not BAD_TITLE.search(s.get('title') or '')]
    if not cands:
        cands = [s for s in raw['kuwo'] if tmatch(s.get('title', ''), title)][:3]
    try:
        ne_all = ne_cache.get(kw) or netease_candidates(title, artist)
        ne_cache[kw] = ne_all
    except Exception:
        ne_all = []
    ne_pick = best_netease(ne_all, title, artist)

    acache = {}
    def albumdet(aid):
        if aid and aid not in acache:
            try:
                acache[aid] = hd.album('kuwo', aid)
            except Exception:
                acache[aid] = {}
        return acache.get(aid) or {}

    scored = []
    for s in cands[:top]:
        sc, why = 0, []
        det = albumdet(s.get('albumId'))
        meta = det.get('album') or {}
        pub = str(meta.get('publishDate') or '')[:4]
        ay = int(pub) if pub.isdigit() else None
        if ay and want:
            if ay == want:
                sc += 6; why.append(f'发行年{ay}吻合')
            elif abs(ay - want) == 1:
                sc += 3; why.append(f'发行年{ay}±1')
            else:
                sc -= 2; why.append(f'发行年{ay}≠{want}')
        if s.get('album'):
            sc += 2
        else:
            sc -= 3; why.append('专辑名空')
        if COMP_ALBUM.search(s.get('album') or ''):
            sc -= 4; why.append('专辑像合辑')
        in_album = False
        for t in (det.get('songs') or []):
            if tmatch(t.get('title') or '', title):
                in_album = True
                if t.get('duration') and s.get('duration') and not dclose(t['duration'], s['duration'], 6):
                    why.append(f"专辑内{t['duration']}s≠{s['duration']}s")
                break
        if in_album:
            sc += 2; why.append('专辑收录确认')
        if ne_pick and s.get('duration') and dclose(s['duration'], ne_pick['dur'], 4):
            sc += 2; why.append('网易云时长一致')
        scored.append((sc, s, ay, why))
    scored.sort(key=lambda x: -x[0])
    best = scored[0] if scored else None

    res = {'no': None, 'title': title, 'artist': artist, 'want_year': want,
           'kuwo_top': [{'id': s['id'], 'album': s.get('album'), 'dur': s.get('duration')} for s in raw['kuwo'][:3]],
           'netease': {'album': (ne_pick or {}).get('album'), 'dur': (ne_pick or {}).get('dur')},
           'score': best[0] if best else None, 'album_year': best[2] if best else None,
           'why': best[3] if best else [], 'chosen': None, 'flags': [], 'verdict': '无候选'}
    if not best:
        return res
    s, ay = best[1], best[2]
    qq_ok = False
    try:
        for a in hd.albums('qqmusic', f"{s.get('album')} {artist}", limit=5):
            if tmatch(a.get('name', ''), s.get('album')) and str(a.get('publishDate') or '')[:4] == str(ay or ''):
                qq_ok = True; break
    except Exception:
        pass
    res['qq_album_ok'] = qq_ok
    flags = []
    if not s.get('album'):
        flags.append('无专辑名')
    if COMP_ALBUM.search(s.get('album') or ''):
        flags.append('专辑像合辑')
    if ay and want and ay != want:
        flags.append(f'发行年{ay}≠{want}')
    if ne_pick and s.get('duration') and not dclose(s['duration'], ne_pick['dur'], 6):
        flags.append(f"与网易云时长不同({ne_pick['dur']}s)")
    res['flags'] = flags
    res['verdict'] = '干净' if not flags else '待人工'
    res['chosen'] = {'platform': 'kuwo', 'id': s['id'], 'mid': s.get('mid', ''), 'title': s.get('title'),
                     'artist': s.get('artist'), 'album': s.get('album'), 'coverUrl': s.get('coverUrl', ''),
                     'mediaMid': s.get('mediaMid', ''), 'qualities': s.get('qualities', []),
                     'duration': s.get('duration')}
    return res

def main(log):
    ap = argparse.ArgumentParser()
    ap.add_argument('--list', required=True, help='music.json（title/artist/year）')
    ap.add_argument('--cred', help='private HotDownloader config path')
    ap.add_argument('--only', default='', help='只跑这些编号（1-based，逗号分隔）')
    ap.add_argument('--download', action='store_true')
    ap.add_argument('--quality', default='128kmp3')
    ap.add_argument('--dir', default=None, help='下载目录（PATCH settings.downloadDir，容器内路径）')
    ap.add_argument('--out', default='settle_out.json')
    a = ap.parse_args()

    cred = credentials(a.cred)
    hd = HotDL(cred['url'], cred['user'], cred['pass'])
    if a.dir:
        try:
            cur = hd.s.get(f"{cred['url']}/api/settings", timeout=20).json()['settings']
            hd.patch_settings({'downloadDir': a.dir, 'defaultQuality': a.quality},
                                  {'downloadDir': cur.get('downloadDir'), 'defaultQuality': cur.get('defaultQuality')})
            log.info('Requested download settings update')
        except Exception as e:
            log.warning('Download settings update failed (%s)', type(e).__name__)

    rows = json.load(open(a.list, encoding='utf-8'))
    only = {int(x) for x in a.only.split(',') if x.strip()} if a.only else None
    out, ne_cache = [], {}
    for i, row in enumerate(rows, 1):
        if only and i not in only:
            continue
        r = settle(hd, row, ne_cache); r['no'] = i
        out.append(r)
        ch = r['chosen'] or {}
        print(f"[{i:02d}] {row['title']}—{row['artist']:<14}{r['verdict']:<5} score={r['score']} "
              f"→ 《{ch.get('album')}》{ch.get('duration')}s 发行年={r['album_year']} "
              f"网易《{r['netease']['album']}》{r['netease']['dur']}s {'⚠' + '/'.join(r['flags']) if r['flags'] else ''}",
              flush=True)
        if a.download and ch:
            try:
                t = hd.task(ch, a.quality)
                # Keep task outcome fields used by downstream tooling, without persisting request URLs or response bodies.
                outcome = t.get('outcome', t)
                if isinstance(outcome, dict):
                    outcome = {key: outcome[key] for key in ('taskId', 'status', 'action') if key in outcome}
                elif outcome not in ('queued', 'created', 'duplicate', 'skipped', 'error'):
                    outcome = 'received'
                r['task'] = outcome
                log.info('Download queue response for row %d received', i)
            except Exception as e:
                r['task'] = 'ERR ' + type(e).__name__
                log.warning('Download queue request for row %d failed (%s)', i, type(e).__name__)
        time.sleep(0.3)
    json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    clean = sum(1 for r in out if r['verdict'] == '干净')
    print(f"\n{len(out)} 首：干净 {clean} / 待人工 {len(out)-clean} → {a.out}")

if __name__ == '__main__':
    raise SystemExit(run_cli(main))
