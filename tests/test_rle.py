import numpy as np
import pytest

from services.rle import RLE

@pytest.fixture
def rle():
    return RLE()

# ---------------------------------------------------------------- encode
def test_encode_example(rle):
    series = [5, 0, 0, 0, 2, 2, 7, 0, 0, 0, 0, 0, 0, 0, 0]
    assert rle.encode(series) == [(5, 1), (0, 3), (2, 2), (7, 1), (0, 8)]


def test_encode_empty(rle):
    assert rle.encode([]) == []


def test_encode_single_value(rle):
    assert rle.encode([7]) == [(7, 1)]


def test_encode_all_equal(rle):
    assert rle.encode([3] * 300) == [(3, 300)]


def test_encode_no_repeats(rle):
    assert rle.encode([1, 2, 3]) == [(1, 1), (2, 1), (3, 1)]


def test_encode_negative_values_and_alternating(rle):
    assert rle.encode([-1, -1, 1, -1]) == [(-1, 2), (1, 1), (-1, 1)]


def test_encode_last_run_is_saved(rle):
    assert rle.encode([1, 2, 2])[-1] == (2, 2)


def test_encode_accepts_numpy_array(rle):
    assert rle.encode(np.array([1, 1, 2])) == [(1, 2), (2, 1)]


def test_encode_counts_add_up_to_length(rle):
    values = np.random.default_rng(7).integers(0, 3, 200).tolist()
    assert sum(count for _, count in rle.encode(values)) == len(values)


def test_encode_neighbouring_runs_have_different_values(rle):
    encoded = rle.encode([1, 1, 2, 2, 2, 1, 1, 3])
    assert all(a[0] != b[0] for a, b in zip(encoded, encoded[1:]))


# ---------------------------------------------------------------- decode
def test_decode_empty(rle):
    assert rle.decode([]) == []


def test_decode_known(rle):
    assert rle.decode([(5, 1), (0, 3), (2, 2)]) == [5, 0, 0, 0, 2, 2]


def test_decode_returns_list(rle):
    assert isinstance(rle.decode([(1, 2)]), list)


# ---------------------------------------------------------------- both
@pytest.mark.parametrize("seed", range(5))
def test_round_trip_random(rle, seed):
    values = np.random.default_rng(seed).integers(-2, 3, 64).tolist()
    assert rle.decode(rle.encode(values)) == values
