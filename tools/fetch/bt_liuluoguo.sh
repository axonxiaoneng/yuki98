#!/bin/bash
# 一次挂上刘罗锅 1~10 集磁力（用完整 tracker 列表 + 显式 DHT 引导节点）
TRK="$(tr '\n' ',' < /tmp/trk.txt | sed 's/,,*/,/g; s/,$//')"
DIR=/mnt/d/win9x/yuki98/tools/_bt3
mkdir -p "$DIR"
cd "$DIR" || exit 1

MAGS=(
"magnet:?xt=urn:btih:3396c040a1771925af5fb6623007db3bdc9d8f2c&dn=liuluoguo-ep01.mp4"
"magnet:?xt=urn:btih:587c202b4ea7dd0b7ca735f50ec134a847940a52&dn=liuluoguo-ep02.mp4"
"magnet:?xt=urn:btih:f168ca90adda621be7c8340e3736e0e659a326ee&dn=liuluoguo-ep03.mp4"
"magnet:?xt=urn:btih:5061906ebcbbba61726547a4316e9a9b56dd613c&dn=liuluoguo-ep04.mp4"
"magnet:?xt=urn:btih:557ad75a794335df52f7d1b195cc58d088a607b1&dn=liuluoguo-ep05.mp4"
"magnet:?xt=urn:btih:abc49c7b5e8927c183826257a1cb6fe9f597868a&dn=liuluoguo-ep06.mp4"
"magnet:?xt=urn:btih:094711a97c93efa6a99dc3c13c32a46d4da91067&dn=liuluoguo-ep07.mp4"
"magnet:?xt=urn:btih:2f302663a9dca7a155584612fd6c0b97bf78e834&dn=liuluoguo-ep08.mp4"
"magnet:?xt=urn:btih:0035cc582debcc3d463d75d59ff72e5313f61c30&dn=liuluoguo-ep09.mp4"
"magnet:?xt=urn:btih:db4a4a0e794e73d63e3185e4ca28227836213129&dn=liuluoguo-ep10.mp4"
)

aria2c \
  --enable-dht=true --dht-entry-point=router.bittorrent.com:6881 \
  --dht-entry-point=router.utorrent.com:6881 --dht-entry-point=dht.transmissionbt.com:6881 \
  --dht-listen-port=7500-7599 --listen-port=7600-7699 \
  --bt-enable-lpd=true --enable-peer-exchange=true --bt-max-peers=0 \
  --bt-tracker="$TRK" --bt-tracker-connect-timeout=15 --bt-tracker-timeout=15 \
  --bt-stop-timeout=1200 --seed-time=0 --seed-ratio=0 \
  --file-allocation=none --console-log-level=notice --summary-interval=30 \
  --dir="$DIR" \
  "${MAGS[@]}"
