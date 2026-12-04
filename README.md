# videoLabs

A FastAPI service that wraps the video-coding experiments from Seminar 1:

- color conversion (RGB to YUV)
- image resize and chroma subsampling (4:4:4 / 4:2:2 / 4:2:0), done by FFmpeg
- a mini-JPEG codec (DCT, quantization, zigzag, RLE) that reports its size and PSNR
- a "battle": mini-JPEG vs JPEG2000 at the same target file size, compared by PSNR and SSIM

The app runs in one container and FFmpeg runs in a second one. They exchange files through a shared Docker volume.

## Assignment structure
After practice 1 the code is organized in modules but on top of the file it says to which question the code belongs.
If a question requires a written answer, screenshots or output images, they are saved in the folder named after the assignment (e.g. seminar1). The written answers are in a file `written_answers.md` and the images are saved in folders with question numbers in the name.

*Unfortunately I did not have time to fix what didn't work after question 10 :(*


## Endpoints

| Method | Path | Input | Output |
|---|---|---|---|
| GET | `/health` | none | `{"status": "ok"}` |
| POST | `/color/rgb-to-yuv` | JSON `r`, `g`, `b` (0 to 255) | JSON `y`, `u`, `v` |
| POST | `/image/resize` | image + `factor` (+ optional `flags`) | resized JPEG |
| POST | `/image/chroma` | image + `subsampling` | JPEG with that chroma subsampling |
| POST | `/jpeg/encode` | image + `quality` (1 to 100) | JSON `symbols`, `psnr` |
| POST | `/battle` | image + `target_bytes` | JSON with size, PSNR and SSIM per codec |

Interactive documentation (Swagger UI) is served at `http://localhost:8000/docs`.

## Architecture

```mermaid
flowchart TB
    client["Client<br/>curl or Swagger UI at /docs"]

    subgraph compose["docker compose"]
        subgraph api["api container: FastAPI, port 8000"]
            main["app/main.py<br/>endpoints"]
            color["services/color.py<br/>ColorTranslator"]
            imgtool["services/image_tool.py<br/>ImageTool"]
            mjpeg["services/mini_jpeg.py<br/>MiniJPEG"]
            battle["services/battle.py<br/>run_battle"]
            dwt["services/dwt.py<br/>DWT"]
            codec["services/block_codec.py<br/>BlockCodec: DCT + quantization"]
            zz["services/zigzag.py<br/>Zigzag"]
            rle["services/rle.py<br/>RLE"]
        end

        vol[("shared volume<br/>/shared")]

        subgraph ff["ffmpeg container"]
            worker["worker.sh<br/>watches /shared for jobs"]
            ffmpeg["ffmpeg"]
        end
    end

    client -->|HTTP| main
    main -->|"/color/rgb-to-yuv"| color
    main -->|"/image/resize, /image/chroma"| imgtool
    main -->|"/jpeg/encode"| mjpeg
    main -->|"/battle"| battle
    battle --> mjpeg
    battle --> dwt
    battle --> rle
    mjpeg --> codec
    mjpeg --> zz
    mjpeg --> rle
    imgtool -->|"input file + job"| vol
    vol -->|"input file + job"| worker
    worker --> ffmpeg
    ffmpeg -->|"output file + done marker"| vol
    vol -->|"output file"| imgtool
```

### How the containers talk

`/image/resize` and `/image/chroma` need FFmpeg, which is not installed in the API container. For each request:

1. `ImageTool` copies the input image to `/shared` and writes a small job file (operation + parameters).
2. `worker.sh` in the FFmpeg container picks up the job, validates its parameters, runs FFmpeg and writes the output next to the input, followed by a `.done` marker (or an `.err` file if FFmpeg failed).
3. `ImageTool` waits for the marker (30 second timeout), reads the output, returns it and cleans up the job's files.

### How `/battle` compares the codecs

Each codec is searched with a binary search until its size is as close as possible to `target_bytes` without going over: `quality` (1 to 100) for the mini-JPEG, and a quantization step for the wavelet codec (Haar DWT + quantization + RLE, standing in for JPEG2000). The result reports the parameter that was chosen, plus PSNR and SSIM against the original.

Size is estimated as the number of RLE symbols times 2 bytes (one run/value pair), using the same estimate for both codecs. These are not real file sizes.

## Requirements

- Docker Desktop (or Docker Engine with the Compose plugin). Nothing else needs to be installed.

## How to run

```bash
git clone https://github.com/zozulllka/videoLabs.git
cd videoLabs
docker compose up --build
```

Wait until the log shows that Uvicorn is running on `0.0.0.0:8000`, then open <http://localhost:8000/docs>.

To stop: press Ctrl+C, then remove the containers with:

```bash
docker compose down
```

## curl examples

The image examples assume a file called `photo.jpg` (JPG or PNG) in the folder where you run the command. For `/jpeg/encode` and `/battle`, use an image of about 512x512 pixels or smaller, because the mini-JPEG is written in pure Python and is slow on large images.

### GET /health

```bash
curl http://localhost:8000/health
```

```json
{"status":"ok"}
```

### POST /color/rgb-to-yuv

```bash
curl -X POST http://localhost:8000/color/rgb-to-yuv \
  -H "Content-Type: application/json" \
  -d '{"r": 255, "g": 0, "b": 0}'
```

```json
{"y":76,"u":-37,"v":157}
```

Each of `r`, `g`, `b` must be an integer from 0 to 255, otherwise the API answers with a 422 error.

### POST /image/resize

Downscales the image by `1/factor`. `flags` is optional and sets the scaling algorithm: `bilinear`, `bicubic`, `lanczos` or `neighbor`.

```bash
curl -X POST http://localhost:8000/image/resize \
  -F "file=@photo.jpg" \
  -F "factor=2" \
  -F "flags=bicubic" \
  -o resized.jpg
```

### POST /image/chroma

`subsampling` is one of `4:4:4`, `4:2:2` or `4:2:0`.

```bash
curl -X POST http://localhost:8000/image/chroma \
  -F "file=@photo.jpg" \
  -F "subsampling=4:2:0" \
  -o chroma.jpg
```

Both image endpoints return a JPEG.

### POST /jpeg/encode

Runs the mini-JPEG round trip (encode, then decode) on a grayscale version of the image. `quality` is optional (default 50, range 1 to 100).

```bash
curl -X POST http://localhost:8000/jpeg/encode \
  -F "file=@photo.jpg" \
  -F "quality=50"
```

| Field | Meaning |
|---|---|
| `symbols` | number of RLE symbols produced (the size measure) |
| `psnr` | PSNR in dB between the original and the decoded image (99.0 means identical) |

### POST /battle

`target_bytes` is the size budget each codec has to fit into.

```bash
curl -X POST http://localhost:8000/battle \
  -F "file=@photo.jpg" \
  -F "target_bytes=20000"
```

The response has the requested `target_bytes` plus one object for `jpeg` and one for `jpeg2000`:

| Field | Meaning |
|---|---|
| `size_bytes` | estimated size the codec ended up with (at most `target_bytes`, unless even its lowest setting is larger) |
| `parameter` | quality (for `jpeg`) or quantization step (for `jpeg2000`) that was chosen |
| `psnr` | PSNR in dB against the original (higher is better) |
| `ssim` | structural similarity, 0 to 1 (higher is better) |

## Tests

```bash
docker compose build
docker compose run --rm api pytest
```

Rebuild first after every code change, because the code and tests are copied into the image at build time. Running the tests also starts the FFmpeg container, so the image endpoint tests go through the real worker. A coverage report is printed at the end. Add `-rs` to see which tests were skipped and why.


## Troubleshooting

- **`failed to connect to the docker API`**: Docker Desktop is not running. Start it and wait until it says the engine is running.
- **Port 8000 already in use**: change the mapping in `docker-compose.yml` (for example `"8080:8000"`) and open `localhost:8080/docs`.
- **Image endpoints time out or return a 500 error**: the FFmpeg container is probably not running. Check with `docker compose ps` and `docker compose logs ffmpeg`.
- **`/bin/sh^M: bad interpreter` in the ffmpeg logs**: `ffmpeg/worker.sh` was saved with Windows line endings. Convert it to LF line endings and rebuild.
