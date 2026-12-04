#!/bin/bash
# 修 run= 行 + 转回 VHD + 换回磁盘
set -e
W=/home/aquarius/win98work
IMG=/mnt/d/win9x/win98/Win98SE/Win98SE.vhd
MNT=/mnt/win98

echo "=== 1) 重新挂载，修正 WIN.INI 的 run= 行 ==="
mount -o loop,rw,offset=32256 "$W/win98.raw" "$MNT"
python3 - "$MNT/WINDOWS/WIN.INI" <<'PY'
import sys, re
p = sys.argv[1]
txt = open(p, "rb").read().decode("latin-1")
txt2 = re.sub(r"(?im)^run\s*=.*$", lambda m: r"run=c:\AGENT\GO.BAT", txt, count=1)
open(p, "wb").write(txt2.encode("latin-1"))
print("  修正后:", re.search(r"(?im)^run\s*=.*$", txt2).group(0))
PY
echo "=== 2) 复查代理文件 ==="
ls -la "$MNT/AGENT/" | tail -3 | awk '{printf "  %s %s\n",$5,$NF}'
head -c 60 "$MNT/AGENT/YUKI.VBS" | tr -d '\r' | sed 's/^/  vbs头: /'; echo
sync
umount "$MNT"

echo "=== 3) 裸镜像 -> VHD ==="
cd "$W"
qemu-img convert -f raw -O vpc win98.raw win98_new.vhd 2>&1 | tail -2 || echo "  (vpc 写失败，稍后改用追加 footer 的方式)"
ls -la win98_new.vhd 2>/dev/null | awk '{printf "  新 VHD: %.2f GB\n",$5/1073741824}'
python3 - <<'PY'
import struct
try:
    d = open("/home/aquarius/win98work/win98_new.vhd","rb"); d.seek(-512,2); f=d.read(512)
    print("  footer 魔数:", f[:8], "类型:", struct.unpack(">I", f[60:64])[0], "(2=固定 3=动态)")
    print("  虚拟容量: %.2f GB" % (struct.unpack(">Q", f[48:56])[0]/1073741824))
except Exception as e:
    print("  ✗", e)
PY

echo "=== 4) 备份原盘 + 换上去 ==="
cp -n "$IMG" "$IMG.orig" && echo "  已备份原盘: Win98SE.vhd.orig"
ls -la "$IMG.orig" | awk '{printf "    %.2f GB\n",$5/1073741824}'
cp -f "$W/win98_new.vhd" "$IMG"
ls -la "$IMG" | awk '{printf "  现在磁盘: %.2f GB\n",$5/1073741824}'
echo "=== 完成 ==="
