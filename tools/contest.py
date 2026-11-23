"""One competition: scoring, ranking and every page of its own (DEVELOPMENT_PLAN.md §43.7).

Until 2026-11-23 all of this stood in geomforms1/evaluate.py, as functions of that one module.
A competition is now an object of this class: geomforms1/evaluate.py makes one from its own
definition, and a challenge made on the moderation page gets one from its entry
(tools/challenge.py, §47). What it says about itself (COMPETITION, TEXT, PICTURES, DATA_TEXT) is the same
for both; what it does with a submission is the same code for every competition.

The names are the ones geomforms1/evaluate.py had (COMPETITION, CONTRACT, load_ground_truth(),
board_files(), ...), so that the service, the scorer, the build and the tests address any
competition as they addressed that module.

**This file reads hidden labels where it is handed them, and gives nothing of them away but
scores** (CLAUDE.md, "Was beißt" 27, 34). On the server only the scorer calls the parts that
read labels.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import io
import json
import os
import subprocess
import sys
import zipfile
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import brand
import numpy as np
from contract import Contract, Kind
from sitelib import (
    PICTURE_ARRAYS,
    PREVIEW_COLUMNS,
    PREVIEW_ROWS,
    Competition,
    Problem,
    Run,
    Site,
    check_page,
    check_paths,
    competition_card,
    competition_paths,
    crumbs,
    data_name,
    data_page,
    data_paths,
    develop_page,
    develop_paths,
    develops,
    esc,
    fmt_number,
    format_section,
    home_path,
    in_language,
    mark,
    options,
    page,
    preview_names,
    preview_sheet,
    submit_page,
    submit_paths,
    t,
)


@dataclass(frozen=True)
class Metric:
    """One number a submission is scored with: its key in the score table and in
    leaderboard.json, the key of its column head in sitelib.STRINGS, and which way is better."""

    key: str
    column: str
    higher_is_better: bool


# What each kind of contract is scored with, in the order of the ranking: the first decides,
# the second breaks a tie, then the earlier submission (§4.9, §43.7, §47.2).
METRICS = {
    Kind.CLASSIFICATION: (
        Metric("accuracy", "col.accuracy", True),
        Metric("macro_f1", "col.f1", True),
    ),
    # Each of k classes there or not: the share of right entries, then F1 class by class.
    Kind.INCLUSIVE: (
        Metric("hamming", "col.hamming", True),
        Metric("macro_f1", "col.f1", True),
    ),
    Kind.REGRESSION: (
        Metric("mse", "col.mse", False),
        Metric("mae", "col.mae", False),
    ),
}


@dataclass
class Result:
    participant: str
    file: str
    submitted: str  # ISO 8601, UTC
    # The two metrics of the competition (METRICS), counted on the whole test set: what a
    # submission is ranked by, and never shown.
    score: float | None = None
    score2: float | None = None
    # The same two on the half of the test set that shown_half() picks: what the leaderboard prints.
    shown_score: float | None = None
    shown_score2: float | None = None
    rank: int | None = None
    problems: list[Problem] = field(default_factory=list)
    # What makes two results the same team: the normalised team name, or the file's own name.
    team: str = ""
    # Only for rows of the score table: the submission's id and its commit in the submissions repository.
    submission: str = ""
    commit: str = ""
    size: int = 0
    # The run whose test pictures the submission answers (DEVELOPMENT_PLAN.md §40).
    run: int = 1
    # Which way each of the two metrics is better; set by the competition that scored it.
    higher: tuple[bool, bool] = (True, True)

    def __post_init__(self) -> None:
        self.team = self.team or self.participant

    @property
    def valid(self) -> bool:
        return not self.problems

    @property
    def scores(self) -> tuple[float, float]:
        """The two metrics of a scored submission. A rejected one has none, and asking it
        raises ValueError: whoever ranks or shows scores has sorted those out first."""
        if self.score is None or self.score2 is None:
            raise ValueError("a submission that was not scored has no scores")
        return self.score, self.score2

    @property
    def shown(self) -> tuple[float, float]:
        """The two metrics on the shown half of the test set: the numbers of the leaderboard.
        Raises ValueError for a submission that was not scored, like scores."""
        if self.shown_score is None or self.shown_score2 is None:
            raise ValueError("a submission that was not scored has no scores")
        return self.shown_score, self.shown_score2

    @property
    def order(self) -> tuple[float, float, str]:
        """The sort key of the ranking: the better first metric first, then the better second,
        then the earlier submission."""
        first, second = self.scores
        return (
            -first if self.higher[0] else first,
            -second if self.higher[1] else second,
            self.submitted,
        )

    @property
    def errors(self) -> list[str]:
        """The problems in English, for the console and leaderboard.json."""
        return [p.text("en") for p in self.problems]


def utc_now() -> dt.datetime:
    return dt.datetime.now(dt.UTC)


def submission_time(path: Path) -> dt.datetime:
    """Time of the last git commit touching *path*; falls back to mtime.

    In a fresh checkout every file's mtime is the checkout time, so the
    commit timestamp is the only meaningful "submitted at" value.
    """
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%ct", "--", path.name],
            cwd=path.parent,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        if out:
            return dt.datetime.fromtimestamp(int(out), tz=dt.UTC)
    except (OSError, subprocess.CalledProcessError, ValueError):
        pass
    return dt.datetime.fromtimestamp(path.stat().st_mtime, tz=dt.UTC)


def fmt_time(iso: str, lang: str = "en") -> str:
    moment = dt.datetime.fromisoformat(iso).astimezone(dt.UTC)
    return moment.strftime(t(lang, "time"))


def f1(hit: int, said: int, there: int) -> float:
    """F1 from the count of hits, of predictions and of true cases; 0 where there are neither,
    as scikit-learn's zero_division=0 counts it."""
    return 2 * hit / (said + there) if said + there else 0.0


def macro_f1(truth: np.ndarray, pred: np.ndarray, classes: int) -> float:
    """The mean of the classes' F1, for predictions and labels by index.

    A class that is never predicted and never true scores 0, as scikit-learn's
    f1_score(average="macro", zero_division=0) does.
    """
    scores = [
        f1(
            int(((truth == cls) & (pred == cls)).sum()),
            int((pred == cls).sum()),
            int((truth == cls).sum()),
        )
        for cls in range(classes)
    ]
    return sum(scores) / len(scores)


def macro_f1_columns(truth: np.ndarray, pred: np.ndarray) -> float:
    """For an inclusive classification, rows of 0 and 1: the mean over the classes of each
    one's F1, counting 1 as the class being there. scikit-learn's f1_score(average="macro",
    zero_division=0) on the same rows."""
    scores = [
        f1(
            int(((truth[:, cls] == 1) & (pred[:, cls] == 1)).sum()),
            int((pred[:, cls] == 1).sum()),
            int((truth[:, cls] == 1).sum()),
        )
        for cls in range(truth.shape[1])
    ]
    return sum(scores) / len(scores)


def errors_of(truth: np.ndarray, pred: np.ndarray) -> np.ndarray:
    """prediction - truth for every value, in float64: float32 squares lose digits."""
    return pred.astype(np.float64) - truth.astype(np.float64)


def mse(truth: np.ndarray, pred: np.ndarray) -> float:
    """Mean squared error over every value, without scikit-learn (the scorer has polars and
    numpy alone). With d values per case the mean over all of them, which is the mean of the d
    errors scikit-learn's mean_squared_error() averages."""
    return float(np.mean(errors_of(truth, pred) ** 2))


def mae(truth: np.ndarray, pred: np.ndarray) -> float:
    """Mean absolute error."""
    return float(np.mean(np.abs(errors_of(truth, pred))))


def label_text(value: Any, whole: bool) -> str:
    """One label as the shown half hashes it: a class as its number, a value as Python prints
    the float it is. These are the spellings polars gave before §47, kept, so that the half of a
    run scored before stays the same half."""
    return str(int(value)) if whole else str(float(value))


def shown_half(truth: np.ndarray) -> np.ndarray:
    """Which test cases the leaderboard's numbers are counted on: exactly half of them
    (DEVELOPMENT_PLAN.md §30; the owner's answer to label probing, 2026-11-18). A submission is
    ranked by all test cases, but shown with its scores on this half only, so that a number on
    the page says nothing about the other half.

    The half is picked by a hash of the labels themselves: the same labels give the same half
    wherever they are scored, in whatever spelling their file is written, and nobody without
    the labels can say which cases are in it. Returns a mask, True for a shown case.
    """
    whole = np.issubdtype(truth.dtype, np.integer)
    labels = (
        "|".join(label_text(value, whole) for value in row)
        if truth.ndim == 2
        else label_text(row, whole)
        for row in truth
    )
    secret = hashlib.sha256(",".join(labels).encode("ascii")).digest()
    by_hash = sorted(
        range(len(truth)),
        key=lambda index: hashlib.sha256(
            secret + str(index).encode("ascii")
        ).digest(),
    )
    chosen = set(by_hash[: len(truth) // 2])
    return np.array(
        [index in chosen for index in range(len(truth))], dtype=bool
    )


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


# What a draw gives: (pictures as .npz, the hidden labels as a file under the contract), from
# the sizes of the two sets and two seeds.
Generate = Callable[[int, int, int, int], tuple[bytes, bytes]]

# The draw the sharing cards show (§44): pictures of the competition's distribution from seeds
# no run can have, since a typed seed has at least twenty digits and a rolled one 128 bits. So
# the card is the same in every run, and it needs no file of the run.
ILLUSTRATION = (0, 1)
# Pictures on a card, and how many are drawn for it.
CARD_PICTURES = 9
DRAWN_FOR_CARD = 12
# The pictures of a card, by competition, kind and parameters: drawn once per process.
ILLUSTRATIONS: dict[tuple[str, str, str], list[bytes]] = {}


@dataclass
class Contest:
    """One competition with everything that is its own. The upper-case attributes are what
    geomforms1/evaluate.py had as constants; the methods are its functions."""

    COMPETITION: Competition
    # What a picture shows, per language: one paragraph (trusted HTML).
    PICTURES: dict[str, str]
    # The task, per language (trusted HTML); placeholders as render_page() fills them.
    TEXT: dict[str, str]
    # The file of pictures, per language, for the data page (trusted HTML).
    DATA_TEXT: dict[str, str]
    # The directory files of the competition are named relative to: its examples, its sample,
    # its data. For a competition from the moderation page, the directory of its kind.
    HERE: Path
    # The example model per language, as source text (COMPETITION.example names the files).
    examples: dict[str, str] = field(default_factory=dict)
    # The sample submission as a file, or None: then it is the constant first class (or 0) as
    # the contract writes it.
    sample_file: Path | None = None
    # How a run is drawn, and the files that make up the recipe besides the seeds (their hash
    # goes into the run's file of the history). None for a competition without a generator.
    generate: Generate | None = None
    recipe: tuple[Path, ...] = ()
    # Whether its first run came with the repository (geomforms1 until its reset, §43.6):
    # then run 1 has no file in the seed history and its labels lie at <labels>/<slug>.csv.
    brought_first_run: bool = False
    # Shown on the site, or only on the moderation page (§43.7). Code-made ones always are.
    public: bool = True
    # Where it comes from: "code" (a directory of this repository) or "moderation".
    origin: str = "code"
    # What it was made from on the moderation page: kind and parameters, for that page to say.
    kind: str = ""
    params: dict = field(default_factory=dict)
    # The pictures of the sharing card, where they were drawn elsewhere: a challenge's draw keeps
    # them in its entry (tools/challenge.py), since nothing that shows pages runs its generator.
    illustrated: tuple[bytes, ...] | None = None

    # ------------------------------------------------------------------ attributes

    @property
    def CONTRACT(self) -> Contract:  # noqa: N802  (the module's name for it)
        return self.COMPETITION.contract

    @property
    def CLASS_NAMES(self) -> tuple[str, ...]:  # noqa: N802
        names = self.COMPETITION.class_names or {}
        return names.get("en", ())

    @property
    def SAMPLE(self) -> Path:  # noqa: N802
        return self.sample_file or self.HERE / "data" / "sample_submission.csv"

    @property
    def DATA_ARRAYS(self) -> tuple[str, ...]:  # noqa: N802
        return PICTURE_ARRAYS

    @property
    def SCORES(self) -> Path:  # noqa: N802
        return self.HERE / "data" / "scores.json"

    @property
    def slug(self) -> str:
        return self.COMPETITION.slug

    @property
    def metrics(self) -> tuple[Metric, Metric]:
        first, second = METRICS[self.CONTRACT.kind]
        return first, second

    # ---------------------------------------------------------------------- files

    def default_ground_truth(self) -> Path:
        return Path(
            os.environ.get(
                "GROUND_TRUTH_PATH", self.HERE / "data" / "ground_truth.csv"
            )
        )

    def sample_bytes(self) -> bytes:
        """The public example of the format: one constant prediction for every test case."""
        if self.sample_file is not None or self.SAMPLE.is_file():
            return self.SAMPLE.read_bytes()
        contract = self.CONTRACT
        value: int | float = 0 if contract.classes else 0.0
        row: Any = value if contract.width == 1 else [value] * contract.width
        return contract.write([row] * contract.rows)

    def load_ground_truth(
        self, path: Path, contract: Contract | None = None
    ) -> np.ndarray:
        """The hidden labels: the class (or value) of each test picture, element i for the
        picture with index i.

        They are a file under the competition's own contract, the submission that is right
        everywhere. Ends the program with a message if the file is missing or is no such file.
        The message names the file and what is wrong with its form, never a label.
        """
        contract = contract or self.CONTRACT
        if not path.is_file():
            sys.exit(
                f"[evaluate] ground truth not found: {path}\n"
                "  Set GROUND_TRUTH_PATH or pass --ground-truth. In a checkout without the hidden labels:\n"
                "  uv run python tools/placeholder_data.py"
            )
        data = path.read_bytes()
        problems = contract.check(data)
        if problems:
            said = "; ".join(p.text("en") for p in problems)
            old = (
                "\n  It is written in the format of before 2026-11-18 (id,label with class names). Draw the set again"
                "\n  with its own recipe and put it in place: tools/make_data.py --redraw DIR, then --install DIR"
                if data.startswith(b"id,label")
                else ""
            )
            sys.exit(
                f"[evaluate] {path.name} is no file under the contract "
                f"({contract.header}, {contract.rows} test cases): {said}{old}"
            )
        return contract.values(data)

    def check_public_sample(
        self, sample_path: Path, contract: Contract | None = None
    ) -> None:
        """The sample submission is published as the example of the format.

        Two gates, both about the one file that sits next to the hidden labels:
        * it must be a valid file under the contract, or the example teaches the wrong format;
        * it must carry one constant prediction. A sample produced by copying the ground truth
          and forgetting to blank it would publish the answers.

        Ends the program with a message if either does not hold.
        """
        contract = contract or self.CONTRACT
        if not sample_path.is_file():
            sys.exit(f"[evaluate] sample submission not found: {sample_path}")
        self.check_sample_bytes(
            sample_path.read_bytes(), sample_path.name, contract
        )

    def check_sample_bytes(
        self, data: bytes, name: str, contract: Contract | None = None
    ) -> None:
        contract = contract or self.CONTRACT
        problems = contract.check(data)
        if problems:
            sys.exit(
                f"[evaluate] {name} is no valid submission: "
                + "; ".join(p.text("en") for p in problems)
            )
        if len(np.unique(contract.values(data))) != 1:
            sys.exit(
                f"[evaluate] {name} must carry one constant prediction.\n"
                "  It is public. Varying predictions there could be the hidden answers."
            )

    def check_public_data(self, path: Path, truth: np.ndarray) -> int:
        """The file of pictures is published, and its test pictures are what a submission answers.

        Four gates, and the number of training pictures as the result:
        * it holds the three arrays and no fourth: one more could be the answers;
        * it has one test picture for each label, and the index is the row number, or a
          submission cannot say which picture it means;
        * its pictures have the size the competition names (COMPETITION.picture): the pages
          say it, and the preview is cut to it;
        * where a manifest lies next to it (tools/make_data.py), it is the file the manifest
          names. A seed is a recipe, the generated file is the truth.
        """
        arrays = self.DATA_ARRAYS
        if not path.is_file():
            sys.exit(
                f"[evaluate] the file of pictures is missing: {path}\n  uv run python tools/make_data.py --help"
            )
        with np.load(path, allow_pickle=False) as archive:
            if tuple(sorted(archive.files)) != tuple(sorted(arrays)):
                sys.exit(
                    f"[evaluate] {path.name}: holds {sorted(archive.files)}, published are only {list(arrays)}"
                )
            n_train, n_labels, n_test = (
                archive[name].shape[0] for name in arrays
            )
            sizes = {
                tuple(archive[name].shape[1:])
                for name in (arrays[0], arrays[2])
            }
        picture = self.COMPETITION.picture
        if picture and sizes != {picture}:
            sys.exit(
                f"[evaluate] {path.name}: pictures of {sorted(sizes)}, the competition names {picture}"
            )
        if n_train != n_labels:
            sys.exit(
                f"[evaluate] {path.name}: {n_train} training pictures, {n_labels} labels"
            )
        if n_test != len(truth):
            sys.exit(
                f"[evaluate] {path.name}: {n_test} test pictures, but the ground truth has {len(truth)} labels"
            )
        manifest = path.with_name("manifest.json")
        if manifest.is_file():
            named = (
                json.loads(manifest.read_text(encoding="utf-8"))["files"]
                .get(path.name, {})
                .get("sha256")
            )
            if hashlib.sha256(path.read_bytes()).hexdigest() != named:
                sys.exit(
                    f"[evaluate] {path.name} is not the file {manifest.name} names"
                )
        return n_train

    # -------------------------------------------------------------------- scoring

    def check_submission(self, data: bytes) -> list[Problem]:
        """Everything that is wrong with a submission's CSV, all of it at once; nothing, if it
        is valid. No label is needed for it: the contract says what a file is.

        This is the one definition of "valid" on the Python side (tools/contract.py). The
        service asks it for every upload, scored() before it scores, and tests/test_parity.py
        holds it against the validator students run.
        """
        return self.CONTRACT.check(data)

    def macro_f1(
        self, truth: np.ndarray, pred: np.ndarray, classes: int | None = None
    ) -> float:
        return macro_f1(truth, pred, classes or self.CONTRACT.classes)

    def measure(
        self, truth: np.ndarray, pred: np.ndarray
    ) -> tuple[float, float]:
        """The two metrics of the competition for *pred* against *truth*, case by case."""
        kind = self.CONTRACT.kind
        if kind is Kind.CLASSIFICATION:
            return (
                int((pred == truth).sum()) / len(truth),
                macro_f1(truth, pred, self.CONTRACT.classes),
            )
        if kind is Kind.INCLUSIVE:
            return (
                int((pred == truth).sum()) / truth.size,
                macro_f1_columns(truth, pred),
            )
        return mse(truth, pred), mae(truth, pred)

    def shown_half(self, truth: np.ndarray) -> np.ndarray:
        return shown_half(truth)

    def scored(self, res: Result, data: bytes, truth: np.ndarray) -> Result:
        """Fill *res* from a CSV against the hidden labels and return it.

        The numbers are counted here, without scikit-learn: the scorer on the server
        (service/score.py) runs with polars and numpy alone (service/requirements.txt).
        scikit-learn stays an oracle the tests hold these counts against (tests/test_evaluate.py).
        """
        res.higher = (
            self.metrics[0].higher_is_better,
            self.metrics[1].higher_is_better,
        )
        res.problems = self.check_submission(data)
        if res.problems:
            return res
        pred = self.CONTRACT.values(data)
        res.score, res.score2 = self.measure(truth, pred)
        half = shown_half(truth)
        res.shown_score, res.shown_score2 = self.measure(
            truth[half], pred[half]
        )
        return res

    def score_submission(
        self,
        path: Path,
        truth: np.ndarray,
        participant: str = "",
        submitted: str = "",
    ) -> Result:
        """Score one file. *participant* and *submitted* come from the submission's own record
        where there is one (tools/moderate.py); a flat file is named by its stem and timed by its
        commit."""
        res = Result(
            participant=participant or path.stem,
            file=path.name,
            submitted=submitted
            or submission_time(path).isoformat(timespec="seconds"),
        )
        return self.scored(res, path.read_bytes(), truth)

    def score_bytes(
        self, data: bytes, truth: np.ndarray, participant: str, submitted: str
    ) -> Result:
        """Score a submission's CSV as it was read: from its bytes, never from a path a second
        time (the reader of the clone has checked the bytes, not what a path leads to later)."""
        return self.scored(
            Result(
                participant=participant,
                file="submission.csv",
                submitted=submitted,
            ),
            data,
            truth,
        )

    def as_json(self, res: Result) -> dict:
        """The row of leaderboard.json: public, so its two numbers are those of the shown
        half. What a submission scores on the whole test set leaves the scorer only as a rank."""
        first, second = self.metrics
        return {
            "participant": res.participant,
            "file": res.file,
            "submitted": res.submitted,
            first.key: res.shown_score,
            second.key: res.shown_score2,
            "rank": res.rank,
            "errors": res.errors,
            "valid": res.valid,
            "run": res.run,
        }

    @staticmethod
    def rank(results: list[Result]) -> list[Result]:
        """Sort valid results (the better first metric, then the second, then the earlier
        submission). Ranks use standard competition ranking ("1224"): equal scores share a
        rank. Invalid submissions are appended unranked."""
        valid = sorted((r for r in results if r.valid), key=lambda r: r.order)
        prev, prev_rank = None, 0
        for i, r in enumerate(valid, start=1):
            key = tuple(round(score, 12) for score in r.scores)
            r.rank = prev_rank if key == prev else i
            prev, prev_rank = key, r.rank
        invalid = sorted(
            (r for r in results if not r.valid), key=lambda r: r.participant
        )
        return valid + invalid

    @staticmethod
    def leader(results: list[Result], run: int | None = None) -> str | None:
        """The team in first place among ranked *results* of the current run (*run*, or the
        latest any result is of), by the name it gave itself, or None while nobody has a valid
        submission there. The landing page says it next to the competition."""
        current = (
            run if run is not None else max((r.run for r in results), default=1)
        )
        return next(
            (
                r.participant
                for r in results
                if r.rank == 1 and r.run == current
            ),
            None,
        )

    def rank_runs(self, results: list[Result]) -> list[Result]:
        """rank() within each run: results of different runs answered different test pictures
        and are not compared. Ordered by run, newest first."""
        ranked: list[Result] = []
        for number in sorted({r.run for r in results}, reverse=True):
            ranked += self.rank([r for r in results if r.run == number])
        return ranked

    @staticmethod
    def for_the_board(results: list[Result]) -> list[Result]:
        """What a team shows on the page: its best valid submission, and its newest one if that
        one was rejected, so the reason stays readable (DEVELOPMENT_PLAN.md §4.9). A flat file
        is a team of its own, so nothing changes for the way by hand."""
        # A team in each run: what it did on earlier data stays there and does not count now.
        teams: dict[tuple[str, int], list[Result]] = {}
        for r in results:
            teams.setdefault((r.team, r.run), []).append(r)
        shown = []
        for group in teams.values():
            valid = [r for r in group if r.valid]
            if valid:
                shown.append(min(valid, key=lambda r: r.order))
            newest = max(group, key=lambda r: r.submitted)
            if not newest.valid:
                shown.append(newest)
        return shown

    def table_key(self, n_test: int) -> tuple:
        """What a score table must have been scored for to be read here."""
        return (self.slug, n_test, self.CONTRACT.as_json(), n_test // 2)

    def load_scores(self, path: Path, n_test: int) -> list[Result]:
        """The rows of the score table as results. The table was scored elsewhere, so the one
        thing checked here is that it was scored for this competition under the contract of
        today: a row that was valid under another one is not valid now."""
        if not path.is_file():
            return []
        table = json.loads(path.read_text(encoding="utf-8"))
        if (
            table.get("competition"),
            table.get("n_test"),
            table.get("contract"),
            # A table from before the shown half has no such numbers in its rows.
            table.get("shown"),
        ) != self.table_key(n_test):
            sys.exit(
                f"[evaluate] {path.name} was scored for {table.get('competition')!r} with {table.get('n_test')} test "
                f"cases ({table.get('shown')} of them shown) under the contract {table.get('contract')}; this is "
                f"{self.slug!r} with {n_test} ({n_test // 2} shown) under {self.CONTRACT.as_json()}.\n  Score again."
            )
        first, second = self.metrics
        higher = (first.higher_is_better, second.higher_is_better)
        return [
            Result(
                participant=row["team"],
                file="submission.csv",
                submitted=row["submitted"],
                score=row[first.key],
                score2=row[second.key],
                shown_score=row[f"shown_{first.key}"],
                shown_score2=row[f"shown_{second.key}"],
                problems=[
                    Problem(p["key"], p["params"]) for p in row["problems"]
                ],
                team=row["key"],
                submission=row["id"],
                commit=row["commit"],
                size=row["bytes"],
                # A table from before the runs (§40) knows only run 1.
                run=row.get("run", 1),
                higher=higher,
            )
            for row in table["scored"]
        ]

    @staticmethod
    def runs_of(path: Path | None) -> list[Run]:
        """The runs the score table names, oldest first; run 1 alone where it names none or
        there is no table. The scorer writes them there from the seed history
        (service/runs.py), so that the moderation page can say them without reading the
        history. A table of a competition without a run names an empty list, and so does this."""
        if path is None or not path.is_file():
            return [Run()]
        # A table that is none names no runs: the moderation page still answers (read_table()
        # in service/mod.py reads it the same way).
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))
            named = loaded.get("runs")
            if named == [] and loaded.get("no_run"):
                return []
            found = [
                Run(int(item["run"]), item["since"], item.get("until"))
                for item in named or []
            ]
        except (ValueError, AttributeError, KeyError, TypeError):
            return [Run()]
        if any(
            not (run.since is None or isinstance(run.since, str))
            or not (run.until is None or isinstance(run.until, str))
            for run in found
        ):
            return [Run()]
        return found or [Run()]

    # ----------------------------------------------------------------------- HTML

    def render_page(
        self,
        results: list[Result],
        n_test: int,
        site: Site,
        lang: str,
        n_train: int = 0,
        runs: list[Run] | None = None,
    ) -> str:
        """The competition's page in one language. *runs* are the competition's runs, oldest
        first (run 1 alone by default, none after a reset): the board of the current one comes
        first, every earlier one follows on its own, newest first (DEVELOPMENT_PLAN.md §40)."""
        runs = [Run()] if runs is None else runs
        # The run that is going: none before the first, and none after one ended (§47.3).
        current = runs[-1] if runs and runs[-1].until is None else None
        earlier = runs[:-1] if current is not None else runs
        number = current.number if current else 0
        valid = [r for r in results if r.valid and r.run == number]
        invalid = [r for r in results if not r.valid and r.run == number]
        c = self.COMPETITION
        paths = competition_paths(c.slug, c.languages)
        first, second = self.metrics

        def th(key: str, css: str = "") -> str:
            return f'<th scope="col"{f' class="{css}"' if css else ""}>{esc(t(lang, key))}</th>'

        def card(named: str, head: str, rows: str) -> str:
            """A table in its box. The box scrolls sideways where the page is narrow, so the
            keyboard reaches it, and it is named by the heading above it (§42.3 Nr. 8)."""
            return (
                f'<div class="card" role="region" tabindex="0" aria-labelledby="{named}">'
                f"<table><thead><tr>{head}</tr></thead><tbody>\n{rows}\n</tbody></table></div>"
            )

        def table(rows_of: list[Result], named: str) -> str:
            if not rows_of:
                return f'<div class="card"><p class="empty">{esc(t(lang, "board.empty"))}</p></div>'
            rows = "\n".join(
                f"<tr{' class="top1"' if r.rank == 1 else ''}>"
                f'<td class="rank">{r.rank}</td>'
                f'<th scope="row" class="name">{esc(r.participant)}</th>'
                f'<td class="num">{fmt_number(lang, r.shown[0])}</td>'
                f'<td class="num">{fmt_number(lang, r.shown[1])}</td>'
                f'<td class="when"><time datetime="{esc(r.submitted)}">{esc(fmt_time(r.submitted, lang))}</time></td>'
                "</tr>"
                for r in rows_of
            )
            head = (
                '<th scope="col">#</th>'
                + th("col.name")
                + th(first.column, "num")
                + th(second.column, "num")
            )
            head += th("col.submitted", "when")
            return card(named, head, rows)

        board = table(valid, "board")
        if current is None and runs:
            which = t(
                lang,
                "draw.ended",
                n=runs[-1].number,
                until=fmt_time(runs[-1].until or "", lang),
            )
        elif current is None:
            which = t(lang, "draw.none")
        elif current.since:
            which = t(
                lang,
                "draw.current.since",
                n=current.number,
                since=fmt_time(current.since, lang),
            )
        else:
            which = t(lang, "draw.current", n=current.number)

        earlier_html = ""
        if earlier:
            parts = [
                f"<h2>{esc(t(lang, 'draw.earlier'))}</h2>",
                f'<p class="hint">{esc(t(lang, "draw.earlier.note"))}</p>',
            ]
            for place in range(len(earlier) - 1, -1, -1):
                run = runs[place]
                # A run ends where the next one begins, or where it ended without one.
                end = (
                    runs[place + 1].since
                    if place + 1 < len(runs)
                    else run.until
                )
                until = fmt_time(end or "", lang)
                span = (
                    t(
                        lang,
                        "draw.span",
                        n=run.number,
                        since=fmt_time(run.since, lang),
                        until=until,
                    )
                    if run.since
                    else t(lang, "draw.span.first", n=run.number, until=until)
                )
                mine = [r for r in results if r.valid and r.run == run.number]
                named = f"run-{run.number}"
                parts += [
                    f'<h3 id="{named}">{esc(span)}</h3>',
                    table(mine, named),
                ]
            earlier_html = "\n".join(parts)

        invalid_html = ""
        if invalid:
            rows = "\n".join(
                f'<tr><th scope="row" class="name">{esc(r.participant)}</th><td class="when">{esc(fmt_time(r.submitted, lang))}</td>'
                f'<td class="err">{esc("; ".join(p.text(lang) for p in r.problems))}</td></tr>'
                for r in invalid
            )
            head = (
                th("col.name") + th("col.submitted", "when") + th("col.problem")
            )
            invalid_html = (
                f'<h2 id="rejected">{esc(t(lang, "rejected.heading"))}</h2>'
                + card("rejected", head, rows)
            )

        last = max((r.submitted for r in results), default=None)
        updated = esc(
            t(lang, "last", time=fmt_time(last, lang))
            if last
            else t(lang, "none")
        )
        # Without a run there are no pictures to get and nothing to hand in: the panels say so.
        shown_c = c if current is not None else replace(c, training=None)
        shown_site = (
            site if current is not None else replace(site, submit=False)
        )
        # The file of pictures by the name it will have, and, before the first run, the panel
        # that says there is none yet instead of the data page, which there is not either.
        name = data_name(c, current or Run()) if c.training else ""
        data = (
            data_paths(c.slug, c.languages)[lang]
            if current is not None
            else f"{paths[lang]}#data"
        )

        body = f"""<header>
{crumbs(lang, [(home_path(lang), site.host)], (paths[lang], c.slug))}
<h1>{mark()}{esc(c.title[lang])}</h1>
<p>{in_language(c.course, c.course_lang, lang)}</p>
</header>

{options(shown_site, competition=shown_c, lang=lang, n_train=n_train, run=current or Run())}

<h2 id="board">{esc(t(lang, "board.heading"))}</h2>
<p class="hint">{esc(which)}</p>
{board}
<p class="hint">{esc(t(lang, "board.note", shown=n_test // 2, all=n_test))}</p>
{invalid_html}
{earlier_html}

{self.TEXT[lang].format(n_test=n_test, pictures=self.PICTURES[lang], data=data, name=name, format=format_section(self.CONTRACT, lang))}"""

        return page(
            site,
            card=competition_card(c, lang),
            lang=lang,
            path=paths[lang],
            alternates=paths,
            title=t(lang, "board.title", title=c.title[lang]),
            description=t(
                lang, "board.description", title=c.title[lang], course=c.course
            ),
            body=body,
            footer=updated,
        )

    # ---------------------------------------------------------------------- build

    def board_names(self, site: Site, running: bool = True) -> list[str]:
        """The files of the board, by their paths below the competition's directory:
        everything the scorer writes (DEVELOPMENT_PLAN.md §24, §40, §43.7). The page in each
        language, leaderboard.json, the check pages and the sample, which hang on the contract
        alone; with a run (*running*) also the submit and develop pages, which name the run, and
        the data pages and preview sheets, which show its pictures."""
        slug = self.slug
        langs = self.COMPETITION.languages

        def pages(paths: dict[str, str]) -> list[str]:
            return [
                f"{p.removeprefix(f'/{slug}/')}index.html"
                for p in paths.values()
            ]

        names = pages(competition_paths(slug, langs)) + ["leaderboard.json"]
        names += pages(check_paths(slug, langs)) + [
            "data/sample_submission.csv"
        ]
        names += [f"og-card-{lang}.png" for lang in langs]
        if not running:
            return names
        if site.submit:
            names += pages(submit_paths(slug, langs))
        if self.COMPETITION.example and develops(site, self.COMPETITION):
            names += pages(develop_paths(slug, langs))
        if self.COMPETITION.training:
            names += pages(data_paths(slug, langs)) + preview_names(
                self.COMPETITION
            )
        return names

    def board_files(
        self,
        results: list[Result],
        n_test: int,
        site: Site,
        n_train: int = 0,
        runs: list[Run] | None = None,
        pictures: Path | None = None,
    ) -> dict[str, bytes]:
        """Every file of board_names(), by its path below the competition's directory.
        *results* are ranked within their runs (rank_runs()), *runs* oldest first (empty: no
        run yet, §43.6), *pictures* the file of the current run's pictures (the data pages and
        previews come from it, and there are none without).

        The build writes them as the fallback, for run 1 where it is given one. On the server
        the scorer writes exactly these again after every submission and every new run, into a
        tree of its own, and the web server prefers that tree (DEVELOPMENT_PLAN.md §24, §40).
        """
        runs = [Run()] if runs is None else runs
        current = runs[-1] if runs and runs[-1].until is None else None
        slug = self.slug
        langs = self.COMPETITION.languages
        competition = self.COMPETITION

        def rel_of(path: str) -> str:
            return f"{path.removeprefix(f'/{slug}/')}index.html"

        files = {}
        for lang, path in competition_paths(slug, langs).items():
            files[rel_of(path)] = self.render_page(
                results, n_test, site, lang, n_train, runs
            ).encode("utf-8")
        payload = {
            "competition": slug,
            "n_test": n_test,
            # How many of them the two numbers of a row are counted on (shown_half()).
            "n_shown": n_test // 2,
            "run": current.number if current else None,
            "results": [self.as_json(r) for r in results],
        }
        files["leaderboard.json"] = (
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
        ).encode("utf-8")
        for lang, path in check_paths(slug, langs).items():
            files[rel_of(path)] = check_page(
                site, competition=competition, lang=lang
            ).encode("utf-8")
        files["data/sample_submission.csv"] = self.sample_bytes()
        files.update(self.card_files())
        if current is None:
            return files
        if site.submit:
            for lang, path in submit_paths(slug, langs).items():
                files[rel_of(path)] = submit_page(
                    site, competition=competition, lang=lang, run=current
                ).encode("utf-8")
        if competition.example and develops(site, competition):
            for lang, path in develop_paths(slug, langs).items():
                files[rel_of(path)] = develop_page(
                    site,
                    competition=competition,
                    lang=lang,
                    example=self.examples[lang],
                    run=current,
                ).encode("utf-8")
        if pictures is not None and competition.training:
            files.update(self.preview_files(pictures))
            size = pictures.stat().st_size
            for lang, path in data_paths(slug, langs).items():
                about = self.DATA_TEXT[lang].format(
                    pictures=self.PICTURES[lang],
                    n_train=n_train,
                    n_test=n_test,
                    name=data_name(competition, current),
                )
                files[rel_of(path)] = data_page(
                    site,
                    competition=competition,
                    lang=lang,
                    about=about,
                    n_train=n_train,
                    size=size,
                    run=current,
                ).encode("utf-8")
        return files

    def build(
        self,
        out_dir: Path,
        site: Site,
        ground_truth: Path | None = None,
        submissions: Path | None = None,
        sample: Path | None = None,
        scores: Path | None = None,
        training: Path | None = None,
    ) -> tuple[list[Result], list[Path]]:
        """Write this competition's part of the site into *out_dir*: its board as the fallback
        under the scorer's, its check pages and its sample.

        With *training* (the pictures) the build writes run 1 from them, scored against
        *ground_truth*: the local stand and the tests. Without, it writes the competition as it
        is before its first run, with no pictures and no form: on the server every run is
        drawn there, and what is seen comes from the scorer (§43.6).

        Returns the ranked results and the files written.
        """
        sample = sample or self.SAMPLE
        if sample.is_file():
            self.check_public_sample(sample)
            sample_bytes = sample.read_bytes()
        else:
            sample_bytes = self.sample_bytes()
            self.check_sample_bytes(sample_bytes, "sample_submission.csv")
        written: list[Path] = []
        results: list[Result] = []
        n_test = self.CONTRACT.rows
        n_train = 0
        runs: list[Run] = []
        if training is not None:
            if not self.COMPETITION.training:
                raise ValueError(
                    "build(): pictures were given, but the competition names no place for them"
                )
            truth = self.load_ground_truth(
                ground_truth or self.default_ground_truth()
            )
            n_test = len(truth)
            n_train = self.check_public_data(training, truth)
            files = sorted(
                (submissions or self.HERE / "submissions").glob("*.csv")
            )
            # A score table only where the caller names one (the local stand, the tests). The
            # repository's own data/scores.json is no source any more: nothing is scored at the
            # owner's desk since 2026-11-18.
            found = [self.score_submission(f, truth) for f in files]
            found += self.load_scores(scores, len(truth)) if scores else []
            results = self.rank_runs(self.for_the_board(found))
            runs = [Run()]
        board = self.board_files(
            results,
            n_test,
            site,
            n_train,
            runs,
            training if runs else None,
        )
        board["data/sample_submission.csv"] = sample_bytes
        for rel, content in board.items():
            target = out_dir / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            written.append(target)
        if training is not None and self.COMPETITION.training:
            public_data = out_dir / self.COMPETITION.training
            public_data.parent.mkdir(parents=True, exist_ok=True)
            public_data.write_bytes(training.read_bytes())
            written.append(public_data)
        return results, written

    def illustration(self) -> list[bytes]:
        """The pictures of the competition's sharing cards: a small draw of its own generator
        from ILLUSTRATION, the classes taking turns. None without a generator."""
        if self.illustrated is not None:
            return list(self.illustrated)
        key = (self.slug, self.kind, json.dumps(self.params, sort_keys=True))
        if key not in ILLUSTRATIONS:
            if self.generate is None or not self.COMPETITION.picture:
                ILLUSTRATIONS[key] = []
            else:
                archive, _ = self.generate(DRAWN_FOR_CARD, 1, *ILLUSTRATION)
                ILLUSTRATIONS[key] = self.card_pictures(archive, CARD_PICTURES)
        return ILLUSTRATIONS[key]

    def card_files(self) -> dict[str, bytes]:
        """The sharing card in each language, by its path below the competition's directory:
        title and short text in that language, the pictures of illustration() (§44)."""
        c = self.COMPETITION
        return {
            f"og-card-{lang}.png": brand.card(
                self.illustration(),
                c.picture or (1, 1),
                c.title[lang],
                c.summary[lang],
            )
            for lang in c.languages
        }

    def card_pictures(
        self, training: Path | bytes, count: int = CARD_PICTURES
    ) -> list[bytes]:
        """Training pictures for a sharing card, the classes taking turns: the first of class
        0, the first of class 1, the second of class 0, and so on, up to *count*. Only training
        pictures, whose labels are published anyway. *training* is a file of pictures or its
        bytes."""
        arrays = self.DATA_ARRAYS
        source = (
            io.BytesIO(training) if isinstance(training, bytes) else training
        )
        with np.load(source, allow_pickle=False) as archive:
            x_train, y_train = archive[arrays[0]], archive[arrays[1]]
        classes = self.CONTRACT.classes or 1
        per_class = [
            list(self.of_class(x_train, y_train, cls)) for cls in range(classes)
        ]
        chosen: list[bytes] = []
        for place in range(count):
            mine = per_class[place % classes]
            index = place // classes
            if index < len(mine):
                chosen.append(mine[index].astype(np.uint8).tobytes())
        return chosen[:count]

    def of_class(
        self, x_train: np.ndarray, y_train: np.ndarray, cls: int
    ) -> np.ndarray:
        """The training pictures of class *cls*: those it is the class of, or, where each class
        is there or not (§47.2), those that have it; every one in a regression."""
        if not self.CONTRACT.classes:
            return x_train
        if y_train.ndim == 2:
            return x_train[y_train[:, cls] == 1]
        return x_train[y_train == cls]

    def preview_files(self, training: Path) -> dict[str, bytes]:
        """The preview sheets, by their paths below the competition's directory: for each class
        its first training pictures in the order of the file *training*, as a PNG (a single
        sheet where nothing is classified). Only training pictures are shown, with the labels
        that are published anyway. Requires the file to have passed check_public_data()."""
        names = preview_names(self.COMPETITION)
        picture = self.COMPETITION.picture
        if not names or not picture:
            return {}
        shown = PREVIEW_COLUMNS * PREVIEW_ROWS
        arrays = self.DATA_ARRAYS
        with np.load(training, allow_pickle=False) as archive:
            x_train, y_train = archive[arrays[0]], archive[arrays[1]]
        sheets = {}
        for cls, name in enumerate(names):
            mine = self.of_class(x_train, y_train, cls)
            sheets[name] = preview_sheet(
                [p.astype(np.uint8).tobytes() for p in mine[:shown]], picture
            )
        return sheets

    def report(self, results: list[Result]) -> None:
        n_valid = sum(r.valid for r in results)
        first, second = self.metrics
        print(
            f"[evaluate] {self.slug}: {len(results)} submission(s), {n_valid} valid"
        )
        for r in results:
            if r.valid:
                print(
                    f"  #{r.rank:<3} {r.participant:<30} {first.key}={r.shown[0]:.4f} "
                    f"{second.key}={r.shown[1]:.4f} (shown half)"
                )
            else:
                print(
                    f"  ---  {r.participant:<30} REJECTED: {'; '.join(r.errors)}"
                )

    # Module-level helpers geomforms1/evaluate.py had, for whoever addressed them there.
    fmt_time = staticmethod(fmt_time)
    submission_time = staticmethod(submission_time)
