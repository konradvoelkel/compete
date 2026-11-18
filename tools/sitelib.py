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
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, TypedDict

import brand
import pyodide_files
import rules

if TYPE_CHECKING:
    # Only for the type checker: tools/contract.py imports Problem from here.
    from contract import Contract


class Competition(TypedDict):
    """What a competition says about itself: COMPETITION in its evaluate.py. The keys are
    declared here, so that the type checker knows them wherever a page is rendered from one."""

    slug: str
    # The first language sits at /<slug>/, every further one at /<slug>/<lang>/.
    languages: tuple[str, ...]
    title: dict[str, str]
    summary: dict[str, str]
    course: str
    course_lang: str
    # The public pictures as a path below the competition's directory, or None while there are none.
    training: str | None
    # What a submission file is: how many test cases, and what is predicted (tools/contract.py).
    contract: Contract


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
        "nav.terms": "Nutzungsbedingungen",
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
        # What is wrong with a file, by the keys of tools/contract.py. tools/validate.js says the
        # same things under the same keys, in English and with hints.
        "err.empty": "die Datei ist leer",
        "err.bom": "die Datei beginnt mit einer Byte-Order-Mark (als UTF-8 ohne BOM speichern)",
        "err.encoding": "die Datei ist kein UTF-8",
        "err.header": "die erste Zeile ist nicht genau {header}",
        "err.rows": "{found} Zeilen nach der Kopfzeile statt genau {rows}",
        "err.line": "{n} Zeile(n) nicht von der Form Index,Vorhersage (zuerst Zeile {line})",
        "err.class": "{n} Zeile(n) mit einer Klasse, die keine ganze Zahl von 0 bis {max} ist (zuerst Zeile {line})",
        "err.target": "{n} Zeile(n) mit einem Wert, der keine endliche Dezimalzahl ist (zuerst Zeile {line})",
        "err.index": "{n} Zeile(n) mit einem Index außerhalb von 0 bis {max} (zuerst Zeile {line})",
        "err.duplicate": "{n} Zeile(n) wiederholen einen Index (zuerst Zeile {line})",
        "err.missing": "{n} Indizes fehlen (der kleinste: {index})",
        # The contract of a submission file in words, filled from a Contract (format_section()).
        "format.heading": "Format der Abgabe",
        "format.intro": "Eine Textdatei in UTF-8 mit genau {lines} Zeilen: der Kopfzeile und einer Zeile für "
        "jeden der {rows} Testfälle.",
        "format.rule.header": "Die erste Zeile ist genau {header}.",
        "format.rule.line": "Jede weitere Zeile ist ein Index, ein Komma und die Vorhersage, sonst nichts: keine "
        "Leerzeichen, keine Anführungszeichen, keine weitere Spalte, keine Leerzeile.",
        "format.rule.index": "{index} ist die Nummer des Testfalls, eine ganze Zahl von {first} bis {last}. Jede "
        "kommt genau einmal vor; die Reihenfolge ist frei.",
        "format.rule.binary": "{column} ist die vorhergesagte Klasse: {first} oder {top}.",
        "format.rule.class": "{column} ist die vorhergesagte Klasse, eine ganze Zahl von {first} bis {top}.",
        "format.rule.target": "{column} ist der vorhergesagte Wert, eine Dezimalzahl, die als float32 endlich ist, "
        "etwa {a}, {b} oder {c}.",
        "format.rule.whole": "Eine ganze Zahl besteht nur aus Ziffern: kein Vorzeichen, keine führende Null, kein "
        "Dezimalpunkt. Also {good} und nicht {padded} oder {float}.",
        "format.rule.ends": "Zeilen enden mit LF oder CRLF. Die Datei beginnt nicht mit einer Byte-Order-Mark.",
        "format.strict": "Eine Datei, die davon abweicht, wird abgelehnt. Nichts wird stillschweigend berichtigt.",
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
        "check.unreadable": "Die Datei konnte nicht gelesen werden.",
        "submit.title": "{title} · Abgeben",
        "submit.description": "Abgabe für „{title}“: Teamname, Vorhersagen und Code.",
        "submit.heading": "Abgeben",
        "submit.crumb": "abgeben",
        "submit.intro": "Wähle deine Vorhersagen und gib einen Teamnamen an. Auf der Bestenliste erscheint "
        "die Abgabe, sobald sie ausgewertet ist.",
        "submit.team": "Teamname",
        "submit.team.hint": "Steht öffentlich auf der Bestenliste. Nimm ein Pseudonym, nicht deinen Namen. "
        "Buchstaben, Ziffern, Leerzeichen, - und _, höchstens {n} Zeichen.",
        "submit.terms": "Ich akzeptiere die Nutzungsbedingungen: Ich lade keine personenbezogenen Daten hoch, "
        "und hochgeladenen Code gebe ich gemeinfrei.",
        "submit.terms.read": "Nutzungsbedingungen lesen",
        "submit.csv": "Vorhersagen (submission.csv)",
        "submit.csv.hint": "Kopfzeile {header}, dann eine Zeile je Testfall; höchstens {kb} kB. Die Datei wird "
        "hier im Browser geprüft, sobald du sie gewählt hast; hochgeladen wird sie erst mit „Abgeben“.",
        "submit.noscript": "Ohne JavaScript wird die Datei erst nach dem Abschicken geprüft.",
        "submit.badnote": "Du kannst trotzdem abgeben. Eine abgelehnte Datei zählt aber gegen deine Abgaben pro Tag.",
        "submit.checkonly": "Nur prüfen, ohne abzugeben",
        "submit.optional": "Optional: Code, Umgebung, Modell-Ausgaben",
        "submit.code": "Code",
        "submit.code.hint": "Dein Inferenzcode: höchstens {files} Textdateien, zusammen {kb} kB. Keine Unterordner, "
        "keine Archive, keine Gewichte.",
        "submit.env": "UMGEBUNG.md",
        "submit.env.hint": "Fassungen, Seed, Startbefehl und die Hardware, auf der du trainiert hast. "
        "Höchstens {kb} kB.",
        "submit.margins": "Modell-Ausgaben (margins.csv)",
        "submit.margins.hint": "Je Testbild die Zahl, die dein Modell vor der Entscheidung ausgibt, zum Beispiel die "
        "Sigmoid-Ausgabe: Spalten index und score. Daran sieht man bei der Gewinnerprüfung, wie knapp eine "
        "Entscheidung war. Höchstens {kb} kB.",
        "submit.send": "Abgeben",
        "run.go": "Vorhersagen hier aus dem Code erzeugen",
        "run.hint": "Führt deinen Code in diesem Browser aus, mit Pyodide {pyodide} (Python {python}, dazu "
        "{packages}); {data} liegt daneben. Gestartet wird {entry} oder, wenn du nur eine wählst, deine eine "
        "Python-Datei. Schreibt das Programm {csv}, wird die Datei oben eingesetzt und geprüft. Hochgeladen "
        "wird dabei nichts. torch und tensorflow gibt es dort nicht. Beim ersten Mal lädt der Browser etwa "
        "{mb} MB.",
        "run.nocode": "Wähle zuerst unter „Code“ deine Python-Dateien.",
        "run.noentry": "Welche Datei ist das Programm? Nenne sie {entry} oder wähle nur eine Python-Datei.",
        "run.loading": "Pyodide wird geladen, beim ersten Mal etwa {mb} MB …",
        "run.running": "{entry} läuft …",
        "run.done": "Fertig nach {seconds} s: {name} ist oben eingesetzt.",
        "run.failed": "Das Programm ist mit einem Fehler abgebrochen.",
        "run.exit": "Das Programm hat sich mit dem Status {status} beendet.",
        "run.timeout": "Nach {seconds} Sekunden abgebrochen. Länger läuft hier kein Programm.",
        "run.toolarge": "{name} ist zu groß und wurde nicht übernommen.",
        "run.nocsv": "Das Programm ist durchgelaufen, hat aber keine Datei {name} geschrieben.",
        "run.broken": "Pyodide konnte nicht gestartet werden.",
        "run.unreadable": "Die gewählten Dateien ließen sich nicht lesen.",
        "run.env": "Die Vorhersagen sind im Browser entstanden, auf der Abgabeseite, aus dem eingereichten Code.",
        "option.data": "Daten",
        "option.data.training": "Bilder für Training und Test ({name})",
        "option.data.sample": "Beispielabgabe (sample_submission.csv)",
        "option.data.pending": "Trainingsdaten und Testbilder gibt es hier noch nicht.",
        "option.submit": "Abgeben",
        "option.submit.text": "Vorhersagen als CSV und ein Teamname. Die Datei wird vor dem Abschicken im "
        "Browser geprüft.",
        "option.submit.go": "Zur Abgabe",
        "option.submit.closed": "Die Abgabe ist noch nicht freigeschaltet.",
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
        "rule.public": "Öffentlich werden der Teamname, die Kennzahlen und der Zeitpunkt, nicht deine Vorhersagen.",
        "rule.private": "Die Abgaben liegen in einem privaten Depot bei GitHub. Das Depot wird nicht veröffentlicht.",
        "rule.code": "Hochgeladenen Code gibst du gemeinfrei. Den Code der Gewinnerlösung können wir "
        "veröffentlichen, etwa am Ende eines Semesters; einen Anspruch darauf gibt es nicht.",
        "rule.nopersonal": "Lade keine personenbezogenen Daten hoch, auch nicht in Kommentaren oder Dateinamen.",
        "rule.nowarranty": "Der Wettbewerb ist ohne Gewähr und ohne Preise. Wir können Teamnamen ändern und "
        "Abgaben löschen, etwa bei Anhaltspunkten für Missbrauch.",
        "rule.winner": "Beim Gewinner prüfen wir von Hand, ob aus dem eingereichten Code die eingereichte Datei "
        "herauskommt. Gib deshalb deinen Code mit ab, auch wenn er hier unter „Optional“ steht.",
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
        "sub.terms": "Die Nutzungsbedingungen in der Fassung vom {version} müssen akzeptiert sein. Setz das "
        "Häkchen; lade die Abgabeseite vorher neu, falls sie schon länger offen ist.",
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
        "nav.terms": "Terms (in German)",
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
        "err.empty": "the file is empty",
        "err.bom": "the file starts with a byte order mark (save it as UTF-8 without BOM)",
        "err.encoding": "the file is not UTF-8",
        "err.header": "the first line is not exactly {header}",
        "err.rows": "{found} lines after the header instead of exactly {rows}",
        "err.line": "{n} line(s) not of the form index,prediction (first: line {line})",
        "err.class": "{n} line(s) with a class that is not a whole number from 0 to {max} (first: line {line})",
        "err.target": "{n} line(s) with a value that is not a finite decimal number (first: line {line})",
        "err.index": "{n} line(s) with an index outside 0 to {max} (first: line {line})",
        "err.duplicate": "{n} line(s) repeat an index (first: line {line})",
        "err.missing": "{n} indices missing (the smallest: {index})",
        "format.heading": "Format of a submission",
        "format.intro": "A text file in UTF-8 of exactly {lines} lines: the header and one line for each of the "
        "{rows} test cases.",
        "format.rule.header": "The first line is exactly {header}.",
        "format.rule.line": "Every further line is an index, a comma and the prediction, nothing else: no spaces, "
        "no quotes, no further column, no blank line.",
        "format.rule.index": "{index} is the number of the test case, a whole number from {first} to {last}. Each "
        "appears exactly once; the order is free.",
        "format.rule.binary": "{column} is the predicted class: {first} or {top}.",
        "format.rule.class": "{column} is the predicted class, a whole number from {first} to {top}.",
        "format.rule.target": "{column} is the predicted value, a decimal number that is finite as a float32, such "
        "as {a}, {b} or {c}.",
        "format.rule.whole": "A whole number is digits only: no sign, no leading zero, no decimal point. So {good} "
        "and not {padded} or {float}.",
        "format.rule.ends": "Lines end with LF or CRLF. The file does not start with a byte order mark.",
        "format.strict": "A file that deviates is rejected. Nothing is corrected silently.",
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
        "check.unreadable": "The file could not be read.",
        "submit.title": "{title} · Submit",
        "submit.description": "Submit to {title}: team name, predictions and code.",
        "submit.heading": "Submit",
        "submit.crumb": "submit",
        "submit.intro": "Pick your predictions and give a team name. A submission appears on the "
        "leaderboard once it has been evaluated.",
        "submit.team": "Team name",
        "submit.team.hint": "Shown publicly on the leaderboard. Take a pseudonym, not your name. "
        "Letters, digits, spaces, - and _, at most {n} characters.",
        "submit.terms": "I accept the terms of use: I upload no personal data, "
        "and I release the code I upload into the public domain.",
        "submit.terms.read": "Read the terms of use (in German)",
        "submit.csv": "Predictions (submission.csv)",
        "submit.csv.hint": "Header {header}, then one line per test case; at most {kb} kB. The file is checked "
        "here in your browser as soon as you have picked it; it is uploaded only with “Submit”.",
        "submit.noscript": "Without JavaScript the file is checked only after you have sent it.",
        "submit.badnote": "You can submit anyway. A rejected file counts towards your submissions per day, though.",
        "submit.checkonly": "Check only, without submitting",
        "submit.optional": "Optional: code, environment, model outputs",
        "submit.code": "Code",
        "submit.code.hint": "Your inference code: at most {files} text files, {kb} kB together. No subfolders, "
        "no archives, no weights.",
        "submit.env": "UMGEBUNG.md",
        "submit.env.hint": "Versions, seed, start command and the hardware you trained on. At most {kb} kB.",
        "submit.margins": "Model outputs (margins.csv)",
        "submit.margins.hint": "Per test image the number your model puts out before deciding, for example the "
        "sigmoid output: columns index and score. It shows in the winner check how close a decision was. "
        "At most {kb} kB.",
        "submit.send": "Submit",
        "run.go": "Make the predictions here, from the code",
        "run.hint": "Runs your code in this browser, with Pyodide {pyodide} (Python {python}, plus {packages}); "
        "{data} lies next to it. What is started is {entry} or, if you choose only one, your one Python file. "
        "If the program writes {csv}, the file is put in above and checked. Nothing is uploaded in the "
        "process. There is no torch and no tensorflow there. The first time, the browser loads about {mb} MB.",
        "run.nocode": "First choose your Python files under “Code”.",
        "run.noentry": "Which file is the program? Name it {entry} or choose only one Python file.",
        "run.loading": "Loading Pyodide, about {mb} MB the first time …",
        "run.running": "{entry} is running …",
        "run.done": "Done after {seconds} s: {name} has been put in above.",
        "run.failed": "The program stopped with an error.",
        "run.exit": "The program ended with status {status}.",
        "run.timeout": "Stopped after {seconds} seconds. No program runs longer here.",
        "run.toolarge": "{name} is too large and was not taken.",
        "run.nocsv": "The program ran to its end but wrote no file {name}.",
        "run.broken": "Pyodide could not be started.",
        "run.unreadable": "The chosen files could not be read.",
        "run.env": "The predictions were made in the browser, on the submit page, from the code handed in.",
        "option.data": "Data",
        "option.data.training": "Images for training and test ({name})",
        "option.data.sample": "Sample submission (sample_submission.csv)",
        "option.data.pending": "Training data and test images are not here yet.",
        "option.submit": "Submit",
        "option.submit.text": "Predictions as a CSV and a team name. The file is checked in your browser "
        "before it is sent.",
        "option.submit.go": "Go to submit",
        "option.submit.closed": "Submitting is not open yet.",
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
        "rule.public": "What becomes public: the team name, the scores and the time. Not your predictions.",
        "rule.private": "Submissions are kept in a private repository at GitHub. The repository will not be "
        "made public.",
        "rule.code": "Code you upload is released into the public domain. We may publish the code of the "
        "winning solution, for example at the end of a term; there is no claim to that.",
        "rule.nopersonal": "Upload no personal data, not in comments or file names either.",
        "rule.nowarranty": "The competition comes without warranty and without prizes. We may change team names "
        "and delete submissions, for example on signs of misuse.",
        "rule.winner": "For the winner we check by hand that the submitted code produces the submitted file. "
        "So hand in your code as well, even though it is listed under “Optional” here.",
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
        "sub.terms": "The terms of use in the version of {version} have to be accepted. Tick the box; "
        "reload the submit page first if it has been open for a while.",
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
    # Whether the server scores by itself and writes the leaderboard (BOARD=server in site.env,
    # DEVELOPMENT_PLAN.md §24). The switch changes what the site says, not what it does: the
    # privacy text names the place where submissions are scored. Set on the day the role's
    # scorer runs; off, the board is what the owner built and delivered.
    board_on_server: bool = False
    # Whether the submit page can make the predictions itself, from the code, in Pyodide
    # (PYODIDE=1 in site.env, DEVELOPMENT_PLAN.md §26). The worker starts only where the role
    # sends its script the line with 'wasm-unsafe-eval'; on, the build ships the pinned
    # distribution (25 MB).
    pyodide: bool = False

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
        board_on_server=env.get("BOARD", "") == "server",
        pyodide=env.get("PYODIDE", "0") == "1",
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


# Where the terms of use stand, German only like the other legal texts.
TERMS_PATH = "/nutzungsbedingungen/"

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
            # The terms exist only together with the form (tools/build.py, TERMS).
            *([f'<a href="{TERMS_PATH}"{legal}>{esc(t(lang, "nav.terms"))}</a>'] if site.submit else []),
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
CLI_EXAMPLE = "node validate.js submission.csv"


def format_section(contract: Contract, lang: str) -> str:
    """The contract of a submission file in words, with an example: the heading, what the file
    is, its rules one by one. The same section stands on the competition's page and on its check
    page, and every number and name in it comes from the contract.
    """

    def say(key: str, **shown: object) -> str:
        """A sentence of the catalogue, with what it names set as code."""
        code = {name: f"<code>{esc(value)}</code>" for name, value in shown.items()}
        return esc(STRINGS[lang][key]).format(**code)

    last = contract.rows - 1
    if contract.column == "class":
        key = "format.rule.binary" if contract.classes == 2 else "format.rule.class"
        value = say(key, column=contract.column, first=0, top=contract.classes - 1)
        sample: list[object] = [1, 0, contract.classes - 1, 1]
    else:
        value = say("format.rule.target", column=contract.column, a="-1.5", b="3", c="2.5e-3")
        sample = ["0.25", "-1.5", "3", "2.5e-3"]
    rules_list = [
        say("format.rule.header", header=contract.header),
        say("format.rule.line"),
        say("format.rule.index", index="index", first=0, last=last),
        value,
        say("format.rule.whole", good="7", padded="07", float="7.0"),
        say("format.rule.ends"),
    ]
    example = [contract.header, f"0,{sample[0]}", f"1,{sample[1]}", f"2,{sample[2]}", "…", f"{last},{sample[3]}"]
    items = "\n".join(f"<li>{item}</li>" for item in rules_list)
    return f"""<h2>{esc(t(lang, "format.heading"))}</h2>
<p>{say("format.intro", lines=contract.lines, rows=contract.rows)}</p>
<pre>{esc(chr(10).join(example))}</pre>
<ul>
{items}
</ul>
<p>{esc(t(lang, "format.strict"))}</p>"""


def check_page(site: Site, *, competition: Competition, lang: str) -> str:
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

    contract = competition["contract"]
    attrs = check_attributes(lang, contract)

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

{format_section(contract, lang)}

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


def check_attributes(lang: str, contract: Contract, bad_note: str = "") -> str:
    """The data-* attributes web/check.js reads: the contract a file is checked against, and
    every word the script shows. It carries neither a rule nor a text of its own, so the contract
    and the catalogue stay the only places with any."""
    data = {
        **{key: str(value) for key, value in contract.as_json().items()},
        "ok": t(lang, "check.ok"),
        "bad": t(lang, "check.bad", n="{n}"),
        "file": t(lang, "check.file", name="{name}"),
        "reading": t(lang, "check.reading"),
        "unreadable": t(lang, "check.unreadable"),
    }
    if bad_note:
        data["badnote"] = bad_note
    return " ".join(f'data-{key}="{esc(value)}"' for key, value in data.items())


# Where the pinned distribution lies in the built tree, and the worker that runs code in it.
PYODIDE_PATH = "/pyodide/"
RUNNER_PATH = "/assets/runner.js"
# The file a program is started by, unless only one Python file is chosen.
RUN_ENTRY = "main.py"
# web/run.js fills these in itself, per run.
RUN_STATES = {
    "nocode": (),
    "noentry": ("entry",),
    "loading": ("mb",),
    "running": ("entry",),
    "done": ("seconds", "name"),
    "failed": (),
    "exit": ("status",),
    "timeout": ("seconds",),
    "toolarge": ("name",),
    "nocsv": ("name",),
    "broken": (),
    "unreadable": (),
    "env": (),
}


def run_block(site: Site, *, competition: Competition, lang: str) -> str:
    """The submit page's way to make the predictions in the browser, from the code (variant B,
    DEVELOPMENT_PLAN.md §26): a button, a line that says where the run stands, and what the
    program printed. Empty unless the site is built with Pyodide and the competition has
    pictures to predict on. Hidden until web/run.js shows it: without script there is no run.

    Like the check box, it carries every word and every number web/run.js needs as data-*:
    the script has no text and no rule of its own.
    """
    pictures = competition["training"]
    if not site.pyodide or not pictures:
        return ""
    slug = competition["slug"]
    data_name = pictures.rsplit("/", 1)[-1]
    mb = pyodide_files.DOWNLOAD_MB
    data = {
        "worker": RUNNER_PATH,
        "pyodide": PYODIDE_PATH,
        "entry": RUN_ENTRY,
        "data-name": data_name,
        "data-url": f"/{slug}/{pictures}",
        "packages": " ".join(pyodide_files.PACKAGES),
        "seconds": rules.RUN_SECONDS_MAX,
        "csv-max": rules.CSV_MAX,
        "margins-max": rules.MARGINS_MAX,
        "mb": mb,
        **{
            key: t(lang, f"run.{key}", **{name: "{" + name + "}" for name in names})
            for key, names in RUN_STATES.items()
        },
    }
    attrs = " ".join(f'data-{key}="{esc(value)}"' for key, value in data.items())
    hint = t(
        lang,
        "run.hint",
        pyodide=pyodide_files.VERSION,
        python=pyodide_files.PYTHON,
        packages=", ".join(pyodide_files.PACKAGES),
        data=data_name,
        entry=RUN_ENTRY,
        csv="submission.csv",
        mb=mb,
    )
    return f"""<div id="run" class="run" hidden {attrs}>
<p><button type="button" id="run-go">{esc(t(lang, "run.go"))}</button>
<span class="hint">{esc(hint)}</span></p>
<p id="run-state" class="note" role="status" aria-live="polite"></p>
<pre id="run-log" hidden></pre>
</div>
"""


def options(site: Site, *, competition: Competition, lang: str) -> str:
    """The two things a participant comes for, side by side: get the data, hand in a file."""
    slug = competition["slug"]
    links = []
    pictures = competition["training"]
    if pictures:
        name = pictures.rsplit("/", 1)[-1]
        label = esc(t(lang, "option.data.training", name=name))
        links.append(f'<a href="/{slug}/{esc(pictures)}" download>{label}</a>')
    links.append(f'<a href="/{slug}/data/sample_submission.csv" download>{esc(t(lang, "option.data.sample"))}</a>')
    items = "\n".join(f"<li>{link}</li>" for link in links)
    pending = "" if pictures else f'\n<p class="hint">{esc(t(lang, "option.data.pending"))}</p>'
    if site.submit:
        go = submit_paths(slug, competition["languages"])[lang]
        handing_in = (
            f"<p>{esc(t(lang, 'option.submit.text'))}</p>\n"
            f'<p><a class="button" href="{go}">{esc(t(lang, "option.submit.go"))}</a></p>'
        )
    else:
        handing_in = f"<p>{esc(t(lang, 'option.submit.closed'))}</p>"
    return f"""<div class="options">
<section id="data">
<h2>{esc(t(lang, "option.data"))}</h2>
<ul>
{items}
</ul>{pending}
</section>
<section id="submit">
<h2>{esc(t(lang, "option.submit"))}</h2>
{handing_in}
</section>
</div>"""


def submit_page(site: Site, *, competition: Competition, lang: str) -> str:
    """The submit page of one competition, in one language.

    A form that works without script and posts to the service (api_path). With script, the
    predictions are checked in the browser the moment they are picked, by the very code of the
    check page (web/check.js calling tools/validate.js): no second definition of "valid", and
    nothing is uploaded before "Submit". The predictions come first; everything else is optional.

    The numbers in the hints and rules are those the service enforces (tools/rules.py), and the
    field names are the ones service/app.py reads.
    """
    slug = competition["slug"]
    title = competition["title"][lang]
    comp = competition_paths(slug, competition["languages"])[lang]
    paths = submit_paths(slug, competition["languages"])
    check_only = check_paths(slug, competition["languages"])[lang]

    def field_row(name: str, key: str, attrs: str, **params: object) -> str:
        return (
            f'<p><label for="{name}">{esc(t(lang, key))}</label>\n'
            f'<input id="{name}" name="{name}" {attrs}>\n'
            f'<span class="hint">{esc(t(lang, key + ".hint", **params))}</span></p>'
        )

    text_attrs = f'type="text" required maxlength="{rules.TEAM_MAX_LEN}" autocomplete="off"'
    csv_attrs = 'type="file" accept=".csv,text/csv"'
    team = field_row("team", "submit.team", text_attrs, n=rules.TEAM_MAX_LEN)
    optional = "\n".join(
        [
            field_row(
                "code", "submit.code", 'type="file" multiple', files=rules.CODE_FILES_MAX, kb=rules.kb(rules.CODE_MAX)
            ),
            field_row(
                "environment",
                "submit.env",
                'type="file" accept=".md,text/markdown,text/plain"',
                kb=rules.kb(rules.ENVIRONMENT_MAX),
            ),
            field_row("margins", "submit.margins", csv_attrs, kb=rules.kb(rules.MARGINS_MAX)),
        ]
    )
    rule_params = {
        "rule.name": {},
        "rule.quota": {"team": rules.TEAM_PER_DAY, "all": rules.ALL_PER_DAY},
        "rule.keep": {"n": rules.KEEP_PER_TEAM, "best": rules.KEEP_BEST},
        "rule.limit": {"n": rules.STORED_MAX, "mb": rules.mb(rules.BYTES_MAX)},
        "rule.delay": {},
        "rule.public": {},
        "rule.private": {},
        "rule.code": {},
        "rule.winner": {},
        "rule.nopersonal": {},
        "rule.nowarranty": {},
    }
    rule_items = "\n".join(f"<li>{esc(t(lang, key, **params))}</li>" for key, params in rule_params.items())
    contract = competition["contract"]
    attrs = check_attributes(lang, contract, bad_note=t(lang, "submit.badnote"))
    terms_lang = "" if lang == LEGAL_LANG else f' hreflang="{LEGAL_LANG}"'

    run = run_block(site, competition=competition, lang=lang)
    crumb = esc(t(lang, "submit.crumb"))
    # The file input is named "submission" for the service and has the id "csv" for check.js.
    body = f"""<header>
<p><a href="{home_path(lang)}">{esc(site.host)}</a> / <a href="{comp}">{esc(slug)}</a> / {crumb}</p>
<h1>{esc(t(lang, "submit.heading"))}</h1>
<p>{esc(t(lang, "submit.intro"))}</p>
</header>

<form class="submit" method="post" enctype="multipart/form-data" action="{api_path(slug)}">
<input type="hidden" name="lang" value="{esc(lang)}">
<div id="check" {attrs}>
<p><label for="csv">{esc(t(lang, "submit.csv"))}</label>
<input id="csv" name="submission" {csv_attrs} required>
<span class="hint">{esc(t(lang, "submit.csv.hint", header=contract.header, kb=rules.kb(rules.CSV_MAX)))}</span></p>
<div id="result" role="status" aria-live="polite"></div>
<noscript><p class="hint">{esc(t(lang, "submit.noscript"))}</p></noscript>
</div>
{run}{team}
<details>
<summary>{esc(t(lang, "submit.optional"))}</summary>
{optional}
</details>
<p class="consent"><input id="terms" name="terms" type="checkbox" value="{rules.TERMS_VERSION}" required>
<label for="terms">{esc(t(lang, "submit.terms"))}</label>
<span class="hint"><a href="{TERMS_PATH}"{terms_lang}>{esc(t(lang, "submit.terms.read"))}</a></span></p>
<p><button type="submit">{esc(t(lang, "submit.send"))}</button></p>
</form>

<p class="hint"><a href="{check_only}">{esc(t(lang, "submit.checkonly"))}</a></p>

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
        scripts=("/tools/validate.js", "/assets/check.js", *(("/assets/run.js",) if run else ())),
    )


def result_page(
    site: Site,
    *,
    competition: Competition,
    lang: str,
    accepted: bool,
    lines: list[str],
    problems: Sequence[Problem] = (),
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
