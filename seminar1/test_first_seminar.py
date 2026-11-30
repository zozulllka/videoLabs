import importlib.util
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

MODULE_PATH = Path(__file__).with_name("first_seminar.py")

# standard JPEG zigzag, as raster indices (0..63) -> for the matrix 1..64 the values are index + 1
JPEG_ZIGZAG_INDEX = [
    0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5,
    12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63,
]

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg not installed")


# --------------------------------------------------------------------------- fixtures
@pytest.fixture(scope="module")
def fs(tmp_path_factory):
    workdir = tmp_path_factory.mktemp("seminar_import")
    rng = np.random.default_rng(0)
    Image.fromarray(rng.integers(0, 256, (16, 16), dtype=np.uint8)).save(workdir / "q8_gray.png")
    old_cwd = os.getcwd()
    os.chdir(workdir)
    try:
        spec = importlib.util.spec_from_file_location("first_seminar", MODULE_PATH)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        os.chdir(old_cwd)
    return module


@pytest.fixture
def codec(fs):
    return fs.BlockCodec(50)


@pytest.fixture
def noisy_block():
    # same block as your test_block_codec(): smooth gradient + noise
    np.random.seed(0)
    row, col = np.mgrid[0:8, 0:8]
    return 100 + 8 * col + 5 * row + np.random.randint(-12, 13, (8, 8))


@pytest.fixture
def texture():
    # 32x32 gradient + noise, a bit like a real image
    rng = np.random.default_rng(0)
    yy, xx = np.mgrid[0:32, 0:32]
    return np.clip(100 + 3 * xx + 2 * yy + rng.integers(-15, 16, (32, 32)), 0, 255).astype(float)


# =========================================================================== Q2: ColorTranslator
class TestColorTranslator:
    @pytest.fixture
    def t(self, fs):
        return fs.ColorTranslator()

    def test_rgb_to_yuv_known_values(self, t):
        assert t.rgb_to_yuv(0, 0, 0) == (0, 0, 0)
        assert t.rgb_to_yuv(255, 255, 255) == (255, 0, 0)
        # red: y = 0.299*255 = 76.2, u = -0.147*255 = -37.5, v = 0.615*255 = 156.8
        assert t.rgb_to_yuv(255, 0, 0) == (76, -37, 157)

    @pytest.mark.parametrize("c", [0, 1, 64, 127, 128, 200, 255])
    def test_grey_has_no_chroma(self, t, c):
        y, u, v = t.rgb_to_yuv(c, c, c)
        assert (y, u, v) == (c, 0, 0)

    def test_accepts_strings_like_input(self, t):
        # input() returns strings, the class converts with float()
        assert t.rgb_to_yuv("255", "0", "0") == t.rgb_to_yuv(255, 0, 0)
        assert t.yuv_to_rgb("76", "-37", "157") == t.yuv_to_rgb(76, -37, 157)

    def test_returns_tuple_of_ints(self, t):
        for result in (t.rgb_to_yuv(10, 20, 30), t.yuv_to_rgb(10, 20, 30)):
            assert isinstance(result, tuple) and len(result) == 3
            assert all(isinstance(x, int) for x in result)

    def test_y_is_luma_weighted_green_most(self, t):
        assert t.rgb_to_yuv(0, 255, 0)[0] > t.rgb_to_yuv(255, 0, 0)[0] > t.rgb_to_yuv(0, 0, 255)[0]

    def test_yuv_to_rgb_known_values(self, t):
        assert t.yuv_to_rgb(0, 0, 0) == (0, 0, 0)
        assert t.yuv_to_rgb(255, 0, 0) == (255, 255, 255)
        assert t.yuv_to_rgb(100, 0, 0) == (100, 100, 100)

    def test_round_trip_is_close_but_not_always_exact(self, t):
        rng = np.random.default_rng(1)
        samples = rng.integers(0, 256, (5000, 3))
        errors = np.array([np.abs(np.array(t.yuv_to_rgb(*t.rgb_to_yuv(*s))) - s) for s in samples])
        assert errors.max() <= 2            # never worse than 2
        assert errors.max() > 0             # ...and sometimes not exact
        assert errors[:, 0].max() <= 1      # R and G are at most +-1 off
        assert errors[:, 1].max() <= 1

    def test_blue_can_be_off_by_two(self, t):
        # your comment says "+-1": for B it can be 2, because B = Y + 2.032*U and U is rounded too
        r, g, b = 0, 6, 184
        _, _, b2 = t.yuv_to_rgb(*t.rgb_to_yuv(r, g, b))
        assert abs(b2 - b) == 2

    @pytest.mark.xfail(reason="suggestion: clamp yuv_to_rgb output to 0..255", strict=False)
    def test_yuv_to_rgb_output_is_in_valid_range(self, t):
        # red -> yuv -> rgb gives g = -1 at the moment
        rgb = t.yuv_to_rgb(*t.rgb_to_yuv(255, 0, 0))
        assert all(0 <= c <= 255 for c in rgb)


# =========================================================================== Q4: ImageTool
class TestImageTool:
    def test_init_stores_path(self, fs):
        assert fs.ImageTool("some/file.png").path == "some/file.png"

    # ---- command construction, no ffmpeg needed
    @pytest.fixture
    def captured(self, fs, monkeypatch):
        calls = []
        monkeypatch.setattr(fs.subprocess, "run", lambda cmd, **kw: calls.append((cmd, kw)))
        return calls

    def test_command_without_flags(self, fs, captured):
        fs.ImageTool("in.png").resize(2, "out.png")
        cmd, kwargs = captured[0]
        assert cmd[0] == "ffmpeg"
        assert cmd[cmd.index("-i") + 1] == "in.png"
        assert cmd[cmd.index("-vf") + 1] == "scale=iw/2:ih/2"
        assert cmd[-1] == "out.png"
        assert kwargs.get("check") is True

    def test_command_with_flags(self, fs, captured):
        fs.ImageTool("in.png").resize(4, "out.png", flags="neighbor")
        cmd, _ = captured[0]
        assert cmd[cmd.index("-vf") + 1] == "scale=iw/4:ih/4:flags=neighbor"

    # ---- real ffmpeg
    @pytest.fixture
    def png(self, tmp_path):
        rng = np.random.default_rng(0)
        path = tmp_path / "in.png"
        Image.fromarray(rng.integers(0, 256, (48, 64, 3), dtype=np.uint8)).save(path)
        return path

    @needs_ffmpeg
    @pytest.mark.parametrize("factor, size", [(2, (32, 24)), (4, (16, 12)), (8, (8, 6))])
    def test_resize_output_size(self, fs, png, tmp_path, factor, size):
        out = tmp_path / "out.png"
        fs.ImageTool(str(png)).resize(factor, str(out))
        assert Image.open(out).size == size

    @needs_ffmpeg
    @pytest.mark.parametrize("flags", ["bicubic", "neighbor", "lanczos", "area"])
    def test_resize_with_algorithms_you_tried(self, fs, png, tmp_path, flags):
        out = tmp_path / "out.png"
        fs.ImageTool(str(png)).resize(2, str(out), flags=flags)
        assert Image.open(out).size == (32, 24)

    @needs_ffmpeg
    def test_neighbor_is_sharper_than_bicubic_on_noise(self, fs, png, tmp_path):
        # bicubic averages neighbouring pixels (noise gets smoother), neighbor just picks pixels
        out_n, out_b = tmp_path / "n.png", tmp_path / "b.png"
        fs.ImageTool(str(png)).resize(4, str(out_n), flags="neighbor")
        fs.ImageTool(str(png)).resize(4, str(out_b))
        assert np.array(Image.open(out_n)).std() > np.array(Image.open(out_b)).std()

    @needs_ffmpeg
    def test_unknown_flag_raises(self, fs, png, tmp_path):
        with pytest.raises(subprocess.CalledProcessError):
            fs.ImageTool(str(png)).resize(2, str(tmp_path / "out.png"), flags="nearest")  # the name is 'neighbor'

    @needs_ffmpeg
    def test_missing_input_raises(self, fs, tmp_path):
        with pytest.raises(subprocess.CalledProcessError):
            fs.ImageTool(str(tmp_path / "nope.png")).resize(2, str(tmp_path / "out.png"))

    @needs_ffmpeg
    @pytest.mark.xfail(reason="suggestion: os.makedirs(dirname(out_path), exist_ok=True) in resize()", strict=False)
    def test_resize_creates_missing_output_folder(self, fs, png, tmp_path):
        out = tmp_path / "q4_resized2" / "half.png"
        fs.ImageTool(str(png)).resize(2, str(out))
        assert out.exists()


# =========================================================================== Q5: zigzag
class TestZigzag:
    def test_known_3x3(self, fs):
        m = np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9]])
        assert fs.zigzag(m) == [1, 2, 4, 7, 5, 3, 6, 8, 9]

    def test_8x8_matches_jpeg_standard_order(self, fs):
        m = np.arange(1, 65).reshape(8, 8)
        assert fs.zigzag(m) == [i + 1 for i in JPEG_ZIGZAG_INDEX]

    def test_8x8_matches_your_list_constant(self, fs):
        assert fs.zigzag(fs.matrix) == fs.list

    def test_returns_list_of_64_python_ints(self, fs):
        result = fs.zigzag(fs.matrix)
        assert isinstance(result, list) and len(result) == 64
        assert all(type(x) is int for x in result)

    def test_is_a_permutation(self, fs):
        rng = np.random.default_rng(2)
        m = rng.integers(-50, 50, (8, 8))
        assert sorted(fs.zigzag(m)) == sorted(m.ravel().tolist())

    def test_low_frequencies_come_first(self, fs):
        # only the top-left 2x2 is non-zero -> after zigzag everything from index 5 on is zero
        m = np.zeros((8, 8), dtype=int)
        m[:2, :2] = [[50, 20], [10, 5]]
        z = fs.zigzag(m)
        assert z[:5] == [50, 20, 10, 0, 5]
        assert not any(z[5:])

    def test_does_not_modify_input(self, fs):
        m = np.arange(64).reshape(8, 8)
        before = m.copy()
        fs.zigzag(m)
        assert (m == before).all()

    @pytest.mark.parametrize("shape", [(8, 8), (3, 5), (5, 3), (1, 4), (4, 1), (1, 1)])
    def test_round_trip_any_shape(self, fs, shape):
        rng = np.random.default_rng(3)
        m = rng.integers(-100, 100, shape)
        assert (fs.inverse_zigzag(fs.zigzag(m), *shape) == m).all()

    @pytest.mark.xfail(reason="suggestion: don't cast to int() in zigzag, floats get truncated", strict=False)
    def test_zigzag_keeps_float_values(self, fs):
        assert fs.zigzag(np.array([[1.5, 2.5], [3.5, 4.5]])) == [1.5, 2.5, 3.5, 4.5]


class TestInverseZigzag:
    def test_known_3x3(self, fs):
        m = fs.inverse_zigzag([1, 2, 4, 7, 5, 3, 6, 8, 9], 3, 3)
        assert (m == np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9]])).all()

    def test_8x8_from_your_list_constant(self, fs):
        m = fs.inverse_zigzag(fs.list, 8, 8)
        assert (m == np.arange(1, 65).reshape(8, 8)).all()

    def test_output_shape_and_dtype(self, fs):
        m = fs.inverse_zigzag(list(range(12)), 3, 4)
        assert m.shape == (3, 4)
        assert np.issubdtype(m.dtype, np.integer)

    def test_float_values_keep_their_dtype(self, fs):
        m = fs.inverse_zigzag([0.5, 1.5, 2.5, 3.5], 2, 2)
        assert m.dtype == float and m[0, 0] == 0.5

    def test_too_short_list_raises(self, fs):
        with pytest.raises((IndexError, ValueError)):
            fs.inverse_zigzag([1, 2, 3], 2, 2)

    @pytest.mark.xfail(reason="suggestion: check len(list) == rows*columns and raise ValueError", strict=False)
    def test_too_long_list_raises(self, fs):
        with pytest.raises(ValueError):
            fs.inverse_zigzag([1, 2, 3, 4, 5], 2, 2)


# =========================================================================== Q6: BlockCodec
class TestBlockCodec:
    def test_default_quality_is_50(self, fs):
        c = fs.BlockCodec()
        assert c.quality == 50 and (c.Q == fs.JPEG_LUMA).all()

    def test_dct_matrix_is_orthonormal(self, codec):
        assert np.allclose(codec.C @ codec.C.T, np.eye(8))

    def test_dct_of_flat_block_only_has_dc(self, codec):
        coeffs = codec.dct(np.full((8, 8), 138.0))
        assert coeffs[0, 0] == pytest.approx(80.0)         # (138-128) * 8
        coeffs[0, 0] = 0
        assert np.allclose(coeffs, 0)

    def test_dct_of_mid_grey_is_all_zero(self, codec):
        assert np.allclose(codec.dct(np.full((8, 8), 128)), 0)

    def test_idct_inverts_dct(self, codec):
        rng = np.random.default_rng(5)
        block = rng.integers(0, 256, (8, 8)).astype(float)
        assert np.allclose(codec.idct(codec.dct(block)), block)

    def test_dct_does_not_modify_input(self, codec):
        block = np.arange(64, dtype=float).reshape(8, 8)
        before = block.copy()
        codec.dct(block)
        assert (block == before).all()

    # ---- quality / quantization table
    @pytest.mark.parametrize("bad", [0, -5, 101, 1000])
    def test_invalid_quality_raises(self, fs, bad):
        with pytest.raises(ValueError):
            fs.BlockCodec(bad)
        with pytest.raises(ValueError):
            fs.BlockCodec(50).set_quality(bad)

    @pytest.mark.parametrize("ok", [1, 50, 100])
    def test_border_qualities_are_valid(self, fs, ok):
        assert fs.BlockCodec(ok).quality == ok

    def test_quality_100_means_all_steps_are_1(self, fs):
        assert (fs.BlockCodec(100).Q == 1).all()

    def test_quality_90_and_10_scale_the_table(self, fs):
        assert fs.BlockCodec(90).Q[0, 0] == 3      # (16*20 + 50) // 100
        assert fs.BlockCodec(10).Q[0, 0] == 80     # (16*500 + 50) // 100

    def test_table_stays_in_1_to_255(self, fs):
        for quality in (1, 5, 25, 50, 75, 100):
            Q = fs.BlockCodec(quality).Q
            assert Q.min() >= 1 and Q.max() <= 255

    def test_lower_quality_means_bigger_steps(self, fs):
        qualities = [100, 90, 75, 50, 25, 10, 1]
        tables = [fs.BlockCodec(q).Q for q in qualities]
        for finer, coarser in zip(tables, tables[1:]):
            assert (coarser >= finer).all()

    def test_set_quality_updates_table(self, fs):
        c = fs.BlockCodec(50)
        c.set_quality(10)
        assert c.quality == 10 and c.Q[0, 0] == 80

    # ---- quantize / dequantize
    def test_quantize_rounds_and_returns_ints(self, codec):
        coeffs = np.full((8, 8), 0.0)
        coeffs[0, 0] = 16 * 2.4        # Q[0,0] = 16 -> 2.4 -> 2
        coeffs[0, 1] = 11 * 2.6        # Q[0,1] = 11 -> 2.6 -> 3
        coeffs[1, 0] = -12 * 2.6       # Q[1,0] = 12 -> -2.6 -> -3
        q = codec.quantize(coeffs)
        assert np.issubdtype(q.dtype, np.integer)
        assert (q[0, 0], q[0, 1], q[1, 0]) == (2, 3, -3)

    def test_dequantize_multiplies_by_table(self, codec):
        q = np.ones((8, 8), dtype=int)
        assert (codec.dequantize(q) == codec.Q).all()

    def test_quantize_of_dequantize_is_identity(self, codec):
        rng = np.random.default_rng(6)
        q = rng.integers(-20, 20, (8, 8))
        assert (codec.quantize(codec.dequantize(q)) == q).all()

    # ---- encode / decode
    def test_encode_shape_and_dtype(self, codec, noisy_block):
        q = codec.encode(noisy_block)
        assert q.shape == (8, 8) and np.issubdtype(q.dtype, np.integer)

    def test_decode_stays_in_0_255(self, codec):
        assert codec.decode(np.full((8, 8), 1000)).min() >= 0
        assert codec.decode(np.full((8, 8), 1000)).max() <= 255
        assert codec.decode(np.full((8, 8), -1000)).min() >= 0

    def test_flat_block_round_trip_is_exact(self, codec):
        block = np.full((8, 8), 128)
        assert (codec.decode(codec.encode(block)) == block).all()

    def test_high_quality_round_trip_is_nearly_lossless(self, fs, noisy_block):
        c = fs.BlockCodec(100)
        error = np.mean((c.decode(c.encode(noisy_block)) - noisy_block) ** 2)
        assert error < 0.5

    def test_encode_does_not_modify_input(self, codec, noisy_block):
        before = noisy_block.copy()
        codec.encode(noisy_block)
        assert (noisy_block == before).all()

    def test_lower_quality_zeroes_high_frequencies_first(self, fs, noisy_block):
        # this is what Q6 asks to show
        nonzero, corner, errors = [], [], []
        for quality in (90, 50, 20, 5):
            c = fs.BlockCodec(quality)
            q = c.encode(noisy_block)
            nonzero.append(np.count_nonzero(q))
            corner.append(np.count_nonzero(q[4:, 4:]))
            errors.append(np.mean((c.decode(q) - noisy_block) ** 2))
        assert nonzero == sorted(nonzero, reverse=True)
        assert corner == sorted(corner, reverse=True)
        assert corner[1] == corner[2] == corner[3] == 0     # nothing left in the bottom-right 4x4 from q=50 down
        assert errors == sorted(errors)                      # error (MSE) grows when quality drops
        assert nonzero[-1] <= 3                              # at q=5 only DC + a few low frequencies survive

    def test_encode_rejects_wrong_block_shape(self, codec):
        with pytest.raises(ValueError):
            codec.encode(np.zeros((8, 5)))


# =========================================================================== Q7: RLE
class TestRLE:
    def test_example_from_your_file(self, fs):
        series = [5, 0, 0, 0, 2, 2, 7, 0, 0, 0, 0, 0, 0, 0, 0]
        assert fs.rle_encode(series) == [(5, 1), (0, 3), (2, 2), (7, 1), (0, 8)]

    def test_empty(self, fs):
        assert fs.rle_encode([]) == []
        assert fs.rle_decode([]) == []

    def test_single_value(self, fs):
        assert fs.rle_encode([7]) == [(7, 1)]

    def test_all_equal(self, fs):
        assert fs.rle_encode([3] * 300) == [(3, 300)]

    def test_no_repeats(self, fs):
        assert fs.rle_encode([1, 2, 3]) == [(1, 1), (2, 1), (3, 1)]

    def test_negative_values_and_alternating(self, fs):
        assert fs.rle_encode([-1, -1, 1, -1]) == [(-1, 2), (1, 1), (-1, 1)]

    def test_last_run_is_saved(self, fs):
        assert fs.rle_encode([1, 2, 2])[-1] == (2, 2)

    def test_accepts_numpy_array(self, fs):
        assert fs.rle_encode(np.array([1, 1, 2])) == [(1, 2), (2, 1)]

    def test_counts_add_up_to_length(self, fs):
        rng = np.random.default_rng(7)
        values = rng.integers(0, 3, 200).tolist()
        assert sum(count for _, count in fs.rle_encode(values)) == len(values)

    def test_no_two_neighbouring_runs_have_the_same_value(self, fs):
        encoded = fs.rle_encode([1, 1, 2, 2, 2, 1, 1, 3])
        assert all(a[0] != b[0] for a, b in zip(encoded, encoded[1:]))

    def test_decode_known(self, fs):
        assert fs.rle_decode([(5, 1), (0, 3), (2, 2)]) == [5, 0, 0, 0, 2, 2]

    def test_decode_returns_list(self, fs):
        assert isinstance(fs.rle_decode([(1, 2)]), list)

    @pytest.mark.parametrize("seed", range(5))
    def test_round_trip_random(self, fs, seed):
        rng = np.random.default_rng(seed)
        values = rng.integers(-2, 3, 64).tolist()
        assert fs.rle_decode(fs.rle_encode(values)) == values

    def test_round_trip_of_a_zigzagged_quantized_block(self, fs, codec, noisy_block):
        z = fs.zigzag(codec.encode(noisy_block))
        assert fs.rle_decode(fs.rle_encode(z)) == z

    def test_zigzag_plus_rle_makes_few_symbols_for_a_smooth_block(self, fs, codec):
        z = fs.zigzag(codec.encode(np.full((8, 8), 200)))
        assert fs.rle_encode(z) == [(z[0], 1), (0, 63)]


# =========================================================================== Q8: mini_jpeg + psnr
class TestMiniJpeg:
    def test_shape_values_and_symbol_count(self, fs, texture):
        result, symbols = fs.mini_jpeg(texture, 50)
        assert result.shape == texture.shape
        assert result.min() >= 0 and result.max() <= 255
        assert isinstance(symbols, int)
        assert symbols >= (32 // 8) ** 2        # at least one symbol per block

    def test_flat_grey_image_is_one_symbol_per_block(self, fs):
        gray = np.full((16, 24), 128.0)
        result, symbols = fs.mini_jpeg(gray, 50)
        assert (result == 128).all()
        assert symbols == (16 // 8) * (24 // 8)

    def test_zigzag_and_rle_are_lossless(self, fs, texture):
        # decoding via zigzag+RLE must give exactly what the codec alone gives
        result, _ = fs.mini_jpeg(texture, 50)
        c = fs.BlockCodec(50)
        expected = np.zeros_like(texture)
        for i in range(0, 32, 8):
            for j in range(0, 32, 8):
                expected[i:i+8, j:j+8] = c.decode(c.encode(texture[i:i+8, j:j+8]))
        assert (result == expected).all()

    def test_lower_quality_means_fewer_symbols_and_lower_psnr(self, fs, texture):
        stats = []
        for quality in (90, 50, 10):
            result, symbols = fs.mini_jpeg(texture, quality)
            stats.append((symbols, fs.psnr(texture, result)))
        symbols, psnrs = zip(*stats)
        assert list(symbols) == sorted(symbols, reverse=True)
        assert list(psnrs) == sorted(psnrs, reverse=True)

    def test_high_quality_is_close_to_original(self, fs, texture):
        result, _ = fs.mini_jpeg(texture, 100)
        assert fs.psnr(texture, result) > 45

    def test_does_not_modify_input(self, fs, texture):
        before = texture.copy()
        fs.mini_jpeg(texture, 50)
        assert (texture == before).all()

    def test_invalid_quality_raises(self, fs, texture):
        with pytest.raises(ValueError):
            fs.mini_jpeg(texture, 0)

    @pytest.mark.xfail(reason="suggestion: pad the image to a multiple of 8 inside mini_jpeg", strict=False)
    def test_size_not_multiple_of_8(self, fs):
        gray = np.random.default_rng(8).random((10, 12)) * 255
        result, _ = fs.mini_jpeg(gray, 50)
        assert result.shape == gray.shape


class TestPsnr:
    def test_known_value(self, fs):
        a = np.zeros((4, 4))
        b = np.full((4, 4), 5.0)
        # mse = 25 -> 10*log10(255^2/25)
        assert fs.psnr(a, b) == pytest.approx(10 * np.log10(255**2 / 25))

    def test_is_symmetric(self, fs):
        rng = np.random.default_rng(9)
        a, b = rng.random((8, 8)) * 255, rng.random((8, 8)) * 255
        assert fs.psnr(a, b) == pytest.approx(fs.psnr(b, a))

    def test_bigger_error_means_lower_psnr(self, fs):
        a = np.zeros((4, 4))
        assert fs.psnr(a, a + 2) > fs.psnr(a, a + 20)

    def test_identical_images_give_infinity(self, fs):
        with np.errstate(divide="ignore"):
            assert fs.psnr(np.ones((4, 4)), np.ones((4, 4))) == np.inf


# =========================================================================== Q9: DWT
class TestDWT:
    @pytest.fixture
    def image(self):
        return np.random.default_rng(10).integers(0, 256, (16, 16)).astype(float)

    def test_default_wavelet_is_haar(self, fs):
        assert fs.DWT().wavelet == "haar"
        assert fs.DWT("db2").wavelet == "db2"

    def test_subbands_are_half_size(self, fs, image):
        for band in fs.DWT().encode(image):
            assert band.shape == (8, 8)

    def test_encode_returns_four_bands(self, fs, image):
        assert len(fs.DWT().encode(image)) == 4

    def test_perfect_reconstruction(self, fs, image):
        d = fs.DWT()
        assert np.allclose(d.decode(*d.encode(image)), image)

    def test_perfect_reconstruction_other_wavelet(self, fs, image):
        d = fs.DWT("db2")
        assert np.allclose(d.decode(*d.encode(image)), image)

    def test_flat_image_only_has_ll(self, fs):
        LL, LH, HL, HH = fs.DWT().encode(np.full((16, 16), 100.0))
        assert np.allclose(LL, 200.0)       # haar LL is 2x the mean, not the mean
        assert np.allclose(LH, 0) and np.allclose(HL, 0) and np.allclose(HH, 0)

    def test_horizontal_edge_ends_up_in_lh(self, fs):
        img = np.zeros((16, 16)); img[7:] = 255        # edge inside a 2x2 block
        LL, LH, HL, HH = fs.DWT().encode(img)
        assert np.abs(LH).max() > 0 and np.allclose(HL, 0) and np.allclose(HH, 0)

    def test_vertical_edge_ends_up_in_hl(self, fs):
        img = np.zeros((16, 16)); img[:, 7:] = 255
        LL, LH, HL, HH = fs.DWT().encode(img)
        assert np.abs(HL).max() > 0 and np.allclose(LH, 0) and np.allclose(HH, 0)

    def test_checkerboard_ends_up_in_hh(self, fs):
        img = np.indices((16, 16)).sum(axis=0) % 2 * 255.0
        LL, LH, HL, HH = fs.DWT().encode(img)
        assert np.abs(HH).max() > 0 and np.allclose(LH, 0) and np.allclose(HL, 0)

    def test_energy_is_preserved(self, fs, image):
        # haar is orthonormal -> sum of squares stays the same
        bands = fs.DWT().encode(image)
        assert sum((b ** 2).sum() for b in bands) == pytest.approx((image ** 2).sum())


# =========================================================================== demo functions (smoke tests)
class TestDemoFunctions:
    def test_color_translator_demo(self, fs, monkeypatch, capsys):
        answers = iter(["255", "0", "0"])
        monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
        fs.test_color_translator()
        out = capsys.readouterr().out
        assert "yuv:" in out and "76 -37 157" in out

    def test_block_codec_demo(self, fs, capsys):
        fs.test_block_codec()
        out = capsys.readouterr().out
        for quality in (90, 50, 20, 5):
            assert f"quality {quality}" in out

    def test_mini_jpeg_demo(self, fs, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        rng = np.random.default_rng(12)
        Image.fromarray(rng.integers(0, 256, (20, 20, 3), dtype=np.uint8)).save("input.png")
        fs.test_mini_jpeg()
        out = capsys.readouterr().out
        assert Image.open("q8_gray.png").size == (16, 16)        # cropped to a multiple of 8
        for quality in (90, 50, 10):
            assert (tmp_path / f"q8_mine_{quality}.png").exists()
            assert f"mine quality {quality}" in out

    def test_dwt_demo_writes_2x2_subband_picture(self, fs, tmp_path, monkeypatch, capsys):
        monkeypatch.chdir(tmp_path)
        Image.fromarray(np.full((16, 16), 100, dtype=np.uint8)).save("q8_gray.png")
        fs.test_dwt()
        assert Image.open("q9_subbands.png").size == (16, 16)
        assert "max difference after decode" in capsys.readouterr().out

    @pytest.mark.xfail(reason="suggestion: divide LL by 2 before astype(uint8), LL goes up to 510 and wraps around", strict=False)
    def test_dwt_demo_ll_picture_is_not_wrapped(self, fs, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        Image.fromarray(np.full((16, 16), 200, dtype=np.uint8)).save("q8_gray.png")
        fs.test_dwt()
        top_left = int(np.array(Image.open("q9_subbands.png"))[0, 0])
        assert abs(top_left - 200) <= 1      # now it is 144 (400 % 256)
