"""The smallest valid challenge (DEVELOPMENT_PLAN.md §47): pictures of noise, 8 x 8 pixels, and
the class says whether a picture is light (1) or dark (0) on average.

generate(seed) returns exactly four numpy arrays: x_train, y_train, x_test, y_test. Their number
types and shapes decide the format of a submission, its check and its scoring. A seed is a
recipe: the same number gives the same arrays.
"""

import numpy as np

TRAIN, TEST = 2000, 500


def generate(seed: int) -> dict[str, np.ndarray]:
    rng = np.random.default_rng(seed)
    x = rng.integers(0, 256, size=(TRAIN + TEST, 8, 8), dtype=np.uint8)
    y = (x.mean(axis=(1, 2)) > 127.5).astype(np.uint8)
    return {
        "x_train": x[:TRAIN],
        "y_train": y[:TRAIN],
        "x_test": x[TRAIN:],
        "y_test": y[TRAIN:],
    }
