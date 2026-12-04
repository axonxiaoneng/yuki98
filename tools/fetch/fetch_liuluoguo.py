#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""《宰相刘罗锅》ep01~ep10 → RealMedia（rv20 320x240 + RealAudio 14.4k），4 并发"""
import os, subprocess, time

FF=os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg")
FP=os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffprobe")
ROOT="/mnt/d/win9x/yuki98"; BASE="http://10.0.2.2:8000/media/real"
LOG=os.path.join(ROOT,"tools/fetch_cn_shows.log"); MAXPAR=4

def log(m):
    line=time.strftime("%H:%M:%S")+"  "+m; print(line,flush=True)
    open(LOG,"a",encoding="utf-8").write(line+"\n")

def info(p):
    r=subprocess.run([FP,"-hide_banner","-v","error","-show_entries",
        "stream=codec_name,width,height:format=duration,size,bit_rate","-of","csv=p=0",p],
        capture_output=True,text=True)
    return r.stdout.strip().replace("\n"," | ")

log("=== 刘罗锅 ep01~10 转 RealMedia（4 并发）===")
pending=[]; running=[]; rows=[]
for i in range(1,11):
    slug=f"tv_liuluoguo_ep{i:02d}"
    src=os.path.join(ROOT,f"tools/_cn/liuluoguo_ep{i:02d}.mp4")
    out=os.path.join(ROOT,f"media/real/tv/{slug}.rm")
    if not os.path.exists(src): log(f"  缺源 {slug}"); continue
    if os.path.exists(out) and os.path.getsize(out)>20000: log(f"  [HAVE] {slug}"); continue
    pending.append((src,out,slug))

while pending or running:
    while pending and len(running)<MAXPAR:
        src,out,slug=pending.pop(0)
        log(f"  启动 {slug}  源 {os.path.getsize(src)/1048576:.0f}MB")
        p=subprocess.Popen([FF,"-hide_banner","-loglevel","error","-y","-i",src,
            "-vf","scale=320:240:force_original_aspect_ratio=decrease,pad=320:240:(ow-iw)/2:(oh-ih)/2:black",
            "-r","12","-c:v","rv20","-q:v","12","-c:a","real_144","-ar","8000","-ac","1",
            "-max_muxing_queue_size","2048",out])
        running.append((p,out,slug,src))
    time.sleep(3)
    for it in running[:]:
        p,out,slug,src=it
        if p.poll() is not None:
            running.remove(it)
            if os.path.exists(out) and os.path.getsize(out)>20000:
                open(os.path.join(ROOT,"media/real/tv",slug+".ram"),"w",encoding="ascii").write(f"{BASE}/tv/{slug}.rm\n")
                log(f"  ✓ {slug}.rm {os.path.getsize(out)/1048576:.1f}MB [{info(out)}]")
                rows.append((slug,os.path.getsize(src),os.path.getsize(out)))
            else:
                log(f"  ✗ {slug} 转码失败")
log(f"=== 完成 {len(rows)}/10 ===")
