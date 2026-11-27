"""tools/fetch_pyodide.py: the distribution for CI and the hook, fetched by its pins
(DEVELOPMENT_PLAN.md §49.2). Without a network: the sources are a fake distribution."""

from __future__ import annotations

import re
import urllib.request
from collections.abc import Callable
from pathlib import Path
from urllib.parse import unquote

import fetch_pyodide
import pyodide_files
import pytest
from conftest import fake_distribution


def served(source: Path, asked: list[str]) -> Callable[[str], bytes]:
    """A network that answers every address with the file of that name in *source*."""

    def get(url: str) -> bytes:
        asked.append(url)
        return (source / unquote(url.rsplit("/", 1)[1])).read_bytes()

    return get


def test_the_distribution_is_fetched_from_its_sources_and_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = fake_distribution(tmp_path / "net", monkeypatch)
    target = tmp_path / "vendor"
    asked: list[str] = []
    said = fetch_pyodide.provide(target, served(source, asked))
    assert pyodide_files.installed(target)
    assert said.startswith(f"{len(pyodide_files.files(target))} files")
    # The core first, the wheels only after the lock file that names them.
    core = len(pyodide_files.PINS)
    assert asked[:core] == [
        fetch_pyodide.CDN + name for name in pyodide_files.PINS
    ]
    assert asked[
        -1
    ] == fetch_pyodide.TORCH_RELEASE + pyodide_files.TORCH.replace("+", "%2B")
    assert sorted(unquote(url.rsplit("/", 1)[1]) for url in asked) == (
        pyodide_files.files(target)
    )

    def nothing(url: str) -> bytes:
        raise AssertionError(f"fetched again: {url}")

    assert "nothing fetched" in fetch_pyodide.provide(target, nothing)


@pytest.mark.parametrize(
    ("name", "said"),
    [
        (pyodide_files.TORCH, f"{pyodide_files.TORCH}: not the pinned content"),
        ("pyodide.asm.wasm", "pyodide.asm.wasm: not the pinned content"),
    ],
)
def test_a_file_that_arrives_changed_stops_the_run_and_nothing_is_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str, said: str
) -> None:
    source = fake_distribution(tmp_path / "net", monkeypatch)
    (source / name).write_bytes(b"somebody else's bytes")
    target = tmp_path / "vendor"
    with pytest.raises(SystemExit, match=re.escape(said)):
        fetch_pyodide.provide(target, served(source, []))
    assert not target.exists()


def test_the_wheels_are_not_asked_for_under_a_lock_file_that_is_not_the_pinned_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = fake_distribution(tmp_path / "net", monkeypatch)
    (source / pyodide_files.LOCK).write_text(
        '{"packages": {}}', encoding="utf-8"
    )
    asked: list[str] = []
    work = tmp_path / "work"
    work.mkdir()
    assert fetch_pyodide.fetch(work, served(source, asked)) == [
        f"{pyodide_files.LOCK}: not the pinned content"
    ]
    assert len(asked) == len(pyodide_files.PINS)


def test_the_release_of_torch_is_the_one_its_wheel_names() -> None:
    found = re.fullmatch(
        r"torch-([\d.]+)\+pyodide([\d.]+)\.r(\d+)-.*\.whl", pyodide_files.TORCH
    )
    assert found
    version, pyodide, build = found.groups()
    assert fetch_pyodide.TORCH_RELEASE.endswith(
        f"/torch-{version}-pyodide-{pyodide}-r{build}/"
    )
    assert f"/v{pyodide_files.VERSION}/" in fetch_pyodide.CDN


def test_a_download_is_tried_again_after_each_pause(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    tries: list[str] = []
    waited: list[float] = []

    class Answer:
        def __enter__(self) -> Answer:
            return self

        def __exit__(self, *_: object) -> None:
            pass

        def read(self) -> bytes:
            return b"bytes"

    def urlopen(url: str, timeout: float) -> Answer:
        tries.append(url)
        if len(tries) <= len(fetch_pyodide.PAUSES):
            raise TimeoutError("timed out")
        return Answer()

    monkeypatch.setattr(urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(fetch_pyodide.time, "sleep", waited.append)
    assert fetch_pyodide.download("https://example.test/a") == b"bytes"
    assert waited == list(fetch_pyodide.PAUSES)
    assert capsys.readouterr().err.count("TimeoutError; trying again") == 2

    def never(url: str, timeout: float) -> Answer:
        raise TimeoutError("timed out")

    monkeypatch.setattr(urllib.request, "urlopen", never)
    waited.clear()
    with pytest.raises(TimeoutError):
        fetch_pyodide.download("https://example.test/a")
    assert waited == list(fetch_pyodide.PAUSES)
    monkeypatch.setattr(fetch_pyodide, "PAUSES", ())
    with pytest.raises(TimeoutError):
        fetch_pyodide.download("https://example.test/a")
