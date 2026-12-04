#!/usr/bin/env python3
"""oicq.exe 逆向工具：GBK 字符串定位 + 交叉引用（xref）查找。

用法:
  python3 re_oicq.py strings "服务器拒绝请求" "用户资料有误" ...
  python3 re_oicq.py grep 拒          # 模糊：列出所有含该 GBK 子串的串
  python3 re_oicq.py xref 0x48XXXX   # 找引用该地址的指令（push imm32 / mov reg,imm32 / 其它 imm32）
"""
import sys
import pefile
import capstone

EXE = "/mnt/d/win9x/yuki98/tools/oicq/host-unpacked/Oicq/oicq.exe"


def load(path=EXE):
    pe = pefile.PE(path, fast_load=True)
    secs = []
    for s in pe.sections:
        secs.append((s.Name.rstrip(b"\x00").decode(), s.VirtualAddress, s.PointerToRawData,
                     s.Misc_VirtualSize, s.SizeOfRawData))
    data = open(path, "rb").read()
    return pe, data, secs


def va2off(secs, va):
    for name, rva, raw, vsz, rsz in secs:
        if rva <= va - 0x400000 < rva + max(vsz, rsz):
            return raw + (va - 0x400000 - rva)
    return None


def off2va(secs, off):
    for name, rva, raw, vsz, rsz in secs:
        if raw <= off < raw + rsz:
            return 0x400000 + rva + (off - raw), name
    return None, None


def find_strings(data, secs, needle: bytes, minlen=2):
    """返回所有命中（含上下文可读串）。"""
    out = []
    start = 0
    while True:
        i = data.find(needle, start)
        if i < 0:
            break
        # 向前后扩展到可打印边界（GBK 双字节范围内）
        a = i
        while a > 0 and 0x20 <= data[a - 1] < 0x80 or (a > 1 and data[a - 2] >= 0x81 and 0x40 <= data[a - 1] <= 0xfe):
            a -= 1
            if i - a > 200:
                break
        b = i + len(needle)
        while b < len(data):
            c = data[b]
            if 0x20 <= c < 0x80:
                b += 1
            elif c >= 0x81 and b + 1 < len(data) and 0x40 <= data[b + 1] <= 0xfe:
                b += 2
            else:
                break
            if b - i > 300:
                break
        raw = data[a:b]
        va, sec = off2va(secs, a)
        out.append((i, va, sec, raw))
        start = i + 1
    return out


def dec(b):
    for enc in ("gbk", "utf-8"):
        try:
            return b.decode(enc)
        except Exception:
            continue
    return b.decode("latin1")


def cmd_strings(args):
    pe, data, secs = load()
    for a in args:
        nb = a.encode("gbk")
        hits = find_strings(data, secs, nb)
        print("### %s  →  %d 处" % (a, len(hits)))
        for off, va, sec, raw in hits:
            print("    file 0x%06x  va 0x%08x  %s  len=%d" % (off, va, sec, len(raw)))
            print("      %r" % dec(raw)[:180])
        print()


def cmd_grep(args):
    pe, data, secs = load()
    nb = args[0].encode("gbk")
    i = 0
    n = 0
    while True:
        i = data.find(nb, i)
        if i < 0:
            break
        a = i
        while a > 0 and 0x20 <= data[a - 1] < 0x80:
            a -= 1
        b = i + len(nb)
        while b < len(data) and 0x20 <= data[b] < 0x80:
            b += 1
        va, sec = off2va(secs, a)
        print("0x%06x  va=0x%08x %s  %s" % (a, va, sec, dec(data[a:b])[:160]))
        n += 1
        i += 1
    print("共 %d 处" % n)


def cmd_xref(args):
    target = int(args[0], 0)
    pe, data, secs = load()
    text = None
    for name, rva, raw, vsz, rsz in secs:
        if name == ".text":
            text = (raw, rsz, 0x400000 + rva)
    raw, rsz, base = text
    code = data[raw:raw + rsz]
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_32)
    md.detail = True
    hits = []
    for ins in md.disasm(code, base):
        for op in ins.operands:
            if op.type == capstone.x86.X86_OP_IMM and op.imm == target:
                hits.append(ins)
                break
    print("引用 0x%08x 的指令 %d 条：" % (target, len(hits)))
    for ins in hits:
        print("  0x%08x: %-24s %s %s" % (ins.address, code[ins.address - base:ins.address - base + ins.size].hex(),
                                         ins.mnemonic, ins.op_str))
    return hits


def cmd_bytestr(args):
    """按十六进制字节找（找不到 GBK 串时的备选）"""
    nb = bytes.fromhex(args[0].replace(" ", ""))
    pe, data, secs = load()
    i = 0
    while True:
        i = data.find(nb, i)
        if i < 0:
            break
        va, sec = off2va(secs, i)
        print("file 0x%06x va=0x%08x %s" % (i, va, sec))
        i += 1


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    c = sys.argv[1]
    {"strings": cmd_strings, "grep": cmd_grep, "xref": cmd_xref, "hex": cmd_bytestr}[c](sys.argv[2:])
