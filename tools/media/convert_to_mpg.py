#!/usr/bin/env python3
"""把 host_player/ 里的原始 mp4 批量转成 Win98(WMP 6.4) 能播【且带声】的 MPEG-1 .mpg。

为什么不是 .rm：ffmpeg 的 RealAudio 编码器/muxer 写出的音轨时间戳全是 0（零长度音轨），
RealPlayer G2 拿到必然「有画无声」——这条已在 2026-10-02 实测确认。

参数：320x240 / 25fps / 420k 视频 + 96k mp2 单声道 44.1k（体积≈0.5Mbps）
输出：media/real/{movies,tv,cartoon}/<同名>.mpg（已存在且 >100KB 则跳过）
用法：python3 convert_to_mpg.py [--parallel N]
"""
import argparse
import glob
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

FF = os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg")
SRC = "/mnt/d/win9x/yuki98/host_player"
DST = "/mnt/d/win9x/yuki98/media/real"
LOG = os.path.join(DST, "_convert.log")


def bucket(name):
    if name.startswith("movie_"):
        return "movies"
    if name.startswith("tv_"):
        return "tv"
    if name.startswith("tj_"):
        return "cartoon"
    return "clips"


def log(line):
    with open(LOG, "a") as f:
        f.write("%s  %s\n" % (time.strftime("%H:%M:%S"), line))
    print(line, flush=True)


def one(args):
    i, n, src, out = args
    os.makedirs(os.path.dirname(out), exist_ok=True)
    t0 = time.time()
    cmd = [
        FF, "-hide_banner", "-v", "error", "-y", "-i", src,
        "-threads", "2",
        "-c:v", "mpeg1video", "-b:v", "420k", "-maxrate", "700k", "-bufsize", "1400k",
        "-vf", "scale=320:240:force_original_aspect_ratio=decrease,"
               "pad=320:240:(ow-iw)/2:(oh-ih)/2",
        "-r", "25",
        "-c:a", "mp2", "-b:a", "96k", "-ar", "44100", "-ac", "1",
        out,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    el = time.time() - t0
    size = os.path.getsize(out) / 1048576 if os.path.exists(out) else 0
    log("[%d/%d] %s  %.1fMB  %.0fs  rc=%d" % (i, n, os.path.basename(out), size, el, r.returncode))
    if r.returncode != 0:
        log("    ERR " + (r.stderr or "")[-300:].replace("\n", " "))
    return r.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parallel", type=int, default=2)
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(SRC, "*.mp4")))
    todo = []
    for f in files:
        base = os.path.basename(f)[:-4]
        out = os.path.join(DST, bucket(base), base + ".mpg")
        if os.path.exists(out) and os.path.getsize(out) > 100 * 1024:
            log("SKIP %s（已存在）" % os.path.basename(out))
            continue
        todo.append((f, out))
    log("=== 开始：待转 %d / 共 %d，并行 %d ===" % (len(todo), len(files), a.parallel))
    jobs = [(i, len(todo), f, o) for i, (f, o) in enumerate(todo, 1)]
    bad = 0
    with ThreadPoolExecutor(max_workers=a.parallel) as ex:
        for rc in ex.map(one, jobs):
            if rc != 0:
                bad += 1
    log("=== 全部结束：失败 %d / %d ===" % (bad, len(todo)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
