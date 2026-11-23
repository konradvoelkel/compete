"""The smallest valid model.

It learns only the mean of the training values and predicts it for every image.
"""

import torch

mean = torch.tensor(0.0)


def train(x: torch.Tensor, y: torch.Tensor) -> None:
    """Called once.

    x are the training images, y their values.
    """
    global mean
    mean = y.mean()


def predict(x: torch.Tensor) -> torch.Tensor:
    """Called once: x are the test images.

    Returns one value per image, as floating-point numbers.
    """
    return torch.full((len(x),), float(mean))
