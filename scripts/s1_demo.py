import numpy as np
from PIL import Image


from services.color import ColorTranslator
from services.image_tool import ImageTool
from services.block_codec import BlockCodec
from services.mini_jpeg import MiniJPEG
from services.dwt import DWT

# Question 2)
ct = ColorTranslator()
def demo_color_translator():
    r_demo = input("r value: ")
    g_demo = input("g value: ")
    b_demo = input("b value: ")

    y_demo, u_demo, v_demo = ct.rgb_to_yuv(r_demo, g_demo, b_demo)
    r_result, g_result, b_result = ct.yuv_to_rgb(y_demo, u_demo, v_demo)

    print("initial rgb: ", r_demo, g_demo, b_demo)
    print("yuv: ", y_demo, u_demo, v_demo)
    print("resulting rgb: ", r_result, g_result, b_result)


# Question 4)
def demo_image_tool(input):
    tool = ImageTool(input)
    tool.resize(2, f"q4_resized/tool_half.png")
    tool.resize(4, f"q4_resized/tool_quarter.png")
    tool.resize(8, f"q4_resized/tool_eighth.png")


# Question 5)
matrix = np.array([ [1.1,  2,  3,  4,  5,  6,  7,  8],
                    [9,  10, 11, 12, 13, 14, 15, 16],
                    [17, 18, 19, 20, 21, 22, 23, 24],
                    [25, 26, 27, 28, 29, 30, 31, 32],
                    [33, 34, 35, 36, 37, 38, 39, 40],
                    [41, 42, 43, 44, 45, 46, 47, 48],
                    [49, 50, 51, 52, 53, 54, 55, 56],
                    [57, 58, 59, 60, 61, 62, 63, 64]])

#print(zigzag(matrix))

list = [1, 2, 9, 17, 10, 3, 4, 11, 18, 25, 33, 26, 19, 12, 5, 6, 13, 20, 27, 34, 41, 49, 42, 35, 28, 21, 14, 7, 8, 15, 22, 29, 36, 43, 50, 57, 58, 51, 44, 37, 30, 23, 16, 24, 31, 38, 45, 52, 59, 60, 53, 46, 39, 32, 40, 47, 54, 61, 62, 55, 48, 56, 63, 64]
#print(inverse_zigzag(list, 8, 8))

#print(inverse_zigzag(zigzag(matrix), 8, 8))


# Question 6)
def demo_block_codec():
    # smooth gradient + a bit of noise
    np.random.seed(0)
    row, col = np.mgrid[0:8, 0:8]
    block = 100 + 8*col + 5*row + np.random.randint(-12, 13, (8, 8))

    for quality in (90, 50, 20, 5):
        codec = BlockCodec(quality)
        q = codec.encode(block)
        error = np.mean((codec.decode(q) - block) ** 2)
        print("quality", quality)
        print(q)
        print("nonzero:", np.count_nonzero(q), "/ 64, bottom-right 4x4 nonzero:", np.count_nonzero(q[4:, 4:]), "/ 16, error:", round(error, 1))
        print()


# Question 7)
series = [5, 0, 0, 0, 2, 2, 7, 0, 0, 0, 0, 0, 0, 0, 0]
#print(rle_encode(series))
#print(rle_decode(rle_encode(series)) == series)
# the output: [(5, 1), (0, 3), (2, 2), (7, 1), (0, 8)]

# Question 8)
def demo_mini_jpeg():
    mj = MiniJPEG()
    gray = np.array(Image.open("input.png").convert("L"), dtype=float)
    h, w = gray.shape
    gray = gray[:h - h % 8, :w - w % 8]   # crop so the size is a multiple of 8
    Image.fromarray(gray.astype(np.uint8)).save("q8_gray.png")
    print("original (raw gray):", gray.size, "bytes")

    # my jpeg
    for quality in (90, 50, 10):
        result, symbols = mj.mini_jpeg(gray, quality)
        Image.fromarray(result.astype(np.uint8)).save(f"q8_mine_{quality}.png")
        # each symbol = value (2 bytes) + count (1 byte)
        print(f"mine quality {quality}: {symbols} symbols, ~{symbols*3} bytes, PSNR {mj.psnr(gray, result):.2f} dB")


# Question 9)
def demo_dwt():
    gray = np.array(Image.open("q8_gray.png"), dtype=float)
    dwt = DWT()
    LL, LH, HL, HH = dwt.encode(gray)

    # decoding gives the original back
    print("max difference after decode:", np.abs(dwt.decode(LL, LH, HL, HH) - gray).max())

    LL_img = np.clip(LL / 2, 0, 255)
    LH_img = np.clip(np.abs(LH) * 4, 0, 255)
    HL_img = np.clip(np.abs(HL) * 4, 0, 255)
    HH_img = np.clip(np.abs(HH) * 4, 0, 255)

    # 2x2 picture: LL top left, HL top right, LH bottom left, HH bottom right
    top = np.hstack([LL_img, HL_img])
    bottom = np.hstack([LH_img, HH_img])
    Image.fromarray(np.vstack([top, bottom]).astype(np.uint8)).save("q9_subbands.png")
