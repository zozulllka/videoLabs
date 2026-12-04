import numpy as np
from skimage.metrics import structural_similarity

from services.dwt import DWT
from services.mini_jpeg import MiniJPEG
from services.rle import RLE

BYTES_PER_SYMBOL = 2  # one (run, value) pair; same for both codecs

mj = MiniJPEG()
dwt = DWT()
rle = RLE()


def ssim(original, decoded):
    return float(structural_similarity(original, decoded, data_range=255))


def jpeg_at_quality(gray, quality):
    decoded, symbols = mj.mini_jpeg(gray, quality)
    return np.clip(decoded, 0, 255), symbols * BYTES_PER_SYMBOL


def dwt_at_step(gray, step):
    h, w = gray.shape
    bands = dwt.encode(gray)  # LL, LH, HL, HH
    quantized = [np.round(b / step) for b in bands]
    symbols = sum(len(rle.encode(q.astype(int).flatten().tolist())) for q in quantized)
    decoded = dwt.decode(*[q * step for q in quantized])[:h, :w]  # crop odd-size padding
    return np.clip(decoded, 0, 255), symbols * BYTES_PER_SYMBOL


def match_jpeg(gray, target_bytes):
    """Highest quality whose size still fits (size grows with quality)."""
    lo, hi = 1, 100
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        decoded, size = jpeg_at_quality(gray, mid)
        if size <= target_bytes:
            best = (decoded, size, mid)
            lo = mid + 1
        else:
            hi = mid - 1
    if best is None:  # even quality 1 is too big: report it anyway
        decoded, size = jpeg_at_quality(gray, 1)
        best = (decoded, size, 1)
    return best


def match_dwt(gray, target_bytes):
    """Smallest step whose size still fits (size shrinks as the step grows)."""
    lo, hi = 0.5, 500.0
    best = None
    for _ in range(12):
        mid = (lo + hi) / 2
        decoded, size = dwt_at_step(gray, mid)
        if size <= target_bytes:
            best = (decoded, size, mid)
            hi = mid  # fits, so try a finer step for better quality
        else:
            lo = mid
    if best is None:  # even the coarsest step is too big: report it anyway
        decoded, size = dwt_at_step(gray, hi)
        best = (decoded, size, hi)
    return best


def run_battle(gray, target_bytes):
    results = {}
    for name, match in (("jpeg", match_jpeg), ("jpeg2000", match_dwt)):
        decoded, size, param = match(gray, target_bytes)
        results[name] = {
            "size_bytes": size,
            "parameter": float(param),
            "psnr": float(mj.psnr(gray, decoded)),
            "ssim": ssim(gray, decoded),
        }
    return results
