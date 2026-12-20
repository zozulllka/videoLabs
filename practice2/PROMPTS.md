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

## 4) Encoding ladder

### Prompt

> 4) Encoding ladder
>
> * Create an endpoint that generates an encoding ladder (e.g. 1080p, 720p, 480p, 360p) with bitrates you choose
> * Reuse your previous methods (inheritance, composition…), don't repeat code
> * Justify your ladder: why those resolutions and bitrates?
>
> Deliver: endpoint + your ladder with its justification

### What I got

A `POST /video/ladder` endpoint that encodes a clip of the Big Buck Bunny file at every rung of a ladder and returns a ZIP with one MP4 per rung and a `ladder.json` manifest (target bitrate, actual size and actual bitrate per rung). It reuses the existing code by composition: a new `Ladder` class holds a `VideoTool` and calls its `change_resolution` method once per rung, which was extended with an optional `bitrate` argument. In `worker.sh` the `video` operation gets an optional fourth value: with it, libx264 targets that bitrate with a cap (`-maxrate`, `-bufsize`), no audio, and keyframes every 60 frames with scene-cut detection off so the rungs have aligned keyframes. Without it, the operation works as before. The AI's rungs and bitrates in the code were placeholders, and it left the choice and the justification to me. It also gave an optional VMAF script for measuring each rung against the source, and tests. The ladder and its justification are mine.

### What I had to fix by hand

- nothing

## 5) Stream it

### Prompt

> 5) Stream it
>
> * Package your ladder as HLS or DASH (master playlist / MPD)
> * Play it in a web player and show the quality switching between renditions
>
> Deliver: a video or GIF of the player switching quality

### What I got

A `POST /video/hls` endpoint that builds my encoding ladder and packages it as HLS, plus a web player at `/player`. The existing `Ladder` class was refactored so the encoding loop is one private method used by both the ZIP and the HLS output, and `build_hls` reuses `VideoTool.change_resolution` for every rung. The renditions are put in a tar, and a new `hls` operation in `worker.sh` packages them without re-encoding (`-c copy`, 2-second segments, `-var_stream_map` with named variants, `-master_pl_name master.m3u8`). This works because all rungs have aligned keyframes. The result comes back as a tar, which the API unpacks into a folder served at `/hls/`. The player is a single HTML page using hls.js. It shows the current rendition, the decoded picture size, the bandwidth estimate and a log of every switch, and has buttons to force a rendition. To trigger automatic switching it suggested throttling the network in the browser's DevTools. It also suggested four tests. I recorded the video myself.

### What I had to fix by hand

- had to reload the player separately cause it wasn't loading.
