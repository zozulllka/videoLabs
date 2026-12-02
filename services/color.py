# Seminar 1 Question 2
class ColorTranslator:
    def rgb_to_yuv(self, r, g, b):
        y = round(0.299*float(r) + 0.587*float(g) + 0.114*float(b))
        u = round(-0.147*float(r) - 0.289*float(g) + 0.436*float(b))
        v = round(0.615*float(r) - 0.515*float(g) - 0.100*float(b))
        return (y, u, v)

    def yuv_to_rgb(self, y, u, v):
        r = max(0, min(255, round(float(y) + 1.140*float(v))))
        g = max(0, min(255, round(float(y) - 0.395*float(u) - 0.581*float(v))))
        b = max(0, min(255, round(float(y) + 2.032*float(u))))
        return (r, g, b)
