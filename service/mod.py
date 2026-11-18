"""The moderation page: what has been submitted, readable, for the owner alone.

    uv run python -m service.mod --clone DIR [--port 8773 | --socket PATH]

One address per competition, /<slug>/mod/: the list of submissions, and with ?id=<id> one of them
with its files. It reads a clone of the submissions repository and writes nothing
(DEVELOPMENT_PLAN.md §22).

One page, two places:

* **On the server** it reads the worker's clone. It holds no label, no key and no way out, and it
  has no button: nothing here can change anything, a POST is not answered. The gate is Caddy's
  basic_auth, so this process only ever hears from Caddy. Started as above, it cannot be anything
  else: this file has no way to score.
* **On the owner's machine** tools/moderate.py --serve (or tools/dev.py serve) hands it a desk,
  the steps that need the labels or change the repository: scoring, discarding, and erasing one
  submission from the history (the bin, DEVELOPMENT_PLAN.md §23). Then the page has buttons.
  The labels stay with the desk; the page gets numbers and never opens the label file.

What it shows is a stranger's code, so:

* Nothing in the clone is used as it stands. Every submission is read by the worker's own reader
  (service/worker.py, read_item): names against service/shape.py, links refused, each directory
  opened once and read through its descriptor. A link in the clone could otherwise put any file
  of this machine on the page -- at the owner's, the hidden labels. What does not pass is listed
  as unreadable, by its place and the reader's reason, and nothing of it is shown.
* Every byte that reaches the page goes through esc(). The files stand in <pre>; there is no
  script, no highlighting, no inline style, nothing from elsewhere. Characters that change how
  code reads without being seen (bidi controls, zero width, control codes) are shown by number.
* Nothing of a submission reaches the journal: an error is reported by its kind.

Where there are buttons, three things guard them, because a page in the same browser could send
the form: the Host must be this machine's own address (a name that merely resolves here is not),
a POST must come from this page (Origin) and carry the token of this process, and discarding
needs the box ticked under exactly the list that was shown.

The words are German only and stand in SAYS: the one reader is the owner.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import socket
import socketserver
import stat
import sys
import threading
import urllib.parse
from dataclasses import dataclass, field, replace
from http.server import BaseHTTPRequestHandler
from pathlib import Path

import build as site_build
import rules
import sitelib
from sitelib import Problem, Site, esc, fmt_number

from service import shape, web, worker

LANG = "de"
PORT = 8773
ROUTE = re.compile(r"/([a-z0-9]+)/mod/")
WITHOUT_SLASH = re.compile(r"/([a-z0-9]+)/mod")
# A form of this page is a few short fields. More than this is not one.
FORM_MAX = 4_000

# The answer loads the stylesheet and nothing else, like the answers of service/web.py; and it is
# nobody's search result. With a desk the page carries forms that post to itself.
READING = {**web.HEADERS, "X-Robots-Tag": "noindex, nofollow"}
ACTING = {
    **READING,
    "Content-Security-Policy": READING["Content-Security-Policy"].replace("form-action 'none'", "form-action 'self'"),
}

# What changes how a line reads without being seen: control codes except tab and line ends, the
# soft hyphen, zero-width characters, the marks and overrides of writing direction, the BOM.
HIDDEN = re.compile(
    "[\u0000-\u0008\u000b-\u000c\u000e-\u001f\u007f-\u009f\u00ad\u061c\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff\ufff9-\ufffb]"
)

# The files a start without the built site serves itself (tools/moderate.py --serve): what the
# page shell links. On the server and under tools/dev.py they come from the site.
ASSETS = {
    "/assets/style.css": ("web/style.css", "text/css; charset=utf-8"),
    "/favicon.ico": ("web/brand/favicon.ico", "image/x-icon"),
    "/assets/favicon.svg": ("web/brand/favicon.svg", "image/svg+xml"),
    "/assets/apple-touch-icon.png": ("web/brand/apple-touch-icon.png", "image/png"),
}

SAYS = {
    "crumb": "Moderation",
    "title": "Moderation · {slug}",
    "description": "Abgaben lesen. Nur für den Betreiber.",
    "count": "{n} Abgabe(n) von {teams} Team(s) im Klon, {scored} davon in der Punktetabelle.",
    "empty": "Im Klon liegt keine Abgabe.",
    "reading": "Diese Seite liest nur. Ausgewertet, verworfen und gelöscht wird dort, wo die Labels liegen:",
    "reading.command": "uv run python tools/moderate.py --repo DIR --serve",
    "reading.stale": "Gezeigt wird der Klon des Workers, und der steht auf dem Stand der letzten Abgabe: Was "
    "danach verworfen wurde, steht hier noch, bis die nächste Abgabe eintrifft.",
    "acting": "Die Liste zeigt den Klon, wie er zuletzt geholt wurde. „Holen und auswerten“ holt den Stand "
    "des Depots, bewertet ihn und schreibt die Punktetabelle.",
    "next.build": "Die Bestenliste ändert sich erst mit dem nächsten Bau und seiner Auslieferung:",
    "next.build.command": "uv run python tools/build.py",
    "next.rebuilt": "Die Seiten dieses Probierstands sind neu gebaut.",
    "th.team": "Team",
    "th.received": "Eingang (UTC)",
    "th.code": "Code",
    "th.size": "Größe",
    "th.terms": "Fassung",
    "th.shape": "Form",
    "th.accuracy": "Accuracy",
    "th.f1": "Macro-F1",
    "shape.ok": "gültig",
    "unscored": "nicht bewertet",
    "rule.drop": "würde verworfen",
    "button.evaluate": "Holen und auswerten",
    "link.discard": "Verwerfen: {n} Abgabe(n) ansehen und bestätigen",
    "nothing.to.drop": "Nach der Regel ist nichts zu verwerfen: Je Team bleiben die {best} besten und die neuste.",
    "odd.heading": "Nicht lesbar",
    "odd.intro": "Was hier steht, ist keine Abgabe, wie der Dienst sie schreibt. Nichts davon wird gezeigt, "
    "und solange es im Klon liegt, wird hier nicht ausgewertet. Links der Ort im Klon, rechts der Grund des Lesers.",
    "one.title": "{team} · {sid}",
    "one.missing.title": "Abgabe nicht gefunden",
    "one.missing": "Im Klon gibt es keine lesbare Abgabe mit dieser Kennung (mehr).",
    "back": "Zur Liste",
    "dt.team": "Team",
    "dt.key": "Schlüssel",
    "dt.id": "Kennung",
    "dt.received": "Eingang (UTC)",
    "dt.size": "Größe",
    "dt.terms": "Nutzungsbedingungen, akzeptierte Fassung",
    "dt.shape": "Form",
    "dt.scores": "Accuracy / Macro-F1",
    "dt.commit": "Commit im Depot",
    "dt.rule": "Regel",
    "files.heading": "Dateien",
    "files.note": "Fremder Text, unverändert bis auf eines: Zeichen, die man nicht sieht oder die die "
    "Leserichtung ändern, stehen als ⟦U+…⟧ da.",
    "file.summary": "{name} · {size} · {lines} Zeile(n)",
    "file.hidden": "{n} unsichtbare(s) oder steuernde(s) Zeichen sichtbar gemacht.",
    "file.undecodable": "Kein gültiges UTF-8; was sich nicht lesen ließ, steht als \ufffd.",
    "discard.title": "Verwerfen · {slug}",
    "discard.intro": "Nach der Punktetabelle würde die Regel diese {n} Abgabe(n) verwerfen. Je Team bleiben "
    "die {best} besten und die neuste.",
    "discard.what": "Verwerfen heißt: ein Commit, der diese Verzeichnisse aus dem Depot löscht, und sein Push. "
    "Vorher wird noch einmal geholt und bewertet. Ergibt das eine andere Liste als diese, wird nichts verworfen.",
    "discard.confirm": "Ja: diese {n} Abgabe(n) aus dem Depot löschen und das pushen. In der "
    "Versionsgeschichte bleiben sie; zurücknehmen lässt es sich nur von Hand.",
    "button.discard": "Endgültig verwerfen",
    "done.evaluated": "Ausgewertet: {n} Abgabe(n) von {teams} Team(s) stehen in der Punktetabelle.",
    "done.would": "Die Regel würde {n} davon verwerfen.",
    "done.discarded": "Verworfen: {n} Abgabe(n), als ein Commit. In der Punktetabelle stehen noch {left}.",
    "done.changed": "Nichts verworfen: Holen und Bewerten ergaben eine andere Liste als die bestätigte. "
    "Die Punktetabelle ist neu geschrieben; sieh dir die Liste noch einmal an.",
    "done.unconfirmed": "Nichts verworfen: Das Häkchen fehlte.",
    "failed": "{step} ist gescheitert ({kind}). Die Einzelheiten stehen im Terminal, in dem diese Seite läuft.",
    "failed.odd": "Im Klon liegt etwas, das keine Abgabe ist (unten unter „Nicht lesbar“).",
    "step.evaluate": "Holen und Auswerten",
    "step.discard": "Verwerfen",
    "step.erase": "Löschen",
    "th.erase": "Löschen",
    "erase.link": "Löschen: {team}, {sid}",
    "erase.one": "Diese Abgabe löschen",
    "erase.title": "Löschen · {team}",
    "erase.intro": "Diese Abgabe wird aus dem Depot genommen, und zwar auch aus seiner Versionsgeschichte: "
    "für den Fall, dass jemand die Löschung verlangt.",
    "erase.files": "{n} Datei(en), zusammen {size}:",
    "erase.what": "Löschen heißt: Der Zweig wird ohne diese Abgabe neu geschrieben und mit Zwang gepusht. Ihr "
    "Commit verschwindet, alle Commits danach bekommen neue Kennungen; ihr Inhalt, ihre Zeit und ihr Text "
    "bleiben. Dieser Klon wirft die alten Commits sofort weg, die Punktetabelle wird neu geschrieben. Vorher "
    "wird noch einmal geholt. Zurücknehmen lässt es sich nicht.",
    "erase.others": "Von diesem Team liegen {listed} weitere Abgabe(n) im Depot und {past} verworfene nur noch "
    "in der Versionsgeschichte. Die löscht dieser Knopf nicht.",
    "erase.beyond.heading": "Was dieser Knopf nicht erreicht",
    "erase.beyond.server": "Die Arbeitskopie auf dem Server. Sie folgt beim nächsten Lauf des Workers und wirft "
    "die alten Commits dann weg; bis dahin zeigt die Moderationsseite im Netz die Abgabe noch.",
    "erase.beyond.ledger": "Das Hauptbuch des Dienstes auf dem Server. Dort steht für die Kontingente weiter "
    "eine Zeile mit Teamname, Zeit und Größe.",
    "erase.beyond.host": "GitHub. Ein Commit, den kein Zweig mehr erreicht, kann dort über seine Kennung noch "
    "eine Zeit lang abrufbar sein; endgültig entfernt ihn nur GitHub selbst.",
    "erase.beyond.board": "Die Bestenliste im Netz. Sie ändert sich mit dem nächsten Bau und seiner Auslieferung.",
    "erase.beyond.copies": "Andere Klone des Depots und Sicherungen dieses Rechners.",
    "erase.confirm": "Ja: diese Abgabe des Teams {team} aus dem Depot und aus seiner Versionsgeschichte "
    "löschen und das pushen. Das lässt sich nicht zurücknehmen.",
    "button.erase": "Endgültig löschen",
    "done.erased": "Gelöscht: die Abgabe {sid} des Teams {team}. {left_out} Commit(s) entfernt, {written} danach "
    "neu geschrieben, die Punktetabelle neu geschrieben.",
    "done.erased.beyond": "Nicht erreicht hat das die Arbeitskopie und das Hauptbuch auf dem Server, GitHubs "
    "eigene Aufbewahrung und andere Klone.",
    "done.erase.unconfirmed": "Nichts gelöscht: Das Häkchen fehlte.",
    "done.erase.changed": "Nichts gelöscht: Die bestätigte Abgabe gibt es im Depot nicht (mehr), oder die "
    "Bestätigung galt einer anderen.",
}

# The bin. Drawn here, in the colour of the text around it; no file, no script, no style.
BIN = (
    '<svg class="icon" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" '
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
    '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/></svg>'
)


def owns(path: str) -> bool:
    """Whether a request path, query and all, is this page's to answer."""
    path = urllib.parse.urlsplit(path).path
    return bool(ROUTE.fullmatch(path) or WITHOUT_SLASH.fullmatch(path))


def say(key: str, **params: object) -> str:
    return esc(SAYS[key].format(**params))


@dataclass(frozen=True)
class Entry:
    """One directory below <slug>/submissions/. With a record it is a submission as the service
    writes it; without one, *refused* says why not and *files* is empty."""

    where: str
    record: dict | None = None
    files: dict[str, bytes] = field(default_factory=dict)
    refused: str = ""


def read_clone(clone: Path, slug: str) -> list[Entry]:
    """Everything below <slug>/submissions/ in the clone's working tree: the submissions newest
    first, then what is none.

    The clone is another repository's content. It is read the way the worker reads its queue:
    each directory opened once, as a real directory and relative to the one above it, and each
    submission by worker.read_item(). git is not called: on the server the clone is another
    user's, and the working tree is all this page is to show.
    """
    found: list[Entry] = []
    try:
        root = worker.open_directory(clone)
    except worker.Refused:
        return found
    open_ones = [root]
    try:
        for part in (slug, "submissions"):
            try:
                open_ones.append(worker.open_directory(part, open_ones[-1]))
            except worker.Refused:
                return found
        base = open_ones[-1]
        for team in sorted(os.listdir(base)):
            try:
                team_fd = worker.open_directory(team, base)
            except worker.Refused as refusal:
                found.append(Entry(team, refused=str(refusal)))
                continue
            try:
                for name in sorted(os.listdir(team_fd)):
                    found.append(read_one(slug, team, name, team_fd))
            finally:
                os.close(team_fd)
    finally:
        for descriptor in reversed(open_ones):
            os.close(descriptor)
    good = sorted((e for e in found if e.record), key=lambda e: (e.record["received"], e.record["id"]), reverse=True)
    return good + sorted((e for e in found if not e.record), key=lambda e: e.where)


def read_one(slug: str, team: str, name: str, team_fd: int) -> Entry:
    where = f"{team}/{name}"
    try:
        record, files = worker.read_item(name, team_fd)
        if record["key"] != team or record["competition"] != slug:
            raise worker.Refused("the record does not describe the directory it lies in")
    except worker.Refused as refusal:
        return Entry(where, refused=str(refusal))
    except Exception as error:  # noqa: BLE001  (whatever a hostile meta.json can raise; its kind, not its text)
        return Entry(where, refused=type(error).__name__)
    return Entry(where, record, files)


def read_table(path: Path) -> dict[tuple[str, str], dict]:
    """The rows of a score table by (team key, id). No table, or one that is not one: no rows."""
    try:
        table = json.loads(path.read_text(encoding="utf-8"))
        return {(row["key"], row["id"]): row for row in table["scored"]}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def shown(data: bytes) -> tuple[str, int, bool]:
    """(the text, escaped; how many hidden characters were made visible; whether it was UTF-8)."""
    try:
        text, clean = data.decode("utf-8"), True
    except UnicodeDecodeError:
        text, clean = data.decode("utf-8", "replace"), False
    text, marked = HIDDEN.subn(lambda found: f"⟦U+{ord(found.group()):04X}⟧", text)
    return esc(text), marked, clean


def kb(size: object) -> str:
    return f"{fmt_number(LANG, size / 1000, 1)} kB" if isinstance(size, int) else "–"


def number(value: object) -> str:
    return fmt_number(LANG, value) if isinstance(value, float) else "–"


def when(module, iso: str) -> str:
    """The competition's own way of writing a time, without the zone: the column's head names it."""
    return module.fmt_time(iso, LANG).removesuffix(" UTC")


def th(key: str, css: str = "") -> str:
    return f'<th class="{css}">{say(key)}</th>' if css else f"<th>{say(key)}</th>"


@dataclass(frozen=True)
class Answer:
    status: int
    html: str


class Mod:
    """The pages. *desk* is what can score and discard (tools/moderate.py, Desk); without one
    the page only reads."""

    def __init__(
        self,
        clone: Path,
        site: Site,
        *,
        scores: dict[str, Path] | None = None,
        desk=None,
        slugs: tuple[str, ...] = site_build.COMPETITIONS,
    ):
        self.clone = clone
        # The banner and the noindex of the preview belong to the public pages. This one is never
        # public; it says so in a header of its own.
        self.site = replace(site, staging=False)
        self.desk = desk
        self.competitions = {slug: site_build.load_competition(slug) for slug in slugs}
        # The public ids: the shape of a file is checked against them, without a label.
        self.ids = {slug: module.sample_ids() for slug, module in self.competitions.items()}
        self.scores = {slug: (scores or {}).get(slug) or module.SCORES for slug, module in self.competitions.items()}
        self.token = secrets.token_urlsafe(24)
        self.busy = threading.Lock()
        # What the check said, by the digest of the bytes it was said about: a submission does
        # not change, and the list is read on every visit.
        self.checked: dict[tuple[str, bytes], list[Problem]] = {}

    @property
    def headers(self) -> dict[str, str]:
        return ACTING if self.desk else READING

    # ------------------------------------------------------------------ reading

    def shape_of(self, slug: str, entry: Entry) -> list[Problem]:
        """What check_submission() says about the CSV: the one definition of "valid", against the
        public ids. From the bytes the reader returned, never from a path a second time."""
        data = entry.files["submission.csv"]
        key = (slug, hashlib.sha256(data).digest())
        if key not in self.checked:
            self.checked[key] = self.competitions[slug].check_submission(io.BytesIO(data), self.ids[slug])[1]
        return self.checked[key]

    def would_drop(self, table: dict[tuple[str, str], dict]) -> list[dict]:
        return self.desk.would_drop(list(table.values())) if self.desk else []

    # -------------------------------------------------------------------- pages

    def shell(self, slug: str, title: str, body: str, status: int = 200) -> Answer:
        html = sitelib.page(
            self.site,
            lang=LANG,
            path=f"/{slug}/mod/",
            title=title,
            description=SAYS["description"],
            body=body,
        )
        return Answer(status, html)

    def crumbs(self, slug: str, leaf: bool) -> str:
        home = f'<a href="{sitelib.home_path(LANG)}">{esc(self.site.host)}</a>'
        competition = f'<a href="/{slug}/">{esc(slug)}</a>'
        here = say("crumb") if leaf else f'<a href="/{slug}/mod/">{say("crumb")}</a>'
        return f"<p>{home} / {competition} / {here}</p>"

    def token_field(self) -> str:
        return f'<input type="hidden" name="token" value="{esc(self.token)}">'

    def bin_link(self, slug: str, record: dict, words: bool = False) -> str:
        """The way to the page that asks before it erases. A link, not a button: nothing happens
        until that page's box is ticked."""
        label = say("erase.link", team=record["team"], sid=record["id"])
        text = f" {say('erase.one')}" if words else ""
        href = f"/{slug}/mod/?step=erase&amp;id={esc(record['id'])}"
        return f'<a class="bin" href="{href}" title="{label}" aria-label="{label}">{BIN}{text}</a>'

    def shape_cell(self, problems: list[Problem]) -> str:
        if not problems:
            return f"<td>{say('shape.ok')}</td>"
        return f'<td class="err">{esc(" ".join(p.text(LANG) for p in problems))}</td>'

    def list_page(self, slug: str, note: tuple[bool, list[str]] | None = None) -> Answer:
        module = self.competitions[slug]
        entries = read_clone(self.clone, slug)
        good = [entry for entry in entries if entry.record]
        odd = [entry for entry in entries if not entry.record]
        table = read_table(self.scores[slug])
        dropped = self.would_drop(table)
        marked = {(row["key"], row["id"]) for row in dropped}

        rows = []
        for entry in good:
            record = entry.record
            scored = table.get((record["key"], record["id"]), {})
            code = sum(1 for name in entry.files if name.startswith(f"{shape.CODE_DIR}/"))
            # What the rule would take is said under the name: one column less, and the scores
            # stay in view without scrolling the table sideways.
            going = (
                f'<br><span class="hint">{say("rule.drop")}</span>' if (record["key"], record["id"]) in marked else ""
            )
            link = f'<a href="/{slug}/mod/?id={esc(record["id"])}">{esc(record["team"])}</a>'
            cells = [
                f'<td class="name">{link}{going}</td>',
                f"<td>{esc(when(module, record['received']))}</td>",
                f'<td class="num">{code or "–"}</td>',
                f'<td class="num">{esc(kb(record["bytes"]))}</td>',
                f"<td>{esc(record['terms'])}</td>",
                self.shape_cell(self.shape_of(slug, entry)),
                f'<td class="num">{esc(number(scored.get("accuracy")))}</td>',
                f'<td class="num">{esc(number(scored.get("macro_f1")))}</td>',
            ]
            if self.desk:
                cells.append(f'<td class="act">{self.bin_link(slug, record)}</td>')
            rows.append(f"<tr>{''.join(cells)}</tr>")

        heads = [
            ("th.team", ""),
            ("th.received", ""),
            ("th.code", "num"),
            ("th.size", "num"),
            ("th.terms", ""),
            ("th.shape", ""),
            ("th.accuracy", "num"),
            ("th.f1", "num"),
        ]
        head = "".join(th(key, css) for key, css in heads)
        if self.desk:
            # The column of the bins has no heading to read, only one to hear.
            head += f'<th class="act" aria-label="{say("th.erase")}"></th>'
        if rows:
            listing = (
                f'<div class="card">\n<table class="tight">\n<thead><tr>{head}</tr></thead>\n<tbody>\n'
                + "\n".join(rows)
                + "\n</tbody>\n</table>\n</div>"
            )
        else:
            listing = f'<div class="card"><p class="empty">{say("empty")}</p></div>'

        scored_here = sum(1 for entry in good if (entry.record["key"], entry.record["id"]) in table)
        count = say("count", n=len(good), teams=len({entry.record["key"] for entry in good}), scored=scored_here)
        body = [
            f"<header>\n{self.crumbs(slug, leaf=True)}\n"
            f"<h1>{sitelib.mark()}{say('title', slug=slug)}</h1>\n<p>{count}</p>\n</header>"
        ]
        if note:
            body.append(self.note(*note))
        body.append(self.controls(slug, dropped) if self.desk else self.reading_note())
        body.append(listing)
        if odd:
            items = "\n".join(
                f"<li><code>{esc(entry.where)}</code>: <code>{esc(entry.refused)}</code></li>" for entry in odd
            )
            body.append(
                f'<h2>{say("odd.heading")}</h2>\n<p>{say("odd.intro")}</p>\n<ul class="msgs errors">\n{items}\n</ul>'
            )
        return self.shell(slug, SAYS["title"].format(slug=slug), "\n\n".join(body))

    def what_next(self) -> str:
        """After the table was written: what it takes until the leaderboard shows it."""
        if getattr(self.desk, "rebuilds", False):
            return say("next.rebuilt")
        return f"{say('next.build')} <code>{say('next.build.command')}</code>"

    def note(self, ok: bool, lines: list[str]) -> str:
        return (
            f'<div class="answer {"ok" if ok else "bad"}">\n'
            + "\n".join(f"<p>{line}</p>" for line in lines)
            + "\n</div>"
        )

    def reading_note(self) -> str:
        command = f"<code>{say('reading.command')}</code>"
        return f'<p class="note">{say("reading")} {command}</p>\n<p class="note">{say("reading.stale")}</p>'

    def controls(self, slug: str, dropped: list[dict]) -> str:
        after = (
            f'<p><a href="/{slug}/mod/?step=discard">{say("link.discard", n=len(dropped))}</a></p>' if dropped else ""
        )
        return (
            f'<form class="submit" method="post" action="/{slug}/mod/">\n{self.token_field()}\n'
            f'<p class="hint">{say("acting")}</p>\n'
            f'<p><button type="submit" name="action" value="evaluate">{say("button.evaluate")}</button></p>\n'
            f"{after}</form>"
        )

    def one_page(self, slug: str, sid: str) -> Answer:
        module = self.competitions[slug]
        entries = [e for e in read_clone(self.clone, slug) if e.record and e.record["id"] == sid]
        if not entries:
            body = (
                f"<header>\n{self.crumbs(slug, leaf=False)}\n<h1>{say('one.missing.title')}</h1>\n</header>\n"
                f'<p>{say("one.missing")}</p>\n<p><a href="/{slug}/mod/">{say("back")}</a></p>'
            )
            return self.shell(slug, SAYS["one.missing.title"], body, status=404)
        table = read_table(self.scores[slug])
        marked = {(row["key"], row["id"]) for row in self.would_drop(table)}

        # Two teams can, once in millions, draw the same id in the same second: then both are shown.
        parts = [f"<header>\n{self.crumbs(slug, leaf=False)}\n</header>"]
        for entry in entries:
            record = entry.record
            scored = table.get((record["key"], record["id"]), {})
            problems = self.shape_of(slug, entry)
            facts = [
                ("dt.team", esc(record["team"])),
                ("dt.key", f"<code>{esc(record['key'])}</code>"),
                ("dt.id", f"<code>{esc(record['id'])}</code>"),
                ("dt.received", esc(when(module, record["received"]))),
                ("dt.size", esc(kb(record["bytes"]))),
                ("dt.terms", esc(record["terms"])),
                ("dt.shape", say("shape.ok") if not problems else esc(" ".join(p.text(LANG) for p in problems))),
                (
                    "dt.scores",
                    f"{esc(number(scored.get('accuracy')))} / {esc(number(scored.get('macro_f1')))}"
                    if scored
                    else say("unscored"),
                ),
            ]
            if scored.get("commit"):
                facts.append(("dt.commit", f"<code>{esc(scored['commit'])}</code>"))
            if (record["key"], record["id"]) in marked:
                facts.append(("dt.rule", say("rule.drop")))
            listed = "\n".join(f'<tr><th>{say(key)}</th><td class="name">{value}</td></tr>' for key, value in facts)
            files = "\n".join(self.file_block(name, entry.files[name]) for name in self.reading_order(entry.files))
            parts.append(
                f"<h1>{esc(record['team'])}</h1>\n"
                f'<div class="card">\n<table>\n<tbody>\n{listed}\n</tbody>\n</table>\n</div>\n'
                f'<h2>{say("files.heading")}</h2>\n<p class="note">{say("files.note")}</p>\n'
                f'<div class="files">\n{files}\n</div>'
            )
        if self.desk:
            parts.extend(f"<p>{self.bin_link(slug, entry.record, words=True)}</p>" for entry in entries)
        parts.append(f'<p><a href="/{slug}/mod/">{say("back")}</a></p>')
        first = entries[0].record
        return self.shell(slug, SAYS["one.title"].format(team=first["team"], sid=sid), "\n\n".join(parts))

    @staticmethod
    def reading_order(files: dict[str, bytes]) -> list[str]:
        """What one comes to read first: the code, then the note on the environment, then the tables."""
        code = sorted(name for name in files if name.startswith(f"{shape.CODE_DIR}/"))
        rest = [name for name in ("UMGEBUNG.md", "submission.csv", "margins.csv") if name in files]
        return code + rest

    def file_block(self, name: str, data: bytes) -> str:
        text, marked, clean = shown(data)
        lines = data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
        notes = []
        if marked:
            notes.append(say("file.hidden", n=marked))
        if not clean:
            notes.append(say("file.undecodable"))
        note = f'<p class="note">{" ".join(notes)}</p>\n' if notes else ""
        opened = "" if name.endswith(".csv") else " open"
        return (
            f"<details{opened}>\n<summary>{say('file.summary', name=name, size=kb(len(data)), lines=lines)}</summary>\n"
            f"{note}<pre>{text}</pre>\n</details>"
        )

    def erase_page(self, slug: str, sid: str) -> Answer:
        """What will go, what that means, what it does not reach, and a box to tick."""
        module = self.competitions[slug]
        everything = [entry for entry in read_clone(self.clone, slug) if entry.record]
        entries = [entry for entry in everything if entry.record["id"] == sid]
        back = f'<p><a href="/{slug}/mod/">{say("back")}</a></p>'
        if not entries:
            body = (
                f"<header>\n{self.crumbs(slug, leaf=False)}\n<h1>{say('one.missing.title')}</h1>\n</header>\n"
                f"<p>{say('one.missing')}</p>\n{back}"
            )
            return self.shell(slug, SAYS["one.missing.title"], body, status=404)
        parts = [f"<header>\n{self.crumbs(slug, leaf=False)}\n</header>"]
        for number_, entry in enumerate(entries):
            record = entry.record
            facts = [
                ("dt.team", esc(record["team"])),
                ("dt.key", f"<code>{esc(record['key'])}</code>"),
                ("dt.id", f"<code>{esc(record['id'])}</code>"),
                ("dt.received", esc(when(module, record["received"]))),
            ]
            listed = "\n".join(f'<tr><th>{say(key)}</th><td class="name">{value}</td></tr>' for key, value in facts)
            names = [*self.reading_order(entry.files), shape.META]
            weight = sum(len(data) for data in entry.files.values())
            files = "\n".join(f"<li><code>{esc(name)}</code></li>" for name in names)
            others = sum(1 for other in everything if other.record["key"] == record["key"]) - 1
            past = self.desk.past(slug, record["key"])
            more = f"<p>{say('erase.others', listed=others, past=past)}</p>\n" if others or past else ""
            beyond = "\n".join(
                f"<li>{say(f'erase.beyond.{what}')}</li>" for what in ("server", "ledger", "host", "board", "copies")
            )
            box = f"confirm-{number_}"
            parts.append(
                f"<h1>{say('erase.title', team=record['team'])}</h1>\n<p>{say('erase.intro')}</p>\n"
                f'<div class="card">\n<table>\n<tbody>\n{listed}\n</tbody>\n</table>\n</div>\n'
                f"<p>{say('erase.files', n=len(names), size=kb(weight))}</p>\n<ul>\n{files}\n</ul>\n"
                f"<p>{say('erase.what')}</p>\n{more}"
                f"<h2>{say('erase.beyond.heading')}</h2>\n<ul>\n{beyond}\n</ul>\n"
                f'<form class="submit" method="post" action="/{slug}/mod/">\n{self.token_field()}\n'
                f'<input type="hidden" name="id" value="{esc(record["id"])}">\n'
                f'<input type="hidden" name="key" value="{esc(record["key"])}">\n'
                f'<input type="hidden" name="set" value="{esc(self.desk.fingerprint([record]))}">\n'
                f'<p class="consent"><input id="{box}" name="confirm" type="checkbox" value="1" required>'
                f'<label for="{box}">{say("erase.confirm", team=record["team"])}</label></p>\n'
                f'<p><button type="submit" name="action" value="erase">{say("button.erase")}</button></p>\n'
                "</form>"
            )
        parts.append(back)
        title = SAYS["erase.title"].format(team=entries[0].record["team"])
        return self.shell(slug, title, "\n\n".join(parts))

    def discard_page(self, slug: str) -> Answer:
        module = self.competitions[slug]
        dropped = self.would_drop(read_table(self.scores[slug]))
        head = f"<header>\n{self.crumbs(slug, leaf=False)}\n<h1>{say('discard.title', slug=slug)}</h1>\n</header>"
        back = f'<p><a href="/{slug}/mod/">{say("back")}</a></p>'
        if not dropped:
            body = f"{head}\n<p>{say('nothing.to.drop', best=rules.KEEP_BEST)}</p>\n{back}"
            return self.shell(slug, SAYS["discard.title"].format(slug=slug), body)
        rows = "\n".join(
            "<tr>"
            f'<td class="name"><a href="/{slug}/mod/?id={esc(row["id"])}">{esc(row["team"])}</a></td>'
            f"<td>{esc(when(module, row['submitted']))}</td>"
            f'<td class="num">{esc(number(row.get("accuracy")))}</td>'
            f'<td class="num">{esc(number(row.get("macro_f1")))}</td>'
            "</tr>"
            for row in dropped
        )
        head_row = th("th.team") + th("th.received") + th("th.accuracy", "num") + th("th.f1", "num")
        body = (
            f"{head}\n<p>{say('discard.intro', n=len(dropped), best=rules.KEEP_BEST)}</p>\n"
            f'<div class="card">\n<table>\n<thead><tr>{head_row}</tr></thead>\n'
            f"<tbody>\n{rows}\n</tbody>\n</table>\n</div>\n"
            f'<form class="submit" method="post" action="/{slug}/mod/">\n{self.token_field()}\n'
            f'<input type="hidden" name="set" value="{esc(self.desk.fingerprint(dropped))}">\n'
            f"<p>{say('discard.what')}</p>\n"
            f'<p class="consent"><input id="confirm" name="confirm" type="checkbox" value="1" required>'
            f'<label for="confirm">{say("discard.confirm", n=len(dropped))}</label></p>\n'
            f'<p><button type="submit" name="action" value="discard">{say("button.discard")}</button></p>\n'
            f"</form>\n{back}"
        )
        return self.shell(slug, SAYS["discard.title"].format(slug=slug), body)

    # ------------------------------------------------------------------ answers

    def get(self, slug: str, query: dict[str, list[str]]) -> Answer | None:
        """The page for one address, or None where there is none."""
        if slug not in self.competitions:
            return None
        if not query:
            return self.list_page(slug)
        if set(query) == {"id"} and len(query["id"]) == 1 and shape.SID.fullmatch(query["id"][0]):
            return self.one_page(slug, query["id"][0])
        if self.desk and query == {"step": ["discard"]}:
            return self.discard_page(slug)
        if self.desk and set(query) == {"step", "id"} and query["step"] == ["erase"]:
            if len(query["id"]) == 1 and shape.SID.fullmatch(query["id"][0]):
                return self.erase_page(slug, query["id"][0])
        return None

    def post(self, slug: str, fields: dict[str, list[str]]) -> Answer | None:
        """One of the buttons. Only ever reached with a desk, and only by a form of this
        process (the handler has checked Host and Origin, this checks the token)."""
        if self.desk is None or slug not in self.competitions:
            return None
        one = {name: values[0] for name, values in fields.items() if len(values) == 1}
        if len(one) != len(fields) or not hmac.compare_digest(one.get("token", "").encode(), self.token.encode()):
            return Answer(403, "")
        action = one.get("action")
        fields_of = {
            "evaluate": {"token", "action"},
            "discard": {"token", "action", "set", "confirm"},
            "erase": {"token", "action", "set", "confirm", "id", "key"},
        }
        if action not in fields_of or set(one) - fields_of[action]:
            return None
        if action == "discard" and one.get("confirm") != "1":
            return self.list_page(slug, (False, [say("done.unconfirmed")]))
        if action == "erase":
            if one.get("confirm") != "1":
                return self.list_page(slug, (False, [say("done.erase.unconfirmed")]))
            # The key is used as a path. It is taken from what the reader found in the clone,
            # never from the form: the form only says which of them is meant.
            meant = [
                entry.record
                for entry in read_clone(self.clone, slug)
                if entry.record and (entry.record["key"], entry.record["id"]) == (one.get("key"), one.get("id"))
            ]
            if len(meant) != 1:
                return self.list_page(slug, (False, [say("done.erase.changed")]))
        with self.busy:
            try:
                if action == "erase":
                    record = meant[0]
                    result = self.desk.erase(slug, record["key"], record["id"], one.get("set", ""))
                    if result is None:
                        return self.list_page(slug, (False, [say("done.erase.changed")]))
                    done = say(
                        "done.erased",
                        sid=record["id"],
                        team=record["team"],
                        left_out=result["left_out"],
                        written=result["written"],
                    )
                    return self.list_page(slug, (True, [done, say("done.erased.beyond"), self.what_next()]))
                if action == "evaluate":
                    rows, dropped = self.desk.evaluate(slug)
                    lines = [say("done.evaluated", n=len(rows), teams=len({row["key"] for row in rows}))]
                    if dropped:
                        lines.append(say("done.would", n=len(dropped)))
                    return self.list_page(slug, (True, [*lines, self.what_next()]))
                gone = self.desk.discard(slug, one.get("set", ""))
                if gone is None:
                    return self.list_page(slug, (False, [say("done.changed")]))
                left = len(read_table(self.scores[slug]))
                return self.list_page(slug, (True, [say("done.discarded", n=len(gone), left=left), self.what_next()]))
            except (Exception, SystemExit) as error:  # noqa: BLE001
                # The kind and nothing of it, here and on the page: the desk has said the rest
                # where the owner started it, and what it says may quote a file.
                print(f"service.mod: {type(error).__name__} while {action}", file=sys.stderr, flush=True)
                lines = [say("failed", step=SAYS[f"step.{action}"], kind=type(error).__name__)]
                if any(not entry.record for entry in read_clone(self.clone, slug)):
                    lines.append(say("failed.odd"))
                return self.list_page(slug, (False, lines))


def make_handler(mod: Mod, base: type[BaseHTTPRequestHandler] = BaseHTTPRequestHandler, assets: Path | None = None):
    """The handler for /<slug>/mod/. Everything else goes to *base* where it answers (tools/dev.py
    puts the site and the submit service there); *assets* is the repository, for a start that has
    neither and must serve the stylesheet itself."""

    class Handler(base):
        timeout = 30

        def version_string(self) -> str:
            return "compete"

        def log_message(self, format, *args):  # noqa: A002
            pass

        def bare(self, status: int, extra: dict[str, str] | None = None) -> None:
            self.send_response(status)
            for name, value in {"Content-Length": "0", "Cache-Control": "no-store", **(extra or {})}.items():
                self.send_header(name, value)
            self.end_headers()

        def page(self, answer: Answer | None) -> None:
            if answer is None or not answer.html:
                return self.bare(404 if answer is None else answer.status)
            data = answer.html.encode("utf-8")
            self.send_response(answer.status)
            for name, value in {**mod.headers, "Content-Length": str(len(data))}.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

        def local(self) -> bool:
            """Where there are buttons: was this address typed as this machine's own? A page
            elsewhere can make a name resolve to 127.0.0.1; it cannot make the browser say so."""
            if mod.desk is None:
                return True
            port = self.server.server_address[1]
            return self.headers.get("Host", "") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def from_here(self) -> bool:
            """A POST that this page's own form sent; a form on another page is refused before
            anything is read.

            Sec-Fetch-Site first, Origin only where a browser does not send the first (Playbook
            §3.10). Not Origin alone: the page goes out with `Referrer-Policy: no-referrer`, and
            under it a browser sends a form with `Origin: null`, also to the page's own address.
            A check on Origin then refuses the page's own button, and a test that sets the header
            by hand does not notice (hAInrich2 2026-11-05, and here again on 2026-11-18).
            """
            site = self.headers.get("Sec-Fetch-Site")
            if site is not None:
                return site == "same-origin"
            origin = self.headers.get("Origin")
            return origin is None or origin == f"http://{self.headers.get('Host', '')}"

        def do_GET(self):  # noqa: N802
            url = urllib.parse.urlsplit(self.path)
            found = ROUTE.fullmatch(url.path)
            if found is None:
                if WITHOUT_SLASH.fullmatch(url.path) and not url.query:
                    return self.bare(308, {"Location": url.path + "/"})
                if base is not BaseHTTPRequestHandler:
                    return super().do_GET()
                if assets is not None and self.path in ASSETS:
                    return self.asset(*ASSETS[self.path])
                return self.bare(404)
            if not self.local():
                return self.bare(403)
            try:
                query = urllib.parse.parse_qs(url.query, keep_blank_values=True, strict_parsing=bool(url.query))
            except ValueError:
                return self.bare(404)
            try:
                answer = mod.get(found.group(1), query)
            except Exception as error:  # noqa: BLE001  (a traceback would quote what was submitted)
                print(f"service.mod: {type(error).__name__} while reading", file=sys.stderr, flush=True)
                return self.bare(500)
            self.page(answer)

        def do_POST(self):  # noqa: N802
            url = urllib.parse.urlsplit(self.path)
            found = ROUTE.fullmatch(url.path)
            if found is None:
                if base is not BaseHTTPRequestHandler:
                    return super().do_POST()
                self.close_connection = True
                return self.bare(404, {"Connection": "close"})
            self.close_connection = True
            # Without a desk there is nothing to post to: not answered, whatever was sent.
            if mod.desk is None or url.query:
                return self.bare(405 if mod.desk is None else 404, {"Allow": "GET", "Connection": "close"})
            if not self.local() or not self.from_here():
                return self.bare(403, {"Connection": "close"})
            length = self.headers.get("Content-Length", "")
            if not length.isdigit() or int(length) > FORM_MAX:
                return self.bare(413 if length.isdigit() else 411, {"Connection": "close"})
            try:
                body = self.rfile.read(int(length)).decode("ascii")
                fields = urllib.parse.parse_qs(body, keep_blank_values=True, strict_parsing=True)
            except ValueError:
                return self.bare(400, {"Connection": "close"})
            self.page(mod.post(found.group(1), fields))

        def asset(self, rel: str, kind: str) -> None:
            try:
                data = (assets / rel).read_bytes()
            except OSError:
                return self.bare(404)
            self.send_response(200)
            for name, value in {
                "Content-Type": kind,
                "Content-Length": str(len(data)),
                "Cache-Control": "no-cache",
            }.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

    return Handler


class Server(web.QuietServer):
    def handle_error(self, *_):
        print(f"service.mod: {type(sys.exception()).__name__} in a request", file=sys.stderr, flush=True)


class SocketServer(Server):
    """The same behind a socket file instead of a port. Who may connect is then a matter of the
    file's mode and group -- on the server: Caddy and nobody else, in particular not the web
    process, which could otherwise ask this page for every team's code."""

    address_family = socket.AF_UNIX

    def server_bind(self):
        # Not HTTPServer's: that one asks for a host name and a port, and a file has neither.
        path = self.server_address
        try:
            if stat.S_ISSOCK(os.lstat(path).st_mode):
                os.unlink(path)
        except FileNotFoundError:
            pass
        socketserver.TCPServer.server_bind(self)
        os.chmod(path, 0o660)
        self.server_name, self.server_port = "localhost", 0


def serve(mod: Mod, port: int = PORT, socket_path: Path | None = None, assets: Path | None = None) -> Server:
    """The page behind 127.0.0.1 and nothing else, or behind a socket file. There is no way to
    ask for another address."""
    handler = make_handler(mod, assets=assets)
    if socket_path is not None:
        if mod.desk is not None:
            raise ValueError("serve(): the buttons are for this machine's own address, not for a socket")
        return SocketServer(str(socket_path), handler)
    return Server(("127.0.0.1", port), handler)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--clone", type=Path, required=True, help="clone of the submissions repository, read only")
    where = p.add_mutually_exclusive_group()
    where.add_argument("--port", type=int, default=PORT, help="on 127.0.0.1")
    where.add_argument("--socket", type=Path, help="a socket file instead of a port")
    args = p.parse_args(argv)
    # No desk: started like this, the page reads and nothing else.
    server = serve(Mod(args.clone, sitelib.load_site()), args.port, args.socket)
    place = args.socket or f"127.0.0.1:{args.port}"
    print(f"service.mod: {place}, reading {args.clone}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
