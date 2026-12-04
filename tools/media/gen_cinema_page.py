#!/usr/bin/env python3
"""生成 Yuki98 家园的「在线影院」页（**框架版**：播放器固定不滚动）。

为什么用框架：
  内嵌的 RealPlayer 插件是一块**独立窗口**，页面滚动时 IE 只重绘网页内容，
  那块视频窗口不会跟着走 → 拖滚动条就出现黑边/错位/残留。
  1999 年的真解法就是框架页：播放器钉在上帧（scrolling=no），片单放下面可滚动帧。

换片的机制（都是实测之后才这么写的）：
  * 可用 = 帧里放一个内嵌插件 <object>（G2 CLSID），插件自己去取 .rm 播放（实测能放）。
  * 不可用 = 点 .rm 链接（IE5 直接当文件下载）；点 .rpm/.ram 播放列表（IE 只取了那个播放列表，
    插件并没有接着去取 .rm，等于白拿）→ 所以本脚本不生成 .rpm/.ram，还负责清掉它们。
  → 每部片生成一个「播放页」player/<stem>.html：点片名 → 播放页加载进上帧 → 插件 autostart 播放。
    这样视频区永不滚动（框架），也不会新开窗口、不会弹下载框。

产出：
  player98.html          框架页（rows=ROWS）→ 上帧 rp98_top.html / 下帧 rp98_list.html
  rp98_top.html          固定的播放器帧（默认摆一集短的，不自动播）
  rp98_list.html         片单帧：片名 → target="rpwin"；「下载」→ 存到本机
  player/<stem>.html     每部片的播放页（上帧里真正干活的页面）

用法：python3 gen_cinema_page.py
"""
import glob
import os
import re

ROOT = "/mnt/d/win9x/yuki98"
REAL = os.path.join(ROOT, "media/real")
PLAYER_DIR = os.path.join(ROOT, "player")
OUT_MAIN = os.path.join(ROOT, "player98.html")
OUT_TOP = os.path.join(ROOT, "rp98_player.html")     # 左栏：固定播放器
OUT_LIST = os.path.join(ROOT, "rp98_list.html")      # 右栏：可滚动片单
PLACEHOLDER = "media/real/cartoon/tj_cj_128.mpg"   # 打开页面时先摆一集短的（不自动播）
VER = "10"                # 改版时 +1：框架子页和首页入口都带 ?v=，强制 IE 不吃旧缓存
COLS = "68%,32%"   # 用百分比：自适应任何屏幕宽度；调这个数字就能改左右占比          # 左右分栏：左栏（播放器）固定 380px，右栏（片单）吃掉剩下的
PW, PH = 520, 400      # 固定像素（老控件不吃 % ✗）。按 800x600 分辨率配：左栏 544 → 控件 520x400（视频≈500x375，4:3 正）
GROUP_LABEL = {"movies": "★ 电　影", "tv": "★ 电视剧", "cartoon": "★ 动　画"}

# Windows Media Player 6.4 控件（Win98SE 自带）：MPEG-1 走它能真·边下边播（实测秒开）
WMP_CID = "22D6F312-B0F6-11D0-94AB-0080C74C7E95"
WMP_OBJECT = ('    <object classid="clsid:__CID__" id="wmp" width="__W__" height="__H__">\n'
              '      <param name="FileName" value="__SRC__">\n'
              '      <param name="AutoStart" value="__AUTO__">\n'
              '      <param name="ShowControls" value="true">\n'
              '      <param name="ShowStatusBar" value="true">\n'
              '    </object>\n')

BANNER = ('  <tr><td bgcolor="#000080" align="center">\n'
          '    <font face="宋体" size="4" color="#FFFFFF"><b>Yuki98 家园 &middot; 在 线 影 院</b></font>\n'
          '    <font face="宋体" size="1" color="#A0A0A0"> RealPlayer Plus G2 &middot; rv20 320x240 10fps + AC3</font>\n'
          '  </td></tr>\n')
SLIM = ('  <tr><td bgcolor="#000080" align="center"><font face="宋体" size="1" color="#FFFFFF">\n'
        '    __NOW__<a href="__HOME__" target="_top">[首页]</a> '
        '<a href="__ALL__" target="_top">[片单]</a>\n'
        '  </font></td></tr>\n')
OBJECT = ('    <object classid="clsid:CFCDAA03-8BE4-11CF-B84B-0020AFBBCCFA" id="rpPlayer" '
          'width="%s" height="%s" align="middle">\n'
          '      <param name="src" value="__SRC__">\n'
          '      <param name="autostart" value="__AUTO__">\n'
          '      <param name="controls" value="ImageWindow,ControlPanel">\n'
          '      <param name="console" value="one">\n'
          '      <embed src="__SRC__" type="audio/x-pn-realaudio-plugin" width="%s" height="%s" '
          'autostart="__AUTO__" controls="ImageWindow,ControlPanel" console="one" '
          'pluginspage="http://www.real.com">\n'
          '    </object>\n') % (PW, PH, PW, PH)


def natsort_key(path):
    """ep01..ep10 按数字排，别按字符串排（否则 ep09 会跑到 ep03 前面）"""
    stem = os.path.basename(path)[:-3]
    m = re.match(r"(.*?)(\d+)$", stem)
    return (m.group(1), int(m.group(2))) if m else (stem, -1)


def zh_title(stem):
    m = re.match(r"tv_liuluoguo_ep(\d+)$", stem)
    if m:
        return "宰相刘罗锅 第 %s 集" % m.group(1)
    m = re.match(r"tv_xiyoujihouzhuan_2000_ep(\d+)$", stem)
    if m:
        return "西游记后传 第 %s 集" % m.group(1)
    m = re.match(r"movie_jiafangyifang_1997(?:_hd)?$", stem)
    if m:
        return "甲方乙方（1997）"
    m = re.match(r"movie_trumanshow_1998_(?:cn|guoyu)$", stem)
    if m:
        return "楚门的世界（1998）"
    m = re.match(r"tj_(cj|hb)_(\d+)$", stem)
    if m:
        return "猫和老鼠 #%s" % m.group(2).lstrip("0")
    return stem


GROUPS = [("movies", GROUP_LABEL["movies"]), ("tv", GROUP_LABEL["tv"]), ("cartoon", GROUP_LABEL["cartoon"])]


def resolve_mpg(sub, stem):
    """找到这部片真正存在的 .mpg（源名可能带 _hd/_guoyu 之类后缀，和 .rm 名不完全一致）。"""
    exact = os.path.join(REAL, sub, stem + ".mpg")
    if os.path.exists(exact):
        return exact
    cands = sorted(glob.glob(os.path.join(REAL, sub, stem + "*.mpg")))
    if cands:
        return cands[0]
    # 再退一步：按前 3 段名（movie_trumanshow_1998*）模糊匹配
    prefix = "_".join(stem.split("_")[:3])
    cands = sorted(glob.glob(os.path.join(REAL, sub, prefix + "*.mpg")))
    return cands[0] if cands else None


def collect():
    out = []
    for sub, label in GROUPS:
        items = []
        files = sorted(glob.glob(os.path.join(REAL, sub, "*.rm")), key=natsort_key)
        for f in files:
            stem = os.path.basename(f)[:-3]
            if stem.endswith("_idx") or "test" in stem:   # 排除临时试验文件
                continue
            mpg = resolve_mpg(sub, stem)
            sz = os.path.getsize(mpg) if mpg else os.path.getsize(f)
            items.append((sub, stem, "media/real/%s/%s.rm" % (sub, stem), zh_title(stem),
                          sz / 1048576, mpg))
        out.append((label, items))
    return out


def write_player_page(sub, stem, title, mpg_path=None):
    """每部片两个页面：player/<stem>.html（WMP 控件 + .mpg，默认）/ player_rm/<stem>.html（RealPlayer 插件 + .rm，原味）"""
    _mp = mpg_path[-1] if isinstance(mpg_path, (list, tuple)) else mpg_path
    src_mpg = "../" + (str(_mp).replace(ROOT + "/", "") if _mp else "media/real/%s/%s.mpg" % (sub, stem))
    src_rm = "../media/real/%s/%s.rm" % (sub, stem)

    def page(slim_now, obj, page_title):
        return ('<html>\n<head>\n<meta http-equiv="Content-Type" content="text/html; charset=gb2312">\n'
                '<title>' + page_title + '</title>\n</head>\n'
                '<body bgcolor="#000000" text="#FFFFCC" link="#00FFFF" leftmargin="0" topmargin="0" '
                'marginwidth="0" marginheight="0">\n<center>\n'
                '<table width="100%" border="0" cellpadding="0" cellspacing="0">\n'
                + SLIM.replace("__HOME__", "../index.html").replace("__ALL__", "../player98.html")
                      .replace("__NOW__", slim_now)
                + '  <tr><td align="center" bgcolor="#101010">\n' + obj +
                '  </td></tr>\n</table>\n</center>\n</body>\n</html>\n')

    wmp = (WMP_OBJECT.replace("__CID__", WMP_CID).replace("__W__", str(PW)).replace("__H__", str(PH))
                    .replace("__SRC__", src_mpg).replace("__AUTO__", "true"))
    rp = OBJECT.replace("__SRC__", src_rm).replace("__AUTO__", "true")
    os.makedirs(os.path.join(ROOT, "player"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "player_rm"), exist_ok=True)
    with open(os.path.join(ROOT, "player", stem + ".html"), "w", encoding="gbk", errors="strict") as f:
        f.write(page("正在放映：<b>" + title + "</b> ", wmp, "正在放映：" + title))
    with open(os.path.join(ROOT, "player_rm", stem + ".html"), "w", encoding="gbk", errors="strict") as f:
        f.write(page("原味 RealPlayer：<b>" + title + "</b> ", rp, "原味 RealPlayer：" + title))
    return os.path.join(ROOT, "player", stem + ".html")


def main():
    groups = collect()
    total = sum(len(it) for _l, it in groups)

    # 清掉已被证明无用的 .rpm/.ram（IE 拿了播放列表后并不会接着去取 .rm）
    removed = 0
    for sub, _label in GROUPS:
        for ext in (".rpm", ".ram"):
            for p in glob.glob(os.path.join(REAL, sub, "*" + ext)):
                os.remove(p)
                removed += 1
    if removed:
        print("  清掉 %d 个 .rpm/.ram（实测无效）" % removed)

    for _label, items in groups:
        for it in items:
            sub, stem, _url, title, _mb = it[0], it[1], it[2], it[3], it[4]
            write_player_page(sub, stem, title, it[5] if len(it) > 5 else None)
    print("  播放页：player/*.html 共 %d 个" % total)

    # ---- 下帧：片单 ----
    blocks = []
    for label, items in groups:
        rows = []
        for it in items:
            sub, stem, url, title, mb = it[0], it[1], it[2], it[3], it[4]
            if True:
                rows.append(
                    '<tr><td><img src="assets/period/rep_arrow2_34_37.gif" width="14" height="13" '
                    'border="0" alt="&gt;"><font size="2"><a href="player/%s.html" target="rpwin">%s</a></font>'
                    '<font size="1" color="#909090">%.0fM</font> '
                    '<a href="player_rm/%s.html" target="rpwin"><font size="1" color="#909090">[原]</font></a>'
                    '<a href="%s"><font size="1" color="#909090">↓</font></a></td></tr>'
                    % (stem, title, mb, stem, ("media/real/%s/%s.mpg" % (sub, stem)) if not (len(it) > 5 and it[5]) else it[5].replace(ROOT + "/", "")))
        blocks.append(
            '  <table width="100%%" border="0" cellpadding="1" cellspacing="0">\n'
            '    <tr><td bgcolor="#CC0000"><font face="宋体" size="2" color="#FFFFFF">'
            '<b>%s</b></font></td></tr>\n%s\n  </table>\n' % (label, "\n".join(rows)))

    list_html = """<html>
<head>
<meta http-equiv="Content-Type" content="text/html; charset=gb2312">
<title>在线影院 &middot; 片单</title>
</head>
<body bgcolor="#000000" text="#FFFFCC" link="#00FFFF" vlink="#FFCCFF" alink="#FFFF00" leftmargin="2" topmargin="0">
<center>
<table width="100%" border="0" cellpadding="1" cellspacing="0">
  <tr><td bgcolor="#000080" align="center">
    <font face="宋体" size="2" color="#FFFFFF"><b>Yuki98 家园 &middot; 在线影院</b></font><br>
    <font face="宋体" size="1" color="#A0A0A0">Powered by RealPlayer Plus G2</font>
  </td></tr>
</table>
<font face="宋体" size="2">
  <marquee scrollamount="2" behavior="alternate" width="100%">
    ★ 今日放映：__TOTAL__ 部片源 &middot; 点片名就在左边那一格里放映 &middot; 1997~2002 年代感画质 ★
  </marquee>
</font>
<table width="100%" border="0" cellpadding="1" cellspacing="0">
__BLOCKS__
</table>
<font face="宋体" size="2" color="#808080">
  共 __TOTAL__ 部 &middot; 点片名 = 左边播放器里直接放映 &middot; 「下」= 存到本机再用 RealPlayer 放<br>
  <a href="index.html">返回 Yuki98 家园</a> &middot; generated by gen_cinema_page.py
</font>
</center>
</body>
</html>
""".replace("__TOTAL__", str(total)).replace("__BLOCKS__", "\n".join(blocks))

    # ---- 上帧：默认播放器（不自动播，点片名才放）----
    nav = (SLIM.replace("__HOME__", "index.html").replace("__ALL__", "player98.html")
                .replace("__NOW__", "<b>在线影院</b> "))
    top_html = ('<html>\n<head>\n<meta http-equiv="Content-Type" content="text/html; charset=gb2312">\n'
                '<title>在线影院 &middot; 播放器</title>\n</head>\n'
                '<body bgcolor="#000000" text="#FFFFCC" link="#00FFFF" leftmargin="0" topmargin="0" '
                'marginwidth="0" marginheight="0">\n<center>\n'
                '<table width="100%" border="0" cellpadding="0" cellspacing="0">\n'
                + nav +
                '  <tr><td align="center" bgcolor="#101010">\n' + OBJECT +
                '  </td></tr>\n</table>\n</center>\n</body>\n</html>\n')
    # 上帧也用 WMP 控件（卸掉 WMP9 之后它就是 6.4 的老外观）
    _wmp = WMP_OBJECT.replace("__CID__", WMP_CID).replace("__W__", str(PW)).replace("__H__", str(PH))
    _wmp = _wmp.replace("__SRC__", PLACEHOLDER).replace("__AUTO__", "false")
    top_html = top_html.replace(OBJECT, _wmp)


    # ---- 框架页 ----
    frames = """<html>
<head>
<meta http-equiv="Content-Type" content="text/html; charset=gb2312">
<title>Yuki98 家园 &middot; 在线影院</title>
</head>
<frameset cols="__COLS__" border="0" frameborder="0" framespacing="0">
  <frame src="rp98_player.html?v=__VER__" name="rpwin" scrolling="no" noresize marginwidth="0" marginheight="0">
  <frame src="rp98_list.html?v=__VER__" name="filmlist" scrolling="auto" marginwidth="0" marginheight="0">
  <noframes><body bgcolor="#000000" text="#FFFFCC"><font face="宋体" size="2">
    你的浏览器不支持框架 &middot; 请 <a href="index.html">返回首页</a>
  </font></body></noframes>
</frameset>
</html>
""".replace("__COLS__", COLS).replace("__VER__", VER).replace("__ROWS__", COLS)

    for path, html in ((OUT_MAIN, frames), (OUT_TOP, top_html), (OUT_LIST, list_html)):
        with open(path, "w", encoding="gbk", errors="strict") as f:
            f.write(html)
        print("  已生成 %s（%d 字节）" % (path, len(html.encode("gbk"))))
    print("完成：%d 部片源（框架版：播放器固定在上帧，片单在下帧滚动）" % total)
    for label, items in groups:
        print("  %s: %d 部" % (label, len(items)))


if __name__ == "__main__":
    main()
