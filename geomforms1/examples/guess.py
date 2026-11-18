"""A model that guesses: for every test picture one of the two classes, drawn uniformly.

It learns nothing, so about half of its answers are right. With 4 000 test pictures the
accuracy of a draw lies within 0.5 +- 0.024 in 997 of 1 000 cases (three standard deviations
of 0.0079), and above 0.5 in almost every second one.

Its use is to try the way a submission takes: the page "Develop" calls train() and predict()
in Pyodide in the browser and writes submission.csv from what predict() returns. The draw comes
from Python's own generator, whose stream is the same in every Python, so one SEED gives one
file wherever it runs. Change SEED for another draw.
"""

import random

import torch

SEED = 1
CLASSES = 2


def train(x: torch.Tensor, y: torch.Tensor) -> None:
    """Nothing to learn: the guess does not look at the pictures."""


def predict(x: torch.Tensor) -> torch.Tensor:
    """One class for each test picture, drawn uniformly with SEED."""
    rng = random.Random(SEED)
    return torch.tensor(
        [rng.randrange(CLASSES) for _ in range(len(x))], dtype=torch.long
    )
