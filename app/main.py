import io
import os
import tempfile
from typing import Literal
import uuid

import numpy as np
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import Response, FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel, Field
from pathlib import Path

from services.color import ColorTranslator
from services.image_tool import ImageTool
from services.mini_jpeg import MiniJPEG
from services import battle as battle_service
from services.video_tool import CONVERT_EXT, VideoTool
from services.ladder import Ladder
from services.jobs import JobStore

app = FastAPI()

HLS_DIR = Path(os.environ.get("HLS_DIR", "/tmp/hls"))
HLS_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/hls", StaticFiles(directory=HLS_DIR), name="hls")

MAX_CONVERT_UPLOAD = 100 * 1024 * 1024  # 100 MB

@app.get("/health")
def health():
    return {"status": "ok"}

color = ColorTranslator()
mj = MiniJPEG()
video_tool = VideoTool()
ladder = Ladder(video_tool)

class RGB(BaseModel):
    r: int = Field(ge=0, le=255)
    g: int = Field(ge=0, le=255)
    b: int = Field(ge=0, le=255)


@app.post("/color/rgb-to-yuv")
def rgb_to_yuv(rgb: RGB):
    (y, u, v) = color.rgb_to_yuv(rgb.r, rgb.g, rgb.b)
    return {"y": y, "u": u, "v": v}


@app.post("/image/resize")
async def resize(
    file: UploadFile = File(...),
    factor: int = Form(2, gt=0)
):
    data = await file.read()
    with tempfile.TemporaryDirectory() as tmp:
        in_path = os.path.join(tmp, "in.jpg")
        out_path = os.path.join(tmp, "out.jpg")
        with open(in_path, "wb") as f:
            f.write(data)
        image_tool = ImageTool(in_path)
        image_tool.resize(factor, out_path)
        with open(out_path, "rb") as f:
            result = f.read()
    return Response(content=result, media_type="image/jpeg")


@app.post("/image/chroma")
async def chroma(
    file: UploadFile = File(...),
    subsampling: Literal["4:4:4", "4:2:2", "4:2:0"] = Form(...),
):
    data = await file.read()
    with tempfile.TemporaryDirectory() as tmp:
        in_path = os.path.join(tmp, "in.jpg")
        out_path = os.path.join(tmp, "out.jpg")
        with open(in_path, "wb") as f:
            f.write(data)
        image_tool = ImageTool(in_path)
        image_tool.chroma_subsample(out_path, subsampling)
        with open(out_path, "rb") as f:
            result = f.read()
    return Response(content=result, media_type="image/jpeg")


@app.post("/jpeg/encode")
async def jpeg_encode(
    file: UploadFile = File(...),
    quality: int = Form(50, ge=1, le=100),
):
    mj = MiniJPEG()
    data = await file.read()
    original = np.array(Image.open(io.BytesIO(data)).convert("L"), dtype=float)
    decoded, symbols = mj.mini_jpeg(original, quality)
    return {"symbols": symbols, "psnr": float(mj.psnr(original, decoded))}


@app.post("/battle")
def battle(
    file: UploadFile = File(...),
    target_bytes: int = Form(..., gt=0),
):
    data = file.file.read()
    gray = np.array(Image.open(io.BytesIO(data)).convert("L"), dtype=float)
    return {"target_bytes": target_bytes, **battle_service.run_battle(gray, target_bytes)}

@app.post("/video/resolution")
def video_resolution(
    resolution: Literal["240p", "360p", "480p", "720p", "1080p"] = Form("360p"),
    start: int = Form(0, ge=0, le=550),
    duration: int = Form(10, ge=1, le=30),
):
    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "out.mp4")
        try:
            video_tool.change_resolution(resolution, start, duration, out_path)
        except TimeoutError:
            raise HTTPException(504, "video processing timed out")
        except RuntimeError:
            raise HTTPException(502, "video processing failed")
        with open(out_path, "rb") as f:
            data = f.read()
    return Response(
        content=data,
        media_type="video/mp4",
        headers={"Content-Disposition": f'attachment; filename="bbb_{resolution}.mp4"'},
    )
@app.post("/video/chroma")
def video_chroma(
    subsampling: Literal["4:4:4", "4:2:2", "4:2:0"] = Form(...),
    start: int = Form(0, ge=0, le=550),
    duration: int = Form(10, ge=1, le=30),
):
    name = subsampling.replace(":", "")
    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "out.mp4")
        try:
            video_tool.change_chroma(subsampling, start, duration, out_path)
        except TimeoutError:
            raise HTTPException(504, "video processing timed out")
        except RuntimeError:
            raise HTTPException(502, "video processing failed")
        with open(out_path, "rb") as f:
            data = f.read()
    return Response(
        content=data,
        media_type="video/mp4",
        headers={"Content-Disposition": f'attachment; filename="bbb_{name}.mp4"'},
    )

@app.get("/video/info")
def video_info():
    try:
        return video_tool.info()
    except TimeoutError:
        raise HTTPException(504, "video processing timed out")
    except RuntimeError:
        raise HTTPException(502, "video processing failed")

@app.post("/video/package")
def video_package(start: int = Form(0, ge=0, le=550)):
    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "out.mp4")
        try:
            video_tool.package(start, out_path)
        except TimeoutError:
            raise HTTPException(504, "video processing timed out")
        except RuntimeError:
            raise HTTPException(502, "video processing failed")
        with open(out_path, "rb") as f:
            data = f.read()
    return Response(
        content=data,
        media_type="video/mp4",
        headers={"Content-Disposition": 'attachment; filename="bbb_4tracks.mp4"'},
    )

MAX_TRACKS_UPLOAD = 100 * 1024 * 1024  # 100 MB


@app.post("/video/tracks")
def video_tracks(file: UploadFile = File(...)):
    with tempfile.TemporaryDirectory() as tmp:
        in_path = os.path.join(tmp, "in.mp4")
        size = 0
        with open(in_path, "wb") as f:
            while chunk := file.file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_TRACKS_UPLOAD:
                    raise HTTPException(413, "file too large")
                f.write(chunk)
        try:
            info = video_tool.tracks(in_path)
        except TimeoutError:
            raise HTTPException(504, "video processing timed out")
        except RuntimeError:
            raise HTTPException(400, "could not read this file")
    if "mp4" not in info["container"].split(","):
        raise HTTPException(415, "not an MP4 file")
    return info

@app.post("/video/vectors")
def video_vectors(
    mode: Literal["both", "vectors", "blocks"] = Form("both"),
    start: int = Form(0, ge=0, le=550),
    duration: int = Form(5, ge=1, le=20),
):
    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "out.mp4")
        try:
            video_tool.show_vectors(mode, start, duration, out_path)
        except TimeoutError:
            raise HTTPException(504, "video processing timed out")
        except RuntimeError:
            raise HTTPException(502, "video processing failed")
        with open(out_path, "rb") as f:
            data = f.read()
    return Response(
        content=data,
        media_type="video/mp4",
        headers={"Content-Disposition": f'attachment; filename="bbb_{mode}.mp4"'},
    )

@app.post("/video/histogram")
def video_histogram(
    start: int = Form(0, ge=0, le=550),
    duration: int = Form(5, ge=1, le=20),
):
    with tempfile.TemporaryDirectory() as tmp:
        out_path = os.path.join(tmp, "out.mp4")
        try:
            video_tool.yuv_histogram(start, duration, out_path)
        except TimeoutError:
            raise HTTPException(504, "video processing timed out")
        except RuntimeError:
            raise HTTPException(502, "video processing failed")
        with open(out_path, "rb") as f:
            data = f.read()
    return Response(
        content=data,
        media_type="video/mp4",
        headers={"Content-Disposition": 'attachment; filename="bbb_yuv_histogram.mp4"'},
    )

@app.post("/video/gop")
def video_gop(
    g: int = Form(30, ge=1, le=600),
    bf: int = Form(2, ge=0, le=16),
    start: int = Form(0, ge=0, le=550),
):
    try:
        return video_tool.gop(g, bf, start)
    except TimeoutError:
        raise HTTPException(504, "video processing timed out")
    except RuntimeError:
        raise HTTPException(502, "video processing failed")

def save_upload(file, path, max_bytes):
    """Stream an upload to disk in 1 MB chunks, refusing files over max_bytes."""
    size = 0
    with open(path, "wb") as f:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > max_bytes:
                raise HTTPException(413, "file too large")
            f.write(chunk)


@app.post("/video/convert")
def video_convert(
    file: UploadFile = File(...),
    codec: Literal["vp8", "vp9", "h265", "av1"] = Form(...),
    duration: int = Form(10, ge=1, le=30),
):
    ext = CONVERT_EXT[codec]
    with tempfile.TemporaryDirectory() as tmp:
        in_path = os.path.join(tmp, "in.video")
        out_path = os.path.join(tmp, f"out.{ext}")
        save_upload(file, in_path, MAX_CONVERT_UPLOAD)
        try:
            video_tool.convert(in_path, codec, duration, out_path)
        except TimeoutError:
            raise HTTPException(504, "conversion timed out")
        except RuntimeError:
            raise HTTPException(400, "could not convert this file")
        with open(out_path, "rb") as f:
            data = f.read()
    return Response(
        content=data,
        media_type=f"video/{ext}",
        headers={"Content-Disposition": f'attachment; filename="converted_{codec}.{ext}"'},
    )

@app.post("/video/ladder")
def video_ladder(
    start: int = Form(0, ge=0, le=550),
    duration: int = Form(10, ge=1, le=20),
):
    with tempfile.TemporaryDirectory() as tmp:
        zip_path = os.path.join(tmp, "ladder.zip")
        try:
            ladder.build_zip(start, duration, zip_path)
        except TimeoutError:
            raise HTTPException(504, "video processing timed out")
        except RuntimeError:
            raise HTTPException(502, "video processing failed")
        with open(zip_path, "rb") as f:
            data = f.read()
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": 'attachment; filename="bbb_ladder.zip"'},
    )


@app.post("/video/hls")
def video_hls(
    start: int = Form(0, ge=0, le=500),
    duration: int = Form(30, ge=10, le=60),
):
    try:
        manifest = ladder.build_hls(start, duration, HLS_DIR)
    except TimeoutError:
        raise HTTPException(504, "video processing timed out")
    except RuntimeError:
        raise HTTPException(502, "video processing failed")
    return {"master_playlist": "/hls/master.m3u8", "player": "/player", "rungs": manifest}


@app.get("/player")
def player():
    return FileResponse(Path(__file__).parent / "static" / "player.html")


jobs = JobStore()

UPLOAD_DIR = Path(os.environ.get("UPLOAD_DIR", "/tmp/uploads"))
RESULTS_DIR = Path(os.environ.get("RESULTS_DIR", "/tmp/results"))
JOB_HLS_DIR = Path(os.environ.get("JOB_HLS_DIR", "/tmp/hls_jobs"))
for directory in (UPLOAD_DIR, RESULTS_DIR, JOB_HLS_DIR):
    directory.mkdir(parents=True, exist_ok=True)
app.mount("/results", StaticFiles(directory=RESULTS_DIR), name="results")
app.mount("/hls-jobs", StaticFiles(directory=JOB_HLS_DIR), name="hls-jobs")


def save_job_upload(file):
    """Save an upload for a background job and return its path."""
    path = UPLOAD_DIR / f"{uuid.uuid4().hex}.video"
    try:
        save_upload(file, path, MAX_CONVERT_UPLOAD)
    except HTTPException:
        path.unlink(missing_ok=True)
        raise
    return path


@app.get("/", include_in_schema=False)
def home():
    return FileResponse(Path(__file__).parent / "static" / "gui.html")


@app.post("/jobs/convert", status_code=202)
def job_convert(
    file: UploadFile = File(...),
    codec: Literal["vp8", "vp9", "h265", "av1"] = Form(...),
    duration: int = Form(10, ge=1, le=30),
):
    in_path = save_job_upload(file)
    job_id = jobs.create(total=1)
    out_path = RESULTS_DIR / f"{job_id}.{CONVERT_EXT[codec]}"

    def work(progress):
        progress(0, f"Converting to {codec.upper()}…")
        try:
            video_tool.convert(str(in_path), codec, duration, str(out_path))
        finally:
            in_path.unlink(missing_ok=True)
        return {
            "kind": "video",
            "codec": codec,
            "url": f"/results/{out_path.name}",
            "size_bytes": out_path.stat().st_size,
        }

    jobs.run(job_id, work)
    return {"job_id": job_id}


@app.post("/jobs/ladder", status_code=202)
def job_ladder(
    file: UploadFile = File(...),
    duration: int = Form(20, ge=10, le=60),
):
    in_path = save_job_upload(file)
    job_id = jobs.create(total=len(Ladder.RUNGS) + 1)
    hls_dir = JOB_HLS_DIR / job_id
    hls_dir.mkdir()

    def work(progress):
        try:
            manifest = ladder.build_hls(0, duration, hls_dir, source=str(in_path), progress=progress)
        finally:
            in_path.unlink(missing_ok=True)
        return {"kind": "hls", "url": f"/hls-jobs/{job_id}/master.m3u8", "rungs": manifest}

    jobs.run(job_id, work)
    return {"job_id": job_id}


@app.get("/jobs/{job_id}")
def job_status(job_id: str):
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "unknown job")
    return job
