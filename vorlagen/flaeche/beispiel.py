"""Das kleinste gültige Modell.

Es lernt nur den Mittelwert der Trainingswerte und sagt ihn für jedes Bild vorher.
"""

import torch

mittel = torch.tensor(0.0)


def train(x: torch.Tensor, y: torch.Tensor) -> None:
    """Wird einmal aufgerufen.

    x sind die Trainingsbilder, y ihre Werte.
    """
    global mittel
    mittel = y.mean()


def predict(x: torch.Tensor) -> torch.Tensor:
    """Wird einmal aufgerufen: x sind die Testbilder.

    Gibt je Bild einen Wert zurück, als Kommazahlen.
    """
    return torch.full((len(x),), float(mittel))
