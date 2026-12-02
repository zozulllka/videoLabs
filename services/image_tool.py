# Seminar 1 Question 4)
import os
import subprocess

class ImageTool:
    def __init__(self, path):
        self.path = path

    def resize(self, factor, out_path, flags=None):
        """Downscale by 1/factor using FFmpeg."""
        vf = f"scale=iw/{factor}:ih/{factor}"
        if flags:
            vf += f":flags={flags}"
        os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
        cmd = ["ffmpeg", "-y", "-i", self.path, "-vf", vf, out_path]
        subprocess.run(cmd, check=True)
