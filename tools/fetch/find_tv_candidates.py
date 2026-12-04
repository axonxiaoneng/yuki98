#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""搜 1998~2000 同期国产剧（优先 VCD/多集形式），列出可下载候选。"""
import json, subprocess, urllib.parse, time

PROXY = "http://127.0.0.1:7890"
def get(u): return subprocess.run(["curl","-sS","-m","35","-x",PROXY,"-A","Mozilla/5.0",u],
                                  capture_output=True,text=True).stdout
def search(q, rows=8):
    u=("https://archive.org/advancedsearch.php?q="+urllib.parse.quote(q)+
       "&fl%5B%5D=identifier&fl%5B%5D=title&fl%5B%5D=year&fl%5B%5D=description&rows="+str(rows)+"&output=json")
    try:
        d=json.loads(get(u)); return d["response"]["docs"], d["response"]["numFound"]
    except Exception: return [], "err"

TITLES = ["西游记续集","水浒传 CCTV","贫嘴张大民的幸福生活","永不瞑目","牵手 电视剧",
          "来来往往","北京人在纽约","铁齿铜牙纪晓岚","还珠格格第二部","射雕英雄传 1994",
          "神雕侠侣 1995","天龙八部 1997","我和僵尸有个约会","花木兰 1998","小李飞刀 1999",
          "将爱情进行到底","雍正王朝 1999","封神榜 1990"]

def vinfo(ident):
    try:
        md=json.loads(get(f"https://archive.org/metadata/{ident}"))
        fs=[(int(f.get('size',0) or 0), f.get('name','')) for f in md.get('files',[])
            if f.get('name','').lower().endswith(('.mp4','.dat','.mpg','.rmvb','.avi','.mkv','.flv'))]
        if not fs: return "无视频文件"
        fs.sort()
        tot=sum(s for s,_ in fs)
        return f"{len(fs)}个文件 共{tot/1048576:.0f}MB 最小{fs[0][0]/1048576:.0f}MB 例:{fs[0][1][:40]}"
    except Exception as e:
        return f"err {e}"

print("### 1998~2000 国产剧候选（archive.org）")
for t in TITLES:
    docs,n=search(f'mediatype:movies AND title:"{t}"')
    hits=[x for x in docs if not str(x.get("identifier","")).startswith("BiliBili")]
    print(f'[{t}] 命中{n}')
    for x in hits[:3]:
        ident=str(x.get("identifier"))
        print(f'    {ident[:46]:46s} | {str(x.get("title"))[:34]:34s} | {vinfo(ident)}')
        time.sleep(0.3)
    time.sleep(0.3)
