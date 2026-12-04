#!/usr/bin/env python3
"""扫描 / 修复站点 HTML 里的「非法 GBK 字节」。

背景（2026-10-06 由 DeepSeek·大肥鱼 定位并修复，详见 docs/PROJECT.md 第十一节）：
歌词源文件 `.lrc` 是 UTF-8，其中的 U+00A0（不换行空格，被当词间分隔符）、U+FEFF（BOM）、
U+00F1（`ñ`）在 GBK 里编不出来，转码生成 GBK 页面时被写成了「前导字节 + ASCII 数字」形状的垃圾。

**必须按 GBK 结构逐字符走**：合法字符（前导 0x81-0xFE + 尾字节 0x40-0x7E / 0x80-0xFE）成对搬运，
只有当前导字节落在**字符边界**时才判定为垃圾。
逐字节匹配会把**上一个合法汉字的尾字节**（同样落在 0x81-0xFE）连同后面的数字一起吃掉。

用法：
    python3 tools/site/fix_gbk_invalid_bytes.py            # 只扫描报告
    python3 tools/site/fix_gbk_invalid_bytes.py --fix      # 扫描并修复（每页先留 .bak-gbkfix-<日期>）

安全闸：修复后要求 ① 非法字节数为 0 ② decode('gbk').encode('gbk') 与原字节完全一致，否则不写入。
注意 ② 只证明「合法」，证明不了「内容没被吃掉」—— 修完请人工看一眼歌词页。
"""
import os
import sys
import io
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SITE = os.path.join(ROOT, "site")

LEAD = lambda c: 0x81 <= c <= 0xFE
TRAIL = lambda c: (0x40 <= c <= 0x7E) or (0x80 <= c <= 0xFE)
DIGIT = lambda c: 0x30 <= c <= 0x39


def invalid_count(b):
    n, i = 0, 0
    while i < len(b):
        c = b[i]
        if c < 0x80:
            i += 1
            continue
        if LEAD(c) and i + 1 < len(b) and TRAIL(b[i + 1]):
            i += 2
            continue
        n += 1
        i += 1
    return n


def fix_struct(b):
    """返回 (修好的字节, 统计字典)。结构化走法：合法字符整对搬运。"""
    res = bytearray()
    i = 0
    stat = {"bom": 0, "n": 0, "space": 0, "dropped": 0}
    while i < len(b):
        c = b[i]
        if c < 0x80:
            res.append(c)
            i += 1
            continue
        if LEAD(c) and i + 1 < len(b) and TRAIL(b[i + 1]):
            res += b[i:i + 2]
            i += 2
            continue
        if b[i:i + 4] == b"\x84\x31\x95\x33":      # UTF-8 BOM 残渣 -> 删
            i += 4
            stat["bom"] += 1
            continue
        if b[i:i + 4] == b"\x81\x30\x8A\x39":      # ñ -> n
            res += b"n"
            i += 4
            stat["n"] += 1
            continue
        if LEAD(c) and i + 1 < len(b) and DIGIT(b[i + 1]):
            pairs = 0
            while i + 1 < len(b) and LEAD(b[i]) and DIGIT(b[i + 1]):
                pairs += 1
                i += 2
            sp = (pairs + 1) // 2                   # 4 字节 = 1 个 U+00A0 = 1 个空格
            res += b" " * sp
            stat["space"] += sp
            continue
        i += 1                                      # 其它形态：丢弃单字节
        stat["dropped"] += 1
    return bytes(res), stat


def main():
    do_fix = "--fix" in sys.argv
    stamp = time.strftime("%Y%m%d")
    total = bad = fixed = 0
    for root, _dirs, files in os.walk(SITE):
        for f in files:
            if not f.lower().endswith(".html") or ".bak" in f:
                continue
            p = os.path.join(root, f)
            b = open(p, "rb").read()
            total += 1
            n = invalid_count(b)
            if not n:
                continue
            bad += 1
            rel = os.path.relpath(p, SITE)
            if not do_fix:
                print("  %4d 处非法字节  %s" % (n, rel))
                continue
            nb, stat = fix_struct(b)
            try:
                ok = (nb.decode("gbk").encode("gbk") == nb)
            except Exception:
                ok = False
            if invalid_count(nb) == 0 and ok:
                io.open(p + ".bak-gbkfix-" + stamp, "wb").write(b)
                io.open(p, "wb").write(nb)
                fixed += 1
                print("  已修 %s  (%d -> 0 处；BOM=%d n=%d 空格=%d 丢弃=%d)"
                      % (rel, n, stat["bom"], stat["n"], stat["space"], stat["dropped"]))
            else:
                print("  未写入 %s（安全闸未通过：残留 %d 处 / 往返 %s）" % (rel, invalid_count(nb), ok))
    print("站点 HTML 共 %d 页；有非法字节 %d 页；%s %d 页"
          % (total, bad, "已修" if do_fix else "待修", fixed))


if __name__ == "__main__":
    main()
