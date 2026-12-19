# PROMPTS.md

AI used: Claude (claude.ai chat, one conversation for the whole assignment).

Every prompt I sent is listed per question, in order, followed by a short summary of what the AI gave me and a section for what I had to change by hand. Long pasted logs are shortened and marked with `[...]`. Code I pasted is kept as sent.

---
## Q1: Give the AI some context

### Prompt 1

> Write an AI_CONTEXT.md for the repo: architecture, conventions, how you call FFmpeg, how you test

**What I got:** an AI_CONTEXT.md file (saved in this repo)

### What I had to fix by hand (Q1)

- nothing

## Q2: Resolution

### Prompt 1

> 2) Resolution

> Create an endpoint to change the resolution of Big Buck Bunny video (FFmpeg in the backend)
> Free interpretation: output as you want

> Deliver: endpoint + prompt in PROMPTS.md

**What I got:**
- upgraded _run_job for services/image_tool.py
- services/video_tool.py
- new endpoint in app/main.py
- upgraded ffmpeg/worker.sh
- docker-compose.yml, ffmpeg service
- new tests in tests/test_api.py

### What I had to fix by hand (Q2)

- nothing

## Q3: Chroma subsampling

### Prompt

> 3) Chroma subsampling
>
> * Create an endpoint to change the chroma subsampling of a video
> * Compare file sizes: 4:4:4 vs 4:2:2 vs 4:2:0
>
> Deliver: endpoint + prompt + size comparison

### What I got

A `POST /video/chroma` endpoint that cuts a short clip from the Big Buck Bunny file on the server and re-encodes it with FFmpeg (libx264, fixed CRF, no audio) as 4:4:4, 4:2:2 or 4:2:0 (`yuv444p`, `yuv422p`, `yuv420p`). It uses the same shared-volume job protocol as the other endpoints: a new `vchroma` operation in `worker.sh` and a new `change_chroma` method on `VideoTool`. For the comparison, it gave a `curl` loop that produces the three files from the same clip and prints their sizes, an `ffprobe` command to check each file's pixel format, a table to fill in, and the expected pattern (4:4:4 > 4:2:2 > 4:2:0). It also suggested a few tests.

### What I had to fix by hand

- wrote down the file sizes

## Q4: Video info

### Prompt

> 4) Video info
>
> * Create an endpoint that reads a video and returns at least 5 relevant data
> * Use ffprobe with JSON output: codec, profile/level, bitrate, fps, pix_fmt, duration…
>
> Deliver: endpoint + an example JSON response
>

### What I got

A `GET /video/info` endpoint that runs `ffprobe` (JSON output, `-show_format -show_streams`) on the Big Buck Bunny file on the server and returns a summary: container, duration, size, bitrate, and for the video stream the codec, profile, level, resolution, pixel format and fps, plus the audio codec, sample rate and channels. It uses the same shared-volume job protocol as the other video endpoints: a new `probe` operation in `worker.sh` and an `info()` method on `VideoTool`, with a `summarize()` function that picks the fields out of ffprobe's JSON. It also suggested two tests for `summarize()` and a command to compare the result with ffprobe run directly.

### What I had to fix by hand

- nothing


## Q5: The BBB container

### Prompt

> 5) The BBB container
>
> * Cut BBB into a 20 seconds video
> * Export its audio as AAC mono, as MP3 stereo with a lower bitrate, and as AC3
> * Package the video + the 3 audio tracks in a single .mp4 with FFmpeg
>
> Deliver: endpoint + ffprobe output of the final MP4 showing 4 tracks

### What I got

A `POST /video/package` endpoint that cuts 20 seconds from the Big Buck Bunny file on the server and writes one MP4 with four tracks using a single FFmpeg command: the video (libx264) and three audio tracks made from the same source audio (AAC mono at 128 kb/s, MP3 stereo at 96 kb/s, and AC3 at 256 kb/s), each with a title. The audio stream is mapped three times with `-map 0:a:0`, and each copy gets its own codec, channel count and bitrate through per-stream options (`-c:a:N`, `-ac:a:N`, `-b:a:N`). It uses the same shared-volume job protocol as the other video endpoints: a new `package` operation in `worker.sh` and a `package()` method on `VideoTool`. It also gave the `ffprobe` commands to check that the result has four streams, and two tests.

### What I had to fix by hand

- nothing

## Q6: Track counter

### Prompt

> 6) Track counter
>
> * Create an endpoint that reads an MP4 and says how many tracks it contains
> * And the type and codec of each track
>
> Deliver: endpoint tested with your MP4 from exercise 5

### What I got

A `POST /video/tracks` endpoint that takes an uploaded MP4, runs `ffprobe` (JSON output, `-show_format -show_streams`) on it in the FFmpeg container, and returns the container, the number of tracks, and for each track its index, type, codec and title, plus the channel count for audio and the resolution for video. It uses the same shared-volume job protocol as the other video endpoints: a new `tracks` operation in `worker.sh` and a `tracks()` method on `VideoTool`, with a `list_tracks()` function that turns ffprobe's JSON into the response. The upload is streamed to disk with a 100 MB limit under a fixed file name, files that aren't readable media get a 400 and files that aren't MP4 get a 415. It also gave a curl command to test it with my 4-track MP4 from exercise 5, and two tests.

### What I had to fix by hand

- TODO

## Q7: Macroblocks & motion vectors

### Prompt

> 7) Macroblocks & motion vectors
>
> * Create an endpoint that outputs a video showing the macroblocks and the motion vectors
> * Warning: the AI will probably get this one wrong. Verify everything
>
> Deliver: the video + the first command the AI gave you and what was wrong

### What I got

The AI said it could not run FFmpeg and gave a first command based on FFmpeg's documentation: the `codecview` filter with `block=1` for the macroblock structure and `mv=pf+bf+bb` for the motion vectors, with the decoder options `-flags2 +export_mvs` and `-export_side_data venc_params` placed before the input. It listed things to verify (arrows on P and B frames only, block size, arrow direction) and, once the command works, an endpoint `POST /video/vectors` with a `mode` parameter (`both`, `vectors` or `blocks`) that uses the same shared-volume job protocol as the other video endpoints.

### The first command the AI gave

```bash
ffmpeg -flags2 +export_mvs -export_side_data venc_params -ss 60 -i /videos/bbb.mp4 -t 5 \
  -vf "codecview=block=1:mv=pf+bf+bb" -c:v libx264 -preset veryfast -crf 23 -an \
  /shared/vectors_test.mp4
```

### What was wrong

- error was:
```
Error opening input: No such file or directory
Error opening input file /videos/bbb.mp4.
Error opening input files: No such file or directory
```

### What I had to fix by hand

- command that worked:
```bash
ffmpeg -flags2 +export_mvs -export_side_data venc_params -ss 60 -i videos/bbb.mp4 -t 5 \
  -vf "codecview=block=1:mv=pf+bf+bb" -c:v libx264 -preset veryfast -crf 23 -an \
  vectors_test.mp4
```

## Q8: YUV histogram

### Prompt

> 8) YUV histogram
>
> * Create an endpoint that outputs a video showing the YUV histogram
> * Hint: FFmpeg histogram filter
>
> Deliver: endpoint + a screenshot of the result

### What I got

A `POST /video/histogram` endpoint that takes a clip from the Big Buck Bunny file on the server and overlays the YUV histogram in the bottom-right corner, using FFmpeg's `histogram` filter. The filtergraph splits each frame, turns one copy into the histogram graphs (Y, U and V stacked vertically), scales them up and overlays them on the other copy. It uses the same shared-volume job protocol as the other video endpoints: a new `histogram` operation in `worker.sh` (which runs FFmpeg inline with the filter in quotes, because of the square brackets in it) and a `yuv_histogram()` method on `VideoTool`. It also explained how to read the three graphs, gave a quick sanity check with a gray test frame, and suggested two tests.

### What I had to fix by hand

- nothing

## Q9: GOP explorer

### Prompt

> 9) GOP explorer
>
> * Create an endpoint that returns the frame type sequence (I / P / B) and the size of each frame
> * Encode BBB with different -g and -bf values and compare
> * Explain what you see in one paragraph
>
> Deliver: JSON or chart + your own paragraph

### What I got

A `POST /video/gop` endpoint that encodes a 10-second clip of the Big Buck Bunny file on the server with libx264 using the `-g` (keyframe interval) and `-bf` (B-frames) values I send, then runs `ffprobe` on the result and returns JSON with the frame type sequence (display order), the size of every frame, and the count, average and total size per frame type. Scene-cut detection (`-sc_threshold 0`) and adaptive B-frame placement (`-b_strategy 0`) are turned off so the settings give a regular structure. It uses the same shared-volume job protocol as the other video endpoints: a new `gop` operation in `worker.sh` and a `gop()` method on `VideoTool`. It also gave a curl loop for six combinations, a script that prints a comparison table, an optional matplotlib chart, checks for the output, and two tests. The explanation paragraph is mine.

### What I had to fix by hand

- nothing
