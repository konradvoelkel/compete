#!/usr/bin/env python3
"""Draw the data of a competition with its generator and write them as files.

    uv run python tools/make_data.py --out DIR [--train N] [--test M]
    uv run python tools/make_data.py --verify DIR
    uv run python tools/make_data.py --install DIR
    uv run python tools/make_data.py --redraw DIR

Written into DIR, which must not exist yet or be empty:

    geomforms1.npz            public   x_train, y_train, x_test, all uint8
    sample_submission.csv     public   one line for each test picture, all class 0
    manifest.json             public   where the data come from: generator, Config, sizes, hashes
    ground_truth.csv          hidden   the classes of the test pictures
    ground_truth.seed.json    hidden   the seed of the test set

The two CSV files are files under the competition's contract (tools/contract.py): the sample is
a valid submission, and the hidden labels are the submission that is right everywhere.

Drawing never writes into a competition's data directory: the hidden labels there are git-ignored
and cannot be restored. Putting a set in place is a step of its own, --install, and the owner's
to order. It verifies the set first, then moves the labels that are there aside into
data/retired/<time>/ (git-ignored as well) and copies the new files in. Nothing is deleted.
After it: the rows of the contract in the competition's evaluate.py and in tools/validate.js,
the tests, and every earlier submission is void.

--redraw draws the set that is in place once more, from its own manifest and hidden seed. It is
for a change in how the files are written (2026-11-18: index,class with numbers instead of
id,label with words): the pictures and their classes stay what they are, the files get the form
of today. It refuses if the pictures do not come out byte for byte as the installed ones.

A seed is a recipe, the generated file is the truth (DEVELOPMENT_PLAN.md §16.3). So everything is
drawn twice and compared before a byte is written, the manifest holds the hash of what was
written, and --verify draws again from the manifest and the hidden seed and says whether the
recipe still gives these files. The seed of the test set is 128 random bits and is never taken
from the command line: a date could be found by trying, and a shell keeps its history.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import secrets
import shutil
import sys
import zipfile
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from types import ModuleType
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))

import rules  # noqa: E402
from build import ROOT, load_competition  # noqa: E402

TRAIN, TEST = 16384, 4000
# Pictures are drawn in blocks of this size. It is part of the recipe: another size, another stream.
BLOCK = 2048
PUBLIC = ("{slug}.npz", "sample_submission.csv", "manifest.json")
HIDDEN = ("ground_truth.csv", "ground_truth.seed.json")


def load_generator(slug: str) -> tuple[ModuleType, Path]:
    path = ROOT / slug / "generator.py"
    spec = importlib.util.spec_from_file_location(
        f"compete_{slug}_generator", path
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"no generator.py to load for {slug}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = (
        module  # dataclasses look their module up while it is being executed
    )
    spec.loader.exec_module(module)
    return module, path


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def draw(
    generator: Any, config: Any, seed: int, n: int
) -> tuple[np.ndarray, np.ndarray]:
    """n pictures as uint8 and their classes, drawn in blocks."""
    rng = np.random.default_rng(seed)
    pictures, classes = [], []
    for start in range(0, n, BLOCK):
        x, y = generator.sample_batch(config, rng, min(BLOCK, n - start))
        pictures.append(generator.to_uint8(x))
        classes.append(y.astype(np.uint8))
    return np.concatenate(pictures), np.concatenate(classes)


def npz_bytes(arrays: dict[str, np.ndarray]) -> bytes:
    """An .npz that np.load reads, with the same bytes for the same arrays: the entries carry a
    fixed date instead of the moment of writing."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, array in arrays.items():
            member = io.BytesIO()
            np.lib.format.write_array(member, array, allow_pickle=False)
            info = zipfile.ZipInfo(
                f"{name}.npy", date_time=(1980, 1, 1, 0, 0, 0)
            )
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, member.getvalue())
    return buffer.getvalue()


def generate(
    slug: str, train: int, test: int, train_seed: int, test_seed: int
) -> dict[str, bytes]:
    """Every file of one set, by name. Nothing is written here."""
    competition = load_competition(slug)
    generator, source = load_generator(slug)
    config = generator.Config()
    x_train, y_train = draw(generator, config, train_seed, train)
    x_test, y_test = draw(generator, config, test_seed, test)
    arrays = {"x_train": x_train, "y_train": y_train, "x_test": x_test}
    archive = npz_bytes(arrays)
    # The competition's contract, for as many test pictures as this draw has.
    contract = replace(competition.CONTRACT, rows=test)
    truth = contract.write(int(c) for c in y_test)
    manifest = {
        "competition": slug,
        "generator": {
            "file": f"{slug}/generator.py",
            "sha256": sha256(source.read_bytes()),
        },
        "config": asdict(config),
        "numpy": np.__version__,
        "block": BLOCK,
        "classes": {
            str(k): competition.CLASS_NAMES[k]
            for k in (generator.TRIANGLE, generator.SQUARE)
        },
        "train": {"n": train, "seed": str(train_seed)},
        "test": {"n": test},
        "arrays": {
            name: {
                "shape": list(a.shape),
                "dtype": str(a.dtype),
                "sha256": sha256(a.tobytes()),
            }
            for name, a in arrays.items()
        },
        "files": {
            f"{slug}.npz": {"bytes": len(archive), "sha256": sha256(archive)}
        },
    }
    hidden = {
        "competition": slug,
        "test_seed": str(test_seed),
        "ground_truth_sha256": sha256(truth),
    }
    return {
        f"{slug}.npz": archive,
        "sample_submission.csv": contract.write(0 for _ in range(test)),
        "manifest.json": (json.dumps(manifest, indent=2) + "\n").encode(),
        "ground_truth.csv": truth,
        "ground_truth.seed.json": (
            json.dumps(hidden, indent=2) + "\n"
        ).encode(),
    }


def make(
    slug: str,
    out: Path,
    train: int = TRAIN,
    test: int = TEST,
    train_seed: int | None = None,
    test_seed: int | None = None,
) -> Path:
    """Draw twice, compare, write into the empty directory *out*."""
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise SystemExit(
            f"make_data.py: {out} is not empty; nothing written. Name a directory of its own."
        )
    data = (ROOT / slug / "data").resolve()
    if out.resolve() == data or data in out.resolve().parents:
        raise SystemExit(
            f"make_data.py: {out} lies in the competition's data directory; nothing written."
        )
    if train < 2 or test < 2:
        raise SystemExit(
            "make_data.py: both sets need at least one picture of each class."
        )
    # A submission names every test picture; written with CRLF it must still fit under the cap.
    contract = replace(load_competition(slug).CONTRACT, rows=test)
    heaviest = (
        len(contract.write(contract.classes - 1 for _ in range(test)))
        + test
        + 1
    )
    if heaviest > rules.CSV_MAX:
        raise SystemExit(
            f"make_data.py: a submission for {test} test pictures can weigh {heaviest} bytes, the cap is "
            f"{rules.CSV_MAX} (tools/rules.py); nothing written."
        )
    train_seed = secrets.randbits(128) if train_seed is None else train_seed
    test_seed = secrets.randbits(128) if test_seed is None else test_seed
    if train_seed == test_seed:
        raise SystemExit(
            "make_data.py: training and test set must not share a seed."
        )
    files = generate(slug, train, test, train_seed, test_seed)
    if generate(slug, train, test, train_seed, test_seed) != files:
        raise SystemExit(
            "make_data.py: the same seeds gave other bytes the second time; nothing written."
        )
    out.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (out / name).write_bytes(content)
    return out


def redraw(slug: str, out: Path, data: Path | None = None) -> Path:
    """Draw the set that is in place again, from its manifest and its hidden seed, into the empty
    directory *out*, and return it.

    A seed is a recipe, the generated file is the truth: the pictures drawn now must be the
    installed ones byte for byte, or the recipe no longer gives this set and *out* is emptied
    again. The seed is read from its file and never shown.
    """
    data = data or ROOT / slug / "data"
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    hidden = json.loads(
        (data / "ground_truth.seed.json").read_text(encoding="utf-8")
    )
    train, test = manifest["train"], manifest["test"]
    make(
        slug,
        out,
        train["n"],
        test["n"],
        int(train["seed"]),
        int(hidden["test_seed"]),
    )
    pictures = f"{slug}.npz"
    if (out / pictures).read_bytes() != (data / pictures).read_bytes():
        shutil.rmtree(out)
        raise SystemExit(
            f"make_data.py: the recipe of the installed set no longer gives its pictures ({pictures} differs); "
            f"{out} is removed again, nothing is to be installed."
        )
    return out


def verify(directory: Path) -> list[str]:
    """What differs between the files in *directory* and a fresh draw from their own recipe."""
    manifest = json.loads(
        (directory / "manifest.json").read_text(encoding="utf-8")
    )
    hidden = json.loads(
        (directory / "ground_truth.seed.json").read_text(encoding="utf-8")
    )
    slug = manifest["competition"]
    generator, source = load_generator(slug)
    problems = []
    if sha256(source.read_bytes()) != manifest["generator"]["sha256"]:
        problems.append(
            f"{slug}/generator.py is not the file these data were drawn with"
        )
    if asdict(generator.Config()) != manifest["config"]:
        problems.append(
            "Config() is not the configuration these data were drawn with"
        )
    if BLOCK != manifest["block"]:
        problems.append(
            f"the block size is {BLOCK}, the data were drawn with {manifest['block']}"
        )
    # The archive on disk is held against its own manifest, its content against a fresh draw:
    # another zlib may pack the same arrays into other bytes, and that would not be a difference.
    archive = directory / f"{slug}.npz"
    if (
        not archive.is_file()
        or sha256(archive.read_bytes())
        != manifest["files"][archive.name]["sha256"]
    ):
        problems.append(f"{archive.name} is not the file the manifest names")
    train, test = manifest["train"], manifest["test"]
    fresh = generate(
        slug,
        train["n"],
        test["n"],
        int(train["seed"]),
        int(hidden["test_seed"]),
    )
    for name, entry in manifest["arrays"].items():
        if json.loads(fresh["manifest.json"])["arrays"].get(name) != entry:
            problems.append(f"the array {name} differs from a fresh draw")
    for name in ("sample_submission.csv", *HIDDEN):
        path = directory / name
        if not path.is_file():
            problems.append(f"{name} is missing")
        elif path.read_bytes() != fresh[name]:
            problems.append(f"{name} differs from a fresh draw")
    return problems


def install(
    directory: Path, data: Path | None = None, now: datetime | None = None
) -> list[str]:
    """Put the verified set in *directory* into the competition's data directory.

    The hidden files that are there are moved aside first, never deleted and never overwritten.
    Returns what was moved, as paths relative to the data directory.
    """
    problems = verify(directory)
    if problems:
        raise SystemExit(
            "make_data.py: not installed, the set is not what its recipe gives:\n  "
            + "\n  ".join(problems)
        )
    slug = json.loads(
        (directory / "manifest.json").read_text(encoding="utf-8")
    )["competition"]
    data = data or ROOT / slug / "data"
    names = [name.format(slug=slug) for name in PUBLIC] + list(HIDDEN)
    stamp = (now or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
    retired = data / "retired" / stamp
    if retired.exists():
        raise SystemExit(
            f"make_data.py: {retired} exists already; nothing moved, nothing installed."
        )
    moved = []
    for name in HIDDEN:
        if (data / name).exists():
            retired.mkdir(parents=True, exist_ok=True)
            shutil.move(data / name, retired / name)
            moved.append(f"retired/{stamp}/{name}")
    data.mkdir(parents=True, exist_ok=True)
    for name in names:
        # The public files are tracked by git, so the ones they replace are not lost.
        shutil.copyfile(directory / name, data / name)
    return moved


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--competition", default="geomforms1")
    parser.add_argument(
        "--out",
        type=Path,
        help="an empty directory of its own for the generated set",
    )
    parser.add_argument(
        "--train",
        type=int,
        default=TRAIN,
        help=f"training pictures (default {TRAIN})",
    )
    parser.add_argument(
        "--test", type=int, default=TEST, help=f"test pictures (default {TEST})"
    )
    parser.add_argument(
        "--verify",
        type=Path,
        metavar="DIR",
        help="draw a generated set again and compare",
    )
    parser.add_argument(
        "--install",
        type=Path,
        metavar="DIR",
        help="put a generated set into the data directory",
    )
    parser.add_argument(
        "--redraw",
        type=Path,
        metavar="DIR",
        help="draw the installed set again, into DIR",
    )
    args = parser.parse_args(argv)
    if (
        sum(
            option is not None
            for option in (args.out, args.verify, args.install, args.redraw)
        )
        != 1
    ):
        parser.error(
            "name exactly one of --out, --verify, --install and --redraw"
        )
    if args.redraw:
        out = redraw(args.competition, args.redraw)
        print(
            f"make_data.py: the installed set drawn again in {out}; its pictures are the installed ones"
        )
        print(
            f"  to put its files in place:  uv run python tools/make_data.py --install {out}"
        )
        return 0
    if args.install:
        moved = install(args.install)
        print(f"make_data.py: {args.install} installed")
        for line in moved:
            print(f"  moved aside, not deleted: {line}")
        print(
            "  next: the contract's rows in evaluate.py and tools/validate.js, uv run pytest;"
        )
        print("  after a new draw every earlier submission is void")
        return 0
    if args.verify:
        problems = verify(args.verify)
        for line in problems:
            print(f"make_data.py: {line}", file=sys.stderr)
        if not problems:
            print(
                f"make_data.py: {args.verify} is what its recipe gives (NumPy {np.__version__})"
            )
        return 1 if problems else 0
    out = make(args.competition, args.out, args.train, args.test)
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    size = manifest["files"][f"{args.competition}.npz"]["bytes"]
    print(
        f"make_data.py: {args.train} training and {args.test} test pictures in {out} ({size / 1e6:.1f} MB)"
    )
    print(
        "  public: "
        + ", ".join(name.format(slug=args.competition) for name in PUBLIC)
    )
    print("  hidden, never to be committed or shipped: " + ", ".join(HIDDEN))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
