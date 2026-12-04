#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OICQ 99a 假服务器 v1 —— 按命令字分派回包

已破解的规律（2026-10-11 实测）：
  * 客户端包结构：02 01 04 00 <cmd> 00 00 00 <3B>  + 号码/字段(0x1f 分隔) + 03
    cmd = 第 5 字节（index 4）：0x03=注册、0x13=登录/认证、0x06=读取详细资料
  * **服务端回包要用和请求相同的命令字**（实测：cmd=0x14/0x15 被无视；cmd=0x13 让它立刻进入下一步）
  * 未知命令 → 原样回显整个请求包（沿用该规律）

用法（Windows 侧）：
    E:\\python\\python.exe D:\\win9x\\yuki98\\tools\\oicq\\oicq_poc.py [cands_v1.json]
候选文件：{ "0x13": [ {"name":..., "parts":[...]} ], "0x06": [...] }
同命令字的候选**按收到的包逐条轮转**，日志里能看到"哪个包用了哪条"。
"""
import json
import os
import re
import select
import socket
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(HERE, "oicq_poc.log")
PORT = 8000
CAND_FILE = sys.argv[1] if len(sys.argv) > 1 else "cands_v1.json"


def hexdump(buf, width=16):
    out = []
    for off in range(0, len(buf), width):
        chunk = buf[off:off + width]
        hexs = " ".join("%02x" % c for c in chunk)
        text = "".join(chr(c) if 32 <= c < 127 else "." for c in chunk)
        out.append("  %04x  %-*s  %s" % (off, width * 3, hexs, text))
    return "\n".join(out)


def parse(buf):
    """解析出 header / cmd / 号码 / 0x1f 字段（仅用于日志）。"""
    info = {"header": " ".join("%02x" % c for c in buf[:11])}
    if len(buf) > 4:
        info["cmd"] = "0x%02x" % buf[4]
    if buf and buf[-1] == 3:
        info["终止"] = "0x03"
    body = buf[11:]
    if body.endswith(b"\x03"):
        body = body[:-1]
    m = re.match(rb"([0-9]{3,12})", body)
    if m:
        info["num"] = m.group(1).decode()
        rest = body[m.end():]
        if rest.startswith(b"\x1f"):
            rest = rest[1:]
        fields = rest.split(b"\x1f")
        out = []
        for f in fields:
            try:
                out.append(f.decode("gbk"))
            except Exception:
                out.append(repr(f))
        info["fields"] = out
    return info


def build(parts, num_text, hdr=b"", req=b""):
    out = bytearray()
    for p in parts:
        if p.startswith("{SEQM1}"):           # 请求序号 - 1（实测客户端登记值 = 发出序号 - 1）
            seq = ((hdr[5] << 8) | hdr[6]) if len(hdr) > 6 else 0
            out += str(seq - 1).encode("ascii")
        elif p.startswith("{SEQM1B}"):        # 请求序号 - 1 的原始两字节（大端）
            seq = ((hdr[5] << 8) | hdr[6]) if len(hdr) > 6 else 0
            out += (seq - 1).to_bytes(2, "big")
        elif p.startswith("{SEQDEC}"):          # 请求序号（头第 5~6 字节，大端）的十进制
            seq = (hdr[5] << 8) | hdr[6] if len(hdr) > 6 else 0
            out += str(seq).encode("ascii")
        elif p.startswith("{REQ:"):              # {REQ:5:7} = 请求包第 5~6 字节（序号）
            m2 = re.match(r"\{REQ:(\d+):(\d+)\}", p)
            out += hdr[int(m2.group(1)):int(m2.group(2))]
        elif p.startswith("{HDR"):             # {HDR} 原样回显请求头；{HDR*4=06} 可改其中字节
            h = bytearray(hdr)
            m = re.match(r"\{HDR\*([^}]*)\}", p)
            if m:
                for kv in m.group(1).split(","):
                    k, v = kv.split("=")
                    h[int(k)] = int(v, 16)
            out += bytes(h)
        elif p.startswith("{TAIL:"):             # {TAIL:11} = 请求从第 11 字节到结尾（原样，含 03）
            n = int(p[6:-1])
            out += req[n:]
        elif p.startswith("{ECHO}"):
            out += req          # 整包原样回显（含完整正文）
        elif p.startswith("h:"):
            for tok in p[2:].split():
                out.append(int(tok, 16))
        elif p.startswith("t:"):
            out += p[2:].replace("{NUM}", num_text).encode("gbk")
        else:
            raise SystemExit("parts 段必须以 {HDR} / h: / t: 开头: %r" % p)
    return bytes(out)


def main():
    with open(os.path.join(HERE, CAND_FILE), encoding="utf-8") as fh:
        table = json.load(fh)
    log = open(LOG, "a", encoding="utf-8")

    def w(line):
        text = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), line)
        log.write(text + "\n")
        log.flush()
        try:
            print(text)
        except Exception:
            pass

    socks = []
    for port in (PORT, 4000):              # 8000 = 服务器通道；4000 = 点对点消息通道
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", port))
        socks.append(s)
    w("=== 启动 监听 %s  候选表 %s  命令字: %s"
      % (", ".join("0.0.0.0:%d/udp" % s.getsockname()[1] for s in socks),
         CAND_FILE, ", ".join(sorted(table))))

    idx = {}
    used = {}
    n = 0
    while True:
        ready, _, _ = select.select(socks, [], [])
        sock = ready[0]
        data, addr = sock.recvfrom(65535)
        n += 1
        info = parse(data)
        cmd = info.get("cmd")
        w("#%d  %d bytes  cmd=%s  from %s:%d  → 本机端口 %d"
          % (n, len(data), cmd, addr[0], addr[1], sock.getsockname()[1]))
        w(hexdump(data))
        w("   解析: %s" % info)
        with open(os.path.join(HERE, "pkt_%04d.bin" % n), "wb") as fh:
            fh.write(data)

        lst = table.get(cmd) if cmd else None
        if lst:
            i = idx.get(cmd, 0) % len(lst)
            # repeat: 同一条候选连续回 N 次再轮换（客户端重发时才会收敛；
            # 不给 repeat 就按 1 处理，等价于旧行为）
            rep = int(lst[i].get("repeat", table.get("_repeat_default", 1)) or 1)
            u = used.get(cmd, 0) + 1
            if u >= rep:
                used[cmd] = 0
                idx[cmd] = i + 1
            else:
                used[cmd] = u
                idx[cmd] = i
            payload = build(lst[i]["parts"], info.get("num", "0"), data[:11], data)
            sock.sendto(payload, addr)
            w("   >>> 回 cmd=%s 候选[%d/%d] %s (第%d/%d次)  %d bytes: %s"
              % (cmd, i + 1, len(lst), lst[i]["name"], u, rep, len(payload),
                 " ".join("%02x" % b for b in payload)))
        else:
            sock.sendto(data, addr)
            w("   >>> cmd=%s 无候选 → 原样回显 %d bytes" % (cmd, len(data)))

        # 一次性外发：blast.hex 里放一串十六进制，收到下一个包时发出去一条然后删掉
        bf = os.path.join(HERE, "blast.hex")
        if os.path.exists(bf):
            try:
                with open(bf, encoding="utf-8") as fh:
                    hx = fh.read().strip()
                payload = bytes(int(t, 16) for t in hx.split())
                sock.sendto(payload, addr)
                w("   *** BLAST 外发 %d bytes: %s"
                  % (len(payload), " ".join("%02x" % b for b in payload)))
            except Exception as exc:
                w("   *** BLAST 失败: %s" % exc)
            finally:
                try:
                    os.remove(bf)
                except Exception:
                    pass


if __name__ == "__main__":
    main()
