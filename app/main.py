import io
import os
import tempfile
from typing import Literal

import numpy as np
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import Response
from PIL import Image
from pydantic import BaseModel, Field

from services.color import ColorTranslator
from services.image_tool import ImageTool
from services.mini_jpeg import MiniJPEG
from services import battle as battle_service

app = FastAPI()


@app.get("/health")
def health():
    return {"status": "ok"}

color = ColorTranslator()
mj = MiniJPEG()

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
