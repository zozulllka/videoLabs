# Seminar 1 Question 4)
import os
import shutil
import time
import uuid
from pathlib import Path

SHARED = Path(os.environ.get("SHARED_DIR", "/shared"))
TIMEOUT = 30


def _run_job(in_path, out_path, *job_lines, out_ext="jpg", timeout=TIMEOUT):
    """Hand a job to the FFmpeg container through the shared volume.
    in_path=None means the worker reads its own input file (the video)."""
    job_id = uuid.uuid4().hex
    if in_path is not None:
        shutil.copy(in_path, SHARED / f"{job_id}.in")

    # write under a temp name, then rename: the worker never sees a half-written job
    tmp = SHARED / f"{job_id}.tmp"
    tmp.write_text("\n".join(str(x) for x in job_lines) + "\n")
    tmp.rename(SHARED / f"{job_id}.job")

    try:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if (SHARED / f"{job_id}.done").exists():
                shutil.copy(SHARED / f"{job_id}.out.{out_ext}", out_path)
                return
            if (SHARED / f"{job_id}.err").exists():
                raise RuntimeError((SHARED / f"{job_id}.err").read_text())
            time.sleep(0.1)
        raise TimeoutError("FFmpeg container did not answer in time")
    finally:
        for f in SHARED.glob(f"{job_id}.*"):
            f.unlink(missing_ok=True)

class ImageTool:
    def __init__(self, path):
        self.path = path

    def resize(self, factor, out_path, flags=None):
        """Downscale by 1/factor using FFmpeg."""
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        _run_job(self.path, out_path, "resize", factor, flags or "")

    def chroma_subsample(self, out_path, fmt):
        _run_job(self.path, out_path, "chroma", fmt)
