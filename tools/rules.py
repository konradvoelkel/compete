"""The numbers of the submission rules, in one place (DEVELOPMENT_PLAN.md §3, §4).

The submit page prints them and the service enforces them; both read them here, so the page
cannot promise a limit the service does not keep. kB and MB are decimal (1000 bytes, 10^6 bytes).
"""

from __future__ import annotations

# Caps per submission (§3).
CSV_MAX = 100_000  # submission.csv
MARGINS_MAX = 100_000  # margins.csv, recommended
ENVIRONMENT_MAX = 16_000  # UMGEBUNG.md
CODE_MAX = 256_000  # all code files together
CODE_FILES_MAX = 20  # flat, no directories

# How long a program may run on the submit page, where the predictions are made in the browser
# (DEVELOPMENT_PLAN.md §26). Counted from its first line, not from the loading of Pyodide.
RUN_SECONDS_MAX = 300

# What a request may weigh before anybody reads it: the caps plus room for the form's own framing.
BODY_MAX = CSV_MAX + MARGINS_MAX + ENVIRONMENT_MAX + CODE_MAX + 64_000

# Quotas (§4). The day is the Berlin day; timestamps stay UTC (§4.3).
TEAM_PER_DAY = 10
ALL_PER_DAY = 500
DAY_ZONE = "Europe/Berlin"

# What is kept (§4.9): the best KEEP_BEST of a team plus its newest.
KEEP_BEST = 4
KEEP_PER_TEAM = KEEP_BEST + 1

# The hard limits of one competition (§4.7, §4.10). At BYTES_MAX nothing new is accepted; up to
# BYTES_RESERVE the store may still grow, so a submission in flight is written to its end.
STORED_MAX = 1000
BYTES_MAX = 500_000_000
BYTES_RESERVE = 550_000_000

# The terms a submission accepts (texte/nutzungsbedingungen.html), by the date of their wording.
# The form's checkbox carries it, the service refuses anything else, and it is stored with the
# submission: which wording somebody agreed to must be answerable later. Change the text, change
# this date.
TERMS_VERSION = "2026-11-17"

# Team names (§4.1).
TEAM_MAX_LEN = 40
TEAM_EXTRA_CHARS = " -_"

# File names inside code/: a positive list, flat.
CODE_NAME_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789._-"
CODE_NAME_MAX_LEN = 80

# Not accepted (§3): archives, and weights by their usual endings.
REFUSED_SUFFIXES = (
    ".zip", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".zst", ".7z", ".rar",
    ".pt", ".pth", ".ckpt", ".safetensors", ".onnx", ".h5", ".hdf5", ".pkl", ".pickle", ".joblib",
    ".npy", ".npz", ".bin", ".pb", ".tflite", ".gguf",
)  # fmt: skip


def kb(n: int) -> int:
    return n // 1000


def mb(n: int) -> int:
    return n // 1_000_000
