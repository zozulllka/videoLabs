#!/bin/sh
cd /shared || exit 1

while true; do
  for job in *.job; do
    [ -e "$job" ] || continue
    id="${job%.job}"
    { read -r op; read -r a; read -r b; } < "$job"
    rm -f "$job"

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
      *) echo "bad operation" > "$id.err"; continue ;;
    esac

    if ffmpeg -nostdin -y -i "$id.in" $opts "$id.out.jpg" > "$id.log" 2>&1; then
      touch "$id.done"
    else
      mv "$id.log" "$id.err"
    fi
  done
  sleep 0.2
done
