# CONTEXT.md

Background for anyone (human or AI assistant) changing this repo. For setup and curl examples see `README.md`.

## What this is

A FastAPI service that wraps the Seminar 1 video-coding code: colour conversion, image resize and chroma subsampling (through FFmpeg), a mini-JPEG codec, and a JPEG vs wavelet "battle" at a fixed file size. On top of that it has a set of video endpoints (resolution, chroma subsampling, stream info, multi-track packaging, track listing, motion vector and macroblock overlay, YUV histogram, GOP analysis) that work on a Big Buck Bunny file stored on the server. It runs as two containers started by `docker compose`: `api` (FastAPI) and `ffmpeg` (a worker that only runs FFmpeg and ffprobe).

## Architecture

```
client -> api container (FastAPI, port 8000)
              |  services/ (plain Python classes)
              |
              +-- shared volume /shared --> ffmpeg container (worker.sh -> ffmpeg / ffprobe)
                                                 ^
                              ./videos (host folder, read-only) mounted as /videos
```

- `app/main.py` holds all endpoints. It only handles HTTP: reading uploads, validating parameters, calling `services/`, building responses.
- `services/` holds the actual logic as plain classes with no FastAPI imports, so they can be tested without a server:

| Module | Class / contents | Role |
|---|---|---|
| `color.py` | `ColorTranslator` | RGB <-> YUV |
| `image_tool.py` | `ImageTool(path)`, `_run_job()` | resize and chroma subsampling via the FFmpeg container; `_run_job` is the job protocol used by every FFmpeg call |
| `video_tool.py` | `VideoTool`, `summarize()`, `list_tracks()`, `summarize_gop()` | the video operations via the FFmpeg container; the module-level functions turn ffprobe JSON into API responses |
| `block_codec.py` | `BlockCodec(quality)` | DCT + quantization of 8x8 blocks |
| `zigzag.py` | `Zigzag` | 8x8 block <-> list |
| `rle.py` | `RLE` | run-length encoding |
| `mini_jpeg.py` | `MiniJPEG` | full encode/decode round trip, `psnr()` |
| `dwt.py` | `DWT` | wavelet transform (PyWavelets, Haar by default) |
| `battle.py` | functions + `run_battle()` | MiniJPEG vs DWT matched to a target size, PSNR and SSIM |

- `MiniJPEG.mini_jpeg(gray, quality)` takes a 2D grayscale float array and returns `(decoded_image, symbols)`, where `symbols` is the total number of RLE symbols.
- `/battle` compares codecs at equal size. Size is estimated as RLE symbols x `BYTES_PER_SYMBOL` (2) for both codecs, not as real file sizes. The `jpeg2000` result is the Haar DWT with quantization + RLE standing in for JPEG2000. Each codec is tuned by binary search (quality for MiniJPEG, quantization step for DWT).
- The API container has no FFmpeg installed. Everything FFmpeg-related goes through the shared volume (next section).

### Video endpoints

| Endpoint | Input | Output | Worker operation |
|---|---|---|---|
| `POST /video/resolution` | `resolution` (240p to 1080p), `start`, `duration` (1 to 30 s) | MP4 clip re-encoded at that height | `video` |
| `POST /video/chroma` | `subsampling` (`4:4:4`, `4:2:2`, `4:2:0`), `start`, `duration` | MP4 with that chroma format, no audio | `vchroma` |
| `GET /video/info` | none | JSON summary: container, duration, size, bitrate, video codec/profile/level/resolution/pix_fmt/fps, audio details | `probe` |
| `POST /video/package` | `start` | 20 s MP4 with four tracks: video + AAC mono + MP3 stereo + AC3 | `package` |
| `POST /video/tracks` | uploaded MP4 | JSON: track count, and index, type, codec (plus title, channels, resolution) of each track | `tracks` |
| `POST /video/vectors` | `mode` (`both`, `vectors`, `blocks`), `start`, `duration` (1 to 20 s) | MP4 with macroblock outlines and/or motion vectors drawn on it | `vectors` |
| `POST /video/histogram` | `start`, `duration` (1 to 20 s) | MP4 with the YUV histogram overlaid in the bottom-right corner | `histogram` |
| `POST /video/gop` | `g`, `bf`, `start` | JSON: frame types (display order) and size of each frame of a 10 s encode, with per-type counts and averages | `gop` |

### The Big Buck Bunny file

- It lives at `videos/bbb.mp4` in the repo root. It is **not committed** (`videos/` is in `.gitignore`) and **not sent to Docker builds** (it is in `.dockerignore`). Without `videos/bbb.mp4` the video endpoints (except `/video/tracks`) fail with a 502.
- `docker-compose.yml` mounts `./videos` read-only as `/videos` in the `ffmpeg` container only. The API container never sees the file.
- The file name is fixed in `worker.sh`. No request parameter can choose which file is read.
- The film is about 10 minutes long, which is why `start` is limited to 550 seconds and clips are short (the durations above).

## How FFmpeg is called

The API never runs `ffmpeg` itself. `_run_job` (in `services/image_tool.py`) hands a job to the worker through files in `/shared` (the path comes from the `SHARED_DIR` environment variable, default `/shared`). Its signature is `_run_job(in_path, out_path, *job_lines, out_ext="jpg", timeout=30)`. For each request, with a unique `<id>` (uuid):

1. If `in_path` is given (images, uploaded MP4), it is copied to `<id>.in`. With `in_path=None` the worker reads its own input (the video in `/videos`).
2. The job is written to `<id>.tmp` and renamed to `<id>.job`, so the worker never sees a half-written job. The job file has one value per line: the operation, then its arguments.
3. `worker.sh` (the container's `CMD`, polling every 0.2 s) reads the job (the operation and up to three arguments, called `a`, `b`, `c` in the script), deletes the `.job` file, validates the arguments, and runs FFmpeg or ffprobe. The result is `<id>.out.<ext>` (`jpg` for images, `mp4` for video, `json` for ffprobe data) followed by `<id>.done`. On failure it saves the log as `<id>.err`.
4. `_run_job` polls for `.done` or `.err` every 0.1 s, with a 30 second timeout (120 seconds, `VIDEO_TIMEOUT`, for video operations), copies the output to `out_path`, and removes every `<id>.*` file in a `finally` block. That also removes intermediate files such as `<id>.gop.mp4`.

### Worker operations

| Operation | Arguments (`a`, `b`, `c`) | What the worker runs |
|---|---|---|
| `resize` | factor, flags | `scale=iw/F:ih/F`, plus `:flags=X` when flags are given. JPEG output |
| `chroma` | subsampling | `-pix_fmt yuvj444p`, `yuvj422p` or `yuvj420p`. JPEG output |
| `video` | height, start, duration | `-ss` start, `-t` duration, `scale=-2:H` (keeps aspect ratio, even width), libx264, AAC audio |
| `vchroma` | subsampling, start, duration | libx264 with `-pix_fmt yuv444p`, `yuv422p` or `yuv420p`, no audio |
| `probe` | none | ffprobe JSON (`-show_format -show_streams`) on `/videos/bbb.mp4` |
| `tracks` | none | the same ffprobe on the uploaded file `<id>.in` |
| `package` | start | a 20 s clip with one `-map 0:v:0` and three `-map 0:a:0`; per-stream codecs: AAC mono 128 kb/s, MP3 stereo 96 kb/s, AC3 256 kb/s. The tracks are titled `AAC-mono`, `MP3-stereo`, `AC3` |
| `vectors` | mode, start, duration | decoder options `-flags2 +export_mvs -export_side_data venc_params` before `-i`, then the `codecview` filter (`block=1` for macroblock outlines, `mv=pf+bf+bb` for motion vectors), no audio |
| `histogram` | start, duration | one filtergraph: `split`, `histogram`, `scale`, `overlay` |
| `gop` | `g`, `bf`, start | encodes 10 s with `-g`, `-bf`, `-sc_threshold 0` and `-b_strategy 0`, then ffprobe `frame=pict_type,pkt_size` as JSON |

Common settings for video encodes: `-preset veryfast -crf 23 -pix_fmt yuv420p` (except where the pixel format is the point, as in `vchroma`), `-ss` before `-i` for fast seeking, and `-movflags +faststart` for MP4 output. Image operations always produce a JPEG, whatever extension the caller asked for.

Two settings in `gop` exist only to make the comparison fair: `-sc_threshold 0` stops x264 from adding I-frames at scene changes (so `-g` decides where they are) and `-b_strategy 0` stops it from choosing the number of B-frames adaptively (so `-bf` gives a regular pattern).

### Rules for changing this

- Do not add `subprocess` calls to FFmpeg anywhere in the API container.
- A new FFmpeg operation needs two changes: a method on `ImageTool` or `VideoTool` that calls `_run_job(...)`, and a new branch in the `case` block of `worker.sh`.
- The worker must whitelist every argument it puts on a command line (digits only for numbers, fixed lists for names, range checks on durations and heights). Job file contents are never pasted into a command unchecked.
- Branches that run ffmpeg or ffprobe themselves (`probe`, `tracks`, `histogram`, `gop`) end with `continue`, so the shared FFmpeg call at the bottom of the loop is skipped.
- A filter with square brackets (for example `[v][h]` in `histogram`) must be written inline, in quotes, in such a self-contained branch. The shared call expands `$opts` without quotes, so the shell could treat `[...]` as a file pattern.
- The shared `$opts` string is split on spaces, so values passed through it cannot contain spaces (that is why track titles are `AAC-mono` and not `AAC mono`).
- `worker.sh` must keep LF line endings. With CRLF the container fails with `/bin/sh^M: bad interpreter`.
- The `ffmpeg` service is locked down in `docker-compose.yml`: non-root user, `cap_drop: [ALL]`, `no-new-privileges`, `read_only: true` (it only writes to `/shared`) and a memory limit sized for 1080p encoding (2 GB). If a video request fails and `docker compose logs ffmpeg` shows exit code 137, the memory limit is too low.

## Conventions

- **Flat and direct:** one class per concept, one module per topic, no extra abstraction layers. Services are plain classes that endpoints instantiate and call (for example `ColorTranslator()` and `VideoTool()` once at module level, `ImageTool(path)` per request because it holds the input path).
- **No top-level side effects** in service modules: no demo code, prints, or file loading on import.
- **Dependencies point one way:** `mini_jpeg` and `battle` use `block_codec`, `zigzag`, `rle`, `dwt`; `video_tool` uses `_run_job` from `image_tool`; nothing in `services/` imports `app/`.
- **Validation at the API boundary** with FastAPI: `Field(ge=..., le=...)` for JSON, `Form(..., gt=...)` and `Literal[...]` for form fields. Invalid input returns 422. Video endpoints limit `start` (at most 550) and `duration` (see the table above).
- **Video endpoints are plain `def`, not `async def`.** They block while waiting for the worker, and FastAPI runs `def` endpoints in a thread pool, so the rest of the API (for example `/health`) keeps answering during an encode.
- **Video endpoint pattern:** create a temporary directory for the output, call a `VideoTool` method with `out_path`, read the file and return it with `Response(content=..., media_type="video/mp4", headers={"Content-Disposition": ...})`. Errors: `TimeoutError` becomes 504 and `RuntimeError` (the worker reported a failure) becomes 502. JSON endpoints return the dictionary built by the module-level function.
- **`/video/tracks` differs on purpose:** the input is the client's file, so a file that ffprobe cannot read is a 400, a file that is not an MP4 is a 415, and an upload over 100 MB is a 413. The upload is streamed to disk in 1 MB chunks.
- **ffprobe JSON becomes responses in pure functions** (`summarize`, `list_tracks`, `summarize_gop`) at module level in `video_tool.py`, so they can be tested with fake dictionaries and no FFmpeg.
- **PSNR** returns `99.0` for identical images instead of infinity, so it can be serialized to JSON.
- **Uploads are never written under their own file name.** Files go into a temporary directory with fixed names (`in.jpg`, `out.jpg`, `in.mp4`, `out.mp4`), so a hostile file name cannot become a path.
- **One Dockerfile per container**, each in its own build context (`./` for the API, `./ffmpeg/` for FFmpeg). Both containers run as the same non-root user (UID 1000), which also owns `/shared`.
- Security findings and fixes are tracked in `AI_ATTACKS.md`, and infrastructure review decisions in `AI_REVIEW.md`.

## How to test

```bash
docker compose build
docker compose run --rm api pytest
```

- Tests, `pytest.ini` and the code are copied into the image at build time, so **rebuild after every change**. Editing files on the host is not enough.
- `docker compose run` also starts the `ffmpeg` service, so image tests go through the real worker and shared volume.
- Settings live in `tests/pytest.ini` (copied to `/app`): `pythonpath = .`, `testpaths = tests`, and coverage with `--cov-fail-under=70`.
- Useful options: `-rs` lists skipped tests and why; `--no-cov` skips the coverage check when running a single file.

Layout of the tests:

- `tests/test_api.py`: `TestClient` tests for every endpoint (the happy path and the 422 cases). Images are built in memory (small gradient JPEGs), so there are no fixture files. The video tests live here too (see below).
- `tests/test_<module>.py`: unit tests for each service class (`test_color`, `test_block_codec`, `test_zigzag`, `test_rle`, `test_mini_jpeg`, `test_dwt`, `test_image_tool`).
- `test_image_tool.py` mocks `services.image_tool._run_job` and checks the arguments handed to it. Tests that need the real worker use the `@needs_ffmpeg` marker, which skips them when the `/shared` volume does not exist (for example when running pytest outside compose).

How the video endpoints are tested:

- The API container cannot see `/videos`, so there are no end-to-end pytest tests for the video endpoints. Pytest covers the parts that don't need the file: 422 responses for out-of-range parameters, the pure functions (`summarize`, `list_tracks`, `summarize_gop`) with fake ffprobe dictionaries, and `VideoTool` methods with `services.video_tool._run_job` mocked (the test asserts the arguments, including the `out_ext` and `timeout` keywords).
- End-to-end checks are manual: start the stack, call the endpoint with `curl`, then inspect the result (`ffprobe -hide_banner file.mp4`, or play it in VLC).

Gotchas:

- A pytest fixture only becomes an object when the test lists it as a parameter. Using the fixture's name without declaring it gives `'FixtureFunctionDefinition' object has no attribute ...`.
- `MiniJPEG` is pure Python and loops over every 8x8 block, and `/battle` runs it several times. Use small images (about 512x512 or less) in tests and manual checks.
- After changing the ownership of `/shared` (for example the user in a Dockerfile), run `docker compose down -v` once so the volume is recreated.
- `/videos` and `/shared` exist only inside the containers. To try an FFmpeg command by hand, use `docker compose exec ffmpeg ffmpeg ...` with those paths, write the output to `/shared`, and copy it out with `docker compose cp ffmpeg:/shared/<file> .`. The same command with those paths fails on the host.
- Chroma sizes do not follow the sample counts. In the comparison of 4:4:4, 4:2:2 and 4:2:0 on a Big Buck Bunny clip (libx264, same settings), 4:2:2 gave the biggest file and 4:4:4 the smallest, with both constant quality (CRF) and constant QP. The source is 4:2:0, so the bigger formats contain upsampled chroma and no extra detail. This is a measured result, not a bug.
- The video endpoints re-encode on every request, which takes seconds. A 504 usually means the clip was too long or the machine is busy; check `docker compose logs ffmpeg`.
