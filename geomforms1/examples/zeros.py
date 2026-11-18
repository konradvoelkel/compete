"""The smallest valid model: it learns nothing and predicts class 0 for every picture."""

import torch


def train(x: torch.Tensor, y: torch.Tensor) -> None:
    """Called once with the training pictures x and their classes y. Nothing to learn here."""


def predict(x: torch.Tensor) -> torch.Tensor:
    """Called once with the test pictures x. Returns one class per picture, as whole numbers."""
    return torch.zeros(len(x), dtype=torch.long)
