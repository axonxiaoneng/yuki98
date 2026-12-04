#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
settle_fallback — 128k 任务失败曲的回退下载

背景：酷我个别曲目的 128k 直链会回落成 100k（HotDownloader 直接判 error：
      “bitrate 不匹配: 请求 128，响应 100”）；另有个别曲目 128k 只给试听片段（约 11s）。
      实测可靠回退 = 取该曲 320k → ffmpeg 转 128k CBR。

两条通道取 320k：
  1) 洛雪星海源后端（默认，实测可用）：GET https://yy.zddyr.top/lx/api/?source=kuwo&songmid=<rid>&quality=320k
  2) HotDownloader：把同一首 desiredQuality 改成 320kmp3 重新入队（--via hotdl）

用法：
  python settle_fallback.py --tasks settle_all.json            # 从任务表里挑 error 的
  python settle_fallback.py --report settle_all.json --dry     # 只看要补哪些
"""
import argparse, base64, json, os, random, re, subprocess, time
import requests

FFMPEG = os.environ.get('FFMPEG', '/home/aquarius/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg')
FFPROBE = os.environ.get('FFPROBE', '/home/aquarius/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffprobe')
OUT_ROOT = '/home/aquarius/.hermes/cache/scratch/hotdl/downloads'

def clean(title, artist):
    t = re.sub(r'[ _\-—–]*《[^》]{0,40}》[^ \-—–]{0,26}', '', title or '')
    t = re.sub(r'[（(][^)）]{0,26}(?:插曲|主题曲|片尾曲|片头曲|宣传曲|推广曲|电影|电视剧|网络剧|动画|版)[^)）]{0,12}[)）]', '', t)
    return f"{t.strip(' -—–_')} - {artist}".strip(' -')

def lx_client():
    S = requests.Session(); S.headers.update({'User-Agent': 'lx-music'})
    ip = S.get('https://yy.zddyr.top/ip.php', timeout=12).json().get('ip', '0.0.0.0')
    tok = base64.b64encode(json.dumps({'device_id': 'lx-online-' + ''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=10)),
                                       'ip': ip, 'timestamp': int(time.time()),
                                       'random': ''.join(random.choices('abcdefghijklmnopqrstuvwxyz0123456789', k=10))}).encode()).decode()
    S.headers.update({'X-Token': tok, 'X-Client': 'XingHaiMusicSource/v3.2.12 (Linux)'})
    return S

def lx_url(S, songmid, quality='320k'):
    r = S.get('https://yy.zddyr.top/lx/api/', params={'source': 'kuwo', 'songmid': str(songmid),
                                                     'quality': quality}, timeout=25).json()
    return r.get('url') or ''

def to128(src, dst):
    subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', src, '-codec:a', 'libmp3lame',
                    '-b:a', '128k', '-ar', '44100', '-write_xing', '1', '-id3v2_version', '3', dst], check=True)
    o = subprocess.run([FFPROBE, '-v', 'error', '-show_entries', 'format=duration,bit_rate', '-of', 'csv=p=0', dst],
                       capture_output=True, text=True).stdout.strip()
    return o

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tasks', required=True, help='settle128 生成的判定/任务表 json')
    ap.add_argument('--cred', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hotdl_creds.txt'))
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--outdir', default=os.path.join(OUT_ROOT, '128k'))
    a = ap.parse_args()
    cred = dict(x.strip().split('=', 1) for x in open(a.cred) if '=' in x)
    H = requests.Session(); H.auth = (cred['user'], cred['pass'])
    tasks = H.get(f"{cred['url']}/api/tasks", timeout=20).json()
    rows = json.load(open(a.tasks, encoding='utf-8'))
    want = {r['title']: r for r in rows}
    todo, seen = [], set()
    for t in tasks:
        if t.get('status') not in ('error', 'failed', 'interrupted'):
            continue
        key = (t.get('platform'), str(t.get('songMid') or t.get('songId')))
        if key in seen:
            continue
        seen.add(key); todo.append(t)
    print(f"任务总数 {len(tasks)}，需要回退 {len(todo)} 条")
    os.makedirs(a.outdir, exist_ok=True)
    if a.dry:
        for t in todo:
            print('  -', t.get('songTitle'), '|', t.get('artist'), '|', t.get('songMid'), '|', (t.get('errorMsg') or '')[:70])
        return
    S = lx_client()
    for t in todo:
        name = clean(t.get('songTitle') or '', t.get('artist') or '')
        mid = t.get('songMid') or t.get('songId')
        print(f"\n→ {name} (songmid={mid}) | {(t.get('errorMsg') or '')[:60]}")
        for q in ('320k', 'flac'):
            try:
                u = lx_url(S, mid, q)
                if not u:
                    print(f'   {q}: 无链接，换下一档'); continue
                raw = os.path.join('/tmp', f'fb_{mid}.{q}.bin')
                d = requests.get(u, timeout=180, headers={'User-Agent': 'Mozilla/5.0'}).content
                open(raw, 'wb').write(d)
                if len(d) < 1_500_000:
                    print(f'   {q}: 只有 {len(d)/1e6:.2f}MB（疑似试听片段），换下一档'); continue
                dst = os.path.join(a.outdir, name + '.mp3')
                print('   ', q, '→ 转 128k:', to128(raw, dst), '→', dst)
                break
            except Exception as e:
                print(f'   {q} 失败: {type(e).__name__} {e}')

if __name__ == '__main__':
    main()
