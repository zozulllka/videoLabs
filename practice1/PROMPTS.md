# PROMPTS.md

AI used: Claude (claude.ai chat, one conversation for the whole assignment).

Every prompt I sent is listed per question, in order, followed by a short summary of what the AI gave me and a section for what I had to change by hand. Long pasted logs are shortened and marked with `[...]`. Code I pasted is kept as sent.

---

## Q1: FastAPI + Docker

### Prompt 1

> i'm doing this practice assignment in video coding. i'll send you the questions. When you answer, give the solution with an explanation of what you are doing and why
> *pasted the questions*
> start with question 1

**What I got:** a `main.py` (`GET /health`), `requirements.txt`, a `Dockerfile` (python:3.12-slim, uvicorn on `0.0.0.0:8000`), the build and run commands, and how to take the `/docs` screenshot.

### Prompt 2

> do i just call the dockerfile 'dockerfile'?

(quoted the heading "4. Container: Dockerfile" from the previous answer)

**What I got:** call it `Dockerfile` (capital D, no extension), plus how to avoid Windows adding `.txt`.

### Prompt 3

> failed to connect to the docker API

(quoted `docker build -t practice1 .`)

**What I got:** Docker Desktop was not running; steps to start it and check with `docker version`, plus fixes for WSL 2, Docker context and permissions.

### Prompt 4

> => ERROR [3/5] COPY requirements.txt . [...]
> ERROR: failed to build: failed to solve: failed to compute cache key: [...] "/requirements.txt": not found
>
> what do i do if the requirements.txt is in the parent folder?

**What I got:** Docker can only `COPY` files inside the build context. Two options: move or copy `requirements.txt` into `practice1/` (recommended), or build from the parent folder with `-f`.

### What I had to fix by hand (Q1)

- nothing. all ai suggestions were good.

---

## Q2: FFmpeg in its own container

### Prompt 1

> let's move on to question 2

**What I got:** a Dockerfile on `debian:bookworm-slim` that installs `ffmpeg`, the build and run commands for the `ffmpeg -version` output, a note on mounting a folder to convert real files, and a recommendation to skip the bonus.

### Prompt 2

> what kind of video should i put here?

(quoted `input.mp4`)

**What I got:** any short video works; a command that generates a test clip with FFmpeg's `testsrc`.


### What I had to fix by hand (Q2)

- adjust the project structure a bit so that it works

---

## Q3: Migrate S1

### Prompt 1

> i sent you the code from seminar 1 before. let's move on to question 3

**What I got:** a target structure (`app/`, `services/`, `tests/`), steps for splitting the S1 file into modules by topic, a `pytest.ini` with `pythonpath = .`, how to move the tests, and the updated API Dockerfile lines.

### Prompt 2

> reorganize the tests into separate files with 1 test file per file in services

**What I got:** reorganized tests

### What I had to fix by hand (Q3)

- fix the tests a bit afterwards, because the ai didn't have some of the changes i made (like making zigzag class)

---

## Q4: Four endpoints

### Prompt 1

> okay now let's move on to question 4

**What I got:** `app/main.py` with `POST /color/rgb-to-yuv`, `/image/resize`, `/image/chroma` and `/jpeg/encode`, FFmpeg helper functions, a PSNR helper, extra requirements (`python-multipart`, `pillow`, `numpy`), an explanation of each choice, and how to run locally and take the `/docs` screenshots.

### Prompt 2

> (y, u, v) = ColorTranslator.rgb_to_yuv(rgb.r, rgb.g, rgb.b)
> TypeError: ColorTranslator.rgb_to_yuv() missing 1 required positional argument: 'b'
>
> ```python
> class ColorTranslator:
>     def rgb_to_yuv(self, r, g, b):
>         y = round(0.299*float(r) + 0.587*float(g) + 0.114*float(b))
>         u = round(-0.147*float(r) - 0.289*float(g) + 0.436*float(b))
>         v = round(0.615*float(r) - 0.515*float(g) - 0.100*float(b))
>         return (y, u, v)
>
>     def yuv_to_rgb(self, y, u, v):
>         r = max(0, min(255, round(float(y) + 1.140*float(v))))
>         g = max(0, min(255, round(float(y) - 0.395*float(u) - 0.581*float(v))))
>         b = max(0, min(255, round(float(y) + 2.032*float(u))))
>         return (r, g, b)
> ```

**What I got:** the method needs an instance. Create `translator = ColorTranslator()` once in `main.py` and call `translator.rgb_to_yuv(...)`.

### Prompt 3

> 422
> Validation Error
> [...]
> (pasted the "Validation Error" response schema block from Swagger UI)

**What I got:** that block is only the documentation of a possible 422 response; the real response is under "Server response". Likely causes per endpoint.


### What I had to fix by hand (Q4)

- adjust method names in the new code (stuff like ai's suggestion from prompt 2)

---

## Q5: docker-compose

### Prompt 1

> let's move on to question 5

**What I got:** a design with a shared volume plus a worker script in the FFmpeg container (`worker.sh`) that watches `/shared` for job files, an updated FFmpeg Dockerfile with a `CMD`, a `_run_job` helper on the API side, and a `docker-compose.yml` with both services and the volume. It also listed the questions the justification paragraph should cover, without writing it.

### Prompt 2

> the file where i currently have my resize() and chroma_subsample() is in the file services/image_tool.py. i don't have ffmpeg_utils.py at all. so should i put this run job in image_tool.py or make a new file?

(quoted `services/ffmpeg_utils.py`)

**What I got:** put it in `image_tool.py`, replace the bodies of my two functions with `_run_job` calls, and update `main.py` imports and calls.

### Prompt 3

> ```python
> # Seminar 1 Question 4)
> import os
> import subprocess
>
> class ImageTool:
>     def __init__(self, path):
>         self.path = path
>
>     def resize(self, factor, out_path, flags=None):
>         """Downscale by 1/factor using FFmpeg."""
>         vf = f"scale=iw/{factor}:ih/{factor}"
>         if flags:
>             vf += f":flags={flags}"
>         os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
>         cmd = ["ffmpeg", "-y", "-i", self.path, "-vf", vf, out_path]
>         subprocess.run(cmd, check=True)
>
>     def chroma_subsample(self, out_path, fmt):
>         pix_fmt = {"4:4:4": "yuvj444p", "4:2:2": "yuvj422p", "4:2:0": "yuvj420p"}[fmt]
>         subprocess.run(
>             ["ffmpeg", "-y", "-i", self.path, "-pix_fmt", pix_fmt, out_path],
>             check=True, capture_output=True,
>         )
> ```
>
> update it according to what i already have

**What I got:** `image_tool.py` rewritten with the same `ImageTool` class and method signatures (factor and flags) but using `_run_job`, an updated `resize` branch in `worker.sh`, and the matching changes in `main.py`.


### What I had to fix by hand (Q5)

- nothing

---

## Q6: POST /battle

### Prompt 1

> let's move on to question 6

**What I got:** a first `services/battle.py` and `/battle` endpoint. Since my `DWT` class only transforms, it added quantization and a size measure (RLE symbols times 2 bytes) so the DWT can get a size target. Each codec is tuned with a binary search (quality for mini-JPEG, quantization step for the DWT) to fit `target_bytes`, then PSNR and SSIM (scikit-image) are measured.

### Prompt 2

> i already have this mini jpeg. remake question 6 accounting for this:
>
> ```python
> # Seminar 1 Question 8)
> import numpy as np
>
> from services.block_codec import BlockCodec
> from services.rle import RLE
> from services.zigzag import Zigzag
>
> class MiniJPEG:
>     def mini_jpeg(self, gray, quality):
>         h, w = gray.shape
>         codec = BlockCodec(quality)
>
>         # pad to a multiple of 8 by repeating the edge pixels
>         padded = np.pad(gray, ((0, -h % 8), (0, -w % 8)), mode="edge")
>         ph, pw = padded.shape
>         result = np.zeros((ph, pw))
>         symbols = 0
>
>         rle = RLE()
>         zigzag = Zigzag()
>
>         for i in range(0, ph, 8):
>             for j in range(0, pw, 8):
>                 block = padded[i:i+8, j:j+8]
>
>                 # encode: DCT + quantization -> zigzag -> RLE
>                 q = codec.encode(block)
>                 encoded = rle.encode(zigzag.to_list(q))
>                 symbols += len(encoded)
>
>                 # decode: RLE -> inverse zigzag -> dequantization + inverse DCT
>                 q_back = zigzag.to_matrix(rle.decode(encoded), 8, 8)
>                 result[i:i+8, j:j+8] = codec.decode(q_back)
>
>         return result[:h, :w], symbols    # crop the padding off again
>
>     def psnr(self, original, compressed):
>         mse = np.mean((original - compressed) ** 2)
>         if mse == 0:
>             return 99.0
>         return 10 * np.log10(255**2 / mse)
> ```

**What I got:** a revised `services/battle.py` using my real `MiniJPEG` and the `services.rle` import path. All the logic is in one `run_battle(gray, target_bytes)` function, so the endpoint only reads the upload and calls it. It also dropped an unnecessary extra encode pass in the JPEG search.

### What I had to fix by hand (Q6)

- nothing

---

## Q7: Tests

### Prompt 1

> let's move on to question 7

**What I got:** `tests/test_api.py` with tests for every endpoint (happy path and 422 cases), a `pytest.ini` with `pytest-cov` and `--cov-fail-under=70`, the extra requirements (`pytest-cov`, `httpx`), and the commands to run it in Docker (`docker compose build`, `docker compose run --rm api pytest`).

### Prompt 2

> ERRORS
> ERROR collecting tests/test_mini_jpeg.py
> ERROR collecting tests/test_rle.py
> [...]
> E   ImportError: cannot import name 'rle_encode' from 'services.rle' (/app/services/rle.py)

**What I got:** my S1 tests still imported the old function-style API; they had to use the `RLE` class (`RLE()`, `.encode`, `.decode`). Rebuild the image before re-running.

### Prompt 3

> FAILED tests/test_api.py::test_resize_rejects_zero_factor - assert 200 == 422
> FAILED tests/test_image_tool.py::test_command_without_flags - FileNotFoundError: [Errno 2] No such file or directory: 'in.png'
> [...]
> FAILED tests/test_mini_jpeg.py::test_shape_values_and_symbol_count - AttributeError: 'FixtureFunctionDefinition' object has no attribute 'mini_jpeg'
> [...]
> 34 failed, 84 passed, 11 skipped, 1 xfailed, 3 xpassed, 1 warning in 2.80s

**What I got:** three causes. Fixtures used without being listed as test parameters (`'FixtureFunctionDefinition' object has no attribute ...`); the `ImageTool` tests needing a rewrite that mocks `_run_job`; and a real bug where `factor=0` was accepted by `/image/resize`.

### Prompt 4

> how do i see which tests are skipped?

**What I got:** run pytest with `-rs` (and `-rsx` to include xfail), plus how to find the skip markers.

### Prompt 5

> the tests that get skipped rn are the ones that need ffmpeg and they are marked @needs_ffmpeg

**What I got:** the marker should check for the shared volume (`SHARED.is_dir()`) instead of an `ffmpeg` binary, so those tests run inside compose and skip outside it.

### Prompt 6

> ```python
> @needs_ffmpeg
> def test_unknown_flag_raises(png, tmp_path):
>     with pytest.raises(subprocess.CalledProcessError):
>         ImageTool(str(png)).resize(2, str(tmp_path / "out.png"), flags="nearest")  # the name is 'neighbor'
>
>
> @needs_ffmpeg
> def test_missing_input_raises(tmp_path):
>     with pytest.raises(subprocess.CalledProcessError):
>         ImageTool(str(tmp_path / "nope.png")).resize(2, str(tmp_path / "out.png"))
> ```
>
> FAILED tests/test_image_tool.py::test_unknown_flag_raises - RuntimeError: ffmpeg version 5.1.9-0+deb12u1 Copyright (c) 2000-2026 the FFmpeg developers
> FAILED tests/test_image_tool.py::test_missing_input_raises - FileNotFoundError: [Errno 2] No such file or directory: '/tmp/pytest-of-root/pytest-0/test_missing_input_raises0/nope.png'

**What I got:** the code now raises different exceptions than the tests expected (`RuntimeError` from the worker's error file, `FileNotFoundError` when copying the input), so the expected exception types in the tests had to change.

### What I had to fix by hand (Q7)

- fix method names, that ai didn't have
- The AI test that was wrong, and how I fixed it (assignment deliverable): test_psnr_identical_images_give_99(mj) was kept test_psnr_identical_images_give_infinity(mj), even tho ai was the one who told me to change my code to 99 because json doesn't have infinity

---

## Q8: README + architecture

### Prompt 1

> make a readme for my project. generate a mermaid architecture for my code. the readme must have: what it does, how to run it, curl examples for each endpoint

**What I got:** `README.md` with what the service does, an endpoint table, a Mermaid architecture diagram, how the containers talk, how to run it, curl examples for each endpoint, how to run the tests and a troubleshooting section.

### What I had to fix by hand (Q8)

- nothing. Mermaid diagramm is good and README is understandable

---

## Q9: AI review of the infrastructure

### Prompt 1
> *sent the dockerfiles and compose file as stated in the exercise*
> do the ai review from question 9

**What I got:** the file I saved under practice1/AI_REVIEW.md

- I checked out the suggestions and filled the `Verdict` column myself after applying/not applying the suggestion.
---

## Q10: AI as attacker

Not done yet.

- TODO

---

## This file

### Prompt 1

> write the prompts.md based on what i asked you to do. i will fill in what i changed

**What I got:** this file.
