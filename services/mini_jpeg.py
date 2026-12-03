# Seminar 1 Question 8)
import numpy as np

from services.block_codec import BlockCodec
from services.rle import RLE
from services.zigzag import Zigzag

class MiniJPEG:
    def mini_jpeg(self, gray, quality):
        h, w = gray.shape
        codec = BlockCodec(quality)

        # pad to a multiple of 8 by repeating the edge pixels
        padded = np.pad(gray, ((0, -h % 8), (0, -w % 8)), mode="edge")
        ph, pw = padded.shape
        result = np.zeros((ph, pw))
        symbols = 0

        rle = RLE()
        zigzag = Zigzag()

        for i in range(0, ph, 8):
            for j in range(0, pw, 8):
                block = padded[i:i+8, j:j+8]

                # encode: DCT + quantization -> zigzag -> RLE
                q = codec.encode(block)
                encoded = rle.encode(zigzag.to_list(q))
                symbols += len(encoded)

                # decode: RLE -> inverse zigzag -> dequantization + inverse DCT
                q_back = zigzag.to_matrix(rle.decode(encoded), 8, 8)
                result[i:i+8, j:j+8] = codec.decode(q_back)

        return result[:h, :w], symbols    # crop the padding off again

    def psnr(self, original, compressed):
        mse = np.mean((original - compressed) ** 2)
        if mse == 0:
            return 99.0
        return 10 * np.log10(255**2 / mse)
