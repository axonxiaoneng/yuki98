#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把一条"来自 10001 的 P2P 消息"塞进外发队列（服务器收到下一个包时发出）。

用法：  python3 queue_msg.py "消息正文"
        python3 queue_msg.py --from 10002 "换个人发"
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def packet(text, sender="10001"):
    """照 1999 年《Oicq的安全问题》里公开的 P2P 消息包结构：
    02 01 07 00 78 <pid2B> + 发送方号码 + 1f '0' 1f '75' 1f 日期 1f 时间 1f 正文 03
    """
    return (bytes([0x02, 0x01, 0x07, 0x00, 0x78, 0x00, 0x01])
            + sender.encode("ascii") + b"\x1f0\x1f75\x1f"
            + time.strftime("%Y-%m-%d").encode()
            + b"\x1f" + time.strftime("%H:%M:%S").encode()
            + b"\x1f" + text.encode("gbk") + b"\x03")


if __name__ == "__main__":
    args = sys.argv[1:]
    sender = "10001"
    if len(args) >= 2 and args[0] == "--from":
        sender, args = args[1], args[2:]
    text = args[0] if args else "你好呀"
    pkt = packet(text, sender)
    with open(os.path.join(HERE, "blast.hex"), "w", encoding="utf-8") as fh:
        fh.write(" ".join("%02x" % b for b in pkt))
    print("已装填(发送方 %s) %d bytes: %s" % (sender, len(pkt),
                                          " ".join("%02x" % b for b in pkt)))
