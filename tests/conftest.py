import numpy as np
import pytest


@pytest.fixture
def noisy_block():
    # smooth gradient + noise (same block as the old test_block_codec demo)
    np.random.seed(0)
    row, col = np.mgrid[0:8, 0:8]
    return 100 + 8 * col + 5 * row + np.random.randint(-12, 13, (8, 8))


@pytest.fixture
def texture():
    # 32x32 gradient + noise, a bit like a real image
    rng = np.random.default_rng(0)
    yy, xx = np.mgrid[0:32, 0:32]
    return np.clip(100 + 3 * xx + 2 * yy + rng.integers(-15, 16, (32, 32)), 0, 255).astype(float)
