#!/usr/bin/env python3
"""收尾：把批转出来的 .rm 对齐成家园页面期望的文件名，并同步更新页面链接。

背景：player98.html / index.html 用的是老文件名（agent 时代）：
  movie_jiafangyifang_1997.rm / movie_trumanshow_1998_cn.rm
而批转产物跟片源 mp4 同名（..._hd / ..._guoyu）→ 这里改名对齐，免得页面 404。
用法：python3 finalize_media.py
"""
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = "/mnt/d/win9x/yuki98"
REAL = os.path.join(ROOT, "media/real")
TOOLS = os.path.join(ROOT, "tools")

RENAME = {                      # 新名 -> 页面上期望的老名（不含扩展名）
    "movie_jiafangyifang_1997_hd": "movie_jiafangyifang_1997",
    "movie_trumanshow_1998_guoyu": "movie_trumanshow_1998_cn",
}


def log(m):
    print("%s  %s" % (time.strftime("%H:%M:%S"), m), flush=True)


def rename_outputs():
    n = 0
    for sub in ("movies", "tv", "cartoon", "clips"):
        d = os.path.join(REAL, sub)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            stem, ext = os.path.splitext(f)
            if ext.lower() not in (".rm", ".mpg"):
                continue
            if stem in RENAME:
                new = RENAME[stem] + ext
                dst = os.path.join(d, new)
                if os.path.exists(dst):
                    os.remove(dst)
                os.rename(os.path.join(d, f), dst)
                log("改名 %s -> %s" % (f, new))
                n += 1
    return n


def patch_homepage():
    p = os.path.join(ROOT, "index.html")
    shutil.copy2(p, p + ".bak-" + time.strftime("%H%M%S"))
    b = open(p, "rb").read()
    orig = b
    # 影音链接：.mpg -> .rm（主页以 .rm 为主），并把两部电影的老名字还原
    b = b.replace(b"/media/real/movies/movie_trumanshow_1998_guoyu.mpg",
                  b"/media/real/movies/movie_trumanshow_1998_cn.rm")
    b = b.replace(b"/media/real/movies/movie_jiafangyifang_1997_hd.mpg",
                  b"/media/real/movies/movie_jiafangyifang_1997.rm")
    b = re.sub(rb"(/media/real/(?:movies|tv|cartoon)/[A-Za-z0-9_\-]+)\.mpg", rb"\1.rm", b)
    # 在「在线影院」区加一条：全部片源入口
    marker = "player98.html".encode()
    if b"media/real/index.html" not in b and marker in b:
        add = ('          <img src="assets/period/new_1.gif" width="40" height="30" border="0" alt="NEW">'
               '<a href="media/real/index.html"><b>&raquo; 全部片源（32 部 · rm 格式）</b></a><br>\n'
               ).encode("gbk", "replace")
        i = b.find(marker)
        j = b.rfind(b"<br>", 0, i)
        j = b.find(b"\n", j if j > 0 else i)
        b = b[:j + 1] + add + b[j + 1:]
    open(p, "wb").write(b)
    log("首页已更新（%+d 字节）｜ 剩余 .mpg 链接 %d 个" % (len(b) - len(orig), b.count(b".mpg\"")))
    return len(b) - len(orig)


def main():
    n = rename_outputs()
    log("共改名 %d 个文件" % n)
    # 重新生成影音库页与播放列表
    r = subprocess.run([sys.executable, os.path.join(TOOLS, "gen_media_index.py")],
                       capture_output=True, text=True)
    for line in (r.stdout or "").splitlines():
        log("  " + line)
    patch_homepage()


if __name__ == "__main__":
    main()
