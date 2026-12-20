import io
import os
import tempfile
from typing import Literal

import numpy as np
from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import Response
from PIL import Image
from pydantic import BaseModel, Field

from services.color import ColorTranslator
from services.image_tool import ImageTool
from services.mini_jpeg import MiniJPEG
from services import battle as battle_service
from services.video_tool import CONVERT_EXT, VideoTool

app = FastAPI()

MAX_CONVERT_UPLOAD = 100 * 1024 * 1024  # 100 MB

@app.get("/health")
def health():
    return {"status": "ok"}

color = ColorTranslator()
mj = MiniJPEG()
video_tool = VideoTool()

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
