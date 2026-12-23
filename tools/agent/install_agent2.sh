#!/bin/bash
# 把可用的批处理代理装进 Win98 镜像（GO.BAT 会被 WIN.INI 的 run= 在开机时调用）
set -e
W=/home/aquarius/win98work
IMG=/mnt/d/win9x/win98/Win98SE/Win98SE.vhd
SRC="$(cd -- "$(dirname -- "$0")" && pwd)"
MNT=/mnt/win98

echo "=== 0) 确认虚拟机关闭 ==="
if /mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe -NoProfile -Command \
   "$v = Get-Process -Name '86Box' -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like 'Win98SE*' }; if ($v) {'RUN'} else {'STOP'}" 2>/dev/null | grep -q RUN; then
  echo "  ✗ 虚拟机还在运行"; exit 1
fi
echo "  ✓ 已关闭"

echo "=== 1) 复制原盘 + 转裸镜像 ==="
mkdir -p "$W" "$MNT"
cp -f "$IMG" "$W/src2.vhd"
qemu-img convert -f vpc -O raw "$W/src2.vhd" "$W/win98b.raw"
echo "  raw 已生成"

echo "=== 2) 挂载 ==="
mount -o loop,rw,offset=32256 "$W/win98b.raw" "$MNT"
echo "  已挂载"

echo "=== 3) 写入代理文件（CRLF）==="
mkdir -p "$MNT/AGENT"
for f in AGENT.BAT GET.FTP PUT.FTP HIDE.VBS GO.BAT YUKI.VBS YUKI2.VBS VBS.REG; do
  sed 's/\r*$/\r/' "$SRC/$f" > "$MNT/AGENT/$f"
  printf "  %-12s %4d 字节\n" "$f" "$(stat -c %s "$MNT/AGENT/$f")"
done

echo "=== 4) 语法自检（关键文件内容）==="
echo "  --- GO.BAT ---";  tr -d '\r' < "$MNT/AGENT/GO.BAT"  | sed 's/^/    /'
echo "  --- HIDE.VBS ---"; tr -d '\r' < "$MNT/AGENT/HIDE.VBS" | sed 's/^/    /'
echo "  --- AGENT.BAT 前 4 行 ---"; tr -d '\r' < "$MNT/AGENT/AGENT.BAT" | head -4 | sed 's/^/    /'

echo "=== 5) 确认 WIN.INI 的 run= 指向 GO.BAT ==="
grep -aiE '^run=' "$MNT/WINDOWS/WIN.INI" | tr -d '\r' | sed 's/^/    /'

sync
umount "$MNT"

echo "=== 6) 转回 VHD + 换盘 ==="
cd "$W"
qemu-img convert -f raw -O vpc win98b.raw win98b_new.vhd
cp -f win98b_new.vhd "$IMG"
ls -la "$IMG" | awk '{printf "  磁盘已就位: %.2f GB\n",$5/1073741824}'
echo "=== 完成，可以开机了 ==="
