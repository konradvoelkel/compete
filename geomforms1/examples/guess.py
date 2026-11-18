"""A submission that guesses: for every test picture one of the two classes, drawn uniformly.

It learns nothing, so about half of its answers are right. With 4 000 test pictures the
accuracy of a draw lies within 0.5 +- 0.024 in 997 of 1 000 cases (three standard deviations
of 0.0079), and above 0.5 in almost every second one.

Its use is to try the way a submission takes. The file runs unchanged in CPython and in Pyodide
in the browser, and for one SEED both write the same submission.csv, byte for byte: the draw
comes from Python's own generator, whose stream is the same in every Python (NumPy does not
promise that for its own across versions). NumPy is here to read the size of the test set.

Reads geomforms1.npz and writes submission.csv, both in the directory it is run in. Change
SEED for another draw.
"""

from __future__ import annotations

import random

import numpy as np

SEED = 1
CLASSES = 2


def guess(rows: int, seed: int) -> list[int]:
    """One class for each of *rows* test pictures, drawn uniformly with *seed*."""
    rng = random.Random(seed)
    return [rng.randrange(CLASSES) for _ in range(rows)]


def main() -> None:
    """Draw a class for every test picture of geomforms1.npz and write submission.csv."""
    with np.load("geomforms1.npz") as data:
        rows = len(data["x_test"])
    classes = guess(rows, SEED)
    with open("submission.csv", "w", encoding="utf-8", newline="\n") as out:
        out.write("index,class\n")
        out.writelines(f"{index},{value}\n" for index, value in enumerate(classes))
    print(f"seed {SEED}: {rows} lines, {sum(classes)} of them class 1")


if __name__ == "__main__":
    main()
