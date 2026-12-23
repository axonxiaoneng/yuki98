#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate a GBK preview catalog linked to the published Win98 jukebox."""
import argparse
import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
MUSIC = ROOT / "music"


def track_key(title, artist):
    title = title.split(" / ", 1)[0]
    artist = re.sub(r"\b(?:ft|feat)\.\s*", "", artist, flags=re.I)
    return tuple(re.sub(r"[^0-9a-z\u4e00-\u9fff]", "", item.casefold()) for item in (title, artist))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="New preview file outside site/")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.is_relative_to(SITE.resolve()) or output.is_relative_to(MUSIC.resolve()):
        parser.error("Choose a new preview path outside site/ and music/.")
    songs = json.loads((ROOT / "data/music.json").read_bytes())
    report = json.loads((ROOT / "tools/settle128/settle_320.json").read_bytes())
    albums = {track_key(row["title"], row["artist"]): (row["chosen"] or {}).get("album") for row in report}

    library = {}
    for page in sorted((SITE / "jukebox").glob("song*.html")):
        content = page.read_bytes().decode("gbk")
        title = re.search(r"<title>点唱机：(.*?) - (.*?)</title>", content)
        audio = re.search(r'<param name="FileName" value="../../music/(p/[0-9]+[.]mp3)">', content, re.I)
        if title and audio and (MUSIC / audio[1]).is_file():
            key = track_key(*(html.unescape(part) for part in title.groups()))
            if key in library:
                raise ValueError("Ambiguous published jukebox track: " + page.name)
            library[key] = (page.name, audio[1])

    n_ok = sum(track_key(s["title"], s["artist"]) in library for s in songs)
    n_albums = sum(bool(albums.get(track_key(s["title"], s["artist"]))) for s in songs)
    esc = html.escape
    rows = []
    for region, label in (('华语', '华 语 金 曲'), ('国外', '欧 美 金 曲')):
        rows.append('<tr bgcolor="#CCCCFF"><td colspan="5" align="center">'
                    '<font face="宋体" size="3" color="#000080"><b>%s</b></font></td></tr>' % label)
        for i, s in enumerate(songs, 1):
            if s['region'] != region:
                continue
            key = track_key(s["title"], s["artist"])
            track = library.get(key)
            if track:
                page, audio = track
                act = ('<a href="/site/jukebox/%s"><b>试听</b></a> '
                       '<a href="/music/%s">MP3</a>') % (page, audio)
            else:
                act = '<font color="#999999">待入库</font>'
            tag = ''
            if s['kind'] == '影视':
                tag = ' <font size="1" color="#CC0000">[影视]</font>'
            if s['source'] == '官方':
                tag += ' <font size="1" color="#000080">[官方榜]</font>'
            rows.append(
                '<tr><td align="right"><font face="宋体" size="2">%d&nbsp;</font></td>'
                '<td><font face="宋体" size="2">%s%s<br><font size="1">%s</font></font></td>'
                '<td><font face="宋体" size="2">%s</font></td>'
                '<td align="center"><font face="宋体" size="2">%d</font></td>'
                '<td align="center"><font face="宋体" size="2">%s</font></td></tr>'
                % (i, esc(s['title']), tag, esc(albums.get(key) or '专辑待查'), esc(s['artist']), s['year'], act))

    page_html = '''<html>
<head>
<meta http-equiv="Content-Type" content="text/html; charset=gbk">
<meta name="GENERATOR" content="Microsoft FrontPage 4.0">
<meta name="keywords" content="Yuki98,Yuki,音乐盒,金曲,90年代">
<title>Yuki98 音乐盒 ── 九十年代金曲点唱机</title>
<link rel="shortcut icon" href="/site/assets/favicon.ico">
</head>
<body background="/site/assets/bg_livingroom.jpg" bgcolor="#FFF3F8" text="#000000" link="#0000CC" vlink="#800080" alink="#FF0000">
<center>
<a name="top"></a>
<table width="620" border="0" cellpadding="2" cellspacing="0" bgcolor="#FFFFFF">

  <tr bgcolor="#EEEECC">
    <td colspan="5" align="center">
      <font face="宋体" size="5" color="#000080"><b>Yuki98 音乐盒</b></font><br>
      <font face="宋体" size="2">九十年代金曲点唱机 ｜ 共 %(total)d 首 ｜ 已入库 %(ok)d 首<br>
      <a href="/site/index.html">回到主页</a> ｜ <a href="#radio">网络电台</a> ｜ <a href="#list">金曲歌单</a></font>
    </td>
  </tr>

  <tr bgcolor="#000080"><td colspan="5" align="center" height="24">
    <font face="宋体" size="3" color="#FFFFCC"><b>用 Winamp 收听 · 边下边播</b></font>
  </td></tr>

  <tr><td colspan="5" bgcolor="#FFFFE0">
    <a name="radio"></a>
    <font face="宋体" size="3" color="#CC0000"><b>★ 网络电台（流媒体，Winamp 2.76 直接认）</b></font><br>
    <font face="宋体" size="2">
    ・<a href="/radio.pls"><b>点这里用 Winamp 收听「Yuki98 金曲电台」</b></a>（连播不中断，Winamp 会自动弹出）<br>
    或手动：Winamp → 播放 → 位置（Ctrl+L），填入 <b>http://10.0.2.2:8000/stream</b><br>
    <a href="/music.m3u"><b>把整个歌单加进 Winamp</b></a>（点播列表）<br>
    <font color="#808080">提示：Winamp 2.76 装好后会自己接手 .pls / .m3u / .mp3 的关联。</font>
    </font>
    <br>
  </td></tr>

  <tr><td colspan="5" bgcolor="#EEEEEE" align="center">
    <a name="list"></a>
    <font face="宋体" size="3" color="#000080"><b>金曲歌单</b></font>
  </td></tr>

  <tr bgcolor="#DDDDDD">
    <td width="32" align="center"><font face="宋体" size="2"><b>#</b></font></td>
    <td width="290" align="center"><font face="宋体" size="2"><b>歌名</b></font></td>
    <td width="150" align="center"><font face="宋体" size="2"><b>歌手</b></font></td>
    <td width="48" align="center"><font face="宋体" size="2"><b>年份</b></font></td>
    <td width="70" align="center"><font face="宋体" size="2"><b>点播</b></font></td>
  </tr>
%(rows)s
  <tr bgcolor="#EEEECC"><td colspan="5" align="center">
    <font face="宋体" size="2">本站歌曲仅供怀旧欣赏 ｜ 建议用 Winamp 2.76 收听 ｜ <a href="#top">回到顶部</a></font>
  </td></tr>

</table>
</center>
</body>
</html>
''' % {'total': len(songs), 'ok': n_ok, 'rows': '\n'.join(rows)}
    content = page_html.encode("gbk", errors="xmlcharrefreplace")
    with output.open("xb") as file:
        file.write(content)
    print(f"Tracks={len(songs)} playable={n_ok} albums={n_albums} GBK bytes={len(content)}")


if __name__ == "__main__":
    main()
