"""Page shell, site settings and the string catalogue, shared by tools/build.py and each
competition's evaluate.py.

Address, contact and the preview switch live in site/site.env and nowhere else.

Languages: a page exists once per language, each under its own URL (there is no script that
could switch in place). The site's own pages are German at the bare path and English under
/en/. A competition names its languages itself; its first one sits at /<slug>/, every further
one at /<slug>/<lang>/. Every page names its alternates with hreflang, and tools/build.py
checks that the sets are reciprocal and resolve to pages it built.
"""

from __future__ import annotations

import html
from dataclasses import dataclass, field
from pathlib import Path

import brand
import rules

ROOT = Path(__file__).resolve().parent.parent
SITE_ENV = ROOT / "site" / "site.env"

# The two preview markers. tools/build.py checks every built page for both.
ROBOTS_META = '<meta name="robots" content="noindex, nofollow">'
BANNER_CLASS = 'class="staging"'

# Every language the site knows, in the order of the language switcher.
LANG_NAMES = {"de": "Deutsch", "en": "English"}
# Languages of the site's own pages (landing page); the first is the default at "/".
SITE_LANGS = ("de", "en")
# The legal texts exist in German only; that version is the binding one.
LEGAL_LANG = "de"
# hreflang="x-default": what a visitor with neither language gets, where the page has it.
X_DEFAULT = "en"

# One catalogue for everything the site says outside a competition's own task text.
# tests/test_i18n.py holds the two languages against each other: same keys, same placeholders.
STRINGS = {
    "de": {
        "banner": "Vorschau: Diese Seite ist noch nicht fertig und kann sich jederzeit ändern. "
        "Die Rechtstexte sind Entwürfe.",
        "lang.label": "Sprache",
        "nav.imprint": "Impressum",
        "nav.privacy": "Datenschutz",
        "only.de": "nur auf Deutsch",
        "only.en": "nur auf Englisch",
        "home.title": "Wettbewerbe",
        "home.description": "Machine-Learning-Wettbewerbe zur Vorlesung {course}.",
        "board.title": "{title} · Bestenliste",
        "board.description": "Bestenliste zur Klassifikationsaufgabe „{title}“ ({course}).",
        "board.heading": "Bestenliste",
        "board.empty": "Noch keine gültige Abgabe. Mach den Anfang!",
        "col.name": "Name",
        "col.accuracy": "Accuracy",
        "col.f1": "Macro-F1",
        "col.submitted": "Abgegeben",
        "col.problem": "Problem",
        "rejected.heading": "Abgelehnte Abgaben",
        "last": "Letzte Abgabe: {time}.",
        "none": "Noch keine Abgaben.",
        "time": "%d.%m.%Y, %H:%M UTC",
        "decimal": ",",
        "err.parse": "CSV nicht lesbar ({detail})",
        "err.columns": "Spalte(n) fehlen: {columns}",
        "err.duplicate": "{n} doppelte ID(s)",
        "err.missing": "{n} Test-ID(s) fehlen",
        "err.unknown": "{n} unbekannte ID(s)",
        "err.label": "{n} ungültige oder leere Label(s)",
        "check.title": "{title} · Abgabe prüfen",
        "check.description": "Prüft eine Abgabedatei für „{title}“ im Browser, ohne sie hochzuladen.",
        "check.heading": "Abgabe prüfen",
        "check.crumb": "prüfen",
        "check.intro": "Wähle deine CSV-Datei. Sie wird in deinem Browser geprüft und nicht hochgeladen.",
        "check.pick": "CSV-Datei wählen",
        "check.same": "Geprüft wird mit demselben Prüfer wie auf der Kommandozeile; seine Meldungen sind englisch.",
        "check.noscript": "Diese Seite braucht JavaScript. Ohne nimm den Prüfer auf der Kommandozeile:",
        "check.cli": "Oder auf der Kommandozeile (Node.js ≥ 16, ohne Installation):",
        "check.ok": "Sieht gültig aus.",
        "check.bad": "Nicht gültig: {n} Fehler.",
        "check.file": "Geprüft: {name}",
        "check.reading": "Wird gelesen …",
        "check.nosample": "Die Liste der Test-IDs war nicht erreichbar; geprüft wurde nur die Zeilenzahl.",
        "check.unreadable": "Die Datei konnte nicht gelesen werden.",
        "submit.title": "{title} · Abgeben",
        "submit.description": "Abgabe für „{title}“: Teamname, Vorhersagen und Code.",
        "submit.heading": "Abgeben",
        "submit.crumb": "abgeben",
        "submit.intro": "Hier gibst du Teamname, Vorhersagen und Code ab. Auf der Bestenliste erscheint "
        "die Abgabe, sobald sie ausgewertet ist.",
        "submit.team": "Teamname",
        "submit.team.hint": "Steht öffentlich auf der Bestenliste, ein Pseudonym genügt. Buchstaben, Ziffern, "
        "Leerzeichen, - und _, höchstens {n} Zeichen.",
        "submit.csv": "Vorhersagen (submission.csv)",
        "submit.csv.hint": "Pflicht. Spalten id und label, höchstens {kb} kB.",
        "submit.code": "Code",
        "submit.code.hint": "Dein Inferenzcode: höchstens {files} Textdateien, zusammen {kb} kB. Keine Unterordner, "
        "keine Archive, keine Gewichte.",
        "submit.env": "UMGEBUNG.md",
        "submit.env.hint": "Fassungen, Seed, Startbefehl und die Hardware, auf der du trainiert hast. "
        "Höchstens {kb} kB.",
        "submit.margins": "Ränder (margins.csv)",
        "submit.margins.hint": "Empfohlen. Spalten id und score: die Ausgabe vor der Schwelle. Höchstens {kb} kB.",
        "submit.send": "Abgeben",
        "submit.rules": "Regeln",
        "rule.name": "Unter demselben Teamnamen zählen alle deine Abgaben zusammen. Es gibt kein Passwort dazu: "
        "Wer deinen Teamnamen kennt, kann unter ihm abgeben.",
        "rule.quota": "Höchstens {team} Abgaben pro Tag und Teamname, {all} pro Tag für den ganzen Wettbewerb. "
        "Eine abgelehnte Datei zählt mit, außer der Grund liegt bei uns. Der Tag ist der Berliner Tag.",
        "rule.keep": "Je Teamname behalten wir höchstens {n} Abgaben: die {best} bestplatzierten und die zuletzt "
        "eingereichte.",
        "rule.limit": "Der Wettbewerb speichert höchstens {n} Abgaben und {mb} MB. Ist der Platz voll, nimmt er "
        "vorübergehend nichts mehr an und sagt das; das liegt dann nicht an deiner Datei.",
        "rule.delay": "Abgaben werden in Durchläufen ausgewertet. Bis dahin ist deine Datei angekommen, steht "
        "aber noch nicht auf der Bestenliste.",
        "rule.public": "Öffentlich werden der Teamname, die Kennzahlen und der Zeitpunkt, nicht deine "
        "Vorhersagen und nicht dein Code.",
        "rule.later": "Die Abgaben liegen in einem privaten Depot bei GitHub. Wir behalten uns vor, es später "
        "zu veröffentlichen; dann wären Code und Vorhersagen aller Abgaben lesbar, auch älterer.",
        "rule.winner": "Beim Gewinner prüfen wir von Hand, ob aus dem eingereichten Code die eingereichte Datei "
        "herauskommt. Gib deshalb deinen Code mit ab.",
        "result.title": "{title} · Abgabe",
        "result.description": "Antwort auf eine Abgabe für „{title}“.",
        "result.accepted.heading": "Angekommen",
        "result.accepted": "Die Abgabe für „{team}“ ist angekommen ({time}). Auf der Bestenliste erscheint sie "
        "nach der nächsten Auswertung.",
        "result.left": "Heute bleiben diesem Teamnamen noch {n} Abgabe(n).",
        "result.rejected.heading": "Nicht angenommen",
        "result.rejected": "Die Abgabe wurde nicht gespeichert:",
        "result.counted": "Sie zählt gegen die {n} Abgaben pro Tag dieses Teamnamens.",
        "result.back": "Zurück zum Formular",
        "result.board": "Zur Bestenliste",
        "sub.request": "Die Anfrage war kein ausgefülltes Abgabeformular.",
        "sub.toolarge": "Die Abgabe ist insgesamt größer als {kb} kB.",
        "sub.team.empty": "Der Teamname fehlt.",
        "sub.team.long": "Der Teamname hat mehr als {n} Zeichen.",
        "sub.team.chars": "Der Teamname enthält Zeichen, die nicht erlaubt sind. Erlaubt sind Buchstaben, Ziffern, "
        "Leerzeichen, - und _.",
        "sub.csv.missing": "Die Datei submission.csv fehlt.",
        "sub.big": "{name} ist größer als {kb} kB.",
        "sub.code.count": "Mehr als {n} Code-Dateien.",
        "sub.code.big": "Der Code ist zusammen größer als {kb} kB.",
        "sub.code.name": "Dateiname nicht erlaubt: {name}. Erlaubt sind Buchstaben, Ziffern, Punkt, - und _, "
        "ohne Unterordner.",
        "sub.code.type": "{name}: Archive und Gewichte nehmen wir nicht an.",
        "sub.code.binary": "{name} ist keine Textdatei.",
        "sub.code.twice": "{name} kommt zweimal vor.",
        "sub.quota.team": "Unter diesem Teamnamen sind heute schon {n} Abgaben eingegangen. Morgen geht es weiter.",
        "sub.quota.day": "Der Wettbewerb hat heute schon {n} Abgaben angenommen. Morgen geht es weiter.",
        "sub.full": "Nicht genug Speicherplatz für weitere Abgaben. Das liegt nicht an deiner Datei; "
        "melde dich bitte, dann räumen wir auf.",
    },
    "en": {
        "banner": "Preview: this site is not final and may change at any time.",
        "lang.label": "Language",
        "nav.imprint": "Legal notice (in German)",
        "nav.privacy": "Privacy (in German)",
        "only.de": "in German only",
        "only.en": "in English only",
        "home.title": "Competitions",
        "home.description": "Machine-learning competitions for the course {course}.",
        "board.title": "{title} · Leaderboard",
        "board.description": "Leaderboard for the {title} classification challenge ({course}).",
        "board.heading": "Leaderboard",
        "board.empty": "No valid submissions yet — be the first!",
        "col.name": "Participant",
        "col.accuracy": "Accuracy",
        "col.f1": "Macro F1",
        "col.submitted": "Submitted",
        "col.problem": "Problem",
        "rejected.heading": "Rejected submissions",
        "last": "Last submission: {time}.",
        "none": "No submissions yet.",
        "time": "%Y-%m-%d %H:%M UTC",
        "decimal": ".",
        "err.parse": "could not parse CSV ({detail})",
        "err.columns": "missing column(s): {columns}",
        "err.duplicate": "{n} duplicate id(s)",
        "err.missing": "{n} test id(s) missing",
        "err.unknown": "{n} unknown id(s)",
        "err.label": "{n} invalid/empty label(s)",
        "check.title": "{title} · Check your submission",
        "check.description": "Checks a submission file for {title} in your browser, without uploading it.",
        "check.heading": "Check your submission",
        "check.crumb": "check",
        "check.intro": "Pick your CSV file. It is checked in your browser and not uploaded.",
        "check.pick": "Choose CSV file",
        "check.same": "This is the same checker as on the command line; its messages are English.",
        "check.noscript": "This page needs JavaScript. Without it, use the checker on the command line:",
        "check.cli": "Or on the command line (Node.js ≥ 16, no installation):",
        "check.ok": "Looks valid.",
        "check.bad": "Not valid: {n} error(s).",
        "check.file": "Checked: {name}",
        "check.reading": "Reading …",
        "check.nosample": "The list of test ids could not be loaded; only the row count was checked.",
        "check.unreadable": "The file could not be read.",
        "submit.title": "{title} · Submit",
        "submit.description": "Submit to {title}: team name, predictions and code.",
        "submit.heading": "Submit",
        "submit.crumb": "submit",
        "submit.intro": "Hand in your team name, predictions and code here. A submission appears on the "
        "leaderboard once it has been evaluated.",
        "submit.team": "Team name",
        "submit.team.hint": "Shown publicly on the leaderboard; a pseudonym is fine. Letters, digits, spaces, "
        "- and _, at most {n} characters.",
        "submit.csv": "Predictions (submission.csv)",
        "submit.csv.hint": "Required. Columns id and label, at most {kb} kB.",
        "submit.code": "Code",
        "submit.code.hint": "Your inference code: at most {files} text files, {kb} kB together. No subfolders, "
        "no archives, no weights.",
        "submit.env": "UMGEBUNG.md",
        "submit.env.hint": "Versions, seed, start command and the hardware you trained on. At most {kb} kB.",
        "submit.margins": "Margins (margins.csv)",
        "submit.margins.hint": "Recommended. Columns id and score: the output before the threshold. At most {kb} kB.",
        "submit.send": "Submit",
        "submit.rules": "Rules",
        "rule.name": "All submissions under one team name count together. There is no password: "
        "whoever knows your team name can submit under it.",
        "rule.quota": "At most {team} submissions per day and team name, {all} per day for the whole competition. "
        "A rejected file counts, unless the reason is on our side. The day is the day in Berlin.",
        "rule.keep": "We keep at most {n} submissions per team name: the {best} best ranked and the one "
        "submitted last.",
        "rule.limit": "The competition stores at most {n} submissions and {mb} MB. When it is full it accepts "
        "nothing for the time being and says so; that is then not about your file.",
        "rule.delay": "Submissions are evaluated in rounds. Until then your file has arrived but is not "
        "on the leaderboard yet.",
        "rule.public": "What becomes public: the team name, the scores and the time. Not your "
        "predictions and not your code.",
        "rule.later": "Submissions are kept in a private repository at GitHub. We reserve the right to publish "
        "it later; code and predictions of all submissions would then be readable, older ones included.",
        "rule.winner": "For the winner we check by hand that the submitted code produces the submitted file. "
        "So hand in your code as well.",
        "result.title": "{title} · Submission",
        "result.description": "Answer to a submission for {title}.",
        "result.accepted.heading": "Received",
        "result.accepted": "The submission for “{team}” has arrived ({time}). It appears on the leaderboard "
        "after the next evaluation.",
        "result.left": "This team name has {n} submission(s) left today.",
        "result.rejected.heading": "Not accepted",
        "result.rejected": "The submission was not stored:",
        "result.counted": "It counts towards this team name's {n} submissions per day.",
        "result.back": "Back to the form",
        "result.board": "To the leaderboard",
        "sub.request": "The request was not a filled-in submission form.",
        "sub.toolarge": "The submission is larger than {kb} kB in total.",
        "sub.team.empty": "The team name is missing.",
        "sub.team.long": "The team name has more than {n} characters.",
        "sub.team.chars": "The team name contains characters that are not allowed. Allowed are letters, digits, "
        "spaces, - and _.",
        "sub.csv.missing": "The file submission.csv is missing.",
        "sub.big": "{name} is larger than {kb} kB.",
        "sub.code.count": "More than {n} code files.",
        "sub.code.big": "The code is larger than {kb} kB together.",
        "sub.code.name": "File name not allowed: {name}. Allowed are letters, digits, dot, - and _, "
        "without subfolders.",
        "sub.code.type": "{name}: we do not accept archives or weights.",
        "sub.code.binary": "{name} is not a text file.",
        "sub.code.twice": "{name} appears twice.",
        "sub.quota.team": "This team name has already made {n} submissions today. Try again tomorrow.",
        "sub.quota.day": "The competition has already accepted {n} submissions today. Try again tomorrow.",
        "sub.full": "Not enough space for further submissions. This is not about your file; "
        "please get in touch and we will make room.",
    },
}


def t(lang: str, key: str, **params: object) -> str:
    return STRINGS[lang][key].format(**params)


@dataclass(frozen=True)
class Problem:
    """Why something was refused: a key of STRINGS plus its numbers, so each page can say it in
    its own language."""

    key: str
    params: dict = field(default_factory=dict)

    def text(self, lang: str) -> str:
        return t(lang, self.key, **self.params)


def fmt_number(lang: str, value: float, digits: int = 4) -> str:
    return f"{value:.{digits}f}".replace(".", STRINGS[lang]["decimal"])


def home_path(lang: str) -> str:
    """The landing page in *lang*."""
    return "/" if lang == SITE_LANGS[0] else f"/{lang}/"


def competition_paths(slug: str, languages: tuple[str, ...]) -> dict[str, str]:
    """language -> path of the competition page; the first language owns the bare path."""
    return {lang: f"/{slug}/" if i == 0 else f"/{slug}/{lang}/" for i, lang in enumerate(languages)}


def check_paths(slug: str, languages: tuple[str, ...]) -> dict[str, str]:
    """language -> path of the competition's check page, one level under the competition page."""
    return {lang: f"{path}check/" for lang, path in competition_paths(slug, languages).items()}


def submit_paths(slug: str, languages: tuple[str, ...]) -> dict[str, str]:
    """language -> path of the competition's submit page, one level under the competition page."""
    return {lang: f"{path}submit/" for lang, path in competition_paths(slug, languages).items()}


def api_path(slug: str) -> str:
    """Where the submit form posts to. The service answers there; everything else is static."""
    return f"/api/{slug}/submit"


def in_language(text: str, text_lang: str, page_lang: str) -> str:
    """Escaped *text*, marked with its own language where the page around it speaks another."""
    return esc(text) if text_lang == page_lang else f'<span lang="{text_lang}">{esc(text)}</span>'


@dataclass(frozen=True)
class Site:
    origin: str
    kontakt: str
    anschrift: tuple[str, ...]
    staging: bool
    # Whether the submit form is built. Off unless site.env says SUBMIT=1: a form that posts to
    # a service that is not there must not ship by accident (DEVELOPMENT_PLAN.md §19.7).
    submit: bool = False

    @property
    def host(self) -> str:
        return self.origin.split("://", 1)[-1].strip("/")


def esc(x: object) -> str:
    return html.escape(str(x), quote=True)


def read_env(path: Path) -> dict[str, str]:
    """KEY=VALUE lines; `#` starts a comment line. Values are taken literally (no shell quoting)."""
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def load_site(path: Path = SITE_ENV) -> Site:
    env = read_env(path)
    for key in ("SITE_ORIGIN", "SITE_KONTAKT", "SITE_ANSCHRIFT"):
        if not env.get(key):
            raise SystemExit(f"{path}: {key} is missing")
    # Fail safe: only an explicit STAGING=0 builds the public version. A missing or mistyped
    # value stays a preview (noindex, banner, robots.txt blocks everything).
    staging = env.get("STAGING", "1") != "0"
    if not staging and not env.get("RECHTSTEXTE_FREIGEGEBEN"):
        raise SystemExit(
            f"{path}: STAGING=0 needs RECHTSTEXTE_FREIGEGEBEN=<date>.\n"
            "  texte/impressum.html and texte/datenschutz.html are drafts until the owner has released them."
        )
    return Site(
        origin=env["SITE_ORIGIN"].rstrip("/"),
        kontakt=env["SITE_KONTAKT"],
        anschrift=tuple(part.strip() for part in env["SITE_ANSCHRIFT"].split("|")),
        staging=staging,
        submit=env.get("SUBMIT", "0") == "1",
    )


def head_links(site: Site, path: str, alternates: dict[str, str]) -> str:
    """Canonical for every page; hreflang for a page that exists in more than one language.

    Open Graph and hreflang know no relative form, so these are the only absolute URLs on the
    site. tools/build.py re-reads them from the built pages.
    """
    links = [f'<link rel="canonical" href="{esc(site.origin + path)}">']
    if len(alternates) > 1:
        links += [
            f'<link rel="alternate" hreflang="{code}" href="{esc(site.origin + alternates[code])}">'
            for code in LANG_NAMES
            if code in alternates
        ]
        fallback = alternates.get(X_DEFAULT, next(iter(alternates.values())))
        links.append(f'<link rel="alternate" hreflang="x-default" href="{esc(site.origin + fallback)}">')
    return "\n".join(links)


def switcher(lang: str, alternates: dict[str, str]) -> str:
    """A way out, not a headline: small, at the end of the top row, and absent on a one-language page."""
    if len(alternates) < 2:
        return ""
    items = [
        f'<span aria-current="page">{LANG_NAMES[code]}</span>'
        if code == lang
        else f'<a href="{alternates[code]}" hreflang="{code}" lang="{code}">{LANG_NAMES[code]}</a>'
        for code in LANG_NAMES
        if code in alternates
    ]
    return f'<nav class="lang" aria-label="{esc(t(lang, "lang.label"))}">{" · ".join(items)}</nav>\n'


# The mark as the browser's own picture of the site. tools/build.py ships exactly these three.
ICON_LINKS = (
    '<link rel="icon" href="/favicon.ico" sizes="32x32">\n'
    '<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">\n'
    '<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">'
)


def mark() -> str:
    """The mark as part of the page, in front of a heading. Drawn inline from the generator's own
    geometry and coloured by the stylesheet (.mark), so it follows the colour scheme and the page
    still loads nothing but its stylesheet. It says nothing a reader needs: hidden from them."""
    left, top, width, height = brand.mark_box()
    return (
        f'<svg class="mark" viewBox="{left} {top} {width} {height}" width="{width}" height="{height}" '
        'aria-hidden="true" focusable="false">'
        f'<path class="triangle" d="{brand.path(brand.TRIANGLE)}"/>'
        f'<path class="podium" d="{brand.path(brand.podium_outline())}"/></svg>'
    )


def page(
    site: Site,
    *,
    lang: str,
    path: str,
    title: str,
    description: str,
    body: str,
    alternates: dict[str, str] | None = None,
    footer: str = "",
    scripts: tuple[str, ...] = (),
) -> str:
    """Wrap *body* (trusted HTML) into the full page at *path*.

    *alternates* maps language -> path for every language this page exists in, itself included.

    No inline style and no inline script: the CSP forbids both, and tests/test_build.py checks
    every built page for it. *scripts* names own files to load with defer, and only the check
    page uses it (DEVELOPMENT_PLAN.md §18.2) -- hence the two CSP matchers in the compete role:
    the narrow line for every script-free page, a second one for this one.
    """
    for src in scripts:
        if not src.startswith("/") or src.startswith("//"):
            raise ValueError(f"page(): script must be an own absolute path, got {src!r}")
    alternates = alternates or {lang: path}
    robots = f"\n{ROBOTS_META}" if site.staging else ""
    banner = f"\n<div {BANNER_CLASS}>{esc(t(lang, 'banner'))}</div>" if site.staging else ""
    note = f"<p>{footer}</p>\n" if footer else ""
    legal = "" if lang == LEGAL_LANG else f' hreflang="{LEGAL_LANG}"'
    script_tags = "".join(f'\n<script src="{esc(src)}" defer></script>' for src in scripts)
    nav = " · ".join(
        [
            f'<a href="{home_path(lang)}">{esc(site.host)}</a>',
            f'<a href="/impressum/"{legal}>{esc(t(lang, "nav.imprint"))}</a>',
            f'<a href="/datenschutz/"{legal}>{esc(t(lang, "nav.privacy"))}</a>',
        ]
    )
    return f"""<!doctype html>
<html lang="{esc(lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">{robots}
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
{head_links(site, path, alternates)}
<link rel="stylesheet" href="/assets/style.css">
{ICON_LINKS}{script_tags}
</head>
<body>{banner}
<main>
{switcher(lang, alternates)}{body}
<footer>
{note}<nav>{nav}</nav>
</footer>
</main>
</body>
</html>
"""


# The one command the pages print verbatim, in every language (tests/test_i18n.py pins it).
CLI_EXAMPLE = "node validate.js deinname.csv --sample sample_submission.csv"


def check_page(
    site: Site,
    *,
    competition: dict,
    lang: str,
    n_test: int,
    sample_url: str,
) -> str:
    """The check page of one competition, in one language.

    It validates in the browser with the very code the command line uses (web/check.js calls
    tools/validate.js), so there is no second definition of "valid" (DEVELOPMENT_PLAN.md §18.1).
    Every word it shows at runtime is handed to the script as a data-* attribute from STRINGS:
    the catalogue stays the only place with visible text, and check.js carries none.
    """
    slug = competition["slug"]
    title = competition["title"][lang]
    comp = competition_paths(slug, competition["languages"])[lang]
    paths = check_paths(slug, competition["languages"])

    data = {
        "sample": sample_url,
        "rows": str(n_test),
        "ok": t(lang, "check.ok"),
        "bad": t(lang, "check.bad", n="{n}"),
        "file": t(lang, "check.file", name="{name}"),
        "reading": t(lang, "check.reading"),
        "nosample": t(lang, "check.nosample"),
        "unreadable": t(lang, "check.unreadable"),
    }
    attrs = " ".join(f'data-{key}="{esc(value)}"' for key, value in data.items())

    crumb = esc(t(lang, "check.crumb"))
    body = f"""<header>
<p><a href="{home_path(lang)}">{esc(site.host)}</a> / <a href="{comp}">{esc(slug)}</a> / {crumb}</p>
<h1>{esc(t(lang, "check.heading"))}</h1>
<p>{esc(t(lang, "check.intro"))}</p>
</header>

<div id="check" {attrs}>
<p><label for="csv">{esc(t(lang, "check.pick"))}</label>
<input id="csv" type="file" accept=".csv,text/csv"></p>
<div id="result" role="status" aria-live="polite"></div>
</div>

<noscript><p>{esc(t(lang, "check.noscript"))}</p></noscript>

<p>{esc(t(lang, "check.same"))}</p>
<p>{esc(t(lang, "check.cli"))}</p>
<pre>{esc(CLI_EXAMPLE)}</pre>"""

    return page(
        site,
        lang=lang,
        path=paths[lang],
        alternates=paths,
        title=t(lang, "check.title", title=title),
        description=t(lang, "check.description", title=title),
        body=body,
        scripts=("/tools/validate.js", "/assets/check.js"),
    )


def submit_page(site: Site, *, competition: dict, lang: str) -> str:
    """The submit page of one competition, in one language: a plain form, no script.

    It posts to the service (api_path); the page itself is static. The numbers in the hints and
    rules are those the service enforces (tools/rules.py), and the field names are the ones
    service/app.py reads.
    """
    slug = competition["slug"]
    title = competition["title"][lang]
    comp = competition_paths(slug, competition["languages"])[lang]
    paths = submit_paths(slug, competition["languages"])

    def field_row(name: str, key: str, attrs: str, **params: object) -> str:
        return (
            f'<p><label for="{name}">{esc(t(lang, key))}</label>\n'
            f'<input id="{name}" name="{name}" {attrs}>\n'
            f'<span class="hint">{esc(t(lang, key + ".hint", **params))}</span></p>'
        )

    text_attrs = f'type="text" required maxlength="{rules.TEAM_MAX_LEN}" autocomplete="off"'
    csv_attrs = 'type="file" accept=".csv,text/csv"'
    rows = [
        ("team", "submit.team", text_attrs, {"n": rules.TEAM_MAX_LEN}),
        ("submission", "submit.csv", csv_attrs + " required", {"kb": rules.kb(rules.CSV_MAX)}),
        (
            "code",
            "submit.code",
            'type="file" multiple',
            {"files": rules.CODE_FILES_MAX, "kb": rules.kb(rules.CODE_MAX)},
        ),
        (
            "environment",
            "submit.env",
            'type="file" accept=".md,text/markdown,text/plain"',
            {"kb": rules.kb(rules.ENVIRONMENT_MAX)},
        ),
        ("margins", "submit.margins", csv_attrs, {"kb": rules.kb(rules.MARGINS_MAX)}),
    ]
    fields = "\n".join(field_row(name, key, attrs, **params) for name, key, attrs, params in rows)
    rule_params = {
        "rule.name": {},
        "rule.quota": {"team": rules.TEAM_PER_DAY, "all": rules.ALL_PER_DAY},
        "rule.keep": {"n": rules.KEEP_PER_TEAM, "best": rules.KEEP_BEST},
        "rule.limit": {"n": rules.STORED_MAX, "mb": rules.mb(rules.BYTES_MAX)},
        "rule.delay": {},
        "rule.public": {},
        "rule.later": {},
        "rule.winner": {},
    }
    rule_items = "\n".join(f"<li>{esc(t(lang, key, **params))}</li>" for key, params in rule_params.items())

    crumb = esc(t(lang, "submit.crumb"))
    body = f"""<header>
<p><a href="{home_path(lang)}">{esc(site.host)}</a> / <a href="{comp}">{esc(slug)}</a> / {crumb}</p>
<h1>{esc(t(lang, "submit.heading"))}</h1>
<p>{esc(t(lang, "submit.intro"))}</p>
</header>

<form class="submit" method="post" enctype="multipart/form-data" action="{api_path(slug)}">
<input type="hidden" name="lang" value="{esc(lang)}">
{fields}
<p><button type="submit">{esc(t(lang, "submit.send"))}</button></p>
</form>

<h2>{esc(t(lang, "submit.rules"))}</h2>
<ul>
{rule_items}
</ul>"""

    return page(
        site,
        lang=lang,
        path=paths[lang],
        alternates=paths,
        title=t(lang, "submit.title", title=title),
        description=t(lang, "submit.description", title=title),
        body=body,
    )


def result_page(
    site: Site,
    *,
    competition: dict,
    lang: str,
    accepted: bool,
    lines: list[str],
    problems: list[Problem] = (),
) -> str:
    """What the service answers to a submission. *lines* are finished sentences from STRINGS.

    The page is not part of dist/ and has no address of its own; it names the submit page as
    canonical, so a copy of the answer in somebody's history leads back to the form.
    """
    slug = competition["slug"]
    title = competition["title"][lang]
    comp = competition_paths(slug, competition["languages"])[lang]
    back = submit_paths(slug, competition["languages"])[lang]
    heading = t(lang, "result.accepted.heading" if accepted else "result.rejected.heading")
    listed = ""
    if problems:
        items = "\n".join(f"<li>{esc(p.text(lang))}</li>" for p in problems)
        listed = f'<ul class="msgs errors">\n{items}\n</ul>\n'
    # The first sentence introduces the list; what follows comes after it.
    first, rest = (f"<p>{esc(line)}</p>" for line in lines[:1]), (f"<p>{esc(line)}</p>" for line in lines[1:])
    crumb = esc(t(lang, "submit.crumb"))
    body = f"""<header>
<p><a href="{home_path(lang)}">{esc(site.host)}</a> / <a href="{comp}">{esc(slug)}</a> / {crumb}</p>
<h1>{esc(heading)}</h1>
</header>

<div class="answer {"ok" if accepted else "bad"}">
{"".join(first)}
{listed}{"".join(rest)}
</div>

<p><a href="{back}">{esc(t(lang, "result.back"))}</a> · <a href="{comp}">{esc(t(lang, "result.board"))}</a></p>"""

    return page(
        site,
        lang=lang,
        path=back,
        title=t(lang, "result.title", title=title),
        description=t(lang, "result.description", title=title),
        body=body,
    )
