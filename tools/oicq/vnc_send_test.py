#!/usr/bin/env python3
"""OICQ 99a「发消息」自动测试台（宿主 WSL 侧，全自动）。

做四件事，一次跑完：
  1. 杀掉监听 UDP 8000/4000 的旧假服务器，按指定候选表起一个新的；
  2. 用 VNC 把 guest 里 OICQ 的聊天窗打开、输一条消息、点「送讯息」；
  3. 等 N 秒（默认 16）；
  4. 截图并**自动判定有没有弹「无法送出讯息/连接服务器超时」框**（靠那个红色 X 图标），
     同时把最后用的候选打印出来。

判据说明（重要）：客户端在等不到它认的响应时，约 5~10 秒后停手弹框；
所以「重发停止」不等于成功，**唯一有效判据是框出现不出现**（或聊天记录落地状态）。

用法（必须用 hermes venv 的 python，因为要 vncdotool）：
  /home/aquarius/.hermes/hermes-agent/venv/bin/python vnc_send_test.py cands_v15.json [--text TESTMSG] [--wait 16] [--tag v15a]
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, "/home/aquarius/.hermes/hermes-agent/venv/lib/python3.11/site-packages")
from PIL import Image                      # noqa: E402
from vncdotool import api                  # noqa: E402

HERE = "/mnt/d/win9x/yuki98/tools/oicq"
VNC = "/mnt/d/win9x/yuki98/tools/vnc/guest_vnc.py"
VENV = "/home/aquarius/.hermes/hermes-agent/venv/bin/python"
LOG = os.path.join(HERE, "oicq_poc.log")
SHOTS = "/home/aquarius/.hermes/cache/scratch/guest"
WIN = "/mnt/c/Windows/System32"

# guest 屏幕（800x600）上量准的坐标
XY_MSGAREA = (420, 230)
XY_SEND = (540, 286)
XY_LIST_10001 = (672, 165)
XY_DLG_NO = (442, 207)      # 「否(N)」/超时框
XY_DLG_OK = (400, 196)      # 「确定」/不能送空讯息框
IMG_MAX = 60 * 1024 * 10    # 单次上传上限（预留）


def sh(args, **kw):
    return subprocess.run(args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", **kw)


def singleton_server(cands):
    """杀掉占用 UDP 8000 的旧实例，起一个干净的新实例。"""
    out = sh([f"{WIN}/netstat.exe", "-ano", "-p", "udp"]).stdout
    pids = set()
    for line in out.splitlines():
        if re.search(r":(8000|4000)\s", line):
            pids.add(line.split()[-1].strip())
    for p in pids:
        sh([f"{WIN}/taskkill.exe", "/PID", p, "/F"])
    time.sleep(1.5)
    sh([f"{WIN}/WindowsPowerShell/v1.0/powershell.exe", "-NoProfile", "-Command",
        "Start-Process -FilePath 'E:\\python\\pythonw.exe' -ArgumentList 'oicq_poc.py','%s' "
        "-WorkingDirectory 'D:\\win9x\\yuki98\\tools\\oicq' -WindowStyle Hidden" % cands])
    time.sleep(3)
    out = sh([f"{WIN}/netstat.exe", "-ano", "-p", "udp"]).stdout
    ok = len([l for l in out.splitlines() if ":8000" in l]) == 1
    print("[server] 候选表=%s 单实例监听 8000=%s" % (cands, ok))
    return ok


def vnc_batch(actions):
    p = "/tmp/vnc_actions.json"
    with open(p, "w") as f:
        json.dump(actions, f)
    r = sh([VENV, VNC, "batch", p])
    if r.returncode != 0:
        print("[vnc] 失败:", r.stdout[-300:], r.stderr[-300:])


def dialog_present(png):
    """判定「无法送出讯息/连接服务器超时」框：找那个红色 X 图标（红色像素团）。"""
    im = Image.open(png).convert("RGB")
    box = im.crop((230, 130, 620, 260))          # 对话框所在带
    red = 0
    for (r, g, b) in box.getdata():
        if r > 150 and g < 90 and b < 90:
            red += 1
    return red > 300, red


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cands")
    ap.add_argument("--text", default="TESTMSG")
    ap.add_argument("--wait", type=int, default=16)
    ap.add_argument("--tag", default="t")
    a = ap.parse_args()

    singleton_server(a.cands)
    mark = os.path.getsize(LOG) if os.path.exists(LOG) else 0

    vnc_batch([["click", XY_DLG_NO[0], XY_DLG_NO[1]], ["pause", 0.8],
               ["click", XY_DLG_OK[0], XY_DLG_OK[1]], ["pause", 0.8],
               ["dblclick", XY_LIST_10001[0], XY_LIST_10001[1]], ["pause", 2.5],
               ["click", XY_MSGAREA[0], XY_MSGAREA[1]], ["pause", 0.8],
               ["key", "ctrl-space"], ["pause", 1.2],
               ["type", a.text], ["pause", 0.8],
               ["click", XY_SEND[0], XY_SEND[1]]])

    print("[test] 已点送讯息，等 %ds（候选每 %s 次轮换）" % (a.wait, "_repeat_default"))
    time.sleep(a.wait)

    shot = os.path.join(SHOTS, "test_%s.png" % a.tag)
    vnc_batch([["shot", "test_%s.png" % a.tag]])
    has, red = dialog_present(shot)

    new = open(LOG, "rb").read()[mark:].decode("utf-8", "replace")
    cands = re.findall(r"回 cmd=0x08 候选\[(\d)/\d\] ([^ ]+)", new)
    used = []
    for c, name in cands:
        if not used or used[-1][0] != c:
            used.append((c, name))
    n08 = len(re.findall(r"cmd=0x08", new))
    print("---- 结果 ----")
    print("0x08 收到 %d 个包；候选顺序: %s" % (n08, " → ".join("%s:%s" % u for u in used)))
    print("最后回的候选: %s" % (used[-1][1] if used else "无"))
    print("红色图标像素=%d  →  弹框=%s" % (red, "有（失败）" if has else "没有（可能是成功！看截图确认）"))
    print("截图: %s" % shot)
    return 0 if not has else 1


if __name__ == "__main__":
    sys.exit(main())
