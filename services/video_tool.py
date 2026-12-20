import json
import os
import tempfile

from services.image_tool import _run_job

HEIGHTS = {"240p": 240, "360p": 360, "480p": 480, "720p": 720, "1080p": 1080}
VIDEO_TIMEOUT = 120  # encoding takes much longer than an image resize

CONVERT_EXT = {"vp8": "webm", "vp9": "webm", "h265": "mp4", "av1": "mp4"}
CONVERT_TIMEOUT = 300  # VP9 and AV1 encode slowly

HLS_TIMEOUT = 120

class VideoTool:
    def change_resolution(self, resolution, start, duration, out_path, bitrate=None, source=None):
        """Cut a clip and re-encode it at the given height.
        With bitrate (kb/s) it targets that bitrate instead of constant quality.
        With source (a file path) it works on that video instead of the server's Big Buck Bunny."""
        args = [HEIGHTS[resolution], start, duration]
        if bitrate is not None:
            args.append(bitrate)
        _run_job(source, out_path, "video", *args, out_ext="mp4", timeout=VIDEO_TIMEOUT)

    def change_chroma(self, subsampling, start, duration, out_path):
        """Cut `duration` seconds from `start` and re-encode with the given chroma subsampling."""
        _run_job(None, out_path, "vchroma", subsampling, start, duration,
                 out_ext="mp4", timeout=VIDEO_TIMEOUT)

    def info(self):
        """Run ffprobe on the server-side video and return a summary of the result."""
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "info.json")
            _run_job(None, out_path, "probe", out_ext="json")
            with open(out_path) as f:
                return summarize(json.load(f))

    def package(self, start, out_path):
        """20 s clip: video + AAC mono, MP3 stereo and AC3 audio tracks in one MP4."""
        _run_job(None, out_path, "package", start, out_ext="mp4", timeout=VIDEO_TIMEOUT)

    def tracks(self, in_path):
        """Run ffprobe on an uploaded file and list its tracks."""
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "tracks.json")
            _run_job(in_path, out_path, "tracks", out_ext="json")
            with open(out_path) as f:
                return list_tracks(json.load(f))

    def show_vectors(self, mode, start, duration, out_path):
        """Clip with macroblock outlines and/or motion vectors drawn on it."""
        _run_job(None, out_path, "vectors", mode, start, duration,
                 out_ext="mp4", timeout=VIDEO_TIMEOUT)

    def yuv_histogram(self, start, duration, out_path):
        """Clip with the YUV histogram overlaid in the corner."""
        _run_job(None, out_path, "histogram", start, duration,
                 out_ext="mp4", timeout=VIDEO_TIMEOUT)

    def gop(self, g, bf, start):
        """Encode a 10 s clip with the given -g and -bf and report its frame types and sizes."""
        with tempfile.TemporaryDirectory() as tmp:
            out_path = os.path.join(tmp, "gop.json")
            _run_job(None, out_path, "gop", g, bf, start, out_ext="json", timeout=VIDEO_TIMEOUT)
            with open(out_path) as f:
                return {"g": g, "bf": bf, **summarize_gop(json.load(f))}

    def convert(self, in_path, codec, duration, out_path):
        """Convert the first `duration` seconds of any video to VP8, VP9, H.265 or AV1."""
        _run_job(in_path, out_path, "convert", codec, duration,
                 out_ext=CONVERT_EXT[codec], timeout=CONVERT_TIMEOUT)

    def package_hls(self, rungs_tar, out_path):
        """Package the rendition MP4s inside rungs_tar as HLS; the result comes back as a tar."""
        _run_job(rungs_tar, out_path, "hls", out_ext="tar", timeout=HLS_TIMEOUT)


def summarize(probe):
    """Pick the useful fields out of ffprobe's JSON (-show_format -show_streams)."""
    video = next(s for s in probe["streams"] if s["codec_type"] == "video")
    audio = next((s for s in probe["streams"] if s["codec_type"] == "audio"), None)

    num, den = video["avg_frame_rate"].split("/")
    fps = round(int(num) / int(den), 3) if int(den) else None

    fmt = probe["format"]
    return {
        "container": fmt["format_long_name"],
        "duration_s": float(fmt["duration"]),
        "size_bytes": int(fmt["size"]),
        "bitrate_bps": int(fmt["bit_rate"]) if "bit_rate" in fmt else None,
        "video": {
            "codec": video["codec_name"],
            "profile": video.get("profile"),
            "level": video.get("level"),
            "width": video["width"],
            "height": video["height"],
            "pix_fmt": video["pix_fmt"],
            "fps": fps,
        },
        "audio": None if audio is None else {
            "codec": audio["codec_name"],
            "sample_rate_hz": int(audio["sample_rate"]),
            "channels": audio["channels"],
        },
    }

def list_tracks(probe):
    """Turn ffprobe's JSON (-show_format -show_streams) into a list of tracks."""
    tracks = []
    for s in probe["streams"]:
        track = {
            "index": s["index"],
            "type": s["codec_type"],
            "codec": s.get("codec_name"),
            "title": s.get("tags", {}).get("title"),
        }
        if s["codec_type"] == "video":
            track["resolution"] = f'{s["width"]}x{s["height"]}'
        if s["codec_type"] == "audio":
            track["channels"] = s["channels"]
        tracks.append(track)
    return {
        "container": probe["format"]["format_name"],
        "track_count": len(tracks),
        "tracks": tracks,
    }

def summarize_gop(probe):
    """Frame types and sizes from ffprobe's JSON (frame=pict_type,pkt_size)."""
    frames = probe["frames"]
    types = "".join(f["pict_type"] for f in frames)
    sizes = [int(f["pkt_size"]) for f in frames]

    by_type = {}
    for t in "IPB":
        t_sizes = [s for ty, s in zip(types, sizes) if ty == t]
        if t_sizes:
            by_type[t] = {
                "count": len(t_sizes),
                "avg_bytes": round(sum(t_sizes) / len(t_sizes)),
                "total_bytes": sum(t_sizes),
            }
    return {
        "frame_count": len(frames),
        "types": types,
        "sizes": sizes,
        "total_bytes": sum(sizes),
        "by_type": by_type,
    }
