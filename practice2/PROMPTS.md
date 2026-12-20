## 2) Codec converter

### Prompt

> 2) Codec converter
>
> * Create an endpoint to convert any input video into VP8, VP9, H.265 and AV1

### What I got

A `POST /video/convert` endpoint that takes an uploaded video, a `codec` (`vp8`, `vp9`, `h265` or `av1`) and a `duration`, and converts the first `duration` seconds (at most 30) with FFmpeg. VP8 and VP9 are written as WebM with Opus audio (libvpx and libvpx-vp9), H.265 and AV1 as MP4 with AAC audio (libx265 tagged `hvc1`, and libaom-av1), all with constant-quality (CRF) settings and forced to 8-bit 4:2:0. The upload is streamed to disk with a 100 MB limit under a fixed file name, and the codec and duration are whitelisted in the worker. It uses the same shared-volume job protocol as the other video endpoints: a new `convert` operation in `worker.sh` and a `convert()` method on `VideoTool` with a longer timeout for the slow encoders. It also gave a loop to convert one file into all four codecs, an `ffprobe` check of each output's codec, notes on AV1 speed and memory, and three tests.

### What I had to fix by hand

- nothing

## 3) Codec Wars

### Prompt

> 3) Codec Wars
>
> * Encode BBB (20s) with the 4 codecs at the same bitrate
> * Measure: encoding time, file size and quality with VMAF (FFmpeg libvmaf)
> * Table + chart. Then the analysis, when is AV1 worth it?

### What I got

The AI gave me a POSIX shell script, `benchmark.sh`, that I run inside the FFmpeg container with `docker compose exec -T ffmpeg sh -s -- <bitrate> <start> < benchmark.sh`. For a 20 s clip of Big Buck Bunny scaled to 720p, it encodes video only with VP8, VP9 (libvpx), H.265 (libx265) and AV1 (libaom) at the same target bitrate, and for each codec prints a CSV row with wall time and CPU time (from `ffmpeg -benchmark`), file size, actual bitrate and VMAF (the `libvmaf` filter, on every third frame). A second script, `wars_chart.py`, reads the CSV files for several bitrates and prints a Markdown table and saves a chart of VMAF against bitrate and of encoding time against bitrate. It also listed the limitations of the comparison and questions for the analysis. The analysis is mine.

### What I had to fix by hand

- had to create bench/Dockerfile for it to work
