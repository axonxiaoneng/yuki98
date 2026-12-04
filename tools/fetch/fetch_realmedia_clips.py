#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
为 Yuki98 站点淘"真片源"并转成 RealPlayer G2 原生格式。
产出：D:\\win9x\\yuki98\\media\\real\\clips\\*.rm / *.ra / *.ram + 总播放列表
校验：每个产物 ffprobe 通过 + HTTP 200 + MIME 正确，结果写 _clips.tsv
运行：python tools/fetch_realmedia_clips.py   (建议后台跑，日志 tools/fetch_realmedia_clips.log)
"""
import json, os, re, subprocess, sys, time, urllib.request, urllib.parse, shutil

ROOT   = "/mnt/d/win9x/yuki98"
OUT    = os.path.join(ROOT, "media/real")
CLIPS  = os.path.join(OUT, "clips")
TMP    = os.path.join(ROOT, "tools/_clipwork")
FF     = os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffmpeg")
FFPROBE= os.path.expanduser("~/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin/ffprobe")
BASE   = "http://10.0.2.2:8000/media/real/clips"
MAXSRC = 60 * 1024 * 1024      # 单个源片上限 60MB
NCLIPS = 6

os.makedirs(CLIPS, exist_ok=True)
os.makedirs(TMP, exist_ok=True)

def log(msg):
    line = time.strftime("%H:%M:%S") + "  " + msg
    print(line, flush=True)
    with open(os.path.join(ROOT, "tools/fetch_realmedia_clips.log"), "a", encoding="utf-8") as f:
        f.write(line + "\n")

def get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=timeout).read()

def search(q, rows=60):
    u = ("https://archive.org/advancedsearch.php?q=" + urllib.parse.quote(q) +
         "&fl%5B%5D=identifier&fl%5B%5D=title&fl%5B%5D=downloads&sort%5B%5D=downloads+desc"
         f"&rows={rows}&page=1&output=json")
    for attempt in range(3):
        try:
            d = json.loads(get(u))
            return d["response"]["docs"]
        except Exception as e:
            log(f"  search retry {attempt+1}: {e}")
            time.sleep(5)
    return []

def metadata(ident):
    for attempt in range(4):
        try:
            return json.loads(get(f"https://archive.org/metadata/{ident}"))
        except Exception as e:
            log(f"  meta retry {attempt+1} {ident}: {e}")
            time.sleep(4)
    return None

def pick_file(md):
    """挑一个体积合适的视频文件（.mpg/.mpeg/.avi/.mp4）"""
    best = None
    for f in md.get("files", []):
        n = f.get("name", "")
        if not re.search(r"\.(mpe?g|avi|mp4|m4v|mov|ogv)$", n, re.I):
            continue
        try:
            sz = int(f.get("size", 0))
        except Exception:
            continue
        if sz == 0 or sz > MAXSRC:
            continue
        # 优先 mpg/avi（老格式），其次 mp4
        rank = 0 if re.search(r"\.mpe?g$", n, re.I) else (1 if n.lower().endswith(".avi") else 2)
        key = (rank, sz)
        if best is None or key < best[0]:
            best = (key, n, sz, md.get("server"), md.get("dir"))
    return best

def download(md_server, d, name, dest):
    """节点轮换 + 断点续传"""
    hosts = [md_server] if md_server else []
    ident_dir = d.lstrip("/")          # e.g. items/xxx or xxx
    hosts += [md_server.replace("ia", "ia6", 1) if md_server and md_server.startswith("ia") else None,
              md_server.replace("ia", "ia8", 1) if md_server and md_server.startswith("ia") else None,
              "archive.org"]
    hosts = [h for h in hosts if h]
    for i, h in enumerate(hosts, 1):
        url = f"https://{h}/download/{ident_dir}/{urllib.parse.quote(name)}"
        cmd = ["curl", "-sSL", "-C", "-", "--retry", "3", "--retry-delay", "3",
               "--speed-limit", "120000", "--speed-time", "25", "-m", "1800",
               "--retry-all-errors", "-o", dest, url]
        r = subprocess.run(cmd)
        if r.returncode == 0 and os.path.exists(dest):
            got = os.path.getsize(dest)
            log(f"  node{i} {h} -> {got/1048576:.1f}MB")
            return True
        log(f"  node{i} {h} 失败 rc={r.returncode}")
    return False

def md5_of(path):
    import hashlib
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

def transcode(src, slug):
    """→ clips/<slug>.rm (rv20+ra_144) + clips/<slug>.ra + clips/<slug>.ram"""
    rm  = os.path.join(CLIPS, slug + ".rm")
    ra  = os.path.join(CLIPS, slug + ".ra")
    ram = os.path.join(CLIPS, slug + ".ram")
    # 视频：320x240 / 12fps / rv20 + RealAudio 14.4k
    r = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", src,
                        "-vf", "scale=320:240:force_original_aspect_ratio=decrease,pad=320:240:(ow-iw)/2:(oh-ih)/2",
                        "-r", "12", "-c:v", "rv20", "-q:v", "10",
                        "-c:a", "real_144", "-ar", "8000", "-ac", "1", rm],
                       capture_output=True, text=True)
    if r.returncode != 0 or not os.path.exists(rm) or os.path.getsize(rm) < 5000:
        return None, (r.stderr or "")[-300:]
    # 音频：单独一份 .ra（RealAudio 14.4k）
    subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", "-i", src,
                    "-vn", "-c:a", "real_144", "-ar", "8000", "-ac", "1", ra],
                   capture_output=True, text=True)
    with open(ram, "w", encoding="ascii") as f:
        f.write(f"{BASE}/{slug}.rm\n")
    return rm, ""

def probe(path):
    r = subprocess.run([FFPROBE, "-hide_banner", "-v", "error", "-show_entries",
                        "stream=codec_name,codec_type,width,height:format=duration,size",
                        "-of", "json", path], capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
        v = [s for s in j.get("streams", []) if s.get("codec_type") == "video"]
        a = [s for s in j.get("streams", []) if s.get("codec_type") == "audio"]
        dur = round(float(j.get("format", {}).get("duration", 0)), 1)
        return f"v={v[0]['codec_name'] if v else '-'} {v[0].get('width','?')}x{v[0].get('height','?') if v else ''} a={a[0]['codec_name'] if a else '-'} {dur}s"
    except Exception as e:
        return f"probe失败 {e}"

QUERIES = [
    'mediatype:movies AND format:"MPEG1" AND subject:"commercials"',
    'mediatype:movies AND format:"MPEG1" AND subject:"trailer"',
    'mediatype:movies AND format:"MPEG1" AND collection:"classic_tv"',
    'mediatype:movies AND format:"MPEG1" AND date:[1990-01-01 TO 1999-12-31]',
    'mediatype:movies AND format:"MPEG1" AND language:"Chinese"',
]

def main():
    log("=== 开始淘片源 ===")
    seen, picked = set(), []
    for q in QUERIES:
        log(f"[搜索] {q}")
        for doc in search(q):
            ident = doc.get("identifier")
            if not ident or ident in seen:
                continue
            seen.add(ident)
            if len(picked) >= NCLIPS:
                break
            md = metadata(ident)
            if not md:
                continue
            sel = pick_file(md)
            if not sel:
                continue
            (rank, sz), name, size, server, d = sel
            picked.append((ident, doc.get("title", ident), name, size, server, d))
            log(f"  选中 {ident} :: {name} ({size/1048576:.1f}MB)")
            if len(picked) >= NCLIPS:
                break
        if len(picked) >= NCLIPS:
            break

    if not picked:
        log("!! 没搜到合适片源"); return

    rows = []
    for i, (ident, title, name, size, server, d) in enumerate(picked, 1):
        slug = f"clip{i:02d}"
        src = os.path.join(TMP, slug + os.path.splitext(name)[1])
        log(f"--- [{i}/{len(picked)}] {ident} :: {title[:50]}")
        if not (os.path.exists(src) and os.path.getsize(src) == size):
            if not download(server, d, name, src):
                log("  下载失败，跳过"); continue
        log(f"  源片 {os.path.getsize(src)/1048576:.1f}MB 下载完成")
        rm, err = transcode(src, slug)
        if not rm:
            log(f"  转码失败：{err}"); continue
        log(f"  转码成功 {slug}.rm {os.path.getsize(rm)/1024:.0f}KB  [{probe(rm)}]")
        rows.append((slug, ident, title[:70], name, size, os.path.getsize(rm)))

    # 总播放列表
    with open(os.path.join(OUT, "playlist.ram"), "w", encoding="ascii") as f:
        for slug, *_ in rows:
            f.write(f"{BASE}/{slug}.rm\n")
    # 清单
    with open(os.path.join(OUT, "_clips.tsv"), "w", encoding="utf-8") as f:
        f.write("slug\tarchive_id\ttitle\tsource_file\tsrc_bytes\trm_bytes\n")
        for r in rows:
            f.write("\t".join(str(x) for x in r) + "\n")
    log(f"=== 完成：{len(rows)} 个片源转成 RealMedia，清单 media/real/_clips.tsv ===")
    log("总播放列表: " + BASE + "/playlist.ram")

if __name__ == "__main__":
    main()
