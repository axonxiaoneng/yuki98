#!/usr/bin/env python3
# Yuki 侧独立反汇编工具（capstone，WSL python3）
# 输入：oicq.exe（99a，ImageBase 0x400000，.text VA==RAW==0x1000）
# 用法：python3 yuki_re.py <命令> [参数]
import sys, struct, json, os
import pefile
from capstone import *

EXE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "oicq.exe")
IMAGEBASE = 0x400000

_pe = None
def load():
    global _pe
    if _pe is None:
        _pe = pefile.PE(EXE, fast_load=True)
    return _pe

def va2off(va):
    pe = load()
    rva = va - pe.OPTIONAL_HEADER.ImageBase
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.SizeOfRawData, s.Misc_VirtualSize):
            return s.PointerToRawData + (rva - s.VirtualAddress)
    return None

def read_va(va, n):
    off = va2off(va)
    if off is None: return None
    with open(EXE, "rb") as f:
        f.seek(off); return f.read(n)

def cstr(va, maxn=120):
    b = read_va(va, maxn) or b""
    out = b.split(b"\x00")[0]
    try: return out.decode("gbk", "replace")
    except: return repr(out)

def text_range():
    pe = load()
    for s in pe.sections:
        if s.Name.rstrip(b"\x00") == b".text":
            return pe.OPTIONAL_HEADER.ImageBase + s.VirtualAddress, s.SizeOfRawData
    raise SystemExit("no .text")

def disasm(from_va, to_va, notes=None):
    md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
    code = read_va(from_va, to_va - from_va)
    out = []
    for i in md.disasm(code, from_va):
        s = f"{i.address:08x}  {i.mnemonic} {i.op_str}"
        if notes:
            for va, txt in notes.items():
                if va in [o.imm for o in i.operands if o.type == CS_OP_IMM] or f"0x{va:x}" in s:
                    s += f"    ; {txt}"
        out.append(s)
    return out

def calls_to(target, lo=None, hi=None):
    """扫描 .text 里所有 E8 rel32 / FF /2，返回指向 target 的调用点"""
    start, size = text_range()
    lo = lo or start; hi = hi or (start + size)
    code = read_va(start, size)
    md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
    hits = []
    for i in md.disasm(code, start):
        if i.address < lo or i.address > hi: continue
        if i.mnemonic == "call":
            if i.operands and i.operands[0].type == CS_OP_IMM and i.operands[0].imm == target:
                hits.append((i.address, "call rel32"))
    return hits

def call_indirect(disp=None, min_lo=None, min_hi=None):
    """扫 call dword ptr [reg+disp]（FF /2），可选按偏移窗口过滤"""
    start, size = text_range()
    code = read_va(start, size)
    md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
    res = []
    for i in md.disasm(code, start):
        if i.mnemonic == "call" and i.operands and i.operands[0].type == CS_OP_MEM:
            m = i.operands[0].mem
            d = m.disp
            va = i.address
            if min_lo is not None and not (min_lo <= va <= min_hi): continue
            if disp is not None and d != disp: continue
            reg = i.reg_name(m.base) if m.base else "?"
            res.append((va, reg, d, f"{i.mnemonic} {i.op_str}"))
    return res

def find_imm32(val):
    """在整个文件里找 little-endian dword == val 的位置（→VA），判所在节"""
    pe = load()
    pat = struct.pack("<I", val)
    with open(EXE, "rb") as f: data = f.read()
    res = []
    pos = 0
    while True:
        p = data.find(pat, pos)
        if p < 0: break
        va = None
        for s in pe.sections:
            if s.PointerToRawData <= p < s.PointerToRawData + s.SizeOfRawData:
                va = pe.OPTIONAL_HEADER.ImageBase + s.VirtualAddress + (p - s.PointerToRawData)
                sec = s.Name.rstrip(b"\x00").decode()
                break
        res.append((p, va, sec if va else "?"))
        pos = p + 1
    return res

def context(va, before=48, after=8):
    md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
    code = read_va(va - before, before + 16)
    out = []
    for i in md.disasm(code, va - before):
        mark = ">>" if i.address == va else "  "
        out.append(f"{mark}{i.address:08x}  {i.mnemonic} {i.op_str}")
    return out

def memdisp(disp, limit=200):
    """扫全 .text：任何操作数里带 [reg+disp] 的指令"""
    start, size = text_range()
    code = read_va(start, size)
    md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
    res = []
    for i in md.disasm(code, start):
        for o in i.operands:
            if o.type == CS_OP_MEM and o.mem.disp == disp and not o.mem.index:
                res.append((i.address, f"{i.mnemonic} {i.op_str}"))
                break
    return res

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "dis":
        a = int(sys.argv[2], 16); b = int(sys.argv[3], 16)
        print("\n".join(disasm(a, b)))
    elif cmd == "calls":
        t = int(sys.argv[2], 16)
        h = calls_to(t)
        print(f"call {t:#x} → {len(h)} 处")
        for va, kind in h: print(f"  {va:#010x}")
    elif cmd == "callsind":
        d = int(sys.argv[2], 16) if len(sys.argv) > 2 else None
        r = call_indirect(d)
        print(f"call [reg+{d:#x}] → {len(r)} 处")
        for va, reg, disp, txt in r: print(f"  {va:#010x} {txt}")
    elif cmd == "imm":
        v = int(sys.argv[2], 16)
        r = find_imm32(v)
        print(f"imm32 {v:#x} → {len(r)} 处")
        for p, va, sec in r: print(f"  file+{p:#x} VA {va if va is None else hex(va)} {sec}")
    elif cmd == "str":
        print(cstr(int(sys.argv[2], 16)))
    elif cmd == "memdisp":
        d = int(sys.argv[2], 16)
        r = memdisp(d)
        print(f"[reg+{d:#x}] 指令 {len(r)} 处")
        for va, txt in r: print(f"  {va:#010x}  {txt}")
    elif cmd == "ctx":
        print("\n".join(context(int(sys.argv[2], 16))))
    else:
        print(__doc__)
