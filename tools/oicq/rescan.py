#!/usr/bin/env python3
"""健壮的线性反汇编扫描器（遇到坏字节跳 1 字节，不中断）。

用法:
  python3 rescan.py iat wsock32              # 列出引用某 DLL 各导入函数的指令
  python3 rescan.py callers 0x41525b         # 谁 call 这个地址
  python3 rescan.py dis 0x415230 0x415330    # 反汇编区间（intel 风格 pr int）
  python3 rescan.py strings-at 0x415240 0x415260   # 区间内每条指令引用的 imm 是否落在 .data 字符串
"""
import sys
import capstone
import pefile

EXE = "/mnt/d/win9x/yuki98/tools/oicq/host-unpacked/Oicq/oicq.exe"
MD = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
MD.detail = True


def load(path=EXE):
    pe = pefile.PE(path)
    data = open(path, "rb").read()
    sec = {}
    for s in pe.sections:
        sec[s.Name.rstrip(b"\x00").decode()] = (0x400000 + s.VirtualAddress, s.PointerToRawData,
                                                s.SizeOfRawData, s.Misc_VirtualSize)
    return pe, data, sec


def sweep(code, base):
    off = 0
    n = len(code)
    while off < n:
        got = list(MD.disasm(code[off:off + 16], base + off))
        if not got:
            off += 1
            continue
        ins = got[0]
        yield ins
        off += ins.size


def text_range(data, sec):
    va, raw, rsz, vsz = sec[".text"]
    return data[raw:raw + rsz], va


def cmd_iat(args):
    dll = args[0].lower()
    pe, data, sec = load()
    iat = {}
    for e in pe.DIRECTORY_ENTRY_IMPORT:
        if e.dll.decode().lower().startswith(dll):
            for imp in e.imports:
                iat[imp.address] = imp.name.decode()
    code, base = text_range(data, sec)
    hits = {}
    for ins in sweep(code, base):
        if ins.mnemonic != "call":
            continue
        for a, name in iat.items():
            pat = "[0x%x]" % a
            if pat in ins.op_str:
                hits.setdefault(name, []).append(ins.address)
    for k in sorted(hits):
        v = hits[k]
        print("%-24s %3d 处: %s" % (k, len(v), " ".join("0x%x" % x for x in v[:14])))
    return hits


def cmd_callers(args):
    target = int(args[0], 0)
    pe, data, sec = load()
    code, base = text_range(data, sec)
    out = []
    for ins in sweep(code, base):
        if ins.mnemonic == "call" and ins.operands and ins.operands[0].type == capstone.x86.X86_OP_IMM \
                and ins.operands[0].imm == target:
            out.append(ins.address)
    print("0x%08x 被 call %d 次: %s" % (target, len(out), " ".join("0x%x" % x for x in out)))
    return out


def cmd_dis(args):
    start = int(args[0], 0)
    stop = int(args[1], 0)
    pe, data, sec = load()
    code, base = text_range(data, sec)
    for ins in sweep(code, base):
        if ins.address < start:
            continue
        if ins.address >= stop:
            break
        raw = code[ins.address - base:ins.address - base + ins.size]
        print("  %08x  %-24s %s %s" % (ins.address, raw.hex(), ins.mnemonic, ins.op_str))


def cmd_dataat(args):
    """打印若干 VA 处的 GBK 字符串（.data/.rdata）"""
    pe, data, sec = load()
    for a in args:
        va = int(a, 0)
        off = None
        for name, (sva, raw, rsz, vsz) in sec.items():
            if sva <= va < sva + max(rsz, vsz):
                off = raw + (va - sva)
        if off is None:
            print("0x%08x 不在节内" % va)
            continue
        end = data.find(b"\x00", off)
        s = data[off:end]
        try:
            t = s.decode("gbk")
        except Exception:
            t = s.decode("latin1")
        print("0x%08x  %s" % (va, t))


if __name__ == "__main__":
    c = sys.argv[1]
    {"iat": cmd_iat, "callers": cmd_callers, "dis": cmd_dis, "data": cmd_dataat}[c](sys.argv[2:])
