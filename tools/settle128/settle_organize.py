#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
settle_organize — 把 HotDownloader 下来的文件按码率分档、洗文件名、（可选）打包

- 识别文件名里的 [128kmp3] / [320kmp3] 标签 → 移动到 <root>/128k 或 <root>/320k
- 洗掉酷我标题里带的副标题噪声（. -《...》...插曲 / (电影版) 之类）与占位符残留
- --listen <json> 可选：用判定表里的正名（曲名/歌手/专辑）覆盖文件名
- --zip <dir> 可选：把 128k / 320k 两个目录各打一个 zip 到指定目录

用法：
  python settle_organize.py --root /home/aquarius/.hermes/cache/scratch/hotdl/downloads
  python settle_organize.py --root ... --listen settle_all.json --zip /mnt/d/desktop
"""
import argparse, json, os, re, shutil, unicodedata, zipfile

TAG = re.compile(r'\[(128kmp3|320kmp3|flac|192kmp3)\]', re.I)
NOISE = re.compile(r'[ _\-—–]*《[^》]{0,40}》[^ \-—–]{0,26}|[（(][^)）]{0,26}(?:插曲|主题曲|片尾曲|片头曲|宣传曲|推广曲|电影|电视剧|网络剧|动画|版)[^)）]{0,12}[)）]|_')

def clean(name):
    n = os.path.splitext(name)[0]
    n = TAG.sub('', n)
    n = n.replace('{title}', '').replace('{song}', '').replace('{artist}', '').replace('{album}', '').replace('{quality}', '')
    n = NOISE.sub('', n)
    n = re.sub(r'\s*[-—–]\s*$', '', n)
    n = re.sub(r'\s{2,}', ' ', n).strip(' -—–_')
    return n

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', required=True)
    ap.add_argument('--listen', default=None)
    ap.add_argument('--zip', dest='zipdir', default=None)
    a = ap.parse_args()

    fixes = {}
    if a.listen and os.path.exists(a.listen):
        for r in json.load(open(a.listen, encoding='utf-8')):
            ch = r.get('chosen') or {}
            if ch.get('title'):
                key = (ch['title'] or '')[:6]
                fixes[key] = (ch['title'], ch.get('artist') or '')

    moved = {'128k': 0, '320k': 0, 'other': 0}
    for fn in sorted(os.listdir(a.root)):
        src = os.path.join(a.root, fn)
        if not os.path.isfile(src):
            continue
        m = TAG.search(fn)
        bucket = '128k' if (m and m.group(1).lower() == '128kmp3') else ('320k' if (m and m.group(1).lower() == '320kmp3') else 'other')
        base, ext = os.path.splitext(fn)
        newbase = clean(base)
        for k, (t, ar) in fixes.items():
            if k and k in newbase:
                newbase = f'{t} - {ar}'
                break
        dest_dir = os.path.join(a.root, bucket) if bucket != 'other' else a.root
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, newbase + ext)
        if os.path.abspath(src) == os.path.abspath(dest):
            continue
        if os.path.exists(dest):
            os.remove(dest)
        shutil.move(src, dest)
        moved[bucket] += 1
        print(f'  {bucket:>5} | {fn}  →  {newbase}{ext}')
        # 同名歌词一起搬
        lsrc = os.path.join(a.root, base + '.lrc')
        if os.path.exists(lsrc):
            shutil.move(lsrc, os.path.join(dest_dir, newbase + '.lrc'))
    print(f"\n分档结果: 128k={moved['128k']} 320k={moved['320k']} 其他={moved['other']}")

    if a.zipdir:
        os.makedirs(a.zipdir, exist_ok=True)
        for b in ('128k', '320k'):
            d = os.path.join(a.root, b)
            files = [f for f in sorted(os.listdir(d)) if os.path.isfile(os.path.join(d, f))] if os.path.isdir(d) else []
            if not files:
                print(f'跳过 {b}（空）'); continue
            zpath = os.path.join(a.zipdir, f'yuki98_music_{b}.zip')
            with zipfile.ZipFile(zpath, 'w', zipfile.ZIP_DEFLATED) as z:
                for f in files:
                    z.write(os.path.join(d, f), arcname=f'{b}/{f}')
            print(f'打包 {b}: {len(files)} 个文件 → {zpath} ({os.path.getsize(zpath)/1e6:.1f} MB)')

if __name__ == '__main__':
    main()
