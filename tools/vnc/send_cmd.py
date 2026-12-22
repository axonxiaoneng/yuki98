#!/usr/bin/env python3
"""Win98 命令通道客户端（宿主侧，WSL 里跑）。

把批处理写到 agent/next2.txt → 客户机 YUKI2.VBS 每 ~1.5s 取走，用 command.com 执行 run.bat，
结果 POST 回 /agent/upload → 追加进 agent/trace.log（out.txt 会被心跳覆盖，不能用来读结果）。

命令输出必须落在 c:\agent\out.txt —— 本脚本自动给每行追加 >> c:\agent\out.txt。
以 ! 开头的行原样执行（不加重定向），例如 !start c:\windows\sndvol32.exe

用法:
    python3 send_cmd.py <<'EOF'
    ver
    dir c:\agent /b
    EOF
    python3 send_cmd.py 命令文件.bat
"""
import os
import re
import subprocess
import sys
import time
from pathlib import Path

AG = Path(__file__).resolve().parents[2] / "agent"
NEXT = os.path.join(AG, "next2.txt")
TRACE = os.path.join(AG, "trace.log")
OUT = r"c:\agent\out.txt"
SPLIT = re.compile(rb"---- \d\d:\d\d:\d\d ----\n")


def build(lines, token):
    buf = ["@echo off", "echo %s > %s" % (token, OUT)]
    for line in lines:
        line = line.rstrip("\r\n")
        if line.startswith("!"):
            buf.append(line[1:])
        elif line.startswith(":") or not line.strip():
            buf.append(line)
        else:
            buf.append("%s >> %s" % (line, OUT))
    buf.append("echo %s-END >> %s" % (token, OUT))
    return "\r\n".join(buf) + "\r\n"


def find_result(token, raw):
    blocks = SPLIT.split(raw)
    for block in reversed(blocks):
        if token.encode() in block:
            try:
                return block.decode("utf-8")
            except UnicodeDecodeError:
                return block.decode("gbk", "replace")
    return None


def main(argv):
    token = "MK%d%d" % (int(time.time()), os.getpid() % 1000)
    if len(argv) > 1 and argv[1] != "-":
        lines = open(argv[1], encoding="utf-8").read().splitlines()
    else:
        lines = sys.stdin.read().splitlines()

    AG.mkdir(exist_ok=True)
    start = os.path.getsize(TRACE) if os.path.exists(TRACE) else 0
    with open(NEXT, "wb") as f:
        f.write(build(lines, token).encode("ascii", "replace"))
    deadline = time.time() + 120
    while time.time() < deadline:
        time.sleep(1.5)
        if os.path.exists(TRACE):
            with open(TRACE, "rb") as f:
                f.seek(start)
                raw = f.read()
            res = find_result(token, raw)
            if res:
                sys.stdout.write(res)
                return 0
    print("[TIMEOUT] 120s 无回执；next2.txt 存在=%s" % os.path.exists(NEXT))
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
