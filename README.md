# compete.konradvoelkel.com

A static, Kaggle-style CSV leaderboard for *Einführung in Deep Learning* (HHU Düsseldorf).
Students submit predictions as a CSV file, the evaluator scores them against hidden labels, and
the site shows the ranking. The site itself is a tree of static files. Next to it stands a small
service that takes submissions through a form.

| Path | Purpose |
|---|---|
| `geomforms1/entry.json`, `vorlagen/geomforms1/` | The competition *geomforms1*, a challenge since §47.6: its entry (template, run 1 brought along, the facts of its data) and its template (generator, example, texts). `geomforms1/evaluate.py` scores a directory of submissions from the command line |
| `tools/contest.py` | What every competition does: scores (accuracy and macro F1 for a classification, MSE and MAE for a regression), ranks and renders its pages (`DEVELOPMENT_PLAN.md` §43.7) |
| `tools/challenge.py`, `vorlagen/` | Challenges (`DEVELOPMENT_PLAN.md` §47): a generator (`generate(seed)`, numpy), an example model, texts and a task that is fixed (k classes one per case, k classes each there or not, or d values); everything else is derived. The templates the moderation page starts a new one from |
| `service/generate.py` | One call of a challenge's generator in a process of its own: never where labels or seeds can be read (§47.4) |
| `service/competitions.py` | The challenges made on the moderation page, one JSON file each on the server: their entry, public or not. Never a seed or a label |
| `tools/contract.py` | The contract of a submission file, said once: how many lines, which header, what a prediction is. Pages, service, scorer and data tool read it from the competition's declaration |
| `geomforms1/data/sample_submission.csv` | Public example of the format: a valid submission that predicts class 0 everywhere |
| `geomforms1/data/ground_truth.csv` | Hidden labels, a file under the same contract: **git-ignored**, never part of the site |
| `tools/validate.js` | Dependency-free validator for students, shipped with the site: the same rules as `tools/contract.py`, one core, run by Node on the command line and by the browser on the check page |
| `web/check.js` | Browser glue of the check page: reads the chosen file, shows the core's messages, uploads nothing |
| `web/browse.js` | The data page's browser (`/geomforms1/data/`): reads the published `.npz` in the browser and pages through every picture with its index and label. Its reader runs under Node for the tests |
| `tools/build.py` | Assembles the site into `dist/` and checks it |
| `tools/placeholder_data.py` | Placeholder labels for a checkout without the hidden ones (a clone, a worktree) |
| `geomforms1/generator.py` | The distribution of the competition: triangles and squares with circles behind and in front of them and a reduced contrast. NumPy only |
| `tools/make_data.py` | Draws a training and a test set with the generator into a directory of its own; `--verify` draws a set again and compares; `--install` puts one in place; `--redraw` draws the installed set once more, for a change in how the files are written |
| `geomforms1/data/geomforms1.npz`, `manifest.json` | The pictures of the competition and where they come from; shipped is the `.npz` only |
| `service/` | The submit service: `web.py`/`app.py` take the form, count and check; `store.py` keeps counters and the queue; `worker.py` commits each submission to the submissions repository |
| `tools/moderate.py` | The owner's desk, kept for the local stack: scores a clone of the submissions repository against the hidden labels and discards by the rules. The leaderboard that is seen is not built from its table any more; the server scores by itself (`service/score.py`). With `--serve` it is the moderation page on 127.0.0.1, with buttons to score, to discard, and a bin that erases one submission from the history of the repository |
| `tools/dev.py` | The whole submission path on one machine, to try it |
| `service/score.py`, `service/scoring.py` | The scorer for the server: after every submission it scores what lies in the worker's clone and writes the score table and the leaderboard into directories of its own. The one process there that reads the hidden labels (`DEVELOPMENT_PLAN.md` §24); in operation since 2026-11-18. It also writes the landing pages, which name the team in first place |
| `service/runs.py`, `service/draws.py`, `service/draw.py` | Runs (`DEVELOPMENT_PLAN.md` §40): which there are and where their labels lie, the requests for a new one the moderation page leaves, and the draw that carries them out on the server |
| `service/history.py`, `service/erasure.py` | Erasing from the history of the submissions repository: the branch written anew without a submission or a team, and the requests the moderation page on the server leaves for the worker |
| `tools/app_files.py`, `site/deploy-app.sh` | What of the service goes to the server (an allowlist by name), and the script that ships it and installs `service/requirements.txt` |
| `tools/rules.py` | Every number of the submission rules; the page prints them, the service enforces them |
| `tools/brand.py` | Generator of the mark (a podium in front of a scalene triangle): writes `web/brand/`, favicon and logo, from data and the palette |
| `tools/palette.py` | Source of every colour: writes the colour blocks of `web/style.css`, `--check` holds the text contrasts |
| `.githooks/pre-push` | Runs what the CI workflow runs, before every push |
| `SECURITY.md` | How to report a vulnerability (German): by email to the address in the imprint, never as an issue |
| `web/`, `texte/` | Stylesheet and legal texts; the privacy text's paragraphs about submitting are switched with the form (`datenschutz-abgabe-an.html` / `-aus.html`) |
| `site/` | `site.env` (address, contact, preview switch) and `deploy.sh` (rsync) |
| `tests/` | Scoring against an independent oracle, the contract and its parity with the validator (same problems, same counts), the build gates |

## Local use

Python 3.13 through [uv](https://docs.astral.sh/uv/). Node runs the validator, and the tests need
it too, as well as `curl`.

```bash
uv sync --frozen
```

Only in a checkout without the hidden labels (it never overwrites any):

```bash
uv run python tools/placeholder_data.py
```

The pages that run a model in the browser (`PYODIDE=1` in `site/site.env`) need the pinned
Pyodide distribution with PyTorch in `vendor/pyodide/`, which is not part of the repository. This
fetches it, about 48 MB, and checks every file against its hash:

```bash
uv run python tools/fetch_pyodide.py
```

```bash
uv run python tools/build.py
```

```bash
python3 -m http.server 8771 --bind 127.0.0.1 -d dist
```

The browser tests need Playwright's Chromium:

```bash
uv run playwright install chromium-headless-shell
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
node tools/validate.js path/to/submission.csv
```

The same check runs in the browser at `/geomforms1/check/` (English: `/geomforms1/en/check/`), without
Node. Script is loaded only by the check, data, develop and submit pages; every other page is plain
HTML and CSS.

## Submitting

A submission is a form: `submission.csv` first, checked in the browser the moment it is picked,
then a team name (a pseudonym), optionally code and `UMGEBUNG.md`, and a required
checkbox for the terms of use (`texte/nutzungsbedingungen.html`: no personal data, uploaded code
goes into the public domain, no warranty, no prizes). The service checks the caps and the file's form (with the evaluator's own check,
against the competition's contract; it never holds a label), counts ten submissions a day per team name and 500
a day per competition, and queues what it accepts. A worker commits each submission to a
repository of its own, one commit each. `DEVELOPMENT_PLAN.md` §19 has the decisions.

The server scores by itself (`service/score.py`, §24; in operation since 2026-11-18): a process
of its own, without network and without a key, reads the hidden labels, scores every submission
in the worker's clone and writes the leaderboard anew, each team once with its best submission,
with the same code and to the same bytes as a build from the same table. Nothing is scored on
the owner's machine any more; what a build writes is the fallback under the server's pages. The
local stack below runs the scorer after every submission.

A competition has runs (`DEVELOPMENT_PLAN.md` §40): a run is one draw of its data. geomforms1's
run 1 came with the repository, until the owner resets it on the moderation page (§43.6); since
then every run is drawn, run 1 too. A run is asked for on the moderation page, with a box to
tick, and drawn on the server by `service/draw.py`, under the scorer's user, from one seed: what
the owner typed into the form (at least twenty digits, none that a run had before), or one drawn
by itself (`secrets`). The seeds go into a history only that user reads
(`service/runs.py`), the labels next to the others, the pictures next to the score tables, from
where the scorer publishes them while the competition is public. Every submission is scored against
the labels of the run it arrived in; the leaderboard shows the current run on top and every
earlier one below it, each ranked on its own. Public is the number of a run and when it began,
never a seed. The picture file keeps its address in every run; it is saved as
`geomforms1-run<n>.npz`, and every page names it so (`DEVELOPMENT_PLAN.md` §40.5).

New competitions, challenges, are made on the moderation page (§47): a generator, an example
model, texts and a task, from a template or from scratch. The draw runs the generator with seed 0
in a process of its own and keeps the entry with what it found; the challenge is not public until
a switch on the same page says so, and until then no page names it and the service takes no
submission for it. A new generator ends the current run. Its runs can be drawn and their pictures looked at on the moderation page
before. The command-line validator checks against a contract named in full
(`node validate.js submission.csv --rows 4000 --classes 3`, with `--inclusive` for columns of 0
and 1, or `--regression` with `--targets D` and `--dtype float16|float32|float64`), which is what
every check page prints.

A second way to make the predictions is in the browser (`PYODIDE` in `site/site.env`,
`DEVELOPMENT_PLAN.md` §26 and §27): the competition page gets a
third panel, "Develop", and a page with an editor for one file, `model.py`, that provides
`train(x, y)` and `predict(x)`. The browser trains and predicts in Pyodide, writes
`submission.csv`, checks it, and takes code and file along to the submit form. What a model
gets and returns is said in `web/harness.py`; `geomforms1/examples/` holds the smallest valid
model and one that guesses. `import torch` is the real PyTorch 2.13, an experimental
WebAssembly build from github.com/mmtftr/pyodide-pytorch, CPU only and on one thread. A small
fully connected network trains on the whole data set in a few seconds per epoch, a small
convolutional one in under a minute (`DEVELOPMENT_PLAN.md` §37.4, §38).

Where the files of the distribution already lie in a directory, they can be copied in without
fetching anything; the tool keeps only files whose hashes it knows:

```bash
uv run python tools/pyodide_files.py --install DIR
```

Try the whole path locally; everything stays under `.dev/`:

```bash
uv run python tools/dev.py serve
```

Then open `http://127.0.0.1:8772/geomforms1/submit/` and submit. The local stack scores at once
and the leaderboard follows, as on the server. To score and discard the way the owner's
desk did, in a second terminal:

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

The same page runs on the server at `/geomforms1/mod/`, behind a password (since 2026-11-18).
There it reads the worker's clone and has one button, the bin: it leaves a request, and the
worker erases the submission from the repository and its history (`DEVELOPMENT_PLAN.md` §22,
§23). The labels and the two buttons above stay on the owner's machine. The overview of all
competitions is at `/mod/` (since 2026-11-23, §45): create one from a template, put it on the
site or take it down, reset, delete; a challenge's own page edits it (`?bearbeiten=1`, §47.5).

The worker holds the key to the submissions repository and does not trust the queue: what a
healthy web process would never write is set aside as `queue/.refused-<id>`, and the worker then
ends with a failure until somebody has looked (`DEVELOPMENT_PLAN.md` §19.10 has the commands).

The form is built only with `SUBMIT=1` in `site/site.env`. Without it the site says that
submitting is not open yet, so the built tree can be deployed at any time.

## The real test set

`geomforms1/data/` holds the set run 1 came with (every later draw happens on the server, see above): `geomforms1.npz` (16384 training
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
in. Then update the facts in `geomforms1/entry.json` and the rows in `CONTRACTS` of
`tools/validate.js` if the number of test pictures changed; a test holds the two together. Every
earlier submission is void, and service and site have to be delivered together, because both
carry the contract.

The build refuses labels and a sample that are no files under the contract, a sample whose
predictions vary, and a file of pictures that holds anything but the three arrays, that has not
one test picture per label, or that is not the file its manifest names. `geomforms1/generator.py` is frozen while a set is
installed: a test holds it against the manifest.

## Languages

The interface is German and English. Every page exists once per language under its own URL, linked
by `hreflang` and a language switcher: the landing page at `/` (German) and `/en/`, a competition in
its first language at `/<slug>/` and in every further one at `/<slug>/<lang>/`. A challenge has
German and English (`LANGS` in `tools/challenge.py`). The words shared by all pages live in
`STRINGS` in `tools/sitelib.py`; a challenge's own text is made from its entry. Imprint and privacy text exist in both languages (the German one is binding), the terms of use
in German only, and the validator's messages in English only.

## The contract of a submission file

One definition, `tools/contract.py`, declared per competition as `COMPETITION.contract`. For
`geomforms1`:

```
index,class
0,1
1,0
…
3999,1
```

- A text file in UTF-8, no byte order mark, lines ending with LF or CRLF.
- The first line is exactly `index,class`.
- Then exactly one line for each of the 4000 test pictures: its index, a comma, the class,
  nothing else. No spaces, no quotes, no further column, no blank line.
- `index` is a whole number from 0 to 3999, each exactly once, in any order. Row `i` of `x_test`
  is index `i`.
- `class` is 0 (triangle) or 1 (square). No words, no `1.0`, no `True`.
- A whole number is digits only: no sign, no leading zero, no decimal point.

Nothing is corrected silently: a file that deviates is rejected, with the kind of each mistake,
how many lines make it and the first of them. The contract has more kinds for the challenges
(§47.2): `class` as a whole number from 0 to k − 1 for k classes; the columns `class_0` to
`class_{k-1}` of 0 and 1 where each class is there or not (scored by Hamming accuracy); and, for
a regression, `target` (or `target_0` …) with decimal numbers that are finite in the labels' type
(`-1.5`, `3`, `2.5e-3`; scored by MSE).

The same rules are written a second time in `tools/validate.js`, for the browser and the
command line. `tests/test_parity.py` holds the two to the same answer, problem by problem.

## Rules of the leaderboard

Ranking: accuracy ↓, then macro F1 ↓, then
earlier submission; equal scores share a rank. A team is listed once, with its best submission;
the time shown is when the service received it. For a file placed by hand in
`geomforms1/submissions/<name>.csv` the name is the file name and the time is its last commit.

The public numbers are those on one half of the test cases, the ranking goes by all of them
(`DEVELOPMENT_PLAN.md` §30). Each run is ranked on its own, and the server keeps five submissions
per team (§50).

## Hosting

The site runs on the owner's own server behind Caddy, not on GitHub Pages. `site/deploy.sh` delivers
`dist/` by rsync; the server itself is managed in a separate repository. The site has been public
since 2026-11-26. A build is a preview unless `site/site.env` says `STAGING=0` and names the date
the legal texts were approved: `noindex`, a banner on every page, `robots.txt` blocks everything.
To run an instance of your own, replace address and contact in `site/site.env` and the legal texts
in `texte/`: they name the operator of this site.

The server sends a Content-Security-Policy that allows script only on the check, develop, data
and submit pages (`/*/check/`, `/*/*/check/` and so on). A check page is therefore always linked by its address with the trailing slash
(`…/check/index.html` would get the script-free policy and stay silent) and never built deeper than
that; two tests in `tests/test_build.py` hold both.

## Licence

The code is under the MIT licence, see `LICENSE`. The published pictures of the competitions are
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), Konrad Völkel. Pyodide, CPython,
PyTorch and the other parts a browser loads keep their own licences; the build writes their texts
to `pyodide/LICENSES.txt`.
