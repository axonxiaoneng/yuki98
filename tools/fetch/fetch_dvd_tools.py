#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""下载 DVD 镜像提取工具到桌面（D:\\desktop）：DVD Decrypter（经典）+ HandBrake（现代）"""
import hashlib, json, os, subprocess, urllib.parse

PROXY="http://127.0.0.1:7890"; DEST="/mnt/d/desktop"
os.makedirs(DEST, exist_ok=True)

def get(u, proxy=True):
    cmd=["curl","-sS","-m","60"]
    if proxy: cmd+=["-x",PROXY]
    cmd += ["-A","Mozilla/5.0",u]
    return subprocess.run(cmd,capture_output=True,text=True).stdout

def md5(p):
    h=hashlib.md5()
    with open(p,"rb") as f:
        for b in iter(lambda: f.read(1<<20), b""): h.update(b)
    return h.hexdigest()

def fetch(url, dest, proxy=True, expected_md5=None):
    if os.path.exists(dest) and os.path.getsize(dest)>100000:
        print(f"  [HAVE] {os.path.basename(dest)} {os.path.getsize(dest)/1048576:.1f}MB")
        return True
    cmd=["curl","-sSL","-m","1200","-C","-","--retry","3","--retry-delay","3",
         "--speed-limit","60000","--speed-time","30","--retry-all-errors","-o",dest,url]
    if proxy: cmd+=["-x",PROXY]
    r=subprocess.run(cmd)
    ok=os.path.exists(dest) and os.path.getsize(dest)>100000
    if ok and expected_md5:
        got=md5(dest); ok = (got==expected_md5)
        print(f"  md5 {'✓ 一致' if ok else '✗ 不一致'}  {got}")
    print(f"  {'[DONE]' if ok else '[FAIL]'} {os.path.basename(dest)} {os.path.getsize(dest)/1048576:.1f}MB" if os.path.exists(dest) else "  [FAIL] 无文件")
    return ok

print("=== 1) DVD Decrypter 3.5.4.0（archive.org，带 md5 校验）===")
for ident in ["setup-dvddecrypter-3.5.4.0_202601","dvd-decrypter-3.5.4","setup-dvddecrypter-3.5.4.0_202509"]:
    try: md=json.loads(get(f"https://archive.org/metadata/{ident}"))
    except Exception: continue
    exe=[f for f in md.get("files",[]) if f.get("name","").lower().endswith(".exe")]
    if not exe: continue
    f=max(exe,key=lambda x:int(x.get("size",0)))
    name=f["name"]; url=f"https://archive.org/download/{ident}/{urllib.parse.quote(name)}"
    print(f"  源: {ident} :: {name}  ({int(f['size'])/1048576:.1f}MB)")
    if fetch(url, os.path.join(DEST,"DVDDecrypter_3540_Setup.exe"), expected_md5=f.get("md5")):
        break

print()
print("=== 2) HandBrake 1.11.2（GitHub 直连）===")
assets={}
try:
    d=json.loads(get("https://api.github.com/repos/HandBrake/HandBrake/releases/latest", proxy=False))
    for a in d.get("assets",[]):
        assets[a["name"]]=a["browser_download_url"]
except Exception as e:
    print("  取 release 失败:", e)
url=assets.get("HandBrake-1.11.2-x86_64-Win_GUI.exe")
if url:
    fetch(url, os.path.join(DEST,"HandBrake-1.11.2-x86_64-Win_GUI.exe"), proxy=False)
print()
print("=== 3) 顺带：ImgBurn（刻录/提取双模，archive.org 有 setup 打包）===")
print("  （需要的话再说，先给你这两个主力）")
print()
print("=== 桌面现状 ===")
for n in sorted(os.listdir(DEST)):
    if n.lower().endswith((".exe",".zip",".7z")):
        print(f"  {n}  {os.path.getsize(os.path.join(DEST,n))/1048576:.1f}MB")
