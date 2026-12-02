import numpy as np
import pytest

from services.rle import rle_encode, rle_decode


# ---------------------------------------------------------------- rle_encode
def test_encode_example():
    series = [5, 0, 0, 0, 2, 2, 7, 0, 0, 0, 0, 0, 0, 0, 0]
    assert rle_encode(series) == [(5, 1), (0, 3), (2, 2), (7, 1), (0, 8)]


def test_encode_empty():
    assert rle_encode([]) == []


def test_encode_single_value():
    assert rle_encode([7]) == [(7, 1)]


def test_encode_all_equal():
    assert rle_encode([3] * 300) == [(3, 300)]


def test_encode_no_repeats():
    assert rle_encode([1, 2, 3]) == [(1, 1), (2, 1), (3, 1)]


def test_encode_negative_values_and_alternating():
    assert rle_encode([-1, -1, 1, -1]) == [(-1, 2), (1, 1), (-1, 1)]


def test_encode_last_run_is_saved():
    assert rle_encode([1, 2, 2])[-1] == (2, 2)


def test_encode_accepts_numpy_array():
    assert rle_encode(np.array([1, 1, 2])) == [(1, 2), (2, 1)]


def test_encode_counts_add_up_to_length():
    values = np.random.default_rng(7).integers(0, 3, 200).tolist()
    assert sum(count for _, count in rle_encode(values)) == len(values)


def test_encode_neighbouring_runs_have_different_values():
    encoded = rle_encode([1, 1, 2, 2, 2, 1, 1, 3])
    assert all(a[0] != b[0] for a, b in zip(encoded, encoded[1:]))


# ---------------------------------------------------------------- rle_decode
def test_decode_empty():
    assert rle_decode([]) == []


def test_decode_known():
    assert rle_decode([(5, 1), (0, 3), (2, 2)]) == [5, 0, 0, 0, 2, 2]


def test_decode_returns_list():
    assert isinstance(rle_decode([(1, 2)]), list)


# ---------------------------------------------------------------- both
@pytest.mark.parametrize("seed", range(5))
def test_round_trip_random(seed):
    values = np.random.default_rng(seed).integers(-2, 3, 64).tolist()
    assert rle_decode(rle_encode(values)) == values
