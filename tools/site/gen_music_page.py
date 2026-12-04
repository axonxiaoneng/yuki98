#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""gen_music_page.py — 生成 Win98 门户「音乐盒」页 (GBK)

输出: music98.html  (与 index.html 同风格: 表格布局 / 宋体 / 580 宽 / 无 CSS 无 JS)
用法: python3 gen_music_page.py
"""
import json, os, glob, re, urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data', 'music.json')
MP3D = os.path.join(ROOT, 'mp3')
OUT = os.path.join(ROOT, 'music98.html')


def esc(s):
    return (s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;'))


def main():
    songs = json.load(open(DATA, encoding='utf-8'))
    import glob
    files = sorted(os.path.basename(p) for p in glob.glob(os.path.join(MP3D, '*.mp3')))

    def nz(s):
        return re.sub(r'[^0-9a-z\u4e00-\u9fff]', '', (s or '').lower())

    def find_file(title, artist):
        keys = []
        for t in (title, re.split(r'[/／(（]', title)[0]):
            k = nz(t)
            if k and k not in keys:
                keys.append(k)
        for k in keys:
            for f in files:
                if k in nz(os.path.splitext(f)[0]):
                    return f
        return None

    n_ok = sum(1 for s in songs if find_file(s['title'], s['artist']))

    rows = []
    for region, label in (('华语', '华 语 金 曲'), ('国外', '欧 美 金 曲')):
        rows.append('<tr bgcolor="#CCCCFF"><td colspan="5" align="center">'
                    '<font face="宋体" size="3" color="#000080"><b>%s</b></font></td></tr>' % label)
        for i, s in enumerate(songs, 1):
            if s['region'] != region:
                continue
            fn = find_file(s['title'], s['artist'])
            if fn:
                act = '<a href="mp3/%s"><b>播放</b></a>' % urllib.parse.quote(fn)
            else:
                act = '<font color="#999999">待入库</font>'
            tag = ''
            if s['kind'] == '影视':
                tag = ' <font size="1" color="#CC0000">[影视]</font>'
            if s['source'] == '官方':
                tag += ' <font size="1" color="#000080">[官方榜]</font>'
            rows.append(
                '<tr><td align="right"><font face="宋体" size="2">%d&nbsp;</font></td>'
                '<td><font face="宋体" size="2">%s%s</font></td>'
                '<td><font face="宋体" size="2">%s</font></td>'
                '<td align="center"><font face="宋体" size="2">%d</font></td>'
                '<td align="center"><font face="宋体" size="2">%s</font></td></tr>'
                % (i, esc(s['title']), tag, esc(s['artist']), s['year'], act))

    html = '''<html>
<head>
<meta http-equiv="Content-Type" content="text/html; charset=gb2312">
<meta name="GENERATOR" content="Microsoft FrontPage 4.0">
<meta name="keywords" content="Yuki98,Yuki,音乐盒,金曲,90年代">
<title>Yuki98 音乐盒 ── 九十年代金曲点唱机</title>
<link rel="shortcut icon" href="assets/favicon.ico">
</head>
<body background="assets/bg_page.jpg" bgcolor="#FFF3F8" text="#000000" link="#0000CC" vlink="#800080" alink="#FF0000">
<center>
<a name="top"></a>
<table width="580" border="0" cellpadding="2" cellspacing="0" bgcolor="#FFFFFF">

  <tr bgcolor="#EEEECC">
    <td colspan="5" align="center">
      <font face="宋体" size="5" color="#000080"><b>Yuki98 音乐盒</b></font><br>
      <font face="宋体" size="2">九十年代金曲点唱机 ｜ 共 %(total)d 首 ｜ 已入库 %(ok)d 首<br>
      <a href="index.html">回到主页</a> ｜ <a href="#radio">网络电台</a> ｜ <a href="#list">金曲歌单</a></font>
    </td>
  </tr>

  <tr bgcolor="#000080"><td colspan="5" align="center" height="24">
    <font face="宋体" size="3" color="#FFFFCC"><b>用 Winamp 收听 · 边下边播</b></font>
  </td></tr>

  <tr><td colspan="5" bgcolor="#FFFFE0">
    <a name="radio"></a>
    <font face="宋体" size="3" color="#CC0000"><b>★ 网络电台（流媒体，Winamp 2.76 直接认）</b></font><br>
    <font face="宋体" size="2">
    ・<a href="radio.pls"><b>点这里用 Winamp 收听「Yuki98 金曲电台」</b></a>（连播不中断，Winamp 会自动弹出）<br>
    或手动：Winamp → 播放 → 位置（Ctrl+L），填入 <b>http://10.0.2.2:8000/stream</b><br>
    <a href="music.m3u"><b>把整个歌单加进 Winamp</b></a>（点播列表）<br>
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
    <td width="230" align="center"><font face="宋体" size="2"><b>歌名</b></font></td>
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
    # GBK 安全化：把不在 GBK 里的字符换成安全等价物（否则 iconv 会中途截断）
    for bad, good in (('\u30fb', '\u00b7'), ('\u25b6', '>'), ('\u25ba', '>'), ('\u2713', '\u221a')):
        html = html.replace(bad, good)
    open(OUT, 'w', encoding='utf-8').write(html)
    print('写出', OUT, len(html), 'bytes (UTF-8)  已入库', n_ok, '/', len(songs))


if __name__ == '__main__':
    main()
