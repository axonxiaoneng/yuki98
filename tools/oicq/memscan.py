#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""宿主侧读 86Box 进程内存，用来把客户机里 OICQ 客户端的"待决结点"抠出来。

86Box 把客户机物理内存（128 MB）整块放在自己进程地址空间里，
所以从宿主 Windows 侧 ReadProcessMemory 就能看到客户机的全部 RAM。

用法（Windows 侧 python，或用 WSL 直接调 E:\\python\\python.exe）：
  memscan.py pid <pid>
  memscan.py find <hex-pattern>            # 搜一段字节，打印命中地址与前后上下文
  memscan.py near <hex-pattern> <window>   # 命中处 ±window 内搜 8 字节 {dword,word} 结点
  memscan.py dump <addr> <len>             # 直接 dump 一段（客户机物理地址 = 偏移）
"""
import ctypes
import ctypes.wintypes as wt
import sys

k32 = ctypes.WinDLL("kernel32", use_last_error=True)
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
PAGE_NOACCESS = 0x01
PAGE_GUARD = 0x100


class MBI(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_void_p),
                ("AllocationBase", ctypes.c_void_p),
                ("AllocationProtect", wt.DWORD),
                ("RegionSize", ctypes.c_size_t),
                ("State", wt.DWORD),
                ("Protect", wt.DWORD),
                ("Type", wt.DWORD)]


def open_proc(pid):
    h = k32.OpenProcess(PROCESS_QUERY_INFORMATION | PROCESS_VM_READ, False, pid)
    if not h:
        raise OSError("OpenProcess 失败 err=%d（试试管理员）" % ctypes.get_last_error())
    return h


def regions(h):
    mbi = MBI()
    addr = 0
    out = []
    while k32.VirtualQueryEx(h, ctypes.c_void_p(addr), ctypes.byref(mbi), ctypes.sizeof(mbi)):
        base = mbi.BaseAddress or 0
        size = mbi.RegionSize or 0
        if size == 0:
            break
        if (mbi.State == MEM_COMMIT and not (mbi.Protect & (PAGE_NOACCESS | PAGE_GUARD))):
            out.append((base, size))
        addr = base + size
    return out


def read(h, addr, size):
    buf = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t(0)
    if k32.ReadProcessMemory(h, ctypes.c_void_p(addr), buf, size, ctypes.byref(got)):
        return buf.raw[:got.value]
    return None


def hexb(b):
    return " ".join("%02x" % x for x in b)


def asciib(b):
    return "".join(chr(x) if 32 <= x < 127 else "." for x in b)


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    pid = int(sys.argv[1])
    h = open_proc(pid)
    regs = regions(h)
    total = sum(s for _, s in regs)
    print("PID %d：可读区 %d 块，共 %.1f MB" % (pid, len(regs), total / 1048576.0), file=sys.stderr)

    sub = sys.argv[2]
    if sub == "find" or sub == "near":
        pat = bytes.fromhex(sys.argv[3].replace(" ", ""))
        win = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0x200
        hits = []
        for base, size in regs:
            data = read(h, base, size)
            if not data:
                continue
            off = 0
            while True:
                i = data.find(pat, off)
                if i < 0:
                    break
                hits.append(base + i)
                off = i + 1
        print("命中 %d 处：" % len(hits))
        for a in hits:
            print("  ---- 命中 @ 0x%08x" % a)
            d = read(h, max(0, a - win), win * 2)
            if not d:
                print("     (读不到上下文)")
                continue
            # 打印上下文：16 字节一行
            start = (a - win) if a >= win else 0
            for k in range(0, len(d), 16):
                chunk = d[k:k + 16]
                marker = " <<<" if start + k <= a < start + k + 16 else ""
                print("    0x%08x  %-47s  %s%s" % (start + k, hexb(chunk), asciib(chunk), marker))
            if sub == "near":
                # 在窗口内找 {dword, word, pad} 结构：word4 == 该处出现的任意 2 字节？此处列出所有 8 字节对齐块
                print("    -- 该窗口内 8 字节块（可能是 {dword0, word4, pad} 结点）：")
                for k in range(0, len(d) - 8, 4):
                    dw = int.from_bytes(d[k:k + 4], "little")
                    w4 = int.from_bytes(d[k + 4:k + 6], "little")
                    if 0 < w4 < 0x10000 and 0 < dw <= 0x00ffffff:
                        print("      0x%08x  dword0=%-12d (0x%08x)  word4=%d (0x%04x)"
                              % (start + k, dw, dw, w4, w4))
    elif sub == "save":
        # 把客户机 RAM（最大区，或指定地址）整块存文件，供差分
        out = sys.argv[3]
        if len(sys.argv) > 5:
            base = int(sys.argv[4], 0)
            size = int(sys.argv[5], 0)
        else:
            base, size = max(regs, key=lambda t: t[1])
        print("dump 0x%x size=%.1f MB -> %s" % (base, size / 1048576.0, out), file=sys.stderr)
        step = 8 * 1024 * 1024
        with open(out, "wb") as fh:
            off = 0
            while off < size:
                n = min(step, size - off)
                d = read(h, base + off, n)
                fh.write(d if d else b"\x00" * n)
                off += n
        print("ok", base, size)
    elif sub == "slots":
        # 定点读"登记表对象"的 17 个槽（只打印非 -1 的活槽），用于亚秒级轮询
        obj = int(sys.argv[3], 0)
        names = {0xdc: "0x04", 0xe0: "0x06", 0xe4: "0x0a", 0xe8: "0x0c", 0xec: "0x05",
                 0xf0: "0x13", 0xf4: "0x03", 0xf8: "0x09", 0xfc: "0x0b", 0x100: "0x02",
                 0x104: "0x14", 0x108: "0x01", 0x10c: "0x0f", 0x110: "0x07", 0x114: "0x10",
                 0x118: "0x0d", 0x11c: "0x08/0x12?"}
        d = read(h, obj + 0xd8, 0x48)
        if d is None:
            print("读不到对象")
            return 1
        live = []
        for off in sorted(names):
            o = off - 0xd8
            if o + 4 > len(d):
                continue
            v = int.from_bytes(d[o:o + 4], "little")
            if v != 0xFFFFFFFF:
                live.append(f"+0x{off:03x}({names[off]})={v}")
        print("LIVE: " + ("; ".join(live) if live else "(none, all -1)"))
    elif sub == "regions":
        for base, size in sorted(regs, key=lambda t: -t[1])[:12]:
            print("  0x%012x  %8.1f MB" % (base, size / 1048576.0))
    elif sub == "nodes":
        # 找"待决结点表"：连续 >=3 个 8 字节块，dword0 相同、word4 递增 1
        need = int(sys.argv[3], 0) if len(sys.argv) > 3 else 3
        for base, size in sorted(regs, key=lambda t: -t[1])[:4]:
            data = read(h, base, size)
            if not data:
                continue
            best = []
            for step in (8,):
                for start in range(0, len(data) - 8 * (need + 1), 4):
                    d0 = int.from_bytes(data[start:start + 4], "little")
                    w4 = int.from_bytes(data[start + 4:start + 6], "little")
                    if w4 == 0 or d0 == 0:
                        continue
                    run = 1
                    while run < need + 8:
                        o = start + step * run
                        if o + 8 > len(data):
                            break
                        d1 = int.from_bytes(data[o:o + 4], "little")
                        w1 = int.from_bytes(data[o + 4:o + 6], "little")
                        if d1 == d0 and w1 == w4 + run:
                            run += 1
                        else:
                            break
                    if run >= need:
                        best.append((base + start, d0, w4, run))
            # 去重（同一处会被多个起点命中）
            uniq = []
            for a, d0, w4, run in best:
                if uniq and a - uniq[-1][0] < 8 * need:
                    if run > uniq[-1][3]:
                        uniq[-1] = (a, d0, w4, run)
                else:
                    uniq.append((a, d0, w4, run))
            print("  区 0x%x (%.1f MB) → %d 处候选结点表" % (base, size / 1048576.0, len(uniq)))
            for a, d0, w4, run in uniq[:20]:
                print("     @0x%012x  dword0=%-12d word4_start=%d 连续=%d  [结点大小8B]" % (a, d0, w4, run))
    elif sub == "list":
        # 在大区（客户机 RAM）里搜 2 字节 LE 值，并打印其前 4 字节（dword0 候选）
        val = int(sys.argv[3], 0)
        lo = int(sys.argv[4], 0) if len(sys.argv) > 4 else 1
        hi = int(sys.argv[5], 0) if len(sys.argv) > 5 else 0x100000
        pat = val.to_bytes(2, "little")
        big = max(regs, key=lambda t: t[1])
        print("# 最大区：0x%x 大小 %.1f MB" % (big[0], big[1] / 1048576.0))
        data = read(h, big[0], big[1])
        if not data:
            print("读不到大区")
            return 1
        seen = {}
        off = 0
        while True:
            i = data.find(pat, off)
            if i < 0:
                break
            if i >= 4:
                dw = int.from_bytes(data[i - 4:i], "little")
                if lo <= dw <= hi:
                    seen.setdefault(dw, []).append(big[0] + i - 4)
            off = i + 1
        print("dword0 候选 %d 个（去重后）：" % len(seen))
        for dw in sorted(seen)[:80]:
            print("  dword0=%-10d (0x%08x)  出现 %d 次  例 @0x%08x"
                  % (dw, dw, len(seen[dw]), seen[dw][0]))
    elif sub == "dump":
        addr = int(sys.argv[3], 0)
        ln = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0x100
        d = read(h, addr, ln) or b""
        for k in range(0, len(d), 16):
            print("0x%08x  %-47s  %s" % (addr + k, hexb(d[k:k + 16]), asciib(d[k:k + 16])))
    else:
        print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
