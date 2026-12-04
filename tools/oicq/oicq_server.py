#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OICQ 99a 假服务器（研究版）

两种模式：
    probe               只收不答，dump 每个包（= oicq_probe.py 的行为）
    reply <cands.json>  收到包就按候选清单**逐条轮转**回一个包，并记录用了哪条

候选文件格式（JSON 数组，按顺序轮转）：
    [
      {"name": "A1 回显头+成功位",
       "parts": ["h:02 01 04 00 03 00 01 00 00 00 00", "t:121386", "h:1f 03"]}
    ]
parts 里每段前缀：
    "h:" 后面是空格分隔的十六进制字节
    "t:" 后面是 GBK 文本（老协议字段全是 GBK）
    "{NUM}" 会被替换成请求包里的号码（ASCII 文本）

跑法（Windows 侧）：
    E:\\python\\python.exe D:\\win9x\\yuki98\\tools\\oicq\\oicq_server.py reply cands.json
日志：同目录 oicq_server.log + pkt_*.bin；每发一条候选也记一行。
"""
import glob
import json
import os
import re
import socket
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "oicq_server.log")
PORT = 8000


def hexdump(buf, width=16):
    out = []
    for off in range(0, len(buf), width):
        chunk = buf[off:off + width]
        hexs = " ".join("%02x" % c for c in chunk)
        text = "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)
        out.append("  %04x  %-*s  %s" % (off, width * 3, hexs, text))
    return "\n".join(out)


def _one_pattern():
    return re.compile(r"-----[^-]*", re.I)


def parse_header(buf):
    """把 11 字节头 + 号码 + 0x1f 字段 + 0x03 结尾解析出来（仅用于日志）。"""
    info = {}
    if len(buf) < 12:
        return info
    info["header"] = " ".join("%02x" % c for c in buf[:11])
    if buf[-1] == 3:
        info["terminator"] = "0x03"
    head = buf[11:]
    m = re.match(rb"([0-9]{4,12})\x1f", head)
    if m:
        info["num"] = m.group(1).decode()
        fields = head[m.end():].rstrip(b"\x03").split(b"\x1f")
        out = []
        for f in fields:
            try:
                out.append(f.decode("gbk"))
            except Exception:
                out.append(repr(f))
        info["fields"] = out
    return info


def build(parts, num_text):
    out = bytearray()
    for p in parts:
        if p.startswith("h:"):
            for tok in p[2:].split():
                out.append(int(tok, 16))
        elif p.startswith("t:"):
            txt = p[2:].replace("{NUM}", num_text)
            out += txt.encode("gbk")
        else:
            raise SystemExit("parts 段必须以 h: 或 t: 开头: %r" % p)
    return bytes(out)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "probe"
    cands = []
    if mode == "reply":
        if len(sys.argv) < 3:
            raise SystemExit("用法: oicq_server.py reply <cands.json>")
        with open(os.path.join(HERE, sys.argv[2]), encoding="utf-8") as fh:
            cands = json.load(fh)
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
    w("mode=%s listening 0.0.0.0:%d/udp  候选 %d 条" % (mode, PORT, len(cands)))

    count = 0
    while True:
        data, addr = sock.recvfrom(65535)
        count += 1
        w("#%d  from %s:%d  %d bytes" % (count, addr[0], addr[1], len(data)))
        w(hexdump(data))
        info = parse_header(data)
        if info:
            w("   解析: %s" % info)
        with open(os.path.join(HERE, "pkt_%04d.bin" % count), "wb") as fh:
            fh.write(data)
        if mode == "reply" and cands:
            c = cands[(count - 1) % len(cands)]
            payload = build(c["parts"], info.get("num", "0"))
            sock.sendto(payload, addr)
            w("   >>> 回复候选 [%s] %d bytes: %s" % (c["name"], len(payload),
                                                    " ".join("%02x" % b for b in payload)))
        elif mode == "reply":
            w("   >>> (无候选，未回复)")


if __name__ == "__main__":
    main()
