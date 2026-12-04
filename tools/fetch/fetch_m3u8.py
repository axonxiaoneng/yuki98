#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用 ffmpeg 抓 影视站 m3u8（HLS）→ mp4（无损 -c copy）"""
import os, subprocess, sys, time

FF="/home/aquarius/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg"
FP="/home/aquarius/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffprobe"
WORK="/mnt/d/win9x/yuki98/tools/_cn"
LOG="/mnt/d/win9x/yuki98/tools/fetch_m3u8.log"
os.makedirs(WORK, exist_ok=True)

def log(m):
    line=time.strftime("%H:%M:%S")+"  "+m; print(line,flush=True)
    open(LOG,"a",encoding="utf-8").write(line+"\n")

JOBS=[
 ("https://vip.ffzy-play6.com/20221206/10068_4bfccafe/index.m3u8","https://3tjy.com/","jiafangyifang_hd","甲方乙方 (土狗·HD国语)"),
]
for url, ref, slug, desc in JOBS:
    out=os.path.join(WORK, slug+".mp4")
    if os.path.exists(out) and os.path.getsize(out)>50_000_000:
        log(f"[HAVE] {slug}"); continue
    log(f"抓流 {desc}")
    hdr=f"Referer: {ref}\r\nUser-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120\r\n"
    r=subprocess.run([FF,"-hide_banner","-loglevel","warning","-y",
        "-headers",hdr,"-i",url,"-c","copy","-bsf:a","aac_adtstoasc",out],capture_output=True,text=True)
    if os.path.exists(out) and os.path.getsize(out)>1_000_000:
        d=subprocess.run([FP,"-hide_banner","-v","error","-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height","-of","csv=p=0",out],
            capture_output=True,text=True).stdout.strip().replace("\n"," | ")
        log(f"  [DONE] {slug} {os.path.getsize(out)/1048576:.1f}MB  [{d}]")
    else:
        log(f"  [FAIL] {slug}  {(r.stderr or '')[-300:]}")
log("=== m3u8 抓取结束 ===")
