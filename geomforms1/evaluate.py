#!/usr/bin/env python3
"""Evaluate all submissions for the *geomforms1* competition and render the leaderboard.

Usage
-----
    python geomforms1/evaluate.py [--ground-truth PATH] [--submissions DIR] [--out DIR]

The ground-truth path can also be set via the environment variable ``GROUND_TRUTH_PATH``.
The hidden labels are git-ignored and never part of the built site.

Outputs (in ``dist/geomforms1/`` by default)
--------------------------------------------
* ``index.html``                   – leaderboard page in the competition's first language
* ``<lang>/index.html``            – the same page in every further language
* ``check/index.html``             – the check page, once per language (DEVELOPMENT_PLAN.md §18)
* ``leaderboard.json``             – the same results in machine-readable form
* ``data/sample_submission.csv``   – the public format example

The whole site (stylesheet, landing page, legal pages) is assembled by ``tools/build.py``,
which calls :func:`build` here. The output is deterministic (no "built at" timestamp), so a
rebuild only changes the tree when the results actually change.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))

from sitelib import (  # noqa: E402
    ROOT,
    Site,
    check_page,
    check_paths,
    competition_paths,
    esc,
    fmt_number,
    home_path,
    in_language,
    load_site,
    page,
    t,
)

COMPETITION = {
    "slug": "geomforms1",
    # The languages of this competition's page. The first sits at /geomforms1/, every further
    # one at /geomforms1/<lang>/. A single language is fine. title, summary and TEXT need an
    # entry for each language named here; tests/test_i18n.py checks that.
    "languages": ("de", "en"),
    "title": {"de": "Dreiecke gegen Quadrate", "en": "Triangles vs. Squares"},
    "summary": {
        "de": "Binäre Bildklassifikation. Metrik: Accuracy.",
        "en": "Binary image classification. Metric: accuracy.",
    },
    # The course's own name. It stays German on every page and is marked as such.
    "course": "Einführung in Deep Learning – HHU Düsseldorf",
    "course_lang": "de",
}

# The task and the way to submit, per language. Trusted HTML; {n_test} and {slug} are filled in.
# The shared words of the leaderboard itself (headings, columns, problems) live in sitelib.STRINGS.
TEXT = {
    "de": """<h2>Aufgabe</h2>
<p>Ordne jedes Bild des verborgenen Testsets ({n_test} Bilder) einer der beiden Klassen
<code>triangle</code> oder <code>square</code> zu. Gewertet wird nach <strong>Accuracy</strong>;
bei Gleichstand entscheidet Macro-F1, danach die frühere Abgabe.</p>

<h2>So gibst du ab</h2>
<ol>
<li>Lade <a href="/{slug}/data/sample_submission.csv" download><code>sample_submission.csv</code></a>
herunter, die Datei zeigt das Format:
<pre>id,label
0,triangle
1,square
…</pre>
Die Labels schreibst du als <code>triangle</code>/<code>square</code> oder als <code>0</code>/<code>1</code>
(0&nbsp;=&nbsp;triangle, 1&nbsp;=&nbsp;square). Mit pandas:
<code>df.to_csv("deinname.csv", index=False)</code>.</li>
<li><a href="check/">Prüfe deine Datei hier</a> — das läuft in deinem Browser, die Datei wird dabei
nicht hochgeladen. Oder auf der Kommandozeile (Node.js ≥ 16, ohne Installation):
<pre>node validate.js deinname.csv --sample sample_submission.csv</pre>
(<a href="/tools/validate.js" download><code>validate.js</code> herunterladen</a>; seine Meldungen sind englisch)</li>
<li>Gib die Datei als <code>{slug}/submissions/&lt;deinname&gt;.csv</code> ab.
Der Dateiname (ohne <code>.csv</code>) steht öffentlich auf der Bestenliste;
wähle also einen Namen, den du dort lesen möchtest.</li>
</ol>""",
    "en": """<h2>Task</h2>
<p>Classify each image of the hidden test set ({n_test} images) as
<code>triangle</code> or <code>square</code>. Submissions are ranked by
<strong>accuracy</strong>; ties are broken by macro F1 and then by submission time.</p>

<h2>How to submit</h2>
<ol>
<li>Download <a href="/{slug}/data/sample_submission.csv" download><code>sample_submission.csv</code></a>
to see the format:
<pre>id,label
0,triangle
1,square
…</pre>
Labels may be written as <code>triangle</code>/<code>square</code> or <code>0</code>/<code>1</code>
(0&nbsp;=&nbsp;triangle, 1&nbsp;=&nbsp;square). With pandas:
<code>df.to_csv("yourname.csv", index=False)</code>.</li>
<li><a href="check/">Check your file here</a> — it runs in your browser, the file is not
uploaded. Or on the command line (Node.js ≥ 16, no installation needed):
<pre>node validate.js yourname.csv --sample sample_submission.csv</pre>
(<a href="/tools/validate.js" download>download <code>validate.js</code></a>)</li>
<li>Submit the file as <code>{slug}/submissions/&lt;yourname&gt;.csv</code>.
The file name (without <code>.csv</code>) is shown publicly on the leaderboard,
so pick a name you are comfortable seeing there.</li>
</ol>""",
}

# Canonical classes; numeric aliases are accepted (0 = triangle, 1 = square).
CLASSES = ("triangle", "square")
ALIASES = {"0": "triangle", "1": "square"}

SAMPLE = HERE / "data" / "sample_submission.csv"


@dataclass(frozen=True)
class Problem:
    """Why a submission was rejected: a key of sitelib.STRINGS plus its numbers, so each page
    can say it in its own language."""

    key: str
    params: dict = field(default_factory=dict)

    def text(self, lang: str) -> str:
        return t(lang, self.key, **self.params)


@dataclass
class Result:
    participant: str
    file: str
    submitted: str  # ISO 8601, UTC
    accuracy: float | None = None
    macro_f1: float | None = None
    rank: int | None = None
    problems: list[Problem] = field(default_factory=list)

    @property
    def valid(self) -> bool:
        return not self.problems

    @property
    def errors(self) -> list[str]:
        """The problems in English, for the console and leaderboard.json."""
        return [p.text("en") for p in self.problems]

    def as_json(self) -> dict:
        return {
            "participant": self.participant,
            "file": self.file,
            "submitted": self.submitted,
            "accuracy": self.accuracy,
            "macro_f1": self.macro_f1,
            "rank": self.rank,
            "errors": self.errors,
            "valid": self.valid,
        }


# --------------------------------------------------------------------------- IO


def read_label_csv(path: Path) -> pd.DataFrame:
    """Read a CSV with everything as string; no implicit NaN conversion."""
    df = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    df.columns = [c.strip().lower() for c in df.columns]
    return df


def normalize_labels(s: pd.Series) -> pd.Series:
    s = s.str.strip().str.lower()
    return s.replace(ALIASES)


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


def default_ground_truth() -> Path:
    return Path(os.environ.get("GROUND_TRUTH_PATH", HERE / "data" / "ground_truth.csv"))


# --------------------------------------------------------------------- scoring


def load_ground_truth(path: Path) -> pd.Series:
    if not path.is_file():
        sys.exit(
            f"[evaluate] ground truth not found: {path}\n"
            "  Set GROUND_TRUTH_PATH or pass --ground-truth. Until the real test set exists:\n"
            "  uv run python tools/placeholder_data.py"
        )
    gt = read_label_csv(path)
    missing = {"id", "label"} - set(gt.columns)
    if missing:
        sys.exit(f"[evaluate] ground truth is missing columns: {sorted(missing)}")
    gt["id"] = gt["id"].str.strip()
    gt["label"] = normalize_labels(gt["label"])
    if gt["id"].duplicated().any():
        sys.exit("[evaluate] ground truth contains duplicate ids")
    bad = set(gt["label"]) - set(CLASSES)
    if bad:
        sys.exit(f"[evaluate] ground truth contains unknown labels: {sorted(bad)}")
    return gt.set_index("id")["label"]


def check_public_sample(sample_path: Path, truth: pd.Series) -> None:
    """The sample submission is published, and students validate their ids against it.

    Two gates, both about the one file that sits next to the hidden labels:
    * its ids must be exactly the test ids, or every correct submission fails the validator;
    * it must carry one constant label. A sample produced by copying the ground truth
      and forgetting to blank the labels would publish the answers.
    """
    if not sample_path.is_file():
        sys.exit(f"[evaluate] sample submission not found: {sample_path}")
    sample = read_label_csv(sample_path)
    missing = {"id", "label"} - set(sample.columns)
    if missing:
        sys.exit(f"[evaluate] sample submission is missing columns: {sorted(missing)}")
    ids = sample["id"].str.strip()
    if ids.duplicated().any() or set(ids) != set(truth.index):
        sys.exit(
            f"[evaluate] {sample_path.name}: ids differ from the ground truth "
            f"({len(set(ids) - set(truth.index))} unknown, {len(set(truth.index) - set(ids))} missing)"
        )
    labels = set(normalize_labels(sample["label"]))
    if len(labels) != 1 or not labels <= set(CLASSES):
        sys.exit(
            f"[evaluate] {sample_path.name} must carry one constant, valid label; found {sorted(labels)[:5]}.\n"
            "  It is public. Varying labels there could be the hidden answers."
        )


def score_submission(path: Path, truth: pd.Series) -> Result:
    res = Result(
        participant=path.stem,
        file=path.name,
        submitted=submission_time(path).isoformat(timespec="seconds"),
    )
    try:
        sub = read_label_csv(path)
    except Exception as exc:  # malformed CSV, encoding problems, empty file, ...
        res.problems.append(Problem("err.parse", {"detail": type(exc).__name__}))
        return res

    missing = {"id", "label"} - set(sub.columns)
    if missing:
        res.problems.append(Problem("err.columns", {"columns": ", ".join(sorted(missing))}))
        return res

    sub["id"] = sub["id"].str.strip()
    sub["label"] = normalize_labels(sub["label"])

    counts = {
        "err.duplicate": int(sub["id"].duplicated().sum()),
        "err.missing": len(set(truth.index) - set(sub["id"])),
        "err.unknown": len(set(sub["id"]) - set(truth.index)),
        "err.label": int((~sub["label"].isin(CLASSES)).sum()),
    }
    res.problems.extend(Problem(key, {"n": n}) for key, n in counts.items() if n)
    if res.problems:
        return res

    pred = sub.set_index("id")["label"].reindex(truth.index)
    res.accuracy = float(accuracy_score(truth, pred))
    # zero_division=0: a class that is never predicted scores F1 = 0, without a warning.
    res.macro_f1 = float(f1_score(truth, pred, average="macro", labels=list(CLASSES), zero_division=0))
    return res


def rank(results: list[Result]) -> list[Result]:
    """Sort valid results (accuracy ↓, F1 ↓, earlier submission first).

    Ranks use standard competition ranking ("1224"): equal scores share a rank.
    Invalid submissions are appended unranked.
    """
    valid = sorted(
        (r for r in results if r.valid),
        key=lambda r: (-r.accuracy, -r.macro_f1, r.submitted),
    )
    prev, prev_rank = None, 0
    for i, r in enumerate(valid, start=1):
        key = (round(r.accuracy, 12), round(r.macro_f1, 12))
        r.rank = prev_rank if key == prev else i
        prev, prev_rank = key, r.rank
    invalid = sorted((r for r in results if not r.valid), key=lambda r: r.participant)
    return valid + invalid


# ------------------------------------------------------------------------ HTML


def fmt_time(iso: str, lang: str = "en") -> str:
    moment = dt.datetime.fromisoformat(iso).astimezone(dt.UTC)
    return moment.strftime(t(lang, "time"))


def render_page(results: list[Result], n_test: int, site: Site, lang: str) -> str:
    valid = [r for r in results if r.valid]
    invalid = [r for r in results if not r.valid]
    c = COMPETITION
    paths = competition_paths(c["slug"], c["languages"])

    def th(key: str, css: str = "") -> str:
        return f"<th{f' class="{css}"' if css else ''}>{esc(t(lang, key))}</th>"

    if valid:
        rows = "\n".join(
            f"<tr{' class="top1"' if r.rank == 1 else ''}>"
            f'<td class="rank">{r.rank}</td>'
            f'<td class="name">{esc(r.participant)}</td>'
            f'<td class="num">{fmt_number(lang, r.accuracy)}</td>'
            f'<td class="num">{fmt_number(lang, r.macro_f1)}</td>'
            f'<td class="when"><time datetime="{esc(r.submitted)}">{esc(fmt_time(r.submitted, lang))}</time></td>'
            "</tr>"
            for r in valid
        )
        head = "<th>#</th>" + th("col.name") + th("col.accuracy", "num") + th("col.f1", "num")
        head += th("col.submitted", "when")
        board = f'<div class="card"><table><thead><tr>{head}</tr></thead><tbody>\n{rows}\n</tbody></table></div>'
    else:
        board = f'<div class="card"><p class="empty">{esc(t(lang, "board.empty"))}</p></div>'

    invalid_html = ""
    if invalid:
        rows = "\n".join(
            f'<tr><td class="name">{esc(r.file)}</td><td class="when">{esc(fmt_time(r.submitted, lang))}</td>'
            f'<td class="err">{esc("; ".join(p.text(lang) for p in r.problems))}</td></tr>'
            for r in invalid
        )
        head = th("col.file") + th("col.submitted", "when") + th("col.problem")
        invalid_html = (
            f"<h2>{esc(t(lang, 'rejected.heading'))}</h2>"
            f'<div class="card"><table><thead><tr>{head}</tr></thead><tbody>\n{rows}\n</tbody></table></div>'
        )

    last = max((r.submitted for r in results), default=None)
    updated = esc(t(lang, "last", time=fmt_time(last, lang)) if last else t(lang, "none"))

    body = f"""<header>
<p><a href="{home_path(lang)}">{esc(site.host)}</a> / {esc(c["slug"])}</p>
<h1>{esc(c["title"][lang])}</h1>
<p>{in_language(c["course"], c["course_lang"], lang)}</p>
</header>

<h2>{esc(t(lang, "board.heading"))}</h2>
{board}
{invalid_html}

{TEXT[lang].format(n_test=n_test, slug=esc(c["slug"]))}"""

    return page(
        site,
        lang=lang,
        path=paths[lang],
        alternates=paths,
        title=t(lang, "board.title", title=c["title"][lang]),
        description=t(lang, "board.description", title=c["title"][lang], course=c["course"]),
        body=body,
        footer=updated,
    )


# ----------------------------------------------------------------------- build


def build(
    out_dir: Path,
    site: Site,
    ground_truth: Path | None = None,
    submissions: Path | None = None,
    sample: Path | None = None,
) -> tuple[list[Result], list[Path]]:
    """Score everything and write this competition's part of the site into *out_dir*.

    Returns the ranked results and the files written.
    """
    truth = load_ground_truth(ground_truth or default_ground_truth())
    sample = sample or SAMPLE
    check_public_sample(sample, truth)
    files = sorted((submissions or HERE / "submissions").glob("*.csv"))
    results = rank([score_submission(f, truth) for f in files])

    written = []
    slug = COMPETITION["slug"]
    for lang, path in competition_paths(slug, COMPETITION["languages"]).items():
        index = out_dir / path.removeprefix(f"/{slug}/") / "index.html"
        index.parent.mkdir(parents=True, exist_ok=True)
        index.write_text(render_page(results, len(truth), site, lang), encoding="utf-8")
        written.append(index)

    sample_url = f"/{slug}/data/sample_submission.csv"
    for lang, path in check_paths(slug, COMPETITION["languages"]).items():
        target = out_dir / path.removeprefix(f"/{slug}/") / "index.html"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            check_page(site, competition=COMPETITION, lang=lang, n_test=len(truth), sample_url=sample_url),
            encoding="utf-8",
        )
        written.append(target)

    board = out_dir / "leaderboard.json"
    payload = {"competition": slug, "n_test": len(truth), "results": [r.as_json() for r in results]}
    board.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    public_sample = out_dir / "data" / "sample_submission.csv"
    public_sample.parent.mkdir(parents=True, exist_ok=True)
    public_sample.write_bytes(sample.read_bytes())
    return results, [*written, board, public_sample]


def report(results: list[Result]) -> None:
    n_valid = sum(r.valid for r in results)
    print(f"[evaluate] {COMPETITION['slug']}: {len(results)} submission(s), {n_valid} valid")
    for r in results:
        if r.valid:
            print(f"  #{r.rank:<3} {r.participant:<30} acc={r.accuracy:.4f} f1={r.macro_f1:.4f}")
        else:
            print(f"  ---  {r.participant:<30} REJECTED: {'; '.join(r.errors)}")


# ------------------------------------------------------------------------ main


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--ground-truth", type=Path, default=default_ground_truth())
    p.add_argument("--submissions", type=Path, default=HERE / "submissions")
    p.add_argument("--out", type=Path, default=ROOT / "dist" / COMPETITION["slug"], help="output directory")
    args = p.parse_args(argv)

    results, _ = build(args.out, load_site(), args.ground_truth, args.submissions)
    report(results)
    print(f"[evaluate] -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
