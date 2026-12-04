#!/usr/bin/env python3
"""把站点里的「动图背景」转成「预缩放的静态 JPG」。

为什么需要（2026-10-06 由 DeepSeek·大肥鱼 定位，详见 docs/PROJECT.md 第十一节）：
IE 5.0 会把 `width/height=100%` 的**动图**背景逐帧缩放整屏，渲染极慢、**整页卡在半截**
（影院左右两帧、80 个点唱机页都栽在这上面）。修法是：缩放的账在宿主机上**一次性付清**，
页面上只留 `<body background="...jpg">` 平铺 —— IE5 只贴一次图。

用法（WSL，需要 Pillow）：
    python3 tools/site/make_static_backgrounds.py

产出（覆盖写）：site/assets/bg_bokeh_800.jpg、bg_starfield_352x480.jpg、bg_starfield_268x480.jpg
"""
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ASSETS = os.path.join(ROOT, "site", "assets")

JOBS = [
    ("bg_bokeh_640.gif",     "bg_bokeh_800.jpg",        (800, 600)),   # 主页/音乐厅/点唱机（800×600 视口）
    ("bg_starfield_352.gif", "bg_starfield_352x480.jpg", (352, 480)),   # 影院左帧
    ("bg_starfield_268.gif", "bg_starfield_268x480.jpg", (268, 480)),   # 影院右帧
]


def main():
    for src, dst, size in JOBS:
        p = os.path.join(ASSETS, src)
        if not os.path.exists(p):
            print("跳过（缺源图）: %s" % src)
            continue
        im = Image.open(p)
        im.seek(0)                       # 动图只取第 1 帧
        im.convert("RGB").resize(size, Image.LANCZOS).save(
            os.path.join(ASSETS, dst), quality=78, optimize=True)
        print("生成 %-26s <- %-22s %s" % (dst, src, size))


if __name__ == "__main__":
    main()
