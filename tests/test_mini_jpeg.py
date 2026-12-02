import numpy as np
import pytest

from services.mini_jpeg import MiniJPEG
from services.block_codec import BlockCodec
from services.rle import rle_encode, rle_decode
from services.zigzag import Zigzag

@pytest.fixture
def mj():
    return MiniJPEG()

# ---------------------------------------------------------------- mini_jpeg
def test_shape_values_and_symbol_count(texture):
    result, symbols = mj.mini_jpeg(texture, 50)
    assert result.shape == texture.shape
    assert result.min() >= 0 and result.max() <= 255
    assert isinstance(symbols, int)
    assert symbols >= (32 // 8) ** 2        # at least one symbol per block


def test_flat_grey_image_is_one_symbol_per_block():
    result, symbols = mj.mini_jpeg(np.full((16, 24), 128.0), 50)
    assert (result == 128).all()
    assert symbols == (16 // 8) * (24 // 8)


def test_zigzag_and_rle_are_lossless(texture):
    # decoding via zigzag + RLE must give exactly what the codec alone gives
    result, _ = mj.mini_jpeg(texture, 50)
    c = BlockCodec(50)
    expected = np.zeros_like(texture)
    for i in range(0, 32, 8):
        for j in range(0, 32, 8):
            expected[i:i+8, j:j+8] = c.decode(c.encode(texture[i:i+8, j:j+8]))
    assert (result == expected).all()


def test_lower_quality_means_fewer_symbols_and_lower_psnr(texture):
    stats = []
    for quality in (90, 50, 10):
        result, symbols = mj.mini_jpeg(texture, quality)
        stats.append((symbols, mj.psnr(texture, result)))
    symbols, psnrs = zip(*stats)
    assert list(symbols) == sorted(symbols, reverse=True)
    assert list(psnrs) == sorted(psnrs, reverse=True)


def test_high_quality_is_close_to_original(texture):
    result, _ = mj.mini_jpeg(texture, 100)
    assert mj.psnr(texture, result) > 45


def test_does_not_modify_input(texture):
    before = texture.copy()
    mj.mini_jpeg(texture, 50)
    assert (texture == before).all()


def test_invalid_quality_raises(texture):
    with pytest.raises(ValueError):
        mj.mini_jpeg(texture, 0)


@pytest.mark.xfail(reason="suggestion: pad the image to a multiple of 8 inside mj.mini_jpeg", strict=False)
def test_size_not_multiple_of_8():
    gray = np.random.default_rng(8).random((10, 12)) * 255
    result, _ = mj.mini_jpeg(gray, 50)
    assert result.shape == gray.shape


# ---- the pieces together (zigzag -> RLE) on one block
def test_zigzag_then_rle_round_trip_of_a_quantized_block(noisy_block):
    zz = Zigzag()
    z = zz.to_list(BlockCodec(50).encode(noisy_block))
    assert rle_decode(rle_encode(z)) == z


def test_smooth_block_gives_dc_plus_one_zero_run():
    z = Zigzag().to_list(BlockCodec(50).encode(np.full((8, 8), 200)))
    assert rle_encode(z) == [(z[0], 1), (0, 63)]


# ---------------------------------------------------------------- psnr
def test_psnr_known_value():
    a, b = np.zeros((4, 4)), np.full((4, 4), 5.0)
    assert mj.psnr(a, b) == pytest.approx(10 * np.log10(255**2 / 25))   # mse = 25


def test_psnr_is_symmetric():
    rng = np.random.default_rng(9)
    a, b = rng.random((8, 8)) * 255, rng.random((8, 8)) * 255
    assert mj.psnr(a, b) == pytest.approx(mj.psnr(b, a))


def test_psnr_bigger_error_means_lower_psnr():
    a = np.zeros((4, 4))
    assert mj.psnr(a, a + 2) > mj.psnr(a, a + 20)


def test_psnr_identical_images_give_infinity():
    with np.errstate(divide="ignore"):
        assert mj.psnr(np.ones((4, 4)), np.ones((4, 4))) == np.inf
