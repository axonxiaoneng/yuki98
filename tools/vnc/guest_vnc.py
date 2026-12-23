#!/usr/bin/env python3
"""Win98 客户机 VNC 控制（86Box SLiRP 把宿主 5900 转发到客户机 WinVNC）。

用 hermes venv 里的 vncdotool 跑：
  /home/aquarius/.hermes/hermes-agent/venv/bin/python guest_vnc.py shot now.png
  ... guest_vnc.py type "c:/agent/x.bat"
  ... guest_vnc.py key enter
  ... guest_vnc.py click 315 277
  ... guest_vnc.py run "c:/windows/wscript.exe c:/agent/yuki2.vbs"   # 走「开始→运行」
  ... guest_vnc.py batch actions.json
  ... guest_vnc.py play                          # 快捷键：连拍几张截图

坐标是客户机 640x480 的绝对坐标（与 VNC 抓图一致）。
"""
import json
import os
import sys
import time

sys.path.insert(0, "/home/aquarius/.hermes/hermes-agent/venv/lib/python3.11/site-packages")

from vnc_config import password, run_cli

SERVER = os.environ.get("GUEST_VNC", "127.0.0.1::5900")
OUTDIR = os.environ.get("GUEST_SHOT_DIR", "/home/aquarius/.hermes/cache/scratch/guest")


def shot(c, name):
    if not name.endswith(".png"):
        name += ".png"
    path = name if os.path.isabs(name) else os.path.join(OUTDIR, name)
    c.captureScreen(path)
    print(path)
    return path


def type_text(c, text, delay=0.06):
    for ch in text:
        c.keyPress(ch)
        time.sleep(delay)


def open_run(c, cmd, clear=40):
    """开始菜单 → 运行(R)，清空输入框后执行 cmd。"""
    c.keyPress("ctrl-esc")
    time.sleep(1.2)
    c.keyPress("r")
    time.sleep(1.5)
    c.keyPress("end")
    time.sleep(0.2)
    for _ in range(clear):
        c.keyPress("bsp")
        time.sleep(0.02)
    type_text(c, cmd)
    time.sleep(0.6)
    c.keyPress("enter")


ACTIONS = {
    "shot": lambda c, a: shot(c, a[0]),
    "key": lambda c, a: c.keyPress(a[0]),
    "type": lambda c, a: type_text(c, a[0]),
    "click": lambda c, a: (c.mouseMove(int(a[0]), int(a[1])), c.mousePress(1)),
    "dblclick": lambda c, a: (c.mouseMove(int(a[0]), int(a[1])), c.mousePress(1), c.mousePress(1)),
    "move": lambda c, a: c.mouseMove(int(a[0]), int(a[1])),
    "pause": lambda c, a: time.sleep(float(a[0])),
    "run": lambda c, a: open_run(c, a[0]),
}


def run_batch(c, actions):
    for item in actions:
        name, args = item[0], item[1:]
        fn = ACTIONS.get(name)
        if fn is None:
            print("unknown action:", name)
            continue
        print(">>", name, flush=True)
        fn(c, args)


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    cmd, args = argv[1], argv[2:]
    secret = password()
    from vncdotool import api
    os.makedirs(OUTDIR, exist_ok=True)
    try:
        c = api.connect(SERVER, password=secret)
    except Exception:
        api.shutdown()
        raise
    try:
        if cmd == "batch":
            run_batch(c, json.load(open(args[0])))
        elif cmd == "play":
            for i in range(int(args[0]) if args else 3):
                shot(c, "seq%d.png" % i)
                time.sleep(1.0)
        elif cmd in ACTIONS:
            ACTIONS[cmd](c, args)
        else:
            print("unknown cmd:", cmd)
            return 2
    finally:
        try:
            api.shutdown()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(run_cli(lambda: main(sys.argv)))
