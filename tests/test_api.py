import io

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from services.video_tool import VideoTool

client = TestClient(app)


def make_image(width=64, height=64):
    """Small gradient JPEG built in memory, so no fixture files are needed."""
    x = np.tile(np.linspace(0, 255, width), (height, 1))
    y = np.tile(np.linspace(0, 255, height), (width, 1)).T
    rgb = np.stack([x, y, (x + y) / 2], axis=-1).astype("uint8")
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, format="JPEG")
    return buf.getvalue()


def upload(data=None):
    return {"file": ("test.jpg", data or make_image(), "image/jpeg")}


# /health

def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


# /color/rgb-to-yuv

def test_rgb_to_yuv_red():
    r = client.post("/color/rgb-to-yuv", json={"r": 255, "g": 0, "b": 0})
    assert r.status_code == 200
    assert r.json() == {"y": 76, "u": -37, "v": 157}


def test_rgb_to_yuv_out_of_range():
    r = client.post("/color/rgb-to-yuv", json={"r": 300, "g": 0, "b": 0})
    assert r.status_code == 422


# /image/resize

def test_resize_halves_the_image():
    r = client.post("/image/resize", files=upload(), data={"factor": 2})
    assert r.status_code == 200
    assert Image.open(io.BytesIO(r.content)).size == (32, 32)


def test_resize_rejects_zero_factor():
    r = client.post("/image/resize", files=upload(), data={"factor": 0})
    assert r.status_code == 422


def test_resize_requires_a_file():
    r = client.post("/image/resize", data={"factor": 2})
    assert r.status_code == 422


# /image/chroma

@pytest.mark.parametrize("subsampling", ["4:4:4", "4:2:2", "4:2:0"])
def test_chroma_returns_same_size_image(subsampling):
    r = client.post("/image/chroma", files=upload(), data={"subsampling": subsampling})
    assert r.status_code == 200
    assert Image.open(io.BytesIO(r.content)).size == (64, 64)


def test_chroma_rejects_unknown_subsampling():
    r = client.post("/image/chroma", files=upload(), data={"subsampling": "4:1:1"})
    assert r.status_code == 422


# /jpeg/encode

def test_jpeg_encode_returns_symbols_and_psnr():
    r = client.post("/jpeg/encode", files=upload(), data={"quality": 50})
    assert r.status_code == 200
    body = r.json()
    assert body["symbols"] > 0
    assert body["psnr"] > 20


def test_jpeg_higher_quality_gives_higher_psnr():
    low = client.post("/jpeg/encode", files=upload(), data={"quality": 10}).json()
    high = client.post("/jpeg/encode", files=upload(), data={"quality": 90}).json()
    assert high["psnr"] > low["psnr"]


def test_jpeg_encode_rejects_bad_quality():
    r = client.post("/jpeg/encode", files=upload(), data={"quality": 0})
    assert r.status_code == 422


# /battle

def test_battle_both_codecs_respect_the_target():
    # use quality 50's size as a target that both codecs can realistically meet
    symbols = client.post("/jpeg/encode", files=upload(), data={"quality": 50}).json()["symbols"]
    target = symbols * 2

    r = client.post("/battle", files=upload(), data={"target_bytes": target})
    assert r.status_code == 200
    body = r.json()
    for codec in ("jpeg", "jpeg2000"):
        assert body[codec]["size_bytes"] <= target
        assert body[codec]["psnr"] > 0
        assert 0 < body[codec]["ssim"] <= 1


def test_battle_requires_a_target():
    r = client.post("/battle", files=upload())
    assert r.status_code == 422


def test_video_resolution_rejects_unknown_option():
    r = client.post("/video/resolution", data={"resolution": "999p"})
    assert r.status_code == 422


def test_video_resolution_rejects_long_duration():
    r = client.post("/video/resolution", data={"duration": 300})
    assert r.status_code == 422


def test_video_tool_sends_the_right_job(monkeypatch):
    calls = []
    monkeypatch.setattr("services.video_tool._run_job", lambda *a, **k: calls.append((a, k)))
    VideoTool().change_resolution("720p", 30, 10, "out.mp4")
    assert calls == [((None, "out.mp4", "video", 720, 30, 10), {"out_ext": "mp4", "timeout": 120})]
