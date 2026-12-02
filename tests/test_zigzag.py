import numpy as np
import pytest

from services.zigzag import Zigzag

# standard JPEG zigzag as raster indices (0..63); for the matrix 1..64 the values are index + 1
JPEG_ZIGZAG_INDEX = [
    0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5,
    12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28,
    35, 42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51,
    58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63,
]


@pytest.fixture
def zz():
    return Zigzag()


# ---------------------------------------------------------------- to_list
def test_to_list_known_3x3(zz):
    m = np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9]])
    assert zz.to_list(m) == [1, 2, 4, 7, 5, 3, 6, 8, 9]


def test_to_list_8x8_matches_jpeg_standard_order(zz):
    m = np.arange(1, 65).reshape(8, 8)
    assert zz.to_list(m) == [i + 1 for i in JPEG_ZIGZAG_INDEX]


def test_to_list_returns_list_of_64_python_ints(zz):
    result = zz.to_list(np.arange(64).reshape(8, 8))
    assert isinstance(result, list) and len(result) == 64
    assert all(type(x) is int for x in result)


def test_to_list_is_a_permutation(zz):
    m = np.random.default_rng(2).integers(-50, 50, (8, 8))
    assert sorted(zz.to_list(m)) == sorted(m.ravel().tolist())


def test_low_frequencies_come_first(zz):
    # only the top-left 2x2 is non-zero -> after zigzag everything from index 5 on is zero
    m = np.zeros((8, 8), dtype=int)
    m[:2, :2] = [[50, 20], [10, 5]]
    z = zz.to_list(m)
    assert z[:5] == [50, 20, 10, 0, 5]
    assert not any(z[5:])


def test_to_list_does_not_modify_input(zz):
    m = np.arange(64).reshape(8, 8)
    before = m.copy()
    zz.to_list(m)
    assert (m == before).all()


@pytest.mark.xfail(reason="suggestion: don't cast to int() in to_list, floats get truncated", strict=False)
def test_to_list_keeps_float_values(zz):
    assert zz.to_list(np.array([[1.5, 2.5], [3.5, 4.5]])) == [1.5, 2.5, 3.5, 4.5]


# ---------------------------------------------------------------- to_matrix
def test_to_matrix_known_3x3(zz):
    m = zz.to_matrix([1, 2, 4, 7, 5, 3, 6, 8, 9], 3, 3)
    assert (m == np.array([[1, 2, 3], [4, 5, 6], [7, 8, 9]])).all()


def test_to_matrix_8x8_from_jpeg_standard_order(zz):
    m = zz.to_matrix([i + 1 for i in JPEG_ZIGZAG_INDEX], 8, 8)
    assert (m == np.arange(1, 65).reshape(8, 8)).all()


def test_to_matrix_output_shape_and_dtype(zz):
    m = zz.to_matrix(list(range(12)), 3, 4)
    assert m.shape == (3, 4)
    assert np.issubdtype(m.dtype, np.integer)


def test_to_matrix_float_values_keep_their_dtype(zz):
    m = zz.to_matrix([0.5, 1.5, 2.5, 3.5], 2, 2)
    assert m.dtype == float and m[0, 0] == 0.5


def test_to_matrix_too_short_list_raises(zz):
    with pytest.raises((IndexError, ValueError)):
        zz.to_matrix([1, 2, 3], 2, 2)


@pytest.mark.xfail(reason="suggestion: check len(values) == rows*columns and raise ValueError", strict=False)
def test_to_matrix_too_long_list_raises(zz):
    with pytest.raises(ValueError):
        zz.to_matrix([1, 2, 3, 4, 5], 2, 2)


# ---------------------------------------------------------------- both
@pytest.mark.parametrize("shape", [(8, 8), (3, 5), (5, 3), (1, 4), (4, 1), (1, 1)])
def test_round_trip_any_shape(zz, shape):
    m = np.random.default_rng(3).integers(-100, 100, shape)
    assert (zz.to_matrix(zz.to_list(m), *shape) == m).all()
