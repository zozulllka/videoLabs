import numpy as np
import pytest

from services.color import ColorTranslator


@pytest.fixture
def t():
    return ColorTranslator()


def test_rgb_to_yuv_known_values(t):
    assert t.rgb_to_yuv(0, 0, 0) == (0, 0, 0)
    assert t.rgb_to_yuv(255, 255, 255) == (255, 0, 0)
    # red: y = 0.299*255 = 76.2, u = -0.147*255 = -37.5, v = 0.615*255 = 156.8
    assert t.rgb_to_yuv(255, 0, 0) == (76, -37, 157)


@pytest.mark.parametrize("c", [0, 1, 64, 127, 128, 200, 255])
def test_grey_has_no_chroma(t, c):
    assert t.rgb_to_yuv(c, c, c) == (c, 0, 0)


def test_accepts_strings_like_input(t):
    # input() returns strings, the class converts with float()
    assert t.rgb_to_yuv("255", "0", "0") == t.rgb_to_yuv(255, 0, 0)
    assert t.yuv_to_rgb("76", "-37", "157") == t.yuv_to_rgb(76, -37, 157)


def test_returns_tuple_of_ints(t):
    for result in (t.rgb_to_yuv(10, 20, 30), t.yuv_to_rgb(10, 20, 30)):
        assert isinstance(result, tuple) and len(result) == 3
        assert all(isinstance(x, int) for x in result)


def test_y_is_luma_weighted_green_most(t):
    assert t.rgb_to_yuv(0, 255, 0)[0] > t.rgb_to_yuv(255, 0, 0)[0] > t.rgb_to_yuv(0, 0, 255)[0]


def test_yuv_to_rgb_known_values(t):
    assert t.yuv_to_rgb(0, 0, 0) == (0, 0, 0)
    assert t.yuv_to_rgb(255, 0, 0) == (255, 255, 255)
    assert t.yuv_to_rgb(100, 0, 0) == (100, 100, 100)


def test_round_trip_is_close_but_not_always_exact(t):
    rng = np.random.default_rng(1)
    samples = rng.integers(0, 256, (5000, 3))
    errors = np.array([np.abs(np.array(t.yuv_to_rgb(*t.rgb_to_yuv(*s))) - s) for s in samples])
    assert errors.max() <= 2            # never worse than 2
    assert errors.max() > 0             # ...and sometimes not exact
    assert errors[:, 0].max() <= 1      # R and G are at most +-1 off
    assert errors[:, 1].max() <= 1


def test_blue_can_be_off_by_two(t):
    # B = Y + 2.032*U and U is rounded too, so the error can be 2
    r, g, b = 0, 6, 184
    _, _, b2 = t.yuv_to_rgb(*t.rgb_to_yuv(r, g, b))
    assert abs(b2 - b) == 2


@pytest.mark.xfail(reason="suggestion: clamp yuv_to_rgb output to 0..255", strict=False)
def test_yuv_to_rgb_output_is_in_valid_range(t):
    # red -> yuv -> rgb gives g = -1 without clamping
    rgb = t.yuv_to_rgb(*t.rgb_to_yuv(255, 0, 0))
    assert all(0 <= c <= 255 for c in rgb)
