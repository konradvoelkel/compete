"""Das kleinste gültige Modell: Es lernt nichts und sagt für jedes Bild die Klasse 0 vorher."""

import torch


def train(x: torch.Tensor, y: torch.Tensor) -> None:
    """Wird einmal aufgerufen, mit den Trainingsbildern x und ihren Klassen y. Hier lernt nichts."""


def predict(x: torch.Tensor) -> torch.Tensor:
    """Wird einmal aufgerufen, mit den Testbildern x. Gibt je Bild eine Klasse zurück, als ganze Zahlen."""
    return torch.zeros(len(x), dtype=torch.long)
