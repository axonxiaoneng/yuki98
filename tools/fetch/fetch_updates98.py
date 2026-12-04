#!/usr/bin/env python3
"""给 Win98SE 虚拟机抓一套「更新升级补丁集」到 download/updates98/。

来源：archive.org（走 7890 代理）。每条：抓条目 metadata → 找最大的目标文件 → 下载。
用法：python3 tools/fetch_updates98.py
"""
import json
import os
import subprocess
import sys

OUT = "/mnt/d/win9x/yuki98/download/updates98"
PROXY = "http://127.0.0.1:7890"

# (archive.org 条目, 保存成什么名字, 文件名里必须包含的关键字)
ITEMS = [
    ("u98sesp3alt", "u98sesp3.exe",
     ("u98sesp3.exe",), "非官方 Windows 98 SE 服务包 3.0（官方补丁合集）"),
    ("windows-media-player-9-for-windows-98me2000-english", "wmp9_98me_english.exe",
     ("mpsetup",), "Windows Media Player 9 for 98/ME（带 MS MPEG-4 / WMV 编解码器）"),
    ("microsoft-direct-x-9.0c-redistributable-for-windows-95-98-me-2000-and-xp", "dx9c_redist.exe",
     ("directx", ".exe"), "DirectX 9.0c 可再发行版（支持 95/98/ME/2000/XP）"),
]


def meta(item):
    out = subprocess.run(
        ["curl", "-s", "--max-time", "60", "https://archive.org/metadata/" + item],
        capture_output=True, text=True,
        env=dict(os.environ, http_proxy=PROXY, https_proxy=PROXY)).stdout
    return json.loads(out)


def main():
    os.makedirs(OUT, exist_ok=True)
    env = dict(os.environ, http_proxy=PROXY, https_proxy=PROXY)
    for item, save_as, keys, desc in ITEMS:
        dest = os.path.join(OUT, save_as)
        if os.path.exists(dest) and os.path.getsize(dest) > 500000:
            print("SKIP %s（已存在 %.1f MB）" % (save_as, os.path.getsize(dest) / 1048576), flush=True)
            continue
        try:
            md = meta(item)
        except Exception as e:
            print("ERR metadata %s: %s" % (item, e), flush=True)
            continue
        cands = []
        for f in md.get("files", []):
            n = f["name"].lower()
            if any(k.lower() in n for k in keys) and int(f.get("size", 0)) > 500000:
                cands.append(f)
        if not cands:
            print("ERR 没有匹配文件 %s" % item, flush=True)
            continue
        f = max(cands, key=lambda x: int(x["size"]))
        url = "https://%s%s/%s" % (md.get("d1") or md.get("d2"), md["dir"], f["name"].replace(" ", "%20"))
        size = int(f["size"]) / 1048576
        print("GET %-24s %.1f MB  ← %s  (%s)" % (save_as, size, item, desc), flush=True)
        r = subprocess.run(["curl", "-L", "--fail", "--retry", "3", "--max-time", "2400",
                            "-o", dest, url], env=env)
        ok = os.path.exists(dest) and abs(os.path.getsize(dest) - int(f["size"])) < 4096
        print("  %s  %s  %.1f MB" % ("✓" if ok else "✗", save_as,
                                     (os.path.getsize(dest) / 1048576) if os.path.exists(dest) else 0), flush=True)
    print("=== 全部结束 ===", flush=True)


if __name__ == "__main__":
    sys.exit(main())
