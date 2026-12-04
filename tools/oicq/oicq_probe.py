#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OICQ 99a 登录探针（只收不答）

用途
    验证 86Box guest(Win98) 里的 OICQ 99a 是否真的把登录包发到宿主
    10.0.2.2:8000，并把包结构原样 dump 出来（报头 / 校验 / 是否加密）。

跑在哪
    必须在 **Windows 侧** 跑（guest 的 10.0.2.2 = Windows 宿主）：
        E:\\python\\python.exe D:\\win9x\\yuki98\\tools\\oicq\\oicq_probe.py

产物
    同目录 oicq_probe.log   —— 时间戳 + 来源 + 长度 + hexdump（UTF-8 追加）
    同目录 pkt_XXXX.bin     —— 每个包一份原始字节，方便后面写解析器

说明
    只 bind 监听、原样打印，**不回任何包**。所以客户端会一路重试到超时，
    这正是我们要的：看它第一次到底发了什么。
"""
import os
import socket
import sys
import time

PORT = 8000
HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "oicq_probe.log")


def hexdump(buf, width=16):
    lines = []
    for off in range(0, len(buf), width):
        chunk = buf[off:off + width]
        hexs = " ".join("%02x" % c for c in chunk)
        text = "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)
        lines.append("  %04x  %-*s  %s" % (off, width * 3, hexs, text))
    return "\n".join(lines)


def main():
    log = open(LOG, "a", encoding="utf-8")

    def w(line):
        stamp = time.strftime("%Y-%m-%d %H:%M:%S")
        text = "[%s] %s" % (stamp, line)
        log.write(text + "\n")
        log.flush()
        try:
            print(text)
        except Exception:
            pass

    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", PORT))
    w("listening 0.0.0.0:%d/udp  (guest 应发到 10.0.2.2:%d)" % (PORT, PORT))
    w("python %s" % sys.version.replace("\n", " "))

    count = 0
    while True:
        data, addr = sock.recvfrom(65535)
        count += 1
        w("#%d  from %s:%d   %d bytes" % (count, addr[0], addr[1], len(data)))
        w(hexdump(data))
        raw = os.path.join(HERE, "pkt_%04d.bin" % count)
        with open(raw, "wb") as fh:
            fh.write(data)


if __name__ == "__main__":
    main()
