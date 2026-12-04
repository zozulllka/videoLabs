import shutil
import subprocess

import numpy as np
import pytest
from PIL import Image

from services.image_tool import ImageTool, SHARED

needs_ffmpeg = pytest.mark.skipif(
    not SHARED.is_dir(),
    reason="shared volume with the FFmpeg container not available",
)


def test_init_stores_path():
    assert ImageTool("some/file.png").path == "some/file.png"


# ---- command construction, no ffmpeg needed
@pytest.fixture
def captured(monkeypatch):
    calls = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: calls.append((cmd, kw)))
    return calls

def test_resize_without_flags(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr("services.image_tool._run_job", lambda *args: calls.append(args))
    out = str(tmp_path / "out.png")
    ImageTool("in.png").resize(2, out)
    assert calls == [("in.png", out, "resize", 2, "")]


def test_resize_with_flags(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr("services.image_tool._run_job", lambda *args: calls.append(args))
    out = str(tmp_path / "out.png")
    ImageTool("in.png").resize(2, out, "lanczos")
    assert calls == [("in.png", out, "resize", 2, "lanczos")]


# ---- real ffmpeg
@pytest.fixture
def png(tmp_path):
    rng = np.random.default_rng(0)
    path = tmp_path / "in.png"
    Image.fromarray(rng.integers(0, 256, (48, 64, 3), dtype=np.uint8)).save(path)
    return path


@needs_ffmpeg
@pytest.mark.parametrize("factor, size", [(2, (32, 24)), (4, (16, 12)), (8, (8, 6))])
def test_resize_output_size(png, tmp_path, factor, size):
    out = tmp_path / "out.png"
    ImageTool(str(png)).resize(factor, str(out))
    assert Image.open(out).size == size


@needs_ffmpeg
@pytest.mark.parametrize("flags", ["bicubic", "neighbor", "lanczos", "area"])
def test_resize_with_algorithms_you_tried(png, tmp_path, flags):
    out = tmp_path / "out.png"
    ImageTool(str(png)).resize(2, str(out), flags=flags)
    assert Image.open(out).size == (32, 24)


@needs_ffmpeg
def test_neighbor_is_sharper_than_bicubic_on_noise(png, tmp_path):
    # bicubic averages neighbouring pixels (noise gets smoother), neighbor just picks pixels
    out_n, out_b = tmp_path / "n.png", tmp_path / "b.png"
    ImageTool(str(png)).resize(4, str(out_n), flags="neighbor")
    ImageTool(str(png)).resize(4, str(out_b))
    assert np.array(Image.open(out_n)).std() > np.array(Image.open(out_b)).std()


@needs_ffmpeg
def test_unknown_flag_raises(png, tmp_path):
    with pytest.raises(RuntimeError):
        ImageTool(str(png)).resize(2, str(tmp_path / "out.png"), flags="nearest")  # the name is 'neighbor'


@needs_ffmpeg
def test_missing_input_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        ImageTool(str(tmp_path / "nope.png")).resize(2, str(tmp_path / "out.png"))


@needs_ffmpeg
def test_resize_creates_missing_output_folder(png, tmp_path):
    out = tmp_path / "q4_resized" / "half.png"
    ImageTool(str(png)).resize(2, str(out))
    assert out.exists()


def test_chroma_subsample(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr("services.image_tool._run_job", lambda *args: calls.append(args))
    out = str(tmp_path / "out.png")
    ImageTool("in.png").chroma_subsample(out, "4:2:0")
    assert calls == [("in.png", out, "chroma", "4:2:0")]
