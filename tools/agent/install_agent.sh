#!/bin/bash
# 把 Yuki 命令通道代理装进 Win98 硬盘镜像（需 root）
set -e
W=/home/aquarius/win98work
IMG=/mnt/d/win9x/win98/Win98SE/Win98SE.vhd
SRC="$(cd -- "$(dirname -- "$0")" && pwd)"
MNT=/mnt/win98

echo "=== 0) 确认虚拟机已关闭 ==="
if /mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -Command "if (Get-Process -Name '86Box' -ErrorAction SilentlyContinue) {'RUN'} else {'STOP'}" 2>/dev/null | grep -q RUN; then
  echo "  ✗ 虚拟机还在运行，先关机"; exit 1
fi
echo "  ✓ 已关闭"

echo "=== 1) 复制 + 转裸镜像（这次是干净快照）==="
mkdir -p "$W" "$MNT"
cp -f "$IMG" "$W/src.vhd"
qemu-img convert -f vpc -O raw "$W/src.vhd" "$W/win98.raw"
ls -la "$W/win98.raw" | awk '{printf "  raw %.3f GB\n",$5/1073741824}'

echo "=== 2) 挂载 ==="
mount -o loop,rw,offset=32256 "$W/win98.raw" "$MNT"
df -h "$MNT" | tail -1 | sed 's/^/  /'

echo "=== 3) 写代理文件（CRLF 行尾）==="
mkdir -p "$MNT/AGENT"
for f in YUKI.VBS GO.BAT; do
  sed 's/\r*$/\r/' "$SRC/$f" > "$MNT/AGENT/$f"
  ls -la "$MNT/AGENT/$f" | awk '{printf "  %s  %d 字节\n",$NF,$5}'
done

echo "=== 4) WIN.INI 现状（[windows] 段）==="
INI="$MNT/WINDOWS/WIN.INI"
cp -n "$INI" "$W/WIN.INI.bak"
awk '/^\[windows\]/{f=1} f&&/^\[/{if(!/^\[windows\]/)f=0} f' "$INI" | head -12 | tr -d '\r' | sed 's/^/  /'
echo "  --- 现有的 load/run 行 ---"
grep -aiE '^(load|run)=' "$INI" | tr -d '\r' | sed 's/^/  /' || echo "  (无)"

echo "=== 5) 写入自启（run=）==="
python3 - "$INI" <<'PY'
import sys, re
p = sys.argv[1]
raw = open(p, "rb").read()
txt = raw.decode("latin-1")
if re.search(r"(?im)^run\s*=", txt):
    print("  已存在 run= → 追加到其后（用逗号分隔）")
    txt = re.sub(r"(?im)^(run\s*=)(.*)$", lambda m: m.group(1) + m.group(2).rstrip() + ",c:\\AGENT\\GO.BAT", txt, count=1)
else:
    # 在 [windows] 段末尾插入
    m = re.search(r"(?is)(\[windows\][^\[]*)", txt)
    if not m:
        print("  ✗ 找不到 [windows] 段"); sys.exit(1)
    seg = m.group(1)
    new_seg = seg.rstrip("\r\n") + "\r\nrun=C:\\AGENT\\GO.BAT\r\n"
    txt = txt[:m.start(1)] + new_seg + txt[m.end(1):]
    print("  已插入 run=C:\\AGENT\\GO.BAT")
open(p, "wb").write(txt.encode("latin-1"))
PY
echo "  --- 写入后 ---"
grep -aiE '^(load|run)=' "$INI" | tr -d '\r' | sed 's/^/  /'
grep -a -A2 '^\[windows\]' "$INI" | tr -d '\r' | head -4 | sed 's/^/  /'

sync
umount "$MNT"
echo "=== 6) 完成（已卸载）==="
