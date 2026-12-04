# Seminar 1 Question 9)
import pywt

class DWT:
    def __init__(self, wavelet="haar"):
        self.wavelet = wavelet

    def encode(self, image):
        # LL = low-pass both ways
        # LH = horizontal edges, HL = vertical edges, HH = diagonal edges
        LL, (LH, HL, HH) = pywt.dwt2(image, self.wavelet)
        return LL, LH, HL, HH

    def decode(self, LL, LH, HL, HH):
        return pywt.idwt2((LL, (LH, HL, HH)), self.wavelet)
