"""tools/make_data.py: what a generated set consists of, what stays hidden, and that the tool
neither overwrites nor reaches into a competition's data directory."""

from __future__ import annotations

import csv
import json
from dataclasses import replace
from pathlib import Path
from types import ModuleType
from typing import Any

import make_data
import numpy as np
import pytest
from conftest import ROOT

SLUG = "geomforms1"
FILES = {
    "geomforms1.npz",
    "sample_submission.csv",
    "manifest.json",
    "ground_truth.csv",
    "ground_truth.seed.json",
}


@pytest.fixture(scope="module")
def made(tmp_path_factory: pytest.TempPathFactory) -> Any:
    return make_data.make(
        SLUG,
        tmp_path_factory.mktemp("made") / "set",
        train=64,
        test=40,
        train_seed=1,
        test_seed=2,
    )


def rows(path: Any) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_a_set_is_five_files_and_the_archive_holds_pictures_and_training_labels_only(
    made: Any, ev: ModuleType
) -> None:
    assert {p.name for p in made.iterdir()} == FILES
    with np.load(made / "geomforms1.npz", allow_pickle=False) as archive:
        assert set(archive.files) == {"x_train", "y_train", "x_test"}
        x_train, y_train, x_test = (
            archive["x_train"],
            archive["y_train"],
            archive["x_test"],
        )
    assert (
        x_train.shape == (64, 32, 32)
        and x_test.shape == (40, 32, 32)
        and y_train.shape == (64,)
    )
    assert x_train.dtype == y_train.dtype == x_test.dtype == np.uint8
    assert np.bincount(y_train).tolist() == [32, 32]

    truth = rows(made / "ground_truth.csv")
    assert [r["index"] for r in truth] == [str(i) for i in range(40)]
    assert sorted(r["class"] for r in truth) == ["0"] * 20 + ["1"] * 20
    assert ev.CLASS_NAMES == ("triangle", "square")
    sample = rows(made / "sample_submission.csv")
    assert [r["index"] for r in sample] == [r["index"] for r in truth] and {
        r["class"] for r in sample
    } == {"0"}


def test_what_is_public_says_nothing_about_the_test_labels(made: Any) -> None:
    manifest = (made / "manifest.json").read_text(encoding="utf-8")
    hidden = json.loads(
        (made / "ground_truth.seed.json").read_text(encoding="utf-8")
    )
    assert hidden["test_seed"] == "2" and set(hidden) == {
        "competition",
        "test_seed",
        "ground_truth_sha256",
    }
    # Neither the seed of the test set nor a hash of its labels: a hash would let somebody test a guess.
    assert (
        "test_seed" not in manifest
        and "ground_truth" not in manifest
        and hidden["ground_truth_sha256"] not in manifest
    )
    assert json.loads(manifest)["test"] == {"n": 40}
    assert json.loads(manifest)["train"] == {"n": 64, "seed": "1"}
    assert set(make_data.HIDDEN) == {
        "ground_truth.csv",
        "ground_truth.seed.json",
    }


def test_the_manifest_names_the_generator_the_configuration_and_the_file(
    made: Any,
) -> None:
    manifest = json.loads((made / "manifest.json").read_text(encoding="utf-8"))
    generator, source = make_data.load_generator(SLUG)
    assert manifest["generator"] == {
        "file": "geomforms1/generator.py",
        "sha256": make_data.sha256(source.read_bytes()),
    }
    assert manifest["config"]["circles_min"] == generator.Config().circles_min
    assert manifest["classes"] == {"0": "triangle", "1": "square"}
    archive = (made / "geomforms1.npz").read_bytes()
    assert manifest["files"]["geomforms1.npz"] == {
        "bytes": len(archive),
        "sha256": make_data.sha256(archive),
    }
    with np.load(made / "geomforms1.npz") as loaded:
        for name, entry in manifest["arrays"].items():
            assert (
                entry["sha256"] == make_data.sha256(loaded[name].tobytes())
                and entry["dtype"] == "uint8"
            )


def test_the_generated_sample_and_labels_are_files_under_the_contract(
    made: Any, ev: ModuleType
) -> None:
    """Both CSV files of a set are what a participant's file has to be: the sample a valid
    submission of one constant class, the labels the submission that is right everywhere."""
    contract = replace(ev.CONTRACT, rows=40)
    sample, truth = (
        (made / "sample_submission.csv").read_bytes(),
        (made / "ground_truth.csv").read_bytes(),
    )
    assert contract.check(sample) == [] and contract.check(truth) == []
    assert (
        len(np.unique(contract.values(sample))) == 1
        and len(np.unique(contract.values(truth))) == 2
    )
    ev.check_public_sample(made / "sample_submission.csv", contract)
    # And not under the competition's own, which counts another number of test pictures.
    assert [p.key for p in ev.CONTRACT.check(sample)] == [
        "err.rows",
        "err.missing",
    ]


def test_the_same_seeds_give_the_same_bytes_and_another_test_seed_another_test_set(
    made: Any, tmp_path: Path
) -> None:
    again = make_data.make(
        SLUG, tmp_path / "again", train=64, test=40, train_seed=1, test_seed=2
    )
    assert all(
        (again / name).read_bytes() == (made / name).read_bytes()
        for name in FILES
    )
    other = make_data.make(
        SLUG, tmp_path / "other", train=64, test=40, train_seed=1, test_seed=3
    )
    with (
        np.load(made / "geomforms1.npz") as a,
        np.load(other / "geomforms1.npz") as b,
    ):
        assert (
            a["x_train"].tobytes() == b["x_train"].tobytes()
            and a["x_test"].tobytes() != b["x_test"].tobytes()
        )


def test_without_seeds_given_both_are_drawn_and_differ_from_run_to_run(
    tmp_path: Path,
) -> None:
    first = make_data.make(SLUG, tmp_path / "a", train=8, test=8)
    second = make_data.make(SLUG, tmp_path / "b", train=8, test=8)
    seeds = [
        json.loads((d / "ground_truth.seed.json").read_text(encoding="utf-8"))[
            "test_seed"
        ]
        for d in (first, second)
    ]
    assert seeds[0] != seeds[1] and all(int(s) > 2**64 for s in seeds)


def test_nothing_is_overwritten(made: Any) -> None:
    before = {name: (made / name).read_bytes() for name in FILES}
    with pytest.raises(SystemExit, match="is not empty"):
        make_data.make(SLUG, made, train=8, test=8)
    assert {name: (made / name).read_bytes() for name in FILES} == before


def test_nothing_goes_into_the_competitions_data_directory() -> None:
    data = ROOT / SLUG / "data"
    listed = sorted(p.name for p in data.iterdir())
    for out in (data, data / "new", data / "a" / "b"):
        with pytest.raises(SystemExit, match="data directory|is not empty"):
            make_data.make(SLUG, out, train=8, test=8)
    assert sorted(p.name for p in data.iterdir()) == listed


def test_a_test_set_too_large_for_one_submission_is_refused(
    tmp_path: Path,
) -> None:
    with pytest.raises(SystemExit, match="the cap is"):
        make_data.make(SLUG, tmp_path / "large", train=8, test=20_000)
    assert not (tmp_path / "large").exists()


def test_training_and_test_set_never_share_a_seed(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="must not share a seed"):
        make_data.make(
            SLUG, tmp_path / "same", train=8, test=8, train_seed=5, test_seed=5
        )


def test_verify_accepts_a_fresh_set_and_names_what_was_changed(
    tmp_path: Path,
) -> None:
    made = make_data.make(
        SLUG, tmp_path / "set", train=16, test=12, train_seed=1, test_seed=2
    )
    assert make_data.verify(made) == []

    truth = made / "ground_truth.csv"
    original = truth.read_bytes()
    lines = original.decode().splitlines()
    lines[1] = "0,1" if lines[1] == "0,0" else "0,0"
    truth.write_bytes(("\n".join(lines) + "\n").encode())
    assert make_data.verify(made) == [
        "ground_truth.csv differs from a fresh draw"
    ]
    truth.write_bytes(original)

    archive = made / "geomforms1.npz"
    packed = archive.read_bytes()
    archive.write_bytes(packed[:-1] + bytes([packed[-1] ^ 1]))
    assert make_data.verify(made) == [
        "geomforms1.npz is not the file the manifest names"
    ]
    archive.write_bytes(packed)

    manifest = made / "manifest.json"
    recipe = json.loads(manifest.read_text(encoding="utf-8"))
    recipe["config"]["circles_max"] += 1
    recipe["train"]["seed"] = "7"
    manifest.write_text(json.dumps(recipe), encoding="utf-8")
    problems = make_data.verify(made)
    assert (
        "Config() is not the configuration these data were drawn with"
        in problems
    )
    assert "the array x_train differs from a fresh draw" in problems
    assert "the array x_test differs from a fresh draw" not in problems


def test_install_moves_the_old_labels_aside_and_deletes_nothing(
    tmp_path: Path,
) -> None:
    made = make_data.make(
        SLUG, tmp_path / "set", train=16, test=12, train_seed=1, test_seed=2
    )
    data = tmp_path / "data"
    data.mkdir()
    (data / "ground_truth.csv").write_bytes(b"id,label\n0,square\n")
    (data / "sample_submission.csv").write_bytes(b"id,label\n0,triangle\n")
    (data / "scores.json").write_bytes(b"{}")

    moved = make_data.install(
        made,
        data=data,
        now=make_data.datetime(2026, 11, 18, 2, 30, tzinfo=make_data.UTC),
    )
    assert moved == ["retired/20261118T023000Z/ground_truth.csv"]
    assert (
        data / "retired" / "20261118T023000Z" / "ground_truth.csv"
    ).read_bytes() == b"id,label\n0,square\n"
    assert all(
        (data / name).read_bytes() == (made / name).read_bytes()
        for name in FILES
    )
    assert (
        data / "scores.json"
    ).read_bytes() == b"{}"  # nothing but the set's own files is touched

    # A second set: now the seed is there too, and both hidden files go aside together.
    other = make_data.make(
        SLUG, tmp_path / "other", train=16, test=12, train_seed=1, test_seed=3
    )
    moved = make_data.install(
        other,
        data=data,
        now=make_data.datetime(2026, 11, 19, tzinfo=make_data.UTC),
    )
    assert moved == [
        f"retired/20261119T000000Z/{name}" for name in make_data.HIDDEN
    ]
    assert (
        data / "retired" / "20261119T000000Z" / "ground_truth.csv"
    ).read_bytes() == (made / "ground_truth.csv").read_bytes()
    with pytest.raises(SystemExit, match="exists already"):
        make_data.install(
            made,
            data=data,
            now=make_data.datetime(2026, 11, 19, tzinfo=make_data.UTC),
        )


def test_a_set_that_is_not_what_its_recipe_gives_is_not_installed(
    tmp_path: Path,
) -> None:
    made = make_data.make(
        SLUG, tmp_path / "set", train=16, test=12, train_seed=1, test_seed=2
    )
    (made / "sample_submission.csv").write_bytes(b"id,label\n0,triangle\n")
    data = tmp_path / "data"
    data.mkdir()
    (data / "ground_truth.csv").write_bytes(b"id,label\n0,square\n")
    with pytest.raises(SystemExit, match="not installed"):
        make_data.install(made, data=data)
    assert sorted(p.name for p in data.iterdir()) == ["ground_truth.csv"]


def installed(tmp_path: Path) -> tuple[Path, Path]:
    """A small set, put in place in a data directory of the test's own: (the set, the directory)."""
    made = make_data.make(
        SLUG, tmp_path / "set", train=16, test=12, train_seed=1, test_seed=2
    )
    data = tmp_path / "data"
    make_data.install(made, data=data)
    return made, data


def test_the_installed_set_can_be_drawn_again_from_its_own_recipe(
    tmp_path: Path,
) -> None:
    """For a change in how the files are written: the same seeds, read from the files and from
    nowhere else, give the same pictures and labels, in the form the writer has today."""
    made, data = installed(tmp_path)
    again = make_data.redraw(SLUG, tmp_path / "again", data=data)
    assert {p.name for p in again.iterdir()} == FILES
    assert all(
        (again / name).read_bytes() == (made / name).read_bytes()
        for name in FILES
    )
    assert make_data.verify(again) == []


def test_a_recipe_that_no_longer_gives_the_installed_pictures_is_not_drawn_again(
    tmp_path: Path,
) -> None:
    """A seed is a recipe, the generated file is the truth: where the two part, nothing is left
    behind that could be installed over the labels that are in place."""
    _, data = installed(tmp_path)
    other = make_data.make(
        SLUG, tmp_path / "other", train=16, test=12, train_seed=1, test_seed=3
    )
    (data / "geomforms1.npz").write_bytes(
        (other / "geomforms1.npz").read_bytes()
    )
    before = {p.name: p.read_bytes() for p in data.iterdir()}
    with pytest.raises(SystemExit, match="no longer gives its pictures"):
        make_data.redraw(SLUG, tmp_path / "again", data=data)
    assert not (tmp_path / "again").exists()
    assert {p.name: p.read_bytes() for p in data.iterdir()} == before


def test_git_ignores_everything_hidden() -> None:
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert {
        "*/data/ground_truth.csv",
        "*/data/ground_truth.seed.json",
        "*/data/retired/",
    } <= set(ignored)


# ------------------------------------------------------------- the set in the repository


def test_the_pictures_in_the_repository_are_what_their_manifest_names(
    ev: ModuleType, ids: list[int]
) -> None:
    """Public half of the installed set: tracked, shipped, and held against its manifest. The
    hidden half is not in a clone, so the labels here are the tests' own."""
    data = ROOT / SLUG / "data"
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    archive = data / "geomforms1.npz"
    assert manifest["files"]["geomforms1.npz"]["sha256"] == make_data.sha256(
        archive.read_bytes()
    )
    assert (
        ids == list(range(manifest["test"]["n"]))
        and ev.CONTRACT.rows == manifest["test"]["n"]
    )
    assert manifest["classes"] == {
        str(number): name for number, name in enumerate(ev.CLASS_NAMES)
    }
    with np.load(archive, allow_pickle=False) as loaded:
        assert set(loaded.files) == set(ev.DATA_ARRAYS)
        assert loaded["x_test"].shape == (len(ids), 32, 32)
        assert loaded["x_train"].shape == (manifest["train"]["n"], 32, 32)
        assert (
            np.bincount(loaded["y_train"]).tolist()
            == [manifest["train"]["n"] // 2] * 2
        )
        for name, entry in manifest["arrays"].items():
            assert entry["sha256"] == make_data.sha256(
                loaded[name].tobytes()
            ), name


def test_the_generator_is_still_the_one_the_pictures_were_drawn_with() -> None:
    """While a set is installed, geomforms1/generator.py is frozen: any line of it may move the
    stream of random numbers, and then the seed no longer gives these pictures (§16.3). Whoever
    has to change it draws a new set, between two competitions."""
    manifest = json.loads(
        (ROOT / SLUG / "data" / "manifest.json").read_text(encoding="utf-8")
    )
    generator, source = make_data.load_generator(SLUG)
    assert manifest["generator"]["sha256"] == make_data.sha256(
        source.read_bytes()
    )
    assert manifest["config"] == make_data.asdict(generator.Config())
    assert manifest["block"] == make_data.BLOCK


def test_placeholder_labels_are_a_file_under_the_contract_and_never_written_over_anything(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], ev: ModuleType
) -> None:
    import placeholder_data

    data = tmp_path / "data"
    data.mkdir()
    assert placeholder_data.main(data) == 0
    before = (data / "ground_truth.csv").read_bytes()
    assert (
        ev.CONTRACT.check(before) == []
        and len(np.unique(ev.CONTRACT.values(before))) == 2
    )
    assert (
        placeholder_data.main(data) == 1
        and (data / "ground_truth.csv").read_bytes() == before
    )
    assert "nothing written" in capsys.readouterr().err
