#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
《西游记后传》(2000) 前 3 集 → RealPlayer G2 原生格式 (rv20 + ra_144)
源：archive.org item XiyoujiHouzhuan （VCD 转制，每集约 248MB）
产物：media/real/tv/tv_xiyoujihouzhuan_2000_ep0N.rm (+.ram)
"""
import json, os, subprocess, time, urllib.parse

ROOT = "/mnt/d/win9x/yuki98"
REAL = os.path.join(ROOT, "media/real")
WORK = os.path.join(ROOT, "tools/_movies")
FF   = os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg")
FP   = os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffprobe")
PROXY = "http://127.0.0.1:7890"
BASE = "http://10.0.2.2:8000/media/real"
LOG  = os.path.join(ROOT, "tools/fetch_tv_series.log")
IDENT = "XiyoujiHouzhuan"
EPISODES = ["01.mp4", "02.mp4", "03.mp4"]

os.makedirs(os.path.join(REAL, "tv"), exist_ok=True)
os.makedirs(WORK, exist_ok=True)

def log(m):
    line = time.strftime("%H:%M:%S") + "  " + m
    print(line, flush=True)
    open(LOG, "a", encoding="utf-8").write(line + "\n")

def curl(args):
    return subprocess.run(["curl","-sS","-m","2400","-x",PROXY] + args)

def metadata(ident):
    for i in range(4):
        r = subprocess.run(["curl","-sS","-m","45","-x",PROXY,
                            f"https://archive.org/metadata/{ident}"], capture_output=True, text=True)
        try:
            md = json.loads(r.stdout)
            if md.get("files"): return md
        except Exception: pass
        time.sleep(4)
    return None

def fetch(md, name, dest):
    size = next((int(f["size"]) for f in md["files"] if f["name"] == name), 0)
    if os.path.exists(dest) and size and os.path.getsize(dest) == size:
        log(f"  [HAVE] {name} {size/1048576:.1f}MB"); return True
    url = f"https://archive.org/download/{IDENT}/{urllib.parse.quote(name)}"
    log(f"  下载 {name} ({size/1048576:.1f}MB) ...")
    r = curl(["-L","-C","-","--retry","3","--retry-delay","3","--speed-limit","120000",
              "--speed-time","25","--retry-all-errors","-o",dest,url])
    ok = r.returncode == 0 and os.path.exists(dest) and (not size or os.path.getsize(dest) == size)
    log(("[DONE] " if ok else "[FAIL] ") + f"{name} {os.path.getsize(dest)/1048576:.1f}MB")
    return ok

def info(p):
    r = subprocess.run([FP,"-hide_banner","-v","error","-show_entries",
        "stream=codec_name,codec_type,width,height:format=duration,size,bit_rate","-of","json",p],
        capture_output=True, text=True)
    try:
        j=json.loads(r.stdout); v=[s for s in j["streams"] if s["codec_type"]=="video"]
        a=[s for s in j["streams"] if s["codec_type"]=="audio"]; f=j.get("format",{})
        return (f"v={v[0]['codec_name'] if v else '-'}:{v[0].get('width','')}x{v[0].get('height','') if v else ''} "
                f"a={a[0]['codec_name'] if a else '-'} {float(f.get('duration',0))/60:.1f}分 "
                f"{int(f.get('size',0))/1048576:.1f}MB {int(f.get('bit_rate',0))//1000}kbps")
    except Exception as e: return f"probe失败:{e}"

def main():
    log("=== 《西游记后传》(2000) 开始 ===")
    md = metadata(IDENT)
    if not md:
        log("metadata 失败"); return
    todo = []
    for ep in EPISODES:
        epno = os.path.splitext(ep)[0]
        slug = f"tv_xiyoujihouzhuan_2000_ep{epno}"
        src = os.path.join(WORK, slug + ".mp4")
        if fetch(md, ep, src):
            todo.append((slug, src, ep))
    log(f"=== 并行转码 {len(todo)} 集 ===")
    procs = []
    for slug, src, ep in todo:
        out = os.path.join(REAL, "tv", slug + ".rm")
        if os.path.exists(out) and os.path.getsize(out) > 20000:
            log(f"  [SKIP] {slug}.rm 已存在"); continue
        log(f"  启动 {slug} (源 {os.path.getsize(src)/1048576:.0f}MB)")
        p = subprocess.Popen([FF,"-hide_banner","-loglevel","error","-y","-i",src,
            "-vf","scale=320:240:force_original_aspect_ratio=decrease,pad=320:240:(ow-iw)/2:(oh-ih)/2:black",
            "-r","12","-c:v","rv20","-q:v","12","-c:a","real_144","-ar","8000","-ac","1",
            "-max_muxing_queue_size","2048", out])
        procs.append((p, slug, out, src, ep))
    rows = []
    for p, slug, out, src, ep in procs:
        rc = p.wait()
        if rc != 0 or not os.path.exists(out):
            log(f"  ✗ {slug} 转码失败 rc={rc}"); continue
        with open(os.path.join(REAL,"tv", slug + ".ram"), "w", encoding="ascii") as f:
            f.write(f"{BASE}/tv/{slug}.rm\n")
        log(f"  ✓ {slug}.rm {os.path.getsize(out)/1048576:.1f}MB  [{info(out)}]")
        rows.append((slug, ep, os.path.getsize(src), os.path.getsize(out)))
    with open(os.path.join(REAL,"_tv.tsv"), "w", encoding="utf-8") as f:
        f.write("slug\tep\tsrc_bytes\trm_bytes\n")
        for r in rows: f.write("\t".join(str(x) for x in r) + "\n")
    log(f"=== 《西游记后传》完成：{len(rows)} 集 ===")
    for r in rows: log(f"    {BASE}/tv/{r[0]}.rm")

if __name__ == "__main__":
    main()
