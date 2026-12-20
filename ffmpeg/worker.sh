#!/bin/sh
cd /shared || exit 1

while true; do
  for job in *.job; do
    [ -e "$job" ] || continue
    id="${job%.job}"
    { read -r op; read -r a; read -r b; read -r c; read -r d; } < "$job"
    rm -f "$job"

    input="$id.in"
    ext=jpg
    pre=""

    case "$op" in
      resize)
        case "$a" in
          ''|*[!0-9]*|0) echo "bad factor" > "$id.err"; continue ;;
        esac
        case "$b" in
          *[!a-z]*) echo "bad flags" > "$id.err"; continue ;;
        esac
        opts="-vf scale=iw/$a:ih/$a"
        [ -n "$b" ] && opts="$opts:flags=$b" ;;
      chroma)
        case "$a" in
          4:4:4) opts="-pix_fmt yuvj444p" ;;
          4:2:2) opts="-pix_fmt yuvj422p" ;;
          4:2:0) opts="-pix_fmt yuvj420p" ;;
          *) echo "bad subsampling" > "$id.err"; continue ;;
        esac ;;
      video)
        case "$a$b$c" in
          *[!0-9]*) echo "bad number" > "$id.err"; continue ;;
        esac
        if [ -z "$a" ] || [ -z "$b" ] || [ -z "$c" ] \
           || [ "$a" -lt 16 ] || [ "$a" -gt 2160 ] || [ "$c" -lt 1 ] || [ "$c" -gt 60 ]; then
          echo "bad number" > "$id.err"; continue
        fi
        rate="-crf 23"
        if [ -n "$d" ]; then
          case "$d" in
            *[!0-9]*) echo "bad bitrate" > "$id.err"; continue ;;
          esac
          if [ "$d" -lt 100 ] || [ "$d" -gt 20000 ]; then
            echo "bad bitrate" > "$id.err"; continue
          fi
          rate="-b:v ${d}k -maxrate $((d * 107 / 100))k -bufsize $((d * 3 / 2))k -g 60 -keyint_min 60 -sc_threshold 0 -an"
        fi
        if [ -f "$id.in" ]; then input="$id.in"; else input=/videos/bbb.mp4; fi
        [ -f "$input" ] || { echo "video not found" > "$id.err"; continue; }
        ext=mp4
        pre="-ss $b"
        opts="-t $c -vf scale=-2:$a -c:v libx264 -preset veryfast $rate -pix_fmt yuv420p -c:a aac -movflags +faststart" ;;
      vchroma)
        case "$a" in
          4:4:4) pix=yuv444p ;;
          4:2:2) pix=yuv422p ;;
          4:2:0) pix=yuv420p ;;
          *) echo "bad subsampling" > "$id.err"; continue ;;
        esac
        case "$b$c" in
          *[!0-9]*) echo "bad number" > "$id.err"; continue ;;
        esac
        if [ -z "$b" ] || [ -z "$c" ] || [ "$c" -lt 1 ] || [ "$c" -gt 60 ]; then
          echo "bad number" > "$id.err"; continue
        fi
        if [ -f "$id.in" ]; then input="$id.in"; else input=/videos/bbb.mp4; fi
        [ -f "$input" ] || { echo "video not found" > "$id.err"; continue; }
        ext=mp4
        pre="-ss $b"
        opts="-t $c -c:v libx264 -preset veryfast -crf 23 -pix_fmt $pix -an -movflags +faststart" ;;
      probe)
        if [ -f "$id.in" ]; then input="$id.in"; else input=/videos/bbb.mp4; fi
        [ -f "$input" ] || { echo "video not found" > "$id.err"; continue; }
        if ffprobe -v error -print_format json -show_format -show_streams "$input" \
            > "$id.out.json" 2> "$id.log"; then
          touch "$id.done"
        else
          mv "$id.log" "$id.err"
        fi
        continue ;;
      package)
        case "$a" in
          ''|*[!0-9]*) echo "bad number" > "$id.err"; continue ;;
        esac
        if [ -f "$id.in" ]; then input="$id.in"; else input=/videos/bbb.mp4; fi
        [ -f "$input" ] || { echo "video not found" > "$id.err"; continue; }
        ext=mp4
        pre="-ss $a"
        opts="-t 20 -map 0:v:0 -map 0:a:0 -map 0:a:0 -map 0:a:0"
        opts="$opts -c:v libx264 -preset veryfast -crf 23 -pix_fmt yuv420p"
        opts="$opts -c:a:0 aac -ac:a:0 1 -b:a:0 128k -metadata:s:a:0 title=AAC-mono"
        opts="$opts -c:a:1 libmp3lame -ac:a:1 2 -b:a:1 96k -metadata:s:a:1 title=MP3-stereo"
        opts="$opts -c:a:2 ac3 -b:a:2 256k -metadata:s:a:2 title=AC3"
        opts="$opts -movflags +faststart" ;;
      tracks)
        if ffprobe -v error -print_format json -show_format -show_streams "$input" \
            > "$id.out.json" 2> "$id.log"; then
          touch "$id.done"
        else
          mv "$id.log" "$id.err"
        fi
        continue ;;
      vectors)
        case "$a" in
          both)    vf="codecview=block=1:mv=pf+bf+bb" ;;
          vectors) vf="codecview=mv=pf+bf+bb" ;;
          blocks)  vf="codecview=block=1" ;;
          *) echo "bad mode" > "$id.err"; continue ;;
        esac
        case "$b$c" in
          *[!0-9]*) echo "bad number" > "$id.err"; continue ;;
        esac
        if [ -z "$b" ] || [ -z "$c" ] || [ "$c" -lt 1 ] || [ "$c" -gt 20 ]; then
          echo "bad number" > "$id.err"; continue
        fi
        if [ -f "$id.in" ]; then input="$id.in"; else input=/videos/bbb.mp4; fi
        [ -f "$input" ] || { echo "video not found" > "$id.err"; continue; }
        ext=mp4
        pre="-ss $b -flags2 +export_mvs -export_side_data venc_params"
        opts="-t $c -vf $vf -c:v libx264 -preset veryfast -crf 23 -pix_fmt yuv420p -an -movflags +faststart" ;;
      histogram)
        case "$a$b" in
          *[!0-9]*) echo "bad number" > "$id.err"; continue ;;
        esac
        if [ -z "$a" ] || [ -z "$b" ] || [ "$b" -lt 1 ] || [ "$b" -gt 20 ]; then
          echo "bad number" > "$id.err"; continue
        fi
        if [ -f "$id.in" ]; then input="$id.in"; else input=/videos/bbb.mp4; fi
        [ -f "$input" ] || { echo "video not found" > "$id.err"; continue; }
        if ffmpeg -nostdin -y -ss "$a" -i "$input" -t "$b" \
            -vf "split[v][h];[h]histogram=level_height=140:scale_height=10,scale=384:-2[hist];[v][hist]overlay=W-w-20:H-h-20" \
            -c:v libx264 -preset veryfast -crf 23 -pix_fmt yuv420p -an -movflags +faststart \
            "$id.out.mp4" > "$id.log" 2>&1; then
          touch "$id.done"
        else
          mv "$id.log" "$id.err"
        fi
        continue ;;
      gop)
        case "$a$b$c" in
          *[!0-9]*) echo "bad number" > "$id.err"; continue ;;
        esac
        if [ -z "$a" ] || [ -z "$b" ] || [ -z "$c" ] \
           || [ "$a" -lt 1 ] || [ "$a" -gt 600 ] || [ "$b" -gt 16 ]; then
          echo "bad number" > "$id.err"; continue
        fi
        if [ -f "$id.in" ]; then input="$id.in"; else input=/videos/bbb.mp4; fi
        [ -f "$input" ] || { echo "video not found" > "$id.err"; continue; }
        if ffmpeg -nostdin -y -ss "$c" -i "$input" -t 10 -an \
            -c:v libx264 -preset veryfast -crf 23 -g "$a" -bf "$b" -sc_threshold 0 -b_strategy 0 \
            "$id.gop.mp4" > "$id.log" 2>&1 \
          && ffprobe -v error -select_streams v:0 -show_entries frame=pict_type,pkt_size \
            -of json "$id.gop.mp4" > "$id.out.json" 2>> "$id.log"; then
          touch "$id.done"
        else
          mv "$id.log" "$id.err"
        fi
        continue ;;
      convert)
        case "$b" in
          ''|*[!0-9]*) echo "bad number" > "$id.err"; continue ;;
        esac
        if [ "$b" -lt 1 ] || [ "$b" -gt 30 ]; then
          echo "bad number" > "$id.err"; continue
        fi
        case "$a" in
          vp8)  ext=webm; opts="-c:v libvpx -crf 10 -b:v 1M -c:a libopus -b:a 96k" ;;
          vp9)  ext=webm; opts="-c:v libvpx-vp9 -crf 32 -b:v 0 -row-mt 1 -deadline good -cpu-used 4 -c:a libopus -b:a 96k" ;;
          h265) ext=mp4;  opts="-c:v libx265 -crf 28 -preset veryfast -tag:v hvc1 -c:a aac -b:a 128k -movflags +faststart" ;;
          av1)  ext=mp4;  opts="-c:v libaom-av1 -crf 35 -b:v 0 -cpu-used 8 -row-mt 1 -c:a aac -b:a 128k -movflags +faststart" ;;
          *) echo "bad codec" > "$id.err"; continue ;;
        esac
        opts="-t $b -sn -dn -pix_fmt yuv420p $opts" ;;
      hls)
        work="work_$id"
        mkdir -p "$work/in" "$work/out"
        inputs=""; maps=""; vsm=""; n=0; ok=0
        if tar -xf "$id.in" -C "$work/in" > "$id.log" 2>&1; then
          for f in "$work"/in/bbb_*p.mp4; do
            [ -f "$f" ] || continue
            name=$(basename "$f" .mp4)
            name=${name#bbb_}
            inputs="$inputs -i $f"
            maps="$maps -map $n:v:0"
            vsm="$vsm v:$n,name:$name"
            n=$((n + 1))
          done
          if [ "$n" -gt 0 ] \
             && ffmpeg -nostdin -y $inputs $maps -c copy -f hls -hls_time 2 -hls_playlist_type vod \
                  -hls_flags independent_segments -master_pl_name master.m3u8 \
                  -var_stream_map "${vsm# }" \
                  -hls_segment_filename "$work/out/%v_%03d.ts" "$work/out/%v.m3u8" >> "$id.log" 2>&1 \
             && tar -cf "$id.out.tar" -C "$work/out" . ; then
            ok=1
          fi
        fi
        rm -rf "$work"
        if [ "$ok" -eq 1 ]; then
          touch "$id.done"
        else
          mv "$id.log" "$id.err"
        fi
        continue ;;
      *) echo "bad operation" > "$id.err"; continue ;;
    esac

    if ffmpeg -nostdin -y $pre -i "$input" $opts "$id.out.$ext" > "$id.log" 2>&1; then
      touch "$id.done"
    else
      mv "$id.log" "$id.err"
    fi
  done
  sleep 0.2
done
