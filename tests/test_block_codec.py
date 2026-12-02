import numpy as np
import pytest

from services.block_codec import BlockCodec, JPEG_LUMA


@pytest.fixture
def codec():
    return BlockCodec(50)


def test_default_quality_is_50():
    c = BlockCodec()
    assert c.quality == 50 and (c.Q == JPEG_LUMA).all()


# ---- DCT
def test_dct_matrix_is_orthonormal(codec):
    assert np.allclose(codec.C @ codec.C.T, np.eye(8))


def test_dct_matches_scipy(codec):
    scipy_fft = pytest.importorskip("scipy.fft")
    block = np.random.default_rng(4).integers(0, 256, (8, 8)).astype(float)
    assert np.allclose(codec.dct(block), scipy_fft.dctn(block - 128, type=2, norm="ortho"))


def test_dct_of_flat_block_only_has_dc(codec):
    coeffs = codec.dct(np.full((8, 8), 138.0))
    assert coeffs[0, 0] == pytest.approx(80.0)         # (138-128) * 8
    coeffs[0, 0] = 0
    assert np.allclose(coeffs, 0)


def test_dct_of_mid_grey_is_all_zero(codec):
    assert np.allclose(codec.dct(np.full((8, 8), 128)), 0)


def test_idct_inverts_dct(codec):
    block = np.random.default_rng(5).integers(0, 256, (8, 8)).astype(float)
    assert np.allclose(codec.idct(codec.dct(block)), block)


def test_dct_does_not_modify_input(codec):
    block = np.arange(64, dtype=float).reshape(8, 8)
    before = block.copy()
    codec.dct(block)
    assert (block == before).all()


# ---- quality / quantization table
@pytest.mark.parametrize("bad", [0, -5, 101, 1000])
def test_invalid_quality_raises(bad):
    with pytest.raises(ValueError):
        BlockCodec(bad)
    with pytest.raises(ValueError):
        BlockCodec(50).set_quality(bad)


@pytest.mark.parametrize("ok", [1, 50, 100])
def test_border_qualities_are_valid(ok):
    assert BlockCodec(ok).quality == ok


def test_quality_100_means_all_steps_are_1():
    assert (BlockCodec(100).Q == 1).all()


def test_quality_90_and_10_scale_the_table():
    assert BlockCodec(90).Q[0, 0] == 3      # (16*20 + 50) // 100
    assert BlockCodec(10).Q[0, 0] == 80     # (16*500 + 50) // 100


def test_table_stays_in_1_to_255():
    for quality in (1, 5, 25, 50, 75, 100):
        Q = BlockCodec(quality).Q
        assert Q.min() >= 1 and Q.max() <= 255


def test_lower_quality_means_bigger_steps():
    tables = [BlockCodec(q).Q for q in (100, 90, 75, 50, 25, 10, 1)]
    for finer, coarser in zip(tables, tables[1:]):
        assert (coarser >= finer).all()


def test_set_quality_updates_table():
    c = BlockCodec(50)
    c.set_quality(10)
    assert c.quality == 10 and c.Q[0, 0] == 80


# ---- quantize / dequantize
def test_quantize_rounds_and_returns_ints(codec):
    coeffs = np.zeros((8, 8))
    coeffs[0, 0] = 16 * 2.4        # Q[0,0] = 16 -> 2.4 -> 2
    coeffs[0, 1] = 11 * 2.6        # Q[0,1] = 11 -> 2.6 -> 3
    coeffs[1, 0] = -12 * 2.6       # Q[1,0] = 12 -> -2.6 -> -3
    q = codec.quantize(coeffs)
    assert np.issubdtype(q.dtype, np.integer)
    assert (q[0, 0], q[0, 1], q[1, 0]) == (2, 3, -3)


def test_dequantize_multiplies_by_table(codec):
    assert (codec.dequantize(np.ones((8, 8), dtype=int)) == codec.Q).all()


def test_quantize_of_dequantize_is_identity(codec):
    q = np.random.default_rng(6).integers(-20, 20, (8, 8))
    assert (codec.quantize(codec.dequantize(q)) == q).all()


# ---- encode / decode
def test_encode_shape_and_dtype(codec, noisy_block):
    q = codec.encode(noisy_block)
    assert q.shape == (8, 8) and np.issubdtype(q.dtype, np.integer)


def test_decode_stays_in_0_255(codec):
    assert codec.decode(np.full((8, 8), 1000)).max() <= 255
    assert codec.decode(np.full((8, 8), -1000)).min() >= 0


def test_flat_block_round_trip_is_exact(codec):
    block = np.full((8, 8), 128)
    assert (codec.decode(codec.encode(block)) == block).all()


def test_high_quality_round_trip_is_nearly_lossless(noisy_block):
    c = BlockCodec(100)
    assert np.mean((c.decode(c.encode(noisy_block)) - noisy_block) ** 2) < 0.5


def test_encode_does_not_modify_input(codec, noisy_block):
    before = noisy_block.copy()
    codec.encode(noisy_block)
    assert (noisy_block == before).all()


def test_encode_rejects_wrong_block_shape(codec):
    with pytest.raises(ValueError):
        codec.encode(np.zeros((8, 5)))


def test_lower_quality_zeroes_high_frequencies_first(noisy_block):
    # this is what Q6 asks to show
    nonzero, corner, errors = [], [], []
    for quality in (90, 50, 20, 5):
        c = BlockCodec(quality)
        q = c.encode(noisy_block)
        nonzero.append(np.count_nonzero(q))
        corner.append(np.count_nonzero(q[4:, 4:]))
        errors.append(np.mean((c.decode(q) - noisy_block) ** 2))
    assert nonzero == sorted(nonzero, reverse=True)
    assert corner == sorted(corner, reverse=True)
    assert corner[1] == corner[2] == corner[3] == 0     # nothing left in the bottom-right 4x4 from q=50 down
    assert errors == sorted(errors)                      # error (MSE) grows when quality drops
    assert nonzero[-1] <= 3                              # at q=5 only DC + a few low frequencies survive
