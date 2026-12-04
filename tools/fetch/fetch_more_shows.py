#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Yuki98 影库扩充 v2：
  1) 猫和老鼠：随机 5 集【威廉·汉纳/巴伯拉时期 1940s】+ 随机 5 集【查克·琼斯时期 1963-67】，交错混排
  2) 西游记后传 第 04~10 集
  3) 宰相刘罗锅 第 01 集（先验配音语言）
统一转 rv20 + RealAudio 14.4k / 320x240 / 12fps → media/real/cartoon|tv/
"""
import json, os, random, re, subprocess, time, urllib.parse

ROOT="/mnt/d/win9x/yuki98"; REAL=os.path.join(ROOT,"media/real"); WORK=os.path.join(ROOT,"tools/_movies")
FF=os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg")
FP=os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffprobe")
PROXY="http://127.0.0.1:7890"; BASE="http://10.0.2.2:8000/media/real"
LOG=os.path.join(ROOT,"tools/fetch_more_shows.log"); MAXPAR=5
random.seed()   # 真随机

CJ_ITEMS=[  # 查克·琼斯时期（1963-1967）单集条目
 "tom-and-jerry-pent-house-mouse-1963-ep128",
 "tom-and-jerry-the-cat-above-and-the-mouse-below-1964-ep129",
 "tom-and-jerry-is-there-a-doctor-in-the-mouse-1964-ep130",
 "tom-and-jerry-much-ado-about-mousing1964-ep131",
 "tom-and-jerry-snowbody-loves-me-1964-ep132",
 "tom-and-jerry-the-unshrinkable-jerry-mouse-1964-ep133",
 "tom-and-jerry-ah-sweet-mouse-story-of-life-1965-ep134",
 "tom-and-jerry-tom-ic-energy-1965-ep135",
 "tom-and-jerry-bad-day-at-cat-rock-1965-ep136",
 "tom-and-jerry-haunted-mouse-1965-ep138",
]
for d in ("cartoon","tv"): os.makedirs(os.path.join(REAL,d), exist_ok=True)
os.makedirs(WORK, exist_ok=True)

def log(m):
    line=time.strftime("%H:%M:%S")+"  "+m; print(line,flush=True)
    open(LOG,"a",encoding="utf-8").write(line+"\n")

def metadata(ident):
    for _ in range(4):
        r=subprocess.run(["curl","-sS","-m","45","-x",PROXY,f"https://archive.org/metadata/{ident}"],
                         capture_output=True,text=True)
        try:
            md=json.loads(r.stdout)
            if md.get("files"): return md
        except Exception: pass
        time.sleep(4)
    return None

def fetch(ident, name, dest):
    size=0
    md=metadata(ident)
    if md: size=next((int(f["size"]) for f in md["files"] if f["name"]==name),0)
    if os.path.exists(dest) and size and os.path.getsize(dest)==size:
        log(f"  [HAVE] {os.path.basename(dest)} {size/1048576:.1f}MB"); return True
    url=f"https://archive.org/download/{ident}/{urllib.parse.quote(name)}"
    log(f"  下载 [{ident}] {name} ({size/1048576:.1f}MB) ...")
    r=subprocess.run(["curl","-sSL","-m","2400","-x",PROXY,"-C","-","--retry","3","--retry-delay","3",
                      "--speed-limit","120000","--speed-time","25","--retry-all-errors","-o",dest,url])
    ok=r.returncode==0 and os.path.exists(dest) and (not size or os.path.getsize(dest)==size)
    log(("[DONE] " if ok else "[FAIL] ")+f"{name}")
    return ok

def pick_smallest_video(md):
    cands=[]
    for f in md.get("files",[]):
        n=f.get("name","")
        if n.lower().endswith((".mp4",".mkv")) and not n.startswith("__"):
            try: cands.append((int(f.get("size",0)), n))
            except: pass
    cands=[c for c in cands if c[0]>5*1048576]
    return min(cands)[1] if cands else None

def audio_info(p):
    r=subprocess.run([FP,"-hide_banner","-v","error","-show_entries","stream=index,codec_type,codec_name,channels:stream_tags=language",
                      "-of","json",p],capture_output=True,text=True)
    try:
        j=json.loads(r.stdout)
        return [f"{s.get('codec_name')}/{s.get('channels')}ch/lang={s.get('tags',{}).get('language','?')}"
                for s in j["streams"] if s["codec_type"]=="audio"]
    except Exception as e: return [f"err {e}"]

def transcode(src,out):
    return subprocess.Popen([FF,"-hide_banner","-loglevel","error","-y","-i",src,
        "-vf","scale=320:240:force_original_aspect_ratio=decrease,pad=320:240:(ow-iw)/2:(oh-ih)/2:black",
        "-r","12","-c:v","rv20","-q:v","12","-c:a","real_144","-ar","8000","-ac","1",
        "-max_muxing_queue_size","2048",out])

def main():
    log("=== 影库扩充 v2（猫和老鼠 5+5 混排）===")
    jobs=[]   # (ident, filename, slug, subdir, desc)
    # --- 汉纳版：从 11to20 里随机 5 集 ---
    md=metadata("tom-and-jerry-11to20")
    hb=[]
    if md:
        for f in md["files"]:
            b=os.path.basename(f["name"])
            m=re.match(r'^(01[1-9]|020)\s+(.+?)\s*\[(\d{4})\]\.mp4$', b)
            if m: hb.append((m.group(1), f["name"], m.group(2), m.group(3)))
    hb.sort()
    log(f"  汉纳版候选 {len(hb)} 集")
    hb_pick=random.sample(hb, min(5,len(hb)))
    for num,name,title,year in hb_pick:
        jobs.append(("tom-and-jerry-11to20", name, f"tj_hb_{num}", "cartoon", f"猫和老鼠·汉纳 {title} ({year})"))
    # --- 查克·琼斯版：随机 5 集 ---
    cj_pick=random.sample(CJ_ITEMS, min(5,len(CJ_ITEMS)))
    for ident in cj_pick:
        md2=metadata(ident)
        if not md2: log(f"  {ident} metadata 失败"); continue
        name=pick_smallest_video(md2)
        if not name: log(f"  {ident} 无可用视频"); continue
        slug="tj_cj_"+ident.split("-ep")[-1] if "-ep" in ident else "tj_cj_"+str(len(jobs))
        jobs.append((ident, name, slug, "cartoon", f"猫和老鼠·查克琼斯 {ident.split('tom-and-jerry-')[-1][:28]}"))
    # --- 混排：交错 ---
    hbj=[j for j in jobs if j[2].startswith("tj_hb_")]; cjj=[j for j in jobs if j[2].startswith("tj_cj_")]
    mixed=[]
    for i in range(max(len(hbj),len(cjj))):
        if i<len(hbj): mixed.append(hbj[i])
        if i<len(cjj): mixed.append(cjj[i])
    log("  混排顺序: "+", ".join(j[2] for j in mixed))
    # --- 西游记后传 04~10 ---
    md3=metadata("XiyoujiHouzhuan")
    if md3:
        for i in range(4,11):
            nm=f"{i:02d}.mp4"
            if any(f["name"]==nm for f in md3["files"]):
                mixed.append(("XiyoujiHouzhuan", nm, f"tv_xiyoujihouzhuan_2000_ep{i:02d}", "tv", f"西游记后传 {i:02d}"))
    # --- 宰相刘罗锅 01 ---
    md4=metadata("te-tuong-luu-gu-3-audio-line-tv-remux-by-tatam")
    if md4:
        cand=[f["name"] for f in md4["files"] if re.match(r'^01\s', os.path.basename(f["name"])) and f["name"].endswith(".mp4")]
        if cand: mixed.append(("te-tuong-luu-gu-3-audio-line-tv-remux-by-tatam", cand[0], "tv_liuluoguo_01", "tv", "宰相刘罗锅 01"))

    log(f"=== 共 {len(mixed)} 个任务，开始下载+转码 ===")
    pending=[]; rows=[]
    for ident,name,slug,sub,desc in mixed:
        src=os.path.join(WORK, slug+os.path.splitext(name)[1])
        if not fetch(ident,name,src):
            log(f"  {desc} 失败，跳过"); continue
        if slug=="tv_liuluoguo_01":
            log(f"  【配音检查】{desc} 音轨: " + " | ".join(audio_info(src)))
        pending.append((src, os.path.join(REAL,sub,slug+".rm"), slug, sub, desc))
    running=[]
    while pending or running:
        while pending and len(running)<MAXPAR:
            src,out,slug,sub,desc=pending.pop(0)
            log(f"  启动 {slug}"); running.append((transcode(src,out),out,slug,sub,desc,src))
        time.sleep(3)
        for it in running[:]:
            p,out,slug,sub,desc,src=it
            if p.poll() is not None:
                running.remove(it)
                if os.path.exists(out) and os.path.getsize(out)>20000:
                    open(os.path.join(REAL,sub,slug+".ram"),"w",encoding="ascii").write(f"{BASE}/{sub}/{slug}.rm\n")
                    d=subprocess.run([FP,"-hide_banner","-v","error","-show_entries","format=duration,size","-of","csv=p=0",out],capture_output=True,text=True).stdout.strip()
                    log(f"  ✓ {slug}.rm {os.path.getsize(out)/1048576:.1f}MB [{d}]")
                    rows.append((slug,desc,os.path.getsize(src),os.path.getsize(out)))
                else:
                    log(f"  ✗ {slug} 转码失败")
    with open(os.path.join(REAL,"_more.tsv"),"w",encoding="utf-8") as f:
        f.write("slug\tdesc\tsrc_bytes\trm_bytes\n")
        for r in rows: f.write("\t".join(str(x) for x in r)+"\n")
    log(f"=== 完成 {len(rows)}/{len(mixed)} ===")
    for r in rows: log(f"    {BASE}/{('cartoon' if r[0].startswith('tj_') else 'tv')}/{r[0]}.rm")

if __name__=="__main__":
    main()
