# CONTEXT.md

Background for anyone (human or AI assistant) changing this repo. For setup and curl examples see `README.md`.

## What this is

A FastAPI service that wraps the Seminar 1 video-coding code: colour conversion, image resize and chroma subsampling (through FFmpeg), a mini-JPEG codec, and a JPEG vs wavelet "battle" at a fixed file size. It runs as two containers started by `docker compose`: `api` (FastAPI) and `ffmpeg` (a worker that only runs FFmpeg).

## Architecture

```
client -> api container (FastAPI, port 8000)
              |  services/ (plain Python classes)
              |
              +-- shared volume /shared --> ffmpeg container (worker.sh -> ffmpeg)
```

- `app/main.py` holds all endpoints. It only handles HTTP: reading uploads, validating parameters, calling `services/`, building responses.
- `services/` holds the actual logic as plain classes with no FastAPI imports, so they can be tested without a server:

| Module | Class / contents | Role |
|---|---|---|
| `color.py` | `ColorTranslator` | RGB <-> YUV |
| `image_tool.py` | `ImageTool(path)` | resize and chroma subsampling, via the FFmpeg container |
| `block_codec.py` | `BlockCodec(quality)` | DCT + quantization of 8x8 blocks |
| `zigzag.py` | `Zigzag` | 8x8 block <-> list |
| `rle.py` | `RLE` | run-length encoding |
| `mini_jpeg.py` | `MiniJPEG` | full encode/decode round trip, `psnr()` |
| `dwt.py` | `DWT` | wavelet transform (PyWavelets, Haar by default) |
| `battle.py` | functions + `run_battle()` | MiniJPEG vs DWT matched to a target size, PSNR and SSIM |

- `MiniJPEG.mini_jpeg(gray, quality)` takes a 2D grayscale float array and returns `(decoded_image, symbols)`, where `symbols` is the total number of RLE symbols.
- `/battle` compares codecs at equal size. Size is estimated as RLE symbols x `BYTES_PER_SYMBOL` (2) for both codecs, not as real file sizes. The `jpeg2000` result is the Haar DWT with quantization + RLE standing in for JPEG2000. Each codec is tuned by binary search (quality for MiniJPEG, quantization step for DWT).
- The API container has no FFmpeg installed. Everything FFmpeg-related goes through the shared volume (next section).

## How FFmpeg is called

The API never runs `ffmpeg` itself. `ImageTool` hands a job to the worker through files in `/shared` (the path comes from the `SHARED_DIR` environment variable, default `/shared`). For each request, with a unique `<id>` (uuid):

1. `ImageTool` copies the input image to `<id>.in`.
2. It writes the job to `<id>.tmp` and renames it to `<id>.job`, so the worker never sees a half-written job. The job file has one value per line: the operation, then its arguments (`resize`, factor, flags; or `chroma`, subsampling).
3. `worker.sh` (the container's `CMD`, polling every 0.2 s) reads the job, deletes the `.job` file, validates the arguments, and runs FFmpeg on `<id>.in`, writing `<id>.out.jpg`. On success it creates `<id>.done`. On failure it saves the FFmpeg log as `<id>.err`.
4. `ImageTool` polls for `.done` or `.err` (every 0.1 s, 30 second timeout), copies the output to the requested path, and removes every `<id>.*` file in a `finally` block.

What FFmpeg is asked to do:

- **resize:** filter `scale=iw/<factor>:ih/<factor>`, plus `:flags=<flags>` when flags are given (`bilinear`, `bicubic`, `lanczos`, `neighbor`).
- **chroma:** `-pix_fmt yuvj444p`, `yuvj422p` or `yuvj420p` for `4:4:4`, `4:2:2` or `4:2:0`.
- The output is always a JPEG, whatever extension the caller asked for.

Rules for changing this:

- Do not add `subprocess` calls to FFmpeg anywhere in the API container.
- A new FFmpeg operation needs two changes: a method on `ImageTool` that calls `_run_job(...)`, and a new branch in the `case` block of `worker.sh`.
- The worker must whitelist every argument it puts on the FFmpeg command line (digits only for numbers, fixed lists for names). Job file contents are never pasted into a command unchecked.
- `worker.sh` must keep LF line endings. With CRLF the container fails with `/bin/sh^M: bad interpreter`.

## Conventions

- **Flat and direct:** one class per concept, one module per topic, no extra abstraction layers. Services are plain classes that endpoints instantiate and call (for example `ColorTranslator()` once at module level, `ImageTool(path)` per request because it holds the input path).
- **No top-level side effects** in service modules: no demo code, prints, or file loading on import.
- **Dependencies point one way:** `mini_jpeg` and `battle` use `block_codec`, `zigzag`, `rle`, `dwt`; nothing in `services/` imports `app/`.
- **Validation at the API boundary** with FastAPI: `Field(ge=..., le=...)` for JSON, `Form(..., gt=...)` and `Literal[...]` for form fields. Invalid input returns 422.
- **PSNR** returns `99.0` for identical images instead of infinity, so it can be serialized to JSON.
- **Uploads are never written under their own file name.** Files go into a temporary directory with fixed names (`in.jpg`, `out.jpg`), so a hostile file name cannot become a path.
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

- `tests/test_api.py`: `TestClient` tests for every endpoint (the happy path and the 422 cases). Images are built in memory (small gradient JPEGs), so there are no fixture files.
- `tests/test_<module>.py`: unit tests for each service class (`test_color`, `test_block_codec`, `test_zigzag`, `test_rle`, `test_mini_jpeg`, `test_dwt`, `test_image_tool`).
- `test_image_tool.py` mocks `services.image_tool._run_job` and checks the arguments handed to it. Tests that need the real worker use the `@needs_ffmpeg` marker, which skips them when the `/shared` volume does not exist (for example when running pytest outside compose).

Gotchas:

- A pytest fixture only becomes an object when the test lists it as a parameter. Using the fixture's name without declaring it gives `'FixtureFunctionDefinition' object has no attribute ...`.
- `MiniJPEG` is pure Python and loops over every 8x8 block, and `/battle` runs it several times. Use small images (about 512x512 or less) in tests and manual checks.
- After changing the ownership of `/shared` (for example the user in a Dockerfile), run `docker compose down -v` once so the volume is recreated.
