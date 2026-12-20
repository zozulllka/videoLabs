import json
import os
import shutil
import tarfile
import tempfile
import zipfile
from pathlib import Path


class Ladder:
    # (resolution, target video bitrate in kb/s): your ladder
    RUNGS = [("1080p", 5000), ("720p", 3000), ("480p", 1500), ("360p", 800)]

    def __init__(self, video_tool):
        self.video_tool = video_tool

    def _encode_rungs(self, start, duration, out_dir, source=None, progress=None):
        """Encode every rung with the video tool; return one manifest entry per rung."""
        manifest = []
        for i, (resolution, kbps) in enumerate(self.RUNGS):
            if progress:
                progress(i, f"Encoding {resolution} ({i + 1} of {len(self.RUNGS)})")
            path = os.path.join(out_dir, f"bbb_{resolution}.mp4")
            self.video_tool.change_resolution(
                resolution, start, duration, path, bitrate=kbps, source=source)
            size = os.path.getsize(path)
            manifest.append({
                "file": os.path.basename(path),
                "resolution": resolution,
                "target_kbps": kbps,
                "size_bytes": size,
                "actual_kbps": round(size * 8 / duration / 1000),
            })
        return manifest

    def build_zip(self, start, duration, zip_path):
        """The ladder as a ZIP of MP4 files plus a ladder.json manifest."""
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self._encode_rungs(start, duration, tmp)
            with zipfile.ZipFile(zip_path, "w") as zf:
                for entry in manifest:
                    zf.write(os.path.join(tmp, entry["file"]), entry["file"])
                zf.writestr("ladder.json", json.dumps(manifest, indent=2))
        return manifest

    def build_hls(self, start, duration, hls_dir, source=None, progress=None):
        """The ladder as HLS: package it in the FFmpeg container and unpack the result into hls_dir."""
        with tempfile.TemporaryDirectory() as tmp:
            manifest = self._encode_rungs(start, duration, tmp, source, progress)

            if progress:
                progress(len(self.RUNGS), "Packaging for streaming")
            rungs_tar = os.path.join(tmp, "rungs.tar")
            with tarfile.open(rungs_tar, "w") as tf:
                for entry in manifest:
                    tf.add(os.path.join(tmp, entry["file"]), arcname=entry["file"])

            hls_tar = os.path.join(tmp, "hls.tar")
            self.video_tool.package_hls(rungs_tar, hls_tar)

            for item in Path(hls_dir).iterdir():  # replace the previous ladder
                shutil.rmtree(item) if item.is_dir() else item.unlink()
            with tarfile.open(hls_tar) as tf:
                tf.extractall(hls_dir, filter="data")
        return manifest
