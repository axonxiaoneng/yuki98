#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
为宿主机播放器（PotPlayer 等）做"友好版"：把 .rm（rv20 + RealAudio 14.4k）
转成 H.264 + AAC 的 .mp4 —— 画面分辨率不变（320x240，保持复古观感），只是换成现代编码。
输出：D:\\win9x\\yuki98\\host_player\\*.mp4
"""
import glob, os, subprocess, time, json

ROOT="/mnt/d/win9x/yuki98"
SRC=[s for s in ("media/real/movies","media/real/tv","media/real/cartoon")]
OUT=os.path.join(ROOT,"host_player")
FF=os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg")
FP=os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffprobe")
LOG=os.path.join(ROOT,"tools/make_host_mp4.log")
os.makedirs(OUT, exist_ok=True)

def log(m):
    line=time.strftime("%H:%M:%S")+"  "+m; print(line,flush=True)
    open(LOG,"a",encoding="utf-8").write(line+"\n")

def probe_level(p):
    r=subprocess.run([FF,"-hide_banner","-i",p,"-vn","-af","volumedetect","-f","null","-"],
                     capture_output=True,text=True)
    return " ".join(l.split("] ")[-1] for l in r.stderr.splitlines() if "volume:" in l)

def main():
    log("=== 生成宿主机观看版（H.264 + AAC）===")
    files=[]
    for d in SRC:
        files += sorted(glob.glob(os.path.join(ROOT,d,"*.rm")))
    log(f"  待处理 {len(files)} 个 .rm")
    done=0
    for src in files:
        name=os.path.basename(src).replace(".rm",".mp4")
        dst=os.path.join(OUT,name)
        if os.path.exists(dst) and os.path.getsize(dst)>100000:
            log(f"  [HAVE] {name}"); done+=1; continue
        t0=time.time()
        # 两步法：先把 .rm 音轨解成干净 PCM（修掉 ra_144 的假时长/乱时间戳），再与视频一起编 AAC
        # 中间 WAV 必须放 D 盘（约 1GB，放 /tmp 内存盘会被 OOM 杀掉）
        os.makedirs(os.path.join(ROOT,"tools/_wav"), exist_ok=True)
        wav=os.path.join(ROOT,"tools/_wav", name+".wav")
        subprocess.run([FF,"-hide_banner","-loglevel","error","-y","-i",src,"-vn",
                        "-ac","2","-ar","44100",wav],capture_output=True,text=True)
        r=subprocess.run([FF,"-hide_banner","-loglevel","error","-y","-i",src,"-i",wav,
                          "-map","0:v","-map","1:a",
                          "-c:v","libx264","-preset","veryfast","-crf","26","-pix_fmt","yuv420p",
                          "-c:a","aac","-b:a","128k","-ar","44100","-ac","2",
                          "-movflags","+faststart", dst],capture_output=True,text=True)
        try: os.remove(wav)
        except OSError: pass
        if r.returncode!=0 or not os.path.exists(dst):
            log(f"  ✗ {name} 失败: {r.stderr[-200:]}"); continue
        mb=os.path.getsize(dst)/1048576
        log(f"  ✓ {name} {mb:.1f}MB ({time.time()-t0:.0f}s)  音轨电平: {probe_level(dst)}")
        done+=1
    log(f"=== 完成 {done}/{len(files)}，输出目录 host_player/ ===")

if __name__=="__main__":
    main()
