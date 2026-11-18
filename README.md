# compete.konradvoelkel.com

A static, Kaggle-style CSV leaderboard for *Einführung in Deep Learning* (HHU Düsseldorf).
Students submit predictions as a CSV file, the evaluator scores them against hidden labels, and
the site shows the ranking. The site itself is a tree of static files. Next to it stands a small
service that takes submissions through a form.

| Path | Purpose |
|---|---|
| `geomforms1/evaluate.py` | Scores every `submissions/*.csv` (accuracy, macro F1) and renders the competition page |
| `geomforms1/data/sample_submission.csv` | Public format example, and the id list for the validator |
| `geomforms1/data/ground_truth.csv` | Hidden labels: **git-ignored**, never part of the site |
| `tools/validate.js` | Dependency-free validator for students, shipped with the site: one core, run by Node on the command line and by the browser on the check page |
| `web/check.js` | Browser glue of the check page: reads the chosen file, shows the core's messages, uploads nothing |
| `tools/build.py` | Assembles the site into `dist/` and checks it |
| `tools/placeholder_data.py` | Placeholder labels for a checkout without the hidden ones (a clone, a worktree) |
| `geomforms1/generator.py` | The distribution of the competition: triangles and squares with circles behind and in front of them and a reduced contrast. NumPy only |
| `tools/make_data.py` | Draws a training and a test set with the generator into a directory of its own; `--verify` draws a set again and compares; `--install` puts one in place |
| `geomforms1/data/geomforms1.npz`, `manifest.json` | The pictures of the competition and where they come from; shipped is the `.npz` only |
| `service/` | The submit service: `web.py`/`app.py` take the form, count and check; `store.py` keeps counters and the queue; `worker.py` commits each submission to the submissions repository |
| `tools/moderate.py` | Scores the submissions repository against the hidden labels and writes `geomforms1/data/scores.json`, the table the leaderboard is built from. With `--serve` it is the moderation page on 127.0.0.1, with buttons to score, to discard, and a bin that erases one submission from the history of the repository |
| `tools/dev.py` | The whole submission path on one machine, to try it |
| `service/score.py`, `service/scoring.py` | The scorer for the server: after every submission it scores what lies in the worker's clone and writes the score table and the leaderboard into directories of its own. The one process there that reads the hidden labels (`DEVELOPMENT_PLAN.md` §24); built, not deployed |
| `service/history.py`, `service/erasure.py` | Erasing from the history of the submissions repository: the branch written anew without a submission or a team, and the requests the moderation page on the server leaves for the worker |
| `tools/app_files.py`, `site/deploy-app.sh` | What of the service goes to the server (an allowlist by name), and the script that ships it and installs `service/requirements.txt` |
| `tools/rules.py` | Every number of the submission rules; the page prints them, the service enforces them |
| `tools/brand.py` | Generator of the mark (a podium in front of a scalene triangle): writes `web/brand/`, favicon and logo, from data and the palette |
| `tools/palette.py` | Source of every colour: writes the colour blocks of `web/style.css`, `--check` holds the text contrasts |
| `.githooks/pre-push` | Runs what the CI workflow runs, before every push |
| `web/`, `texte/` | Stylesheet and legal texts; the privacy text's paragraphs about submitting are switched with the form (`datenschutz-abgabe-an.html` / `-aus.html`) |
| `site/` | `site.env` (address, contact, preview switch) and `deploy.sh` (rsync) |
| `tests/` | Scoring against an independent oracle, validator/evaluator parity, the build gates |

## Local use

Python 3.13 through [uv](https://docs.astral.sh/uv/); Node only for the validator.

```bash
uv sync --frozen
```

Only in a checkout without the hidden labels (it never overwrites any):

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

Once per checkout, so that a push runs lint, the type check and the tests first:

```bash
git config core.hooksPath .githooks
```

Check a single submission the way a student would:

```bash
node tools/validate.js path/to/submission.csv --sample geomforms1/data/sample_submission.csv
```

The same check runs in the browser at `/geomforms1/check/` (English: `/geomforms1/en/check/`), without
Node. These two pages are the only ones that load script; every other page is plain HTML and CSS.

## Submitting

A submission is a form: `submission.csv` first, checked in the browser the moment it is picked,
then a team name (a pseudonym), optionally code, `UMGEBUNG.md` and `margins.csv`, and a required
checkbox for the terms of use (`texte/nutzungsbedingungen.html`: no personal data, uploaded code
goes into the public domain, no warranty, no prizes). The service checks the caps and the file's shape (with the evaluator's own check,
against the public ids; it never holds a label), counts ten submissions a day per team name and 500
a day per competition, and queues what it accepts. A worker commits each submission to a
repository of its own, one commit each. Scoring happens on the owner's machine:
`tools/moderate.py` writes the score table, and the next build shows each team once, with its best
submission. `DEVELOPMENT_PLAN.md` §19 has the decisions.

The server is meant to score by itself as well (`service/score.py`, §24): a process of its own,
without network and without a key, reads the hidden labels, scores every submission in the
worker's clone and writes the leaderboard anew, with the same code and to the same bytes as the
build. It is built and tested, and the local stack below runs it after every submission; on the
server it waits for its unit and for the labels.

Try the whole path locally; everything stays under `.dev/`:

```bash
uv run python tools/dev.py serve
```

Then open `http://127.0.0.1:8772/geomforms1/submit/` and submit. The local stack scores at once
and the leaderboard follows, as the server is meant to. To score and discard the way the owner's
desk does, in a second terminal:

```bash
uv run python tools/dev.py moderate
```

To moderate, there is a page instead of the command: the list of submissions, each one's code
to read (escaped, no script), a button that pulls and scores, and one that discards after a
confirmation. In the local stack it is at `http://127.0.0.1:8772/geomforms1/mod/`; over a clone
of the real submissions repository:

```bash
uv run python tools/moderate.py --repo DIR --serve
```

The same page is meant to run on the server at `/geomforms1/mod/`, behind a password, where it
only reads: the labels and both buttons stay on the owner's machine (`DEVELOPMENT_PLAN.md` §22).
It is not deployed yet.

The worker holds the key to the submissions repository and does not trust the queue: what a
healthy web process would never write is set aside as `queue/.refused-<id>`, and the worker then
ends with a failure until somebody has looked (`DEVELOPMENT_PLAN.md` §19.10 has the commands).

The form is built only with `SUBMIT=1` in `site/site.env`. Without it the site says that
submitting is not open yet, so the built tree can be deployed at any time.

## The real test set

`geomforms1/data/` holds the set the competition runs on: `geomforms1.npz` (16384 training
pictures with labels, 4000 test pictures without), `sample_submission.csv` and `manifest.json`,
all tracked, and the two hidden, git-ignored files `ground_truth.csv` and
`ground_truth.seed.json`. A clone has only the public half; `tools/placeholder_data.py` writes
random labels for it, so that the site builds.

A new set, between two competitions and never during one:

```bash
uv run python tools/make_data.py --out /some/empty/dir
```

```bash
uv run python tools/make_data.py --install /some/empty/dir
```

Drawing writes into a directory of its own. Installing verifies the set, moves the hidden files
that are in place into `geomforms1/data/retired/` (nothing is deleted) and copies the new ones
in. Then update `EXPECTED_ROWS` in `tools/validate.js` if the number of test pictures changed; a
test holds it against the sample. Every earlier submission is void, and service and site have to
be delivered together, because the service checks ids against the sample it ships with.

The build refuses a sample whose ids differ from the ground truth or whose labels vary, and a
file of pictures that holds anything but the three arrays, that has not one test picture per id,
or that is not the file its manifest names. `geomforms1/generator.py` is frozen while a set is
installed: a test holds it against the manifest.

## Languages

The interface is German and English. Every page exists once per language under its own URL, linked
by `hreflang` and a language switcher: the landing page at `/` (German) and `/en/`, a competition in
its first language at `/<slug>/` and in every further one at `/<slug>/<lang>/`. A competition names
its languages in `COMPETITION["languages"]` of its `evaluate.py`; one language is enough. The words
shared by all pages live in `STRINGS` in `tools/sitelib.py`, a competition's own task text in its
`TEXT`. The legal pages are German only, and the validator's messages English only.

## Rules of the leaderboard

Labels are `triangle`/`square` or `0`/`1` (0 = triangle). Ranking: accuracy ↓, then macro F1 ↓, then
earlier submission; equal scores share a rank. A team is listed once, with its best submission;
the time shown is when the service received it. For a file placed by hand in
`geomforms1/submissions/<name>.csv` the name is the file name and the time is its last commit.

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
