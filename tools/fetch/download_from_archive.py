#!/usr/bin/env python3
"""用 archive.org 直连节点(d1) + 断点续传 下载剩余大文件"""
import json, os, subprocess, hashlib, time, urllib.parse, shlex
PROXY="http://127.0.0.1:7890"; ROOT="/mnt/d/win9x/yuki98/download"
MANIFEST=os.path.join(ROOT,"_manifest.tsv")
CUR=[("games","xianjian_qixiazhuan_1997_win",["7z"],"XIANJIAN98_CD.7z"),
     ("games","igsmj-2-r-100_202603",["iso"],"IGSMJ2_R100.iso"),
     ("games","red-alert-2_202103",["7z"],"REDALERT2.7z"),
     ("media","RealPlayer4.0.1-5.0-6.0-G2-7-8",["g2"],"REALPLAYER.iso"),
     ("media","KingsoftPowerWordiIICHS1098",["iso"],"KINGSOFT_PWIII.iso"),
     ("media","SuperJiebaPlatniumEditionCHS2000",["iso"],"SUPERJIEBA.iso"),
     ("games","pc-the-legend-of-swordman-chs-cht_202211",["datacd","bin"],"JIANXIA_DATACD.bin"),
     ("games","xuan_yuan_sword_dance_maple_banners",["zip"],"XUANYUAN_MAPLE.zip"),
     ("games","sangokushi-sousouden-chs_202210",["img","iso","rar","7z"],"CAOCAO.img")]
SKIP=(".xml",".sqlite",".torrent",".png",".jpg",".gif",".txt",".md5",".sfv","._",".cue",".torrent")
def sh(c,t=3000): return subprocess.run(c,shell=True,capture_output=True,text=True,timeout=t)
def meta(i):
    for a in range(5):
        r=sh(f"curl -sS -m 60 -x {PROXY} 'https://archive.org/metadata/{urllib.parse.quote(i)}'")
        try:
            d=json.loads(r.stdout)
            if d.get("files"): return d
        except Exception: pass
        time.sleep(5)
    return {}
def md5(p):
    h=hashlib.md5()
    with open(p,"rb") as f:
        for b in iter(lambda:f.read(1<<20),b""): h.update(b)
    return h.hexdigest()
# 先把遗留的临时/半成品文件规整成目标名（保留进度）
PRE=[("games","CD_Redumper.7z","XIANJIAN98_CD.7z"),
     ("media","RealPlayer 4.0.1-5.0-6.0 (G2)-7-8.iso","REALPLAYER.iso")]
for cat,a,b in PRE:
    pa=os.path.join(ROOT,cat,a); pb=os.path.join(ROOT,cat,b)
    if os.path.exists(pa) and not os.path.exists(pb):
        os.rename(pa,pb); print(f"[MV ] {a} -> {b}",flush=True)
for cat,ident,keys,out in CUR:
    d=os.path.join(ROOT,cat); os.makedirs(d,exist_ok=True)
    dest=os.path.join(d,out)
    m=meta(ident)
    fl=[f for f in m.get("files",[]) if not f.get("name","").lower().endswith(SKIP)]
    if not fl: print(f"[SKIP] {ident}",flush=True); continue
    def score(f):
        n=f.get("name","").lower(); k=0
        for idx,key in enumerate(keys):
            if key in n: k=max(k,len(keys)-idx)
        if n.endswith((".iso",".rar",".zip",".7z",".bin",".exe",".isz",".img")): k+=0.5
        return (k,int(f.get("size",0)))
    fl.sort(key=score,reverse=True); f=fl[0]
    name=f["name"]; size=int(f.get("size",0))
    if os.path.exists(dest) and os.path.getsize(dest)==size:
        ok="OK" if f.get("md5") and md5(dest)==f["md5"] else "MODIFIED"
        print(f"[HAVE] {cat}/{out} {size/1048576:.1f}MB md5={ok}",flush=True)
        with open(MANIFEST,"a") as fh: fh.write(f"{cat}\t{ident}\t{out}\t{size}\t{ok}\t-\tnode\n")
        continue
    host=m.get("d1") or "archive.org"
    dirp=m.get("dir","")
    if host=="archive.org":
        url=f"https://archive.org/download/{urllib.parse.quote(ident)}/{urllib.parse.quote(name)}"
    else:
        url=f"https://{host}{urllib.parse.quote(dirp+'/'+name)}"
    have=os.path.getsize(dest) if os.path.exists(dest) else 0
    print(f"[GET ] {cat}/{out} {size/1048576:.1f}MB (已存 {have/1048576:.1f}MB) via {host}",flush=True)
    t0=time.time()
    r=sh(f"curl -sS -L -m 3000 --retry 5 --retry-delay 2 --speed-limit 120000 --speed-time 20 -C - -x {PROXY} -o {shlex.quote(dest)} {shlex.quote(url)}")
    got=os.path.getsize(dest) if os.path.exists(dest) else 0
    if got<4096: print(f"[FAIL] {(r.stderr or '')[:110]}",flush=True); continue
    ok="?" if not f.get("md5") else ("OK" if md5(dest)==f["md5"] else ("PARTIAL" if got<size else "MISMATCH"))
    with open(MANIFEST,"a") as fh: fh.write(f"{cat}\t{ident}\t{out}\t{got}\t{ok}\t-\t{url}\n")
    print(f"[DONE] {cat}/{out} {got/1048576:.1f}MB/{size/1048576:.1f}MB md5={ok} {got/1048576/max(1e-3,(time.time()-t0)):.2f}MB/s",flush=True)
print("=== FAST BATCH FINISHED ===",flush=True)
