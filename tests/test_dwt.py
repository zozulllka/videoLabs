import numpy as np
import pytest

from services.dwt import DWT


@pytest.fixture
def image():
    return np.random.default_rng(10).integers(0, 256, (16, 16)).astype(float)


def test_default_wavelet_is_haar():
    assert DWT().wavelet == "haar"
    assert DWT("db2").wavelet == "db2"


def test_encode_returns_four_half_size_bands(image):
    bands = DWT().encode(image)
    assert len(bands) == 4
    assert all(b.shape == (8, 8) for b in bands)


def test_perfect_reconstruction(image):
    d = DWT()
    assert np.allclose(d.decode(*d.encode(image)), image)


def test_perfect_reconstruction_other_wavelet(image):
    d = DWT("db2")
    assert np.allclose(d.decode(*d.encode(image)), image)


def test_flat_image_only_has_ll():
    LL, LH, HL, HH = DWT().encode(np.full((16, 16), 100.0))
    assert np.allclose(LL, 200.0)       # haar LL is 2x the mean, not the mean
    assert np.allclose(LH, 0) and np.allclose(HL, 0) and np.allclose(HH, 0)


def test_horizontal_edge_ends_up_in_lh():
    img = np.zeros((16, 16)); img[7:] = 255        # edge inside a 2x2 block
    LL, LH, HL, HH = DWT().encode(img)
    assert np.abs(LH).max() > 0 and np.allclose(HL, 0) and np.allclose(HH, 0)


def test_vertical_edge_ends_up_in_hl():
    img = np.zeros((16, 16)); img[:, 7:] = 255
    LL, LH, HL, HH = DWT().encode(img)
    assert np.abs(HL).max() > 0 and np.allclose(LH, 0) and np.allclose(HH, 0)


def test_checkerboard_ends_up_in_hh():
    img = np.indices((16, 16)).sum(axis=0) % 2 * 255.0
    LL, LH, HL, HH = DWT().encode(img)
    assert np.abs(HH).max() > 0 and np.allclose(LH, 0) and np.allclose(HL, 0)


def test_energy_is_preserved(image):
    # haar is orthonormal -> sum of squares stays the same
    bands = DWT().encode(image)
    assert sum((b ** 2).sum() for b in bands) == pytest.approx((image ** 2).sum())
