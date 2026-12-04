#!/usr/bin/env python3
"""接线 v3：正则匹配页面当前文字（幂等、带上下文守卫）"""
import io, os, re
ROOT="/mnt/d/win9x/yuki98"; SRC=os.path.join(ROOT,"index_yuki98.utf8.html")
E=[  # (匹配正则, 链接显示文字, 文件, 最多接几处)
 (r'WinZip 8\.0',"WinZip 8.0","download/pack/wz32v800.exe",99),
 (r'WinRAR 2\.60',"WinRAR 2.60","download/pack/wrar260.exe",99),
 (r'WinAce 2\.6',"WinAce 2.6","download/pack/wace26i1.exe",99),
 (r'ACDSee 32 v2\.2',"ACDSee 32 v2.2","download/view/ACDSee32.iso",99),
 (r'OICQ 99a 中文版',"OICQ 99a 中文版","download/net/oicq99a.rar",99),
 (r'OICQ 99a',"OICQ 99a","download/net/oicq99a.rar",99),
 (r'GetRight 4\.2b',"GetRight 4.2b","download/net/getrt42b.zip",99),
 (r'仙剑奇侠传 98 柔情版（CD）',"仙剑奇侠传 98 柔情版（CD）","download/games/XIANJIAN98_CD.7z",99),
 (r'金庸群侠传',"金庸群侠传","download/games/JINYONG.zip",99),
 (r'轩辕剑外传 · 枫之舞',"轩辕剑外传 · 枫之舞","download/games/XUANYUAN_MAPLE.zip",99),
 (r'剑侠情缘（数据盘）',"剑侠情缘（数据盘）","download/games/JIANXIA_DATACD.bin",99),
 (r'三国志曹操传',"三国志曹操传","download/games/CAOCAO.img",99),
 (r'大富翁 4',"大富翁 4","download/games/RICH4.ISO",99),
 (r'明星三缺一',"明星三缺一","download/games/IGSMJ2_R100.iso",99),
 (r'红色警戒 2',"红色警戒 2","download/games/REDALERT2.7z",99),
 (r'星际争霸 试玩版',"星际争霸 试玩版","download/games/SC_DEMO.exe",99),
 (r'帝国时代 II 试玩版',"帝国时代 II 试玩版","download/games/AOE2_DEMO.zip",99),
 (r'雷神之锤 II 试玩（Glide）',"雷神之锤 II 试玩（Glide）","download/games/QUAKE2_DEMO.zip",99),
 (r'古墓丽影 III 试玩版',"古墓丽影 III 试玩版","download/games/TR3_DEMO.exe",99),
 (r'半条命',"半条命","download/games/HALFLIFE.zip",99),
 (r'主题医院 中文版',"主题医院 中文版","download/games/THEME_HOSPITAL.iso",99),
 (r'Winamp 2\.5e',"Winamp 2.5e","download/media/winamp25e.exe",99),
 (r'超级解霸 白金版',"超级解霸 白金版","download/media/SUPERJIEBA.iso",99),
 (r'RealPlayer G2',"RealPlayer G2","download/media/REALPLAYER.iso",99),
 (r'金山词霸 III',"金山词霸 III","download/media/KINGSOFT_PWIII.iso",99),
 (r'DirectX 7\.0',"DirectX 7.0","download/patch/dx70eng.exe",99),
 (r'IE 5\.0(?!\s*或)',"IE 5.0","download/patch/ie5.zip",99),
 (r'3dfx Voodoo2 驱动',"3dfx Voodoo2 驱动","download/patch/Voodoo2_Drivers.iso",99),
 (r'网络蚂蚁 NetAnts 1\.25',"网络蚂蚁 NetAnts 1.25","download/_from123/NetAnts125.exe",99),
 (r'网络蚂蚁 1\.0',"网络蚂蚁 NetAnts 1.25","download/_from123/NetAnts125.exe",1),
 (r'HyperSnap 4\.0',"HyperSnap 4.0","download/_wayback/HyperSnap4_Setup.exe",99),
 (r'KV300\+ 升级补丁',"KV300+ 升级补丁","download/_wayback/kv300fix.exe",99),
]
src=io.open(SRC,encoding="utf-8",newline="").read()
src=re.sub(r'<a href="download/[^"]*"[^>]*>(.*?)</a>', r'\1', src, flags=re.S)
src=re.sub(r'<a href="#(?:s|g|n|m|dl)\d+">(.*?)</a>', r'\1', src)
tot=0
for pat,label,f,cap in E:
    if not os.path.exists(os.path.join(ROOT,f)):
        print(f"  - 跳过（文件缺）: {label}"); continue
    parts=re.split(r'(<[^>]+>)', src); left=cap; hits=0
    for i,seg in enumerate(parts):
        if left<=0: break
        if seg.startswith('<'): continue
        prev=parts[i-1] if i>0 else ""
        if prev.startswith('<a href="download/'): continue
        def rep(mm,_l=label,_f=f): return f'<a href="{_f}">{_l}</a>'
        seg2,n=re.subn(pat, rep, seg, count=left)
        if n: parts[i]=seg2; left-=n; hits+=n
    if hits: src="".join(parts); tot+=hits
    print(f"  {'✓' if hits else '!'} {pat} → {hits} 处" + ("" if hits else " 未匹配"))
io.open(SRC,"w",encoding="utf-8",newline="").write(src)
print(f"共接 {tot} 处")
