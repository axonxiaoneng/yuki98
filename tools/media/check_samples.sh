#!/bin/bash
# 校验 media/real 下的样片与旧 .rm 的音频情况
P=/home/aquarius/.hermes/tools/ffmpeg-9.0.1-linux-x64/bin
D=/mnt/d/win9x/yuki98/media/real
cd "$D" || exit 1

echo "=== 新样片 ==="
for f in sample_yuki.mpg sample_yuki.avi sample_yuki.wav; do
  if [ -f "$f" ]; then
    echo "--- $f ($(stat -c%s "$f") B) ---"
    "$P/ffprobe" -hide_banner -i "$f" 2>&1 | grep -E "Duration|Stream"
    echo -n "    音量: "
    "$P/ffmpeg" -hide_banner -i "$f" -af astats=metadata=1 -f null - 2>&1 \
      | grep -E "^\[Parsed_astats.*(RMS level dB|Peak level dB)" | tr '\n' ' '
    echo
  else
    echo "--- $f 不存在"
  fi
done

echo
echo "=== 旧 .rm 的音频包时间戳 ==="
for f in test30s.rm movies/movie_trumanshow_1998_cn.rm; do
  echo "--- $f"
  "$P/ffprobe" -v error -select_streams a -show_entries packet=pts_time,duration_time -of csv=p=0 "$f" 2>&1 | head -4
  echo "    (前 4 个音频包；全 0 = 时间戳坏的)"
done
