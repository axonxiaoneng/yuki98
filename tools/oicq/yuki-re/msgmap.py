#!/usr/bin/env python3
"""把 oicq.exe 的「消息表」(AFX_MSGMAP_ENTRY 风格) 全部还原成 msg → handler 表。
条目形状（实测）：24 字节 = [nMessage][nCode][nID][nLastID][nSig][pfn]
识别法：pfn 落在 .text，前一个 dword 是小整数（nSig <= 0x40），且 24 字节对齐可连续。
"""
import struct, os, re
import pefile
from capstone import *

EXE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "oicq.exe")
IB = 0x400000
pe = pefile.PE(EXE, fast_load=True)
DATA = open(EXE, "rb").read()


def secs():
    for s in pe.sections:
        yield s.Name.rstrip(b"\x00").decode(), IB + s.VirtualAddress, s.PointerToRawData, s.SizeOfRawData


def va2off(va):
    for n, base, raw, size in secs():
        if base <= va < base + size:
            return raw + (va - base)
    return None


def in_text(va):
    for n, base, raw, size in secs():
        if n == ".text" and base <= va < base + size:
            return True
    return False


def readable_string(va, n=60):
    o = va2off(va)
    if o is None:
        return None
    b = DATA[o:o + n].split(b"\x00")[0]
    if len(b) < 3:
        return None
    try:
        s = b.decode("gbk")
    except Exception:
        return None
    if sum(1 for c in s if 32 <= ord(c) < 127 or ord(c) > 0x2000) / max(1, len(s)) < 0.8:
        return None
    return s


entries = []
for name, base, raw, size in secs():
    if name not in (".rdata", ".data"):
        continue
    for off in range(raw, raw + size - 24, 4):
        msg, code, nid, lastid, sig, pfn = struct.unpack_from("<6I", DATA, off)
        if not (in_text(pfn) and 0 < sig <= 0x60):
            continue
        if msg > 0x10000 or code > 0x10000 or nid > 0x10000 or lastid > 0x10000:
            continue
        va = base + (off - raw)
        entries.append((va, msg, code, nid, lastid, sig, pfn))

# 连续聚簇（同一张表内）
clusters = []
cur = [entries[0]] if entries else []
for e in entries[1:]:
    if e[0] - cur[-1][0] == 24:
        cur.append(e)
    else:
        clusters.append(cur)
        cur = [e]
if cur:
    clusters.append(cur)

which = os.environ.get("WHICH", "")
for cl in clusters:
    if len(cl) < 2:
        continue
    if which and which not in hex(cl[0][0]):
        continue
    print(f"=== 消息表 @ {cl[0][0]:#010x}  共 {len(cl)} 条 ===")
    for va, msg, code, nid, lastid, sig, pfn in cl:
        print(f"  {va:#010x}  msg={msg:#08x}  sig={sig:#04x}  pfn={pfn:#010x}")
    print()
