"""The smallest valid model.

It learns nothing and predicts class 0 for every picture.
"""

import torch


def train(x: torch.Tensor, y: torch.Tensor) -> None:
    """Called once.

    x are the training pictures, y their classes.
    """
    pass


def predict(x: torch.Tensor) -> torch.Tensor:
    """Called once: x are the test pictures.

    Returns one class per picture, as whole numbers.
    """
    return torch.zeros(len(x), dtype=torch.long)
