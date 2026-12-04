#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 B 站下载三部片（国内源、直连、无需翻墙）→ 供转 RealMedia 用"""
import os, subprocess, time

YT="/home/aquarius/.hermes/hermes-agent/venv/bin/yt-dlp"
WORK="/mnt/d/win9x/yuki98/tools/_cn"
os.makedirs(WORK, exist_ok=True)
LOG="/mnt/d/win9x/yuki98/tools/fetch_cn_shows.log"

JOBS=[
 ("BV1gCCjBgEaS","jiafangyifang_1997","甲方乙方(1997)"),
 ("BV1hY4y1G7XJ","truman_chinese_1998","楚门的世界(1998 中字/中配待验)"),
 ("BV1RmJbzrEYJ","liuluoguo_01_chinese","宰相刘罗锅 ep01(中文待验)"),
]

def log(m):
    line=time.strftime("%H:%M:%S")+"  "+m; print(line,flush=True)
    open(LOG,"a",encoding="utf-8").write(line+"\n")

for bv,slug,desc in JOBS:
    out=os.path.join(WORK, slug+".mp4")
    if os.path.exists(out) and os.path.getsize(out)>5_000_000:
        log(f"[HAVE] {slug}"); continue
    log(f"下载 {desc}   https://www.bilibili.com/video/{bv}")
    r=subprocess.run([YT,"--no-warnings","--no-playlist",
        "-f","bv*[height<=480]+ba/b[height<=480]/b",
        "--merge-output-format","mp4",
        "-o",out,
        "--referer","https://www.bilibili.com/",
        "--retries","5","--fragment-retries","10","--no-part",
        f"https://www.bilibili.com/video/{bv}"],capture_output=True,text=True)
    if os.path.exists(out):
        log(f"  [DONE] {slug} {os.path.getsize(out)/1048576:.1f}MB")
        pr=subprocess.run([os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffprobe"),
            "-hide_banner","-v","error","-show_entries","format=duration,size:stream=codec_type,codec_name,channels",
            "-of","csv=p=0",out],capture_output=True,text=True)
        log("  "+pr.stdout.strip().replace("\n"," | "))
    else:
        log("  [FAIL] "+(r.stderr or "")[-300:])
log("=== B站下载结束 ===")
