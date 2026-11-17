# compete.konradvoelkel.com

A static, Kaggle-style CSV leaderboard for *Einführung in Deep Learning* (HHU Düsseldorf).
Students submit predictions as a CSV file, the evaluator scores them against hidden labels, and
the site shows the ranking. There is no server-side code: the site is a tree of static files.

| Path | Purpose |
|---|---|
| `geomforms1/evaluate.py` | Scores every `submissions/*.csv` (accuracy, macro F1) and renders the competition page |
| `geomforms1/data/sample_submission.csv` | Public format example, and the id list for the validator |
| `geomforms1/data/ground_truth.csv` | Hidden labels: **git-ignored**, never part of the site |
| `tools/validate.js` | Dependency-free validator for students, shipped with the site: one core, run by Node on the command line and by the browser on the check page |
| `web/check.js` | Browser glue of the check page: reads the chosen file, shows the core's messages, uploads nothing |
| `tools/build.py` | Assembles the site into `dist/` and checks it |
| `tools/placeholder_data.py` | Placeholder test set until the real one exists |
| `tools/palette.py` | Source of every colour: writes the colour blocks of `web/style.css`, `--check` holds the text contrasts |
| `.githooks/pre-push` | Runs what the CI workflow runs, before every push |
| `web/`, `texte/` | Stylesheet and legal texts |
| `site/` | `site.env` (address, contact, preview switch) and `deploy.sh` (rsync) |
| `tests/` | Scoring against an independent oracle, validator/evaluator parity, the build gates |

## Local use

Python 3.13 through [uv](https://docs.astral.sh/uv/); Node only for the validator.

```bash
uv sync --frozen
```

```bash
uv run python tools/placeholder_data.py
```

```bash
uv run python tools/build.py
```

```bash
python3 -m http.server 8771 --bind 127.0.0.1 -d dist
```

```bash
uv run pytest
```

Once per checkout, so that a push runs lint and tests first:

```bash
git config core.hooksPath .githooks
```

Check a single submission the way a student would:

```bash
node tools/validate.js path/to/submission.csv --sample geomforms1/data/sample_submission.csv
```

The same check runs in the browser at `/geomforms1/check/` (English: `/geomforms1/en/check/`), without
Node. These two pages are the only ones that load script; every other page is plain HTML and CSS.

## The real test set

Replace the two files in `geomforms1/data/`: `ground_truth.csv` (`id,label`; labels `triangle`/`square`
or `0`/`1`) and `sample_submission.csv` with the same ids and one constant label. The build refuses
a sample whose ids differ from the ground truth or whose labels vary, because that file is public.
If the number of test images changes, update `EXPECTED_ROWS` in `tools/validate.js`; a test holds
it against the sample.

## Languages

The interface is German and English. Every page exists once per language under its own URL, linked
by `hreflang` and a language switcher: the landing page at `/` (German) and `/en/`, a competition in
its first language at `/<slug>/` and in every further one at `/<slug>/<lang>/`. A competition names
its languages in `COMPETITION["languages"]` of its `evaluate.py`; one language is enough. The words
shared by all pages live in `STRINGS` in `tools/sitelib.py`, a competition's own task text in its
`TEXT`. The legal pages are German only, and the validator's messages English only.

## Rules of the leaderboard

Labels are `triangle`/`square` or `0`/`1` (0 = triangle). Ranking: accuracy ↓, then macro F1 ↓, then
earlier submission; equal scores share a rank. The submission time is the time of the last git
commit touching the file, and the file's mtime outside git. The file name without `.csv` is the
name shown on the leaderboard.

## Hosting

The site runs on the owner's own server behind Caddy, not on GitHub Pages. `site/deploy.sh` delivers
`dist/` by rsync; the server itself is managed in a separate repository. Until release the site is
built as a preview: `noindex`, a banner on every page, `robots.txt` blocks everything.

The server sends a Content-Security-Policy that allows script only under `/*/check/` and
`/*/*/check/`. A check page is therefore always linked by its address with the trailing slash
(`…/check/index.html` would get the script-free policy and stay silent) and never built deeper than
that; two tests in `tests/test_build.py` hold both.

## Licence

MIT, see `LICENSE`.
