#!/usr/bin/env python3
"""修复被重复接线弄脏的标签 + 重新接线（幂等，带负向断言防前缀误配）"""
import io, os, re
ROOT="/mnt/d/win9x/yuki98"; SRC=os.path.join(ROOT,"index_yuki98.utf8.html")
s=io.open(SRC,encoding="utf-8",newline="").read()
s=re.sub(r'<a href="download/[^"]*"[^>]*>(.*?)</a>', r'\1', s, flags=re.S)
s=re.sub(r'<a href="#(?:s|g|n|m|dl)\d+">(.*?)</a>', r'\1', s)
FIX=[("WinRAR 2.6000","WinRAR 2.60"),("OICQ 99aaa 中文版","OICQ 99a 中文版"),("OICQ 99aaa","OICQ 99a"),
     ("网络蚂蚁 NetAnts 1.25 1.25","网络蚂蚁 NetAnts 1.25"),
     ("星际争霸 试玩版 试玩版 试玩版","星际争霸 试玩版"),
     ("帝国时代 II 试玩版 试玩版 试玩版","帝国时代 II 试玩版"),
     ("古墓丽影 III 试玩版 试玩版 试玩版","古墓丽影 III 试玩版"),
     ("主题医院 中文版 中文版 中文版","主题医院 中文版")]
for a,b in FIX:
    if a in s: s=s.replace(a,b); print(f"  修复标签: {a} -> {b}")
E=[
 (r'OICQ 99a 中文版',"OICQ 99a 中文版","download/net/oicq99a.rar"),
 (r'OICQ 99a(?!a)',"OICQ 99a","download/net/oicq99a.rar"),
 (r'网络蚂蚁 NetAnts 1\.25(?! 1\.25)',"网络蚂蚁 NetAnts 1.25","download/_from123/NetAnts125.exe"),
 (r'网络蚂蚁 1\.0',"网络蚂蚁 NetAnts 1.25","download/_from123/NetAnts125.exe"),
 (r'WinZip 8\.0',"WinZip 8.0","download/pack/wz32v800.exe"),
 (r'WinRAR 2\.60(?!\d)',"WinRAR 2.60","download/pack/wrar260.exe"),
 (r'WinAce 2\.6',"WinAce 2.6","download/pack/wace26i1.exe"),
 (r'ACDSee 32 v2\.2',"ACDSee 32 v2.2","download/view/ACDSee32.iso"),
 (r'GetRight 4\.2b',"GetRight 4.2b","download/net/getrt42b.zip"),
 (r'HyperSnap 4\.0',"HyperSnap 4.0","download/_wayback/HyperSnap4_Setup.exe"),
 (r'KV300\+ 升级补丁',"KV300+ 升级补丁","download/_wayback/kv300fix.exe"),
 (r'仙剑奇侠传 98 柔情版（CD）',"仙剑奇侠传 98 柔情版（CD）","download/games/XIANJIAN98_CD.7z"),
 (r'三国志 V',"三国志 V","download/games/san5.cue"),
 (r'沙丘 2000',"沙丘 2000","download/games/DUNE2000/Dune 2000 (USA).cue"),
 (r'虚拟人生',"虚拟人生","download/games/VIRTUALLIFE.iso"),
 (r'极品飞车 III',"极品飞车 III","download/games/NFS3_OEM.cue"),
 (r'金庸群侠传',"金庸群侠传","download/games/JINYONG.zip"),
 (r'轩辕剑外传 · 枫之舞',"轩辕剑外传 · 枫之舞","download/games/XUANYUAN_MAPLE.zip"),
 (r'剑侠情缘（数据盘）',"剑侠情缘（数据盘）","download/games/JIANXIA_DATACD.cue"),
 (r'三国志曹操传',"三国志曹操传","download/games/CAOCAO.cue"),
 (r'大富翁 4',"大富翁 4","download/games/RICH4.ISO"),
 (r'明星三缺一',"明星三缺一","download/games/IGSMJ2_R100.iso"),
 (r'红色警戒 2',"红色警戒 2","download/games/REDALERT2.7z"),
 (r'星际争霸 试玩版',"星际争霸 试玩版","download/games/SC_DEMO.exe"),
 (r'帝国时代 II 试玩版',"帝国时代 II 试玩版","download/games/AOE2_DEMO.zip"),
 (r'雷神之锤 II 试玩（Glide）',"雷神之锤 II 试玩（Glide）","download/games/QUAKE2_DEMO.zip"),
 (r'古墓丽影 III 试玩版',"古墓丽影 III 试玩版","download/games/TR3_DEMO.exe"),
 (r'半条命',"半条命","download/games/HALFLIFE.zip"),
 (r'主题医院 中文版',"主题医院 中文版","download/games/THEME_HOSPITAL.iso"),
 (r'Winamp 2\.5e',"Winamp 2.5e","download/media/winamp25e.exe"),
 (r'超级解霸 白金版',"超级解霸 白金版","download/media/SUPERJIEBA.iso"),
 (r'RealPlayer G2',"RealPlayer G2","download/media/REALPLAYER.iso"),
 (r'金山词霸 III',"金山词霸 III","download/media/KINGSOFT_PWIII.iso"),
 (r'DirectX 7\.0',"DirectX 7.0","download/patch/dx70eng.exe"),
 (r'IE 5\.0(?!\s*或)',"IE 5.0","download/patch/ie5.zip"),
 (r'3dfx Voodoo2 驱动',"3dfx Voodoo2 驱动","download/patch/Voodoo2_Drivers.iso"),
]
tot=0
for pat,label,f in E:
    if not os.path.exists(os.path.join(ROOT,f)):
        print(f"  - 跳过: {label}"); continue
    parts=re.split(r'(<[^>]+>)', s); hits=0
    for i,seg in enumerate(parts):
        if seg.startswith('<'): continue
        prev=parts[i-1] if i>0 else ""
        if prev.startswith('<a href="download/'): continue
        seg2,n=re.subn(pat, lambda m,_l=label,_f=f: f'<a href="{_f}">{_l}</a>', seg)
        if n: parts[i]=seg2; hits+=n
    if hits: s="".join(parts); tot+=hits
    else: print(f"  ! 未匹配: {pat}")
print(f"共接 {tot} 处")
io.open(SRC,"w",encoding="utf-8",newline="").write(s)
