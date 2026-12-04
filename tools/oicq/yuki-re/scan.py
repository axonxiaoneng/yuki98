#!/usr/bin/env python3
"""稳健反汇编扫描（重同步走法）：用于 oicq.exe 静态分析（Yuki 侧，独立于大肥鱼的工具链）
原则：从 .text 起点逐条反汇编；遇无效字节则跳过 1 字节重试；只接受能解出合法指令的字节做基准。
"""
import sys, struct, json, os
import pefile
from capstone import *

EXE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "oicq.exe")
IB = 0x400000
pe = pefile.PE(EXE, fast_load=True)
DATA = open(EXE, "rb").read()


def sec_of_rva(rva):
    for s in pe.sections:
        if s.VirtualAddress <= rva < s.VirtualAddress + max(s.SizeOfRawData, s.Misc_VirtualSize):
            return s
    return None


def va2off(va):
    s = sec_of_rva(va - IB)
    return None if s is None else s.PointerToRawData + (va - IB - s.VirtualAddress)


def text():
    s = sec_of_rva(0x1000)
    return IB + s.VirtualAddress, s.SizeOfRawData


def walk(lo=None, hi=None, md=None):
    """重同步线性扫描：yield capstone insn。"""
    if md is None:
        md = Cs(CS_ARCH_X86, CS_MODE_32)
        md.detail = True
    start, size = text()
    code = DATA[va2off(start): va2off(start) + size]
    i = 0
    while i < len(code) - 15:
        got = list(md.disasm(code[i:i + 15], start + i))
        if not got:
            i += 1
            continue
        ins = got[0]
        if lo is None or lo <= ins.address <= hi:
            yield ins
        i += ins.size


def cstr(va, n=100):
    o = va2off(va)
    b = DATA[o:o + n].split(b"\x00")[0]
    return b.decode("gbk", "replace")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "memdisp":
        want = {int(x, 16) for x in sys.argv[2:]}
        n = 0
        for i in walk():
            for o in i.operands:
                if o.type == CS_OP_MEM and o.mem.disp in want:
                    print(f"{i.address:#010x}  {i.mnemonic} {i.op_str}")
                    n += 1
                    break
        print(f"--- {n} 处")
    elif cmd == "fncode":
        s = sec_of_rva(0x1000)
        pat = bytes.fromhex(sys.argv[2])
        n = 0
        for i in walk():
            if i.bytes[:len(pat)] == pat:
                print(f"{i.address:#010x}  {i.mnemonic} {i.op_str}")
                n += 1
        print(f"--- {n} 处")
