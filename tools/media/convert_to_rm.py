#!/usr/bin/env python3
"""把 host_player/ 的原始 mp4 批量转成【RealPlayer 原生可放】的 .rm。

配方（2026-10-02 在客户机 RealPlayer Plus G2 上实测通过）：
  rv20 视频 320x240 10fps + AC3(dnet) 音频 单声道 32kHz 64k
  + 起始时间对齐 + -muxdelay 0（治音视频不同步）
注意：ffmpeg 的 real_144 编码器写出的音轨 pts 全是 0（零长度音轨）→ RealPlayer 必然没声，
      所以音轨必须用 ac3；44.1kHz 立体声 G2 不认，必须 32kHz 单声道。

输出：media/real/{movies,tv,cartoon}/<同名>.rm（已存在且 >100KB 则跳过）
用法：python3 convert_to_rm.py [--parallel N]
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
LOG = os.path.join(DST, "_convert_rm.log")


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
    i, n, src, out, threads = args
    os.makedirs(os.path.dirname(out), exist_ok=True)
    t0 = time.time()
    cmd = [
        FF, "-hide_banner", "-v", "error", "-y", "-i", src,
        "-threads", str(threads),
        "-c:v", "rv20", "-q:v", "10", "-s", "320x240", "-r", "10",
        "-vf", "scale=320:240:force_original_aspect_ratio=decrease,"
               "pad=320:240:(ow-iw)/2:(oh-ih)/2",
        "-c:a", "ac3", "-b:a", "64k", "-ar", "32000", "-ac", "1",
        "-strict", "-2", "-async", "1", "-muxdelay", "0", "-muxpreload", "0",
        out,
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    el = time.time() - t0
    size = os.path.getsize(out) / 1048576 if os.path.exists(out) else 0
    log("[%d/%d] %s  %.1fMB  %.0fs  rc=%d" % (i, n, os.path.basename(out), size, el, r.returncode))
    if r.returncode != 0:
        log("    ERR " + (r.stderr or "")[-300:].replace("\n", " "))
    return r.returncode


def done_set():
    """已成功转过的文件名集合（从日志里读 rc=0 的条目）——比"看文件大小"可靠：
    被 kill 打断会留下不完整的 .rm，只按大小判断会误跳过。"""
    done = set()
    if os.path.exists(LOG):
        for line in open(LOG, errors="replace"):
            if "rc=0" in line:
                parts = line.split()
                for p in parts:
                    if p.endswith((".rm", ".mpg")):
                        done.add(os.path.basename(p))
                        break
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parallel", type=int, default=1)
    ap.add_argument("--threads", type=int, default=2)
    a = ap.parse_args()

    files = sorted(glob.glob(os.path.join(SRC, "*.mp4")))
    done = done_set()
    todo = []
    for f in files:
        base = os.path.basename(f)[:-4]
        out = os.path.join(DST, bucket(base), base + ".rm")
        if base + ".rm" in done:
            log("SKIP %s（日志记录已成功）" % os.path.basename(out))
            continue
        if os.path.exists(out):
            os.remove(out)      # 上次被中断的不完整文件：删掉重转
            log("重转 %s（上次未完成）" % os.path.basename(out))
        todo.append((f, out))
    log("=== 开始：待转 %d / 共 %d，并行 %d ===" % (len(todo), len(files), a.parallel))
    jobs = [(i, len(todo), f, o, a.threads) for i, (f, o) in enumerate(todo, 1)]
    bad = 0
    with ThreadPoolExecutor(max_workers=a.parallel) as ex:
        for rc in ex.map(one, jobs):
            if rc != 0:
                bad += 1
    log("=== 全部结束：失败 %d / %d ===" % (bad, len(todo)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
