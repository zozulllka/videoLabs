# Seminar 1 Question 6)
import numpy as np

# Standard JPEG luminance quantization table (quality 50)
JPEG_LUMA = np.array([
    [16, 11, 10, 16,  24,  40,  51,  61],
    [12, 12, 14, 19,  26,  58,  60,  55],
    [14, 13, 16, 24,  40,  57,  69,  56],
    [14, 17, 22, 29,  51,  87,  80,  62],
    [18, 22, 37, 56,  68, 109, 103,  77],
    [24, 35, 55, 64,  81, 104, 113,  92],
    [49, 64, 78, 87, 103, 121, 120, 101],
    [72, 92, 95, 98, 112, 100, 103,  99],
])

class BlockCodec:
    N = 8

    def __init__(self, quality=50):
        self.set_quality(quality)
        # orthonormal DCT-II matrix: C[k, n] = a(k) * cos((2n+1) * k * pi / 2N)
        n = np.arange(self.N)
        k = n.reshape(-1, 1)
        self.C = np.cos((2*n + 1) * k * np.pi / (2*self.N))
        self.C[0] *= np.sqrt(1 / self.N)
        self.C[1:] *= np.sqrt(2 / self.N)

    def set_quality(self, quality):
        if not 1 <= quality <= 100:
            raise ValueError("quality must be in 1..100")
        self.quality = quality
        # IJG quality scaling
        scale = 5000 / quality if quality < 50 else 200 - 2*quality
        self.Q = np.clip((JPEG_LUMA * scale + 50) // 100, 1, 255)

    # 2D DCT-II and its inverse: C @ X @ C.T
    def dct(self, block):
        return self.C @ (block - 128.0) @ self.C.T      # level shift like JPEG

    def idct(self, coeffs):
        return self.C.T @ coeffs @ self.C + 128.0

    def quantize(self, coeffs):
        return np.round(coeffs / self.Q).astype(int)

    def dequantize(self, q):
        return q * self.Q

    def encode(self, block):
        return self.quantize(self.dct(block))

    def decode(self, q):
        return np.clip(np.round(self.idct(self.dequantize(q))), 0, 255)
