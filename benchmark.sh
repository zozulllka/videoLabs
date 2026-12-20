#!/bin/sh
# Codec wars: encode a 20 s clip of BBB with VP8, VP9, H.265 and AV1 at the same bitrate,
# then measure encoding time, file size and VMAF.
# Usage: sh benchmark.sh [bitrate_kbps] [start_seconds]
# Progress goes to stderr, the CSV result to stdout.

BR=${1:-1000}
START=${2:-60}
DUR=20
W=1280
H=720
SRC=/videos/bbb.mp4
DIR=/tmp/wars_$$

ffmpeg -hide_banner -filters 2>/dev/null | grep -q libvmaf || {
  echo "this ffmpeg has no libvmaf filter" >&2
  exit 1
}

mkdir -p "$DIR" && cd "$DIR" || exit 1

# value of a "key=number" pair from ffmpeg -benchmark output
bench() { grep -o "$1=[0-9.]*" "$2" | tail -1 | cut -d= -f2; }

run() {
  name=$1; ext=$2; shift 2
  out="$name.$ext"

  echo "encoding $name at ${BR} kb/s..." >&2
  if ! ffmpeg -nostdin -y -benchmark -ss "$START" -i "$SRC" -t "$DUR" -an -sn -dn \
        -vf "scale=$W:$H,format=yuv420p" -b:v "${BR}k" "$@" "$out" > "$name.enc.log" 2>&1; then
    echo "$name: encoding failed, last lines of its log:" >&2
    tail -n 5 "$name.enc.log" >&2
    return
  fi
  wall=$(bench rtime "$name.enc.log")
  ut=$(bench utime "$name.enc.log")
  st=$(bench stime "$name.enc.log")
  cpu=$(awk "BEGIN {printf \"%.1f\", $ut + $st}")
  size=$(wc -c < "$out")
  kbps=$(awk "BEGIN {printf \"%.0f\", $size * 8 / $DUR / 1000}")

  echo "measuring VMAF for $name..." >&2
  ffmpeg -nostdin -y -i "$out" -ss "$START" -t "$DUR" -i "$SRC" \
    -lavfi "[0:v]format=yuv420p,setpts=PTS-STARTPTS[d];[1:v]scale=$W:$H,format=yuv420p,setpts=PTS-STARTPTS[r];[d][r]libvmaf=n_threads=4:n_subsample=3" \
    -f null - > "$name.vmaf.log" 2>&1
  vmaf=$(grep -o 'VMAF score: [0-9.]*' "$name.vmaf.log" | tail -1 | cut -d' ' -f3)

  echo "$name,$BR,$wall,$cpu,$size,$kbps,$vmaf"
}

echo "codec,target_kbps,wall_s,cpu_s,size_bytes,actual_kbps,vmaf"
run vp8  webm -c:v libvpx -deadline good -cpu-used 2
run vp9  webm -c:v libvpx-vp9 -deadline good -cpu-used 2 -row-mt 1
run h265 mp4  -c:v libx265 -preset medium -tag:v hvc1
run av1  mp4  -c:v libaom-av1 -cpu-used 4 -row-mt 1

cd / && rm -rf "$DIR"
