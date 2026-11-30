#!/bin/sh
set -eu
cd "$(dirname "$0")"
frames=${RELAY_FRAMES:-.render}
target=${1:-"$frames/Relay-Desk-Automation.mp4"}
count=$(find "$frames" -maxdepth 1 -name '[0-9][0-9][0-9][0-9].png' | wc -l | tr -d ' ')
test "$count" -eq 1380
if [ -n "${RELAY_VIDEO_ENCODER:-}" ]; then
  encoder=$RELAY_VIDEO_ENCODER
elif [ "$(uname -s)" = Darwin ]; then
  encoder=h264_videotoolbox
else
  encoder=libx264
fi
ffmpeg -nostdin -v error -y -framerate 30 -i "$frames/%04d.png" -i audio/edition-08/mix.wav \
  -map 0:v:0 -map 1:a:0 -t 46 -c:v "$encoder" -b:v 8500k \
  -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 \
  -af volume=3dB -c:a aac -ar 48000 -b:a 256k -movflags +faststart "$target"
ffmpeg -nostdin -v error -xerror -i "$target" -f null -
