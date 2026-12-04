#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
淘"与 Win98 同期(1998~2000)"的片子 → 转成 RealPlayer G2 原生格式(rv20 + RealAudio 14.4k)

  国内电影 :《一个都不能少》1999        (1999-not-one-less-zhang-yimou-china)
  国外电影 :《楚门的世界》1998          (the-truman-show-1998-web-dl-1080p-dual)
  国内电视剧:待定（另见 tools/fetch_tv_series.py）

流程：阶段1 顺序下载所有源片 → 阶段2 并行转码 → 校验 + 写清单
产物：media/real/movies/*.rm(+.ram)  清单 media/real/_movies.tsv
"""
import json, os, subprocess, sys, time, urllib.parse

ROOT = "/mnt/d/win9x/yuki98"
REAL = os.path.join(ROOT, "media/real")
WORK = os.path.join(ROOT, "tools/_movies")
FF   = os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg")
FP   = os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffprobe")
PROXY = "http://127.0.0.1:7890"
BASE = "http://10.0.2.2:8000/media/real"
LOG  = os.path.join(ROOT, "tools/fetch_era_movies.log")

os.makedirs(os.path.join(REAL, "movies"), exist_ok=True)
os.makedirs(os.path.join(REAL, "tv"), exist_ok=True)
os.makedirs(WORK, exist_ok=True)

def log(m):
    line = time.strftime("%H:%M:%S") + "  " + m
    print(line, flush=True)
    open(LOG, "a", encoding="utf-8").write(line + "\n")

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

def fetch_file(md, name, dest):
    ident = md["metadata"]["identifier"]
    size = next((int(f["size"]) for f in md["files"] if f["name"] == name), 0)
    if os.path.exists(dest) and size and os.path.getsize(dest) == size:
        log(f"  [HAVE] {name} {size/1048576:.1f}MB"); return True
    url = f"https://archive.org/download/{ident}/{urllib.parse.quote(name)}"
    log(f"  下载 {name} ({size/1048576:.1f}MB) ...")
    r = subprocess.run(["curl","-sSL","-m","2400","-x",PROXY,"-C","-","--retry","3","--retry-delay","3",
                        "--speed-limit","120000","--speed-time","25","--retry-all-errors","-o",dest,url])
    ok = r.returncode == 0 and os.path.exists(dest) and (not size or os.path.getsize(dest) == size)
    if ok: log(f"  [DONE] {name} {os.path.getsize(dest)/1048576:.1f}MB")
    else:  log(f"  [FAIL] {name} rc={r.returncode}")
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

JOBS = [
 ("movie","movies","movie_notoneless_1999","1999-not-one-less-zhang-yimou-china",
  "1999 not one less (zhang yimou) (china).mp4","国内电影《一个都不能少》1999"),
 ("movie","movies","movie_trumanshow_1998","the-truman-show-1998-web-dl-1080p-dual",
  "The Truman Show 1998 WEB DL 1080p DUAL.mp4","国外电影《楚门的世界》1998"),
]

def main():
    log("=== 阶段1：下载源片 ===")
    todo = []
    for kind, sub, slug, ident, name, desc in JOBS:
        log(f"--- {desc}")
        md = metadata(ident)
        if not md: log("  metadata 失败，跳过"); continue
        src = os.path.join(WORK, slug + os.path.splitext(name)[1])
        if fetch_file(md, name, src):
            todo.append((kind, sub, slug, src, desc, ident, name))

    log(f"=== 阶段2：并行转码 {len(todo)} 个（rv20 + ra_144 / 320x240 / 12fps）===")
    rows = []
    procs = []
    for kind, sub, slug, src, desc, ident, name in todo:
        out = os.path.join(REAL, sub, slug + ".rm")
        if os.path.exists(out) and os.path.getsize(out) > 20000:
            log(f"  [SKIP] {slug}.rm 已存在（{os.path.getsize(out)/1048576:.1f}MB），不重转")
            rows.append((slug, desc, ident, name, os.path.getsize(src), os.path.getsize(out)))
            with open(os.path.join(REAL, sub, slug + ".ram"), "w", encoding="ascii") as f:
                f.write(f"{BASE}/{sub}/{slug}.rm\n")
            continue
        log(f"  启动 {slug}  (源 {os.path.getsize(src)/1048576:.0f}MB)")
        p = subprocess.Popen([FF,"-hide_banner","-loglevel","error","-y","-i",src,
            "-vf","scale=320:240:force_original_aspect_ratio=decrease,pad=320:240:(ow-iw)/2:(oh-ih)/2:black",
            "-r","12","-c:v","rv20","-q:v","12","-c:a","real_144","-ar","8000","-ac","1",
            "-max_muxing_queue_size","2048", out])
        procs.append((p, kind, sub, slug, out, src, desc, ident, name))
    rows = []
    for p, kind, sub, slug, out, src, desc, ident, name in procs:
        rc = p.wait()
        if rc != 0 or not os.path.exists(out) or os.path.getsize(out) < 20000:
            log(f"  ✗ {slug} 转码失败 rc={rc}"); continue
        with open(os.path.join(REAL, sub, slug + ".ram"), "w", encoding="ascii") as f:
            f.write(f"{BASE}/{sub}/{slug}.rm\n")
        log(f"  ✓ {slug}.rm {os.path.getsize(out)/1048576:.1f}MB  [{info(out)}]")
        rows.append((slug, desc, ident, name, os.path.getsize(src), os.path.getsize(out)))
    with open(os.path.join(REAL, "_movies.tsv"), "w", encoding="utf-8") as f:
        f.write("slug\tdescription\tarchive_id\tsource_file\tsrc_bytes\trm_bytes\n")
        for r in rows: f.write("\t".join(str(x) for x in r) + "\n")
    with open(os.path.join(REAL, "movies_playlist.ram"), "w", encoding="ascii") as f:
        for r in rows: f.write(f"{BASE}/{('movies' if r[0].startswith('movie_') else 'tv')}/{r[0]}.rm\n")
    log(f"=== 完成：{len(rows)}/{len(JOBS)} 个 RealMedia 产物 ===")
    for r in rows: log(f"    {BASE}/{('movies' if r[0].startswith('movie_') else 'tv')}/{r[0]}.rm")

if __name__ == "__main__":
    main()
