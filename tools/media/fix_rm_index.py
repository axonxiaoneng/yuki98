#!/usr/bin/env python3
"""给 ffmpeg 生成的 .rm 补上 RealMedia 索引（INDX）→ 让 RealPlayer 能"边下边播"、能拖进度条。

为什么需要（实测）：
  * 年代真件（RealProducer 出的 .rm）尾部有 INDX：播放器先读文件尾的索引，拿到每个 seek 点的
    （时间戳, 文件偏移, 包号），于是能边下边播。我们的是 ffmpeg 生成的 —— PROP.index_offset=0、
    完全没有 INDX → RealPlayer 只能把整片先灌进自己的缓存再放，所以只有小文件"秒开"。
  * INDX 结构（multimedia.cx 规范 + 真件字节逐字段实测一致）：
      INDX: id(4) size(4) ver(2) entries(4) stream(2) next_indx_offset(4) + entries[]
      entry(14): entry_ver(2)=0, timestamp_ms(4), file_offset(4), packet_number(4)
      真件：每个流一份 INDX，用 next_indx_offset 串起来；PROP.index_offset 指第一份；
            DATA 的声明长度只到第一份 INDX 为止。
  * ffmpeg 的 .rm 包结构（12 字节包头，实测校准）：
      ver(2) size(2) stream(2) ts_ms(4) ?(1) flags(1)   ← 关键帧 = 末字节 bit 0x02
      DATA 载荷前 8 字节 = 包总数(4) + 0(4)

用法：
  python3 fix_rm_index.py probe  <file.rm>          # 只解析打印
  python3 fix_rm_index.py apply  <file.rm> [...]    # 原地补索引（先存 .noindex 备份）
  python3 fix_rm_index.py revert <file.rm>          # 从 .noindex 备份还原
"""
import os
import re
import struct
import sys

KF_FLAG = 0x02          # 包头末字节的关键帧标志（对 ffmpeg 写的 v1 包实测校准过）
AUDIO_INDEX_MS = 2200   # 音频流每 ~2.2 秒一个 seek 点（与真件一致）


def parse(d):
    """解析块表 + PROP + 各流。"""
    o, chunks, prop, data, streams = 0, [], None, None, {}
    while o + 10 <= len(d):
        tag = bytes(d[o:o + 4])
        size = struct.unpack(">I", d[o + 4:o + 8])[0]
        if any(c < 32 or c > 126 for c in tag) or size < 10:
            break
        chunks.append((tag.decode("ascii", "replace"), o, size))
        p = o + 10
        if tag == b"PROP":
            prop = o
            f = struct.unpack(">IIIIIIIIIHH", bytes(d[p:p + 40]))
            info = dict(maxbr=f[0], avgbr=f[1], maxpkt=f[2], avgpkt=f[3], pkts=f[4],
                        duration=f[5], preroll=f[6], index_offset=f[7], data_offset=f[8],
                        nstreams=f[9], flags=f[10])
        elif tag == b"MDPR":
            # 找到 payload 里的 mime 串（xxx/x-pn-yyy），流号用「名字串前 1 字节的长度」定位不可靠，
            # 改成靠包本身判断（见 build 里的 vid 检测），这里只记录 mime 供打印。
            pay = bytes(d[p:p + size - 10])
            m = re.search(rb"(audio|video)/x-pn[-\w]*", pay)
            if m:
                streams.setdefault("mimes", []).append(m.group(0).decode("ascii", "replace"))
        elif tag == b"DATA":
            data = o
            break
        o += size
    return dict(chunks=chunks, prop=prop, data=data, streams=streams, **info)


def walk(d, info):
    """逐包走 DATA 区，返回 [(offset, stream, ts_ms, flags)] 和走到的结束位置。
    边界 = PROP.index_offset（有索引时）或文件尾；不要用 len(d)+8 —— ffmpeg 的
    DATA 声明长度比真实数据多 10 字节，那样会把尾部垃圾读成一个假包。"""
    end = info["index_offset"] or len(d)
    o = info["data_offset"] + 10 + 8
    out = []
    while o + 12 <= end:
        ver, size, stream = struct.unpack(">HHH", bytes(d[o:o + 6]))
        ts, = struct.unpack(">I", bytes(d[o + 6:o + 10]))
        if size < 12 or o + size > end:
            break
        out.append((o, stream, ts, d[o + 11]))
        o += size
    return out, o


def build(path):
    d = bytearray(open(path, "rb").read())
    info = parse(d)
    pk, body_end = walk(d, info)
    sns = sorted(set(p[1] for p in pk))
    kf_sns = [sn for sn in sns if any(p[1] == sn and p[3] & KF_FLAG for p in pk)]
    vid = kf_sns[0] if kf_sns else min(sns, key=lambda s: sum(1 for p in pk if p[1] == s))
    chunks = []
    for sn in sns:
        if sn == vid:
            picks, k = [], 0
            for p in pk:
                if p[1] != sn:
                    continue
                if p[3] & KF_FLAG:
                    picks.append((k, p))
                k += 1
        else:
            picks, last, k = [], -10 ** 9, 0
            for p in pk:
                if p[1] != sn:
                    continue
                if p[2] - last >= AUDIO_INDEX_MS:
                    picks.append((k, p))
                    last = p[2]
                k += 1
        body = b"".join(struct.pack(">HIII", 0, p[2], p[0], k) for k, p in picks)
        chunks.append((sn, len(picks), 20 + len(body), body))
    new = bytearray(d[:body_end])
    first_off = len(new)
    for i, (sn, cnt, size, body) in enumerate(chunks):
        nxt = first_off + sum(c[2] for c in chunks[:i + 1]) if i + 1 < len(chunks) else 0
        new += struct.pack(">4sIHIHI", b"INDX", size, 0, cnt, sn, nxt) + body
    struct.pack_into(">I", new, info["data"] + 4, first_off - info["data_offset"])
    struct.pack_into(">I", new, info["prop"] + 10 + 28, first_off)
    return dict(info=info, pk=pk, chunks=chunks, new=bytes(new), first_off=first_off,
                body_end=body_end, vid=vid)


def cmd_probe(path):
    d = open(path, "rb").read()
    info = parse(d)
    pk, end = walk(d, info)
    print("=" * 72)
    print(os.path.basename(path), " {:,} 字节".format(len(d)))
    print("  块:", info["chunks"])
    print("  MDPR 里的 mime:", info["streams"].get("mimes"))
    print("  PROP: data_offset=%d index_offset=%d duration=%dms preroll=%d flags=0x%x"
          % (info["data_offset"], info["index_offset"], info["duration"], info["preroll"], info["flags"]))
    print("  包: %d 个（PROP 声明 %d），数据区走完 @%d" % (len(pk), info["pkts"], end))
    for sn in sorted(set(p[1] for p in pk)):
        n = sum(1 for p in pk if p[1] == sn)
        kf = sum(1 for p in pk if p[1] == sn and p[3] & KF_FLAG)
        print("    流%d: 包 %-6d 关键帧 %d%s" % (sn, n, kf, "   ← 视频" if kf else ""))
    if info["index_offset"]:
        off = info["index_offset"]
        while off:
            size = struct.unpack(">I", d[off + 4:off + 8])[0]
            cnt = struct.unpack(">I", d[off + 10:off + 14])[0]
            sn = struct.unpack(">H", d[off + 14:off + 16])[0]
            nxt = struct.unpack(">I", d[off + 16:off + 20])[0]
            print("    INDX @%d 流%d 条目%d 声明size=%d next=%d" % (off, sn, cnt, size, nxt))
            off = nxt


def cmd_apply(path, dry=False):
    r = build(path)
    info = r["info"]
    if info["index_offset"]:
        print("  跳过（已有索引 index_offset=%d）: %s" % (info["index_offset"], path))
        return
    out = os.path.join("/tmp", "idx_tmp.rm")
    open(out, "wb").write(r["new"])
    print("  %s: %d → %d 字节（+%d）  INDX: %s  第一份 @%d"
          % (os.path.basename(path), os.path.getsize(path), len(r["new"]),
             len(r["new"]) - os.path.getsize(path),
             [(c[0], c[1], c[2]) for c in r["chunks"]], r["first_off"]))
    if dry:
        return
    bak = path + ".noindex"
    if not os.path.exists(bak):
        os.replace(path, bak)          # 原文件留作备份（可 revert）
    else:
        os.remove(path)
    os.replace(out, path)


def cmd_revert(path):
    bak = path + ".noindex"
    if not os.path.exists(bak):
        print("  没有备份:", bak)
        return
    os.replace(bak, path)
    print("  已还原:", path)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "probe"
    args = sys.argv[2:]
    if cmd == "probe":
        for a in args:
            cmd_probe(a)
    elif cmd == "apply":
        for a in args:
            cmd_apply(a)
    elif cmd == "dry":
        for a in args:
            cmd_apply(a, dry=True)
    elif cmd == "revert":
        for a in args:
            cmd_revert(a)
    else:
        print(__doc__)
