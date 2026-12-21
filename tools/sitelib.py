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
import json
import struct
import zlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

import brand
import pyodide_files
import rules

if TYPE_CHECKING:
    # Only for the type checker: tools/contract.py imports Problem from here.
    from contract import Contract


@dataclass(frozen=True)
class DataLicense:
    """The licence the published pictures are under (DEVELOPMENT_PLAN.md §41): its short name,
    the address of its text, and who grants it. The data page says all three and marks them up
    for Google Dataset Search (dataset_markup())."""

    name: str
    url: str
    holder: str


@dataclass(frozen=True)
class Competition:
    """What a competition says about itself: COMPETITION in its evaluate.py. A dataclass and
    not a dictionary with agreed keys: a misspelt field fails where it is written, and the
    type checker knows every one of them wherever a page is rendered."""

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
    # The smallest valid model, per language as a path below the competition's directory: what
    # the page "Develop" shows and puts into its editor. The same code in every language, with
    # its sentences in that language. Without one, the competition has no such page.
    example: dict[str, str] | None = None
    # What the classes are called, per language, by their number. Words for people only: the
    # preview and the data page say them next to the number.
    class_names: dict[str, tuple[str, ...]] | None = None
    # Height and width of one picture, in pixels. With it the page shows a preview of the
    # training pictures (preview_sheet()); the build holds it against the published file.
    picture: tuple[int, int] | None = None
    # The licence of the published pictures. With it the data page names licence and holder,
    # visibly and in its Dataset markup; without one it says nothing about rights.
    data_license: DataLicense | None = None
    # The number type of x_train and x_test (§47.2): pictures are bytes, "uint8", and a model
    # gets them divided by 255; any other type it gets as it is (web/harness.py).
    pixels: str = "uint8"
    # Whether the example is the smallest valid model, as the page says of it; a challenge's
    # example is its author's (§47.5).
    example_minimal: bool = True


ROOT = Path(__file__).resolve().parent.parent
SITE_ENV = ROOT / "site" / "site.env"

# The two preview markers. tools/build.py checks every built page for both.
ROBOTS_META = '<meta name="robots" content="noindex, nofollow">'
BANNER_CLASS = 'class="staging"'

# Every language the site knows, in the order of the language switcher.
LANG_NAMES = {"de": "Deutsch", "en": "English"}
# Languages of the site's own pages (landing page); the first is the default at "/".
SITE_LANGS = ("de", "en")
# The legal texts are German; imprint and privacy have an English translation since §43.2, the
# terms of use do not. Where the two differ, the German text is the binding one.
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
        "nav.label": "Website",
        "crumbs.label": "Pfad",
        "draw.current": "Durchlauf {n}",
        "draw.none": "Noch kein Durchlauf: Bilder und Abgabe gibt es, sobald Durchlauf 1 beginnt.",
        "draw.none.short": "Noch kein Durchlauf",
        "draw.ended": "Durchlauf {n} ist am {until} zu Ende gegangen; der nächste hat noch nicht begonnen. Bis "
        "dahin gibt es keine Bilder und keine Abgabe.",
        "draw.current.since": "Durchlauf {n}, seit {since}",
        "draw.earlier": "Frühere Durchläufe",
        "draw.earlier.note": "Diese Abgaben liefen auf den Daten eines früheren Durchlaufs, mit anderen "
        "Testbildern. Jeder Durchlauf ist für sich gereiht.",
        "draw.span.first": "Durchlauf {n}, bis {until}",
        "draw.span": "Durchlauf {n}, {since} bis {until}",
        "draw.data": "Das sind die Daten von Durchlauf {n}, dem laufenden. Beginnt ein neuer Durchlauf, "
        "liegen hier neue Bilder, und Abgaben zählen von da an nur für ihn.",
        "draw.develop": "Dein Code trainiert auf den Daten von Durchlauf {n}, dem laufenden.",
        "draw.submit": "Abgaben zählen für den laufenden Durchlauf {n}. Die Vorhersagen müssen zu dessen "
        "Testbildern gehören.",
        "nav.about": "Über",
        "nav.source": "Quellcode",
        "og.alt": "Das Zeichen von compete, der Name der Vorlesung und neun Bilder aus einem Wettbewerb.",
        "og.alt.competition": "Das Zeichen von compete, der Titel „{title}“ und neun Bilder, wie der "
        "Wettbewerb sie zeigt.",
        "about.title": "Über diese Seite",
        "about.description": "Was hier technisch passiert: was in deinem Browser läuft, was auf dem Server, und "
        "was nicht geht.",
        "about.intro": "Was technisch passiert, wenn du an einem Wettbewerb teilnimmst: was in deinem Browser "
        "läuft, was auf dem Server, und was nicht geht.",
        "about.way": "Der Weg einer Abgabe",
        "about.way.data": "Du lädst die Bilder herunter, oder du schreibst dein Modell gleich auf der Seite "
        "„Entwickeln“.",
        "about.way.file": "Aus deinem Modell entsteht eine Datei mit einer Vorhersage je Testbild. Auf "
        "„Entwickeln“ entsteht sie in deinem Browser; auf deinem eigenen Rechner schreibst du sie selbst.",
        "about.way.submit": "Du reichst die Datei mit einem Teamnamen ein. Der Server prüft ihre Form, legt sie "
        "ab und vergleicht sie mit den verborgenen Klassen der Testbilder.",
        "about.way.board": "Die Bestenliste zeigt je Team das beste Ergebnis. Dein Code läuft auf dem Server nie.",
        "about.browser": "Was in deinem Browser läuft",
        "about.browser.check": "Jede Abgabedatei prüft dein Browser selbst, mit demselben Prüfer wie auf der "
        "Kommandozeile, bevor etwas gesendet wird.",
        "about.browser.pyodide": "Auf „Entwickeln“ läuft dein Code in Pyodide {pyodide}: Python {python} als "
        "WebAssembly, in einem eigenen Worker deines Browsers. Hochgeladen wird dabei nichts; beim ersten Mal "
        "lädt der Browser etwa {mb} MB.",
        "about.browser.numpy": "Als Paket ist {numpy} in der Fassung {version} da, dazu Pythons "
        "Standardbibliothek.",
        "about.browser.torch": "Unter {torch} steht das echte PyTorch {version} bereit, als WebAssembly gebaut: "
        "nur der Prozessor, ein Thread. Es ist ein inoffizieller, experimenteller Bau ({source}), denn PyTorch "
        "selbst gibt es für den Browser nicht. Daneben liegen {sympy} und {typing}, die torch braucht.",
        "about.not": "Was nicht läuft",
        "about.not.torch": "Was in PyTorch eine Grafikkarte oder einen Compiler braucht: {cuda}, {compile} und "
        "{func} melden sich mit einem Fehler.",
        "about.not.packages": "Weitere Pakete. torchvision, pandas, scikit-learn, matplotlib und alles andere "
        "gibt es hier nicht, und nichts lädt sie nach.",
        "about.not.hardware": "Grafikkarte, Threads und Prozesse. Browser können über WebGPU auf der "
        "Grafikkarte rechnen, dieses PyTorch kann dort aber nur vorhersagen, nicht lernen. Gerechnet wird auf "
        "einem Kern, um ein Vielfaches langsamer als mit PyTorch auf deinem Rechner.",
        "about.not.net": "Das Netz. Dein Code erreicht keinen anderen Server, und er sieht keine Dateien außer "
        "seiner eigenen und den Bildern.",
        "about.not.time": "Ein Lauf ohne die Seite. Dein Code rechnet, so lange er braucht, aber nur, solange "
        "die Seite offen ist: Wer sie schließt oder neu lädt, fängt von vorn an.",
        "about.not.notebook": "Notebook-Zeilen wie {pip} oder {magic}. Deine Datei ist ein Python-Modul.",
        "about.licences": "Lizenzen",
        "about.licences.text": "Was dein Browser für „Entwickeln“ lädt, ist freie Software, jedes Teil unter "
        "seiner eigenen Lizenz: Pyodide {pyodide} unter der MPL-2.0, CPython unter der PSF-2.0, numpy, "
        "sympy, mpmath und typing-extensions, und PyTorch mit rund hundert Bestandteilen. Alle Lizenztexte, "
        "vollständig und auf Englisch:",
        "about.licences.file": "LICENSES.txt",
        "about.server": "Was auf dem Server läuft",
        "about.server.service": "Ein kleiner Dienst nimmt das Formular an, zählt die Abgaben je Team und Tag und "
        "prüft die Datei gegen das Format des Wettbewerbs.",
        "about.server.store": "Jede angenommene Abgabe wird ein Commit in einem privaten Depot bei GitHub.",
        "about.server.score": "Ein eigener Prozess ohne Netzzugang vergleicht die Vorhersagen mit den "
        "verborgenen Klassen und schreibt die Bestenliste neu. Sie zeigt die Zahlen auf der Hälfte der "
        "Testbilder und reiht nach allen.",
        "about.server.draw": "Ein neuer Durchlauf zieht Trainings- und Testbilder neu, auf dem Server und aus "
        "einem Seed, den keine Seite zeigt. Jede Abgabe zählt für den Durchlauf, in dem sie einging, und "
        "jeder Durchlauf wird für sich gereiht.",
        "about.static": "Alles andere sind fertige Dateien. Die Seiten laden ein Stylesheet und, wo geprüft, "
        "gezeichnet oder gerechnet wird, eigene Skripte von dieser Adresse. Nichts kommt von fremden Servern.",
        "about.privacy": "Was dabei mit deinen Daten geschieht, steht im Datenschutztext.",
        "nav.imprint": "Impressum",
        "nav.privacy": "Datenschutz",
        "legal.impressum.description": "Impressum und Kontakt.",
        "legal.datenschutz.description": "Welche Daten diese Website verarbeitet.",
        "nav.terms": "Nutzungsbedingungen",
        "only.de": "nur auf Deutsch",
        "only.en": "nur auf Englisch",
        "home.title": "Wettbewerbe",
        "missing.title": "Nicht gefunden",
        "missing.text": "Diese Seite gibt es nicht. Vielleicht ist die Adresse vertippt, oder die Seite ist "
        "umgezogen.",
        "missing.home": "Zu den Wettbewerben",
        "home.description": "Machine-Learning-Wettbewerbe zur Vorlesung {course}.",
        "home.course_name": "Einführung in Deep Learning",
        "home.page_title": "Wettbewerbe zur Vorlesung {course}",
        "home.about": "compete ist eine Bestenliste im Kaggle-Stil für Studierende: Du trainierst ein "
        "Deep-Learning-Modell für eine Aufgabe, gibst deine Vorhersagen ab und siehst deinen Rang.",
        "home.leader": "Platz 1: {team}",
        "board.title": "{title} · Bestenliste",
        "board.description": "Bestenliste zur Klassifikationsaufgabe „{title}“ ({course}).",
        "board.heading": "Bestenliste",
        "board.empty": "Noch keine gültige Abgabe. Mach den Anfang!",
        "board.note": "Die Zahlen sind auf {shown} der {all} Testbilder gezählt, die Reihenfolge richtet "
        "sich nach allen. Welche Bilder das sind, sagen wir nicht.",
        "col.name": "Name",
        "col.accuracy": "Accuracy",
        "col.f1": "Macro-F1",
        "col.hamming": "Hamming-Accuracy",
        "col.mse": "MSE",
        "col.mae": "MAE",
        "col.submitted": "Eingereicht",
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
        "err.label": "{n} Zeile(n) mit einer Klassenspalte, die nicht 0 oder 1 ist (zuerst Zeile {line})",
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
        "format.rule.lines": "Jede weitere Zeile ist ein Index und {n} Vorhersagen, durch Kommas getrennt, sonst "
        "nichts: keine Leerzeichen, keine Anführungszeichen, keine weitere Spalte, keine Leerzeile.",
        "format.rule.index": "{index} ist die Nummer des Testfalls, eine ganze Zahl von {first} bis {last}. Jede "
        "kommt genau einmal vor; die Reihenfolge ist frei.",
        "format.rule.binary": "{column} ist die vorhergesagte Klasse: {first} oder {top}.",
        "format.rule.class": "{column} ist die vorhergesagte Klasse, eine ganze Zahl von {first} bis {top}.",
        "format.rule.target": "{column} ist der vorhergesagte Wert, eine Dezimalzahl, die als {dtype} endlich ist, "
        "etwa {a}, {b} oder {c}.",
        "format.rule.targets": "{first} bis {last} sind die {d} vorhergesagten Werte, jeder eine Dezimalzahl, die "
        "als {dtype} endlich ist, etwa {a}, {b} oder {c}.",
        "format.rule.labels": "{first} bis {last} sind die {k} Klassen: in jeder Spalte {one}, wenn der Testfall "
        "die Klasse hat, sonst {zero}. Ein Testfall kann mehrere Klassen haben oder keine.",
        "format.rule.whole": "Eine ganze Zahl besteht nur aus Ziffern: kein Vorzeichen, keine führende Null, kein "
        "Dezimalpunkt. Also {good} und nicht {padded} oder {float}.",
        "format.rule.ends": "Zeilen enden mit LF oder CRLF. Die Datei beginnt nicht mit einer Byte-Order-Mark.",
        "format.strict": "Eine Datei, die davon abweicht, wird abgelehnt. Nichts wird stillschweigend berichtigt.",
        "check.title": "Abgabe prüfen · {title}",
        "check.description": "Prüft eine Abgabedatei für „{title}“ im Browser, ohne sie hochzuladen.",
        "check.heading": "Abgabe prüfen",
        "check.crumb": "Prüfen",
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
        "check.toolarge": "Größer als {kb} kB: So groß ist keine Abgabe, und der Dienst nähme sie nicht an. "
        "Geprüft wird sie hier nicht.",
        "submit.title": "Einreichen · {title}",
        "submit.description": "Abgabe für „{title}“: Teamname, Vorhersagen und Code.",
        "submit.heading": "Einreichen",
        "submit.crumb": "Einreichen",
        "submit.intro": "Wähle deine Vorhersagen und gib einen Teamnamen an. Auf der Bestenliste erscheint "
        "die Abgabe, sobald sie ausgewertet ist.",
        "submit.team": "Teamname",
        "submit.team.hint": "Steht öffentlich auf der Bestenliste. Nimm ein Pseudonym, nicht deinen Namen. "
        "Buchstaben, Ziffern, Leerzeichen, - und _, höchstens {n} Zeichen. Dein Browser merkt sich den Namen "
        "für die nächste Abgabe.",
        "submit.terms": "Ich akzeptiere die Nutzungsbedingungen: Ich lade keine personenbezogenen Daten hoch, "
        "hochgeladenen Code gebe ich gemeinfrei, und mein Browser merkt sich den Teamnamen.",
        "submit.terms.read": "Nutzungsbedingungen lesen",
        "submit.required": "Felder mit * müssen ausgefüllt sein.",
        "submit.csv.missing": "Die Datei mit den Vorhersagen fehlt.",
        "submit.team.missing": "Der Teamname fehlt.",
        "submit.terms.missing": "Ohne dein Einverständnis mit den Nutzungsbedingungen geht keine Abgabe ab.",
        "submit.csv": "Vorhersagen (submission.csv)",
        "submit.csv.hint": "Kopfzeile {header}, dann eine Zeile je Testfall; höchstens {kb} kB. Die Datei wird "
        "hier im Browser geprüft, sobald du sie gewählt hast; hochgeladen wird sie erst mit „Einreichen“.",
        "submit.noscript": "Ohne JavaScript wird die Datei erst nach dem Abschicken geprüft.",
        "submit.badnote": "Du kannst trotzdem einreichen. Eine abgelehnte Datei zählt aber gegen deine Abgaben pro Tag.",
        "submit.checkonly": "Nur prüfen, ohne einzureichen",
        "submit.optional": "Optional: Code und Umgebung",
        "submit.code": "Code",
        "submit.code.hint": "Dein Code: höchstens {files} Textdateien, zusammen {kb} kB. Keine Unterordner, "
        "keine Archive, keine Gewichte.",
        "submit.env": "UMGEBUNG.md",
        "submit.env.hint": "Fassungen, Seed, Startbefehl und die Hardware, auf der du trainiert hast. "
        "Höchstens {kb} kB.",
        "submit.send": "Einreichen",
        "run.empty": "Der Editor ist leer.",
        "run.loading": "Pyodide und torch werden geladen, beim ersten Mal etwa {mb} MB …",
        # While train() runs, then from predict() on (§53): the second sentence goes on from the first.
        "run.training": "Dein Code läuft: erst train …",
        "run.running": "Dein Code läuft: erst train, dann predict …",
        "run.done": "Fertig nach {seconds} s. {name} ist erzeugt und unten geprüft.",
        "run.failed": "Dein Code ist mit einem Fehler abgebrochen.",
        "run.exit": "Dein Code hat sich mit dem Status {status} beendet.",
        "run.stopped": "Abgebrochen nach {time}.",
        "run.cancelled": "Abgebrochen, bevor dein Code lief.",
        "run.clock": "Läuft seit {time}.",
        "run.broken": "Pyodide konnte nicht gestartet werden.",
        "run.missing": "Deine Datei hat keine Funktion {name}.",
        "run.type": "predict hat keinen Tensor zurückgegeben, sondern {got}.",
        "run.shape": "predict hat die Form {got} zurückgegeben. Erwartet ist {want}: eine Klasse je Testbild.",
        "run.dtype": "predict hat einen Tensor vom Typ {got} zurückgegeben. Erwartet sind ganze Zahlen.",
        "run.shape.target": "predict hat die Form {got} zurückgegeben. Erwartet ist {want}: ein Wert je Testbild.",
        "run.shape.labels": "predict hat die Form {got} zurückgegeben. Erwartet ist {want}: eine Zeile aus Nullen "
        "und Einsen je Testbild.",
        "run.shape.targets": "predict hat die Form {got} zurückgegeben. Erwartet ist {want}: eine Zeile mit den "
        "Werten je Testbild.",
        "run.dtype.target": "predict hat einen Tensor vom Typ {got} zurückgegeben. Erwartet sind Kommazahlen.",
        "run.env": "Die Vorhersagen sind im Browser entstanden, auf der Seite „Entwickeln“, aus dem "
        "eingereichten Code.",
        "handover.note": "Aus „Entwickeln“ übernommen: {files}. Es fehlt nur noch dein Teamname.",
        "handover.drop": "Nicht übernehmen",
        "develop.crumb": "Entwickeln",
        "develop.title": "Entwickeln · {title}",
        "develop.description": "Ein Modell für „{title}“ im Browser schreiben, trainieren und prüfen, ohne etwas "
        "hochzuladen.",
        "develop.heading": "Entwickeln",
        "develop.intro": "Schreib dein Modell als eine Python-Datei mit zwei Funktionen. Dein Browser trainiert "
        "es auf den Trainingsbildern und lässt es die Testbilder vorhersagen; daraus entsteht die Datei für die "
        "Abgabe. Hochgeladen wird dabei nichts.",
        "develop.noscript": "Diese Seite braucht JavaScript: Dein Code läuft in deinem Browser.",
        "develop.how": "Was dein Code können muss",
        "develop.how.interface": "Deine Datei stellt zwei Funktionen bereit. {train} bekommt die Trainingsbilder "
        "und ihre Labels und wird einmal aufgerufen. Danach wird {predict} einmal mit den Testbildern "
        "aufgerufen und gibt für jedes Bild eine Klasse zurück. Was dein Modell gelernt hat, behält deine Datei "
        "selbst, zum Beispiel in einer Variablen des Moduls.",
        "develop.how.x": "{x} ist ein torch-Tensor vom Typ {xtype} mit der Form (n, Höhe, Breite): die Bilder "
        "aus {data}, geteilt durch {scale}, also Werte von {low} bis {high}.",
        "develop.how.x.data": "{x} ist ein torch-Tensor vom Typ {xtype} mit der Form {shape}: die Daten aus "
        "{data}, unverändert.",
        "develop.how.y": "{y} ist ein Tensor vom Typ {ytype} mit n Einträgen, den Klassen aus {labels}.",
        "develop.how.y.target": "{y} ist ein Tensor vom Typ {ytype} mit n Einträgen, den Werten aus {labels}.",
        "develop.how.y.targets": "{y} ist ein Tensor vom Typ {ytype} der Form {shape}, den Werten aus {labels}.",
        "develop.how.y.labels": "{y} ist ein Tensor vom Typ {ytype} der Form {shape} aus {labels}: in jeder "
        "Spalte 1, wo das Bild die Klasse hat, sonst 0.",
        "develop.how.interface.labels": "Deine Datei stellt zwei Funktionen bereit. {train} bekommt die "
        "Trainingsbilder und ihre Klassen und wird einmal aufgerufen. Danach wird {predict} einmal mit den "
        "Testbildern aufgerufen und gibt für jedes Bild zurück, welche Klassen es hat. Was dein Modell gelernt "
        "hat, behält deine Datei selbst, zum Beispiel in einer Variablen des Moduls.",
        "develop.how.interface.targets": "Deine Datei stellt zwei Funktionen bereit. {train} bekommt die "
        "Trainingsbilder und ihre Werte und wird einmal aufgerufen. Danach wird {predict} einmal mit den "
        "Testbildern aufgerufen und gibt für jedes Bild seine Werte zurück. Was dein Modell gelernt hat, behält "
        "deine Datei selbst, zum Beispiel in einer Variablen des Moduls.",
        "develop.how.output.labels": "{predict} gibt einen Tensor mit ganzen Zahlen der Form {shape} zurück: je "
        "Testbild eine Zeile aus 0 und 1, in der Reihenfolge der Bilder und der Klassen. Daraus schreibt die "
        "Seite {csv} und prüft sie; du schreibst keine Datei selbst. Zurechtgebogen wird nichts: Kommazahlen, "
        "Wahrheitswerte oder eine andere Form lehnt die Seite ab.",
        "develop.how.output.targets": "{predict} gibt einen Tensor mit Kommazahlen der Form {shape} zurück: je "
        "Testbild eine Zeile mit seinen Werten, in der Reihenfolge der Bilder. Daraus schreibt die Seite {csv} "
        "und prüft sie; du schreibst keine Datei selbst. Zurechtgebogen wird nichts: ganze Zahlen, "
        "Wahrheitswerte oder eine andere Form lehnt die Seite ab.",
        "develop.how.example.given": "Das Beispielmodell dieser Challenge, zum Anfangen:",
        "develop.eval.run.labels": "In deinem Browser führt die Seite deine Datei mit diesen Zeilen aus. Davor "
        "prüft sie, ob es {train} und {predict} gibt, und danach, ob {predict} einen Tensor ganzer Zahlen mit "
        "einer Zeile je Testbild zurückgegeben hat. Das ganze Skript ist {harness}.",
        "develop.eval.run.targets": "In deinem Browser führt die Seite deine Datei mit diesen Zeilen aus. Davor "
        "prüft sie, ob es {train} und {predict} gibt, und danach, ob {predict} einen Tensor mit Kommazahlen "
        "und einer Zeile je Testbild zurückgegeben hat. Das ganze Skript ist {harness}.",
        "develop.how.output": "{predict} gibt einen Tensor mit ganzen Zahlen zurück: eine Klasse je Testbild, in "
        "der Reihenfolge der Bilder. Daraus schreibt die Seite {csv} und prüft sie; du schreibst keine Datei "
        "selbst. Zurechtgebogen wird nichts: Kommazahlen, Wahrheitswerte oder eine andere Form lehnt die Seite "
        "ab.",
        "develop.how.packages": "Es läuft Pyodide {pyodide} mit Python {python}. Mit {torch} bekommst du das "
        "echte PyTorch {version}, nur auf dem Prozessor; dazu gibt es {numpy}. Weitere Pakete wie torchvision "
        "gibt es nicht.",
        "develop.how.speed": "torch rechnet hier auf einem Kern, ohne Grafikkarte, und ist deshalb langsamer als "
        "auf deinem Rechner. Ein kleines Netz aus vollverbundenen Schichten lernt auf allen Trainingsbildern in "
        "wenigen Sekunden je Durchgang, ein kleines Faltungsnetz in unter einer Minute.",
        "develop.how.limits": "Ein Lauf dauert, so lange er braucht, und mit „{stop}“ endet er früher. Die "
        "Seite muss dafür offen bleiben; im Hintergrund rechnet der Browser oft langsamer. Dein Code hat kein "
        "Netz und sieht keine anderen Dateien. Was er mit print ausgibt, steht unter dem Editor.",
        "develop.how.example": "Das kleinste gültige Modell lernt nichts und sagt für jedes Bild die Klasse {first}:",
        "develop.how.interface.target": "Deine Datei stellt zwei Funktionen bereit. {train} bekommt die "
        "Trainingsbilder und ihre Werte und wird einmal aufgerufen. Danach wird {predict} einmal mit den "
        "Testbildern aufgerufen und gibt für jedes Bild einen Wert zurück. Was dein Modell gelernt hat, behält "
        "deine Datei selbst, zum Beispiel in einer Variablen des Moduls.",
        "develop.how.output.target": "{predict} gibt einen Tensor mit Kommazahlen zurück: einen Wert je "
        "Testbild, in der Reihenfolge der Bilder. Daraus schreibt die Seite {csv} und prüft sie; du schreibst "
        "keine Datei selbst. Zurechtgebogen wird nichts: ganze Zahlen, Wahrheitswerte oder eine andere Form "
        "lehnt die Seite ab.",
        "develop.how.example.target": "Das kleinste gültige Modell lernt nur den Mittelwert der Trainingswerte "
        "und sagt ihn für jedes Bild:",
        "develop.eval": "Wie dein Code evaluiert wird",
        "develop.eval.run": "In deinem Browser führt die Seite deine Datei mit diesen Zeilen aus. Davor prüft "
        "sie, ob es {train} und {predict} gibt, und danach, ob {predict} einen Tensor ganzer Zahlen mit einem "
        "Eintrag je Testbild zurückgegeben hat. Das ganze Skript ist {harness}.",
        "develop.eval.local": "Dasselbe auf deinem Rechner, mit dem echten PyTorch: Speichere die Zeilen als "
        "{run} neben {model} und {data}. Dieser Befehl schreibt dann {csv}:",
        "develop.eval.differs": "Der Befehl nimmt dieselbe Fassung von PyTorch wie der Browser. Mit demselben "
        "Seed kommen dann dieselben Zahlen heraus, bis auf die letzten Stellen; auf einer Grafikkarte oder mit "
        "einer anderen Fassung können sie sich unterscheiden.",
        "develop.eval.server": "Auf dem Server läuft dein Code nicht. Bewertet wird nur {csv}: Die Datei wird "
        "auf ihre Form geprüft und dann mit den verborgenen Klassen der Testbilder verglichen. Vereinfacht, "
        "wobei {labels} für die verborgene Datei steht, die wie eine Abgabe aufgebaut ist:",
        "develop.eval.run.target": "In deinem Browser führt die Seite deine Datei mit diesen Zeilen aus. Davor "
        "prüft sie, ob es {train} und {predict} gibt, und danach, ob {predict} einen Tensor mit Kommazahlen und "
        "einem Eintrag je Testbild zurückgegeben hat. Das ganze Skript ist {harness}.",
        "develop.eval.server.target": "Auf dem Server läuft dein Code nicht. Bewertet wird nur {csv}: Die Datei "
        "wird auf ihre Form geprüft und dann mit den verborgenen Werten der Testbilder verglichen. Vereinfacht, "
        "wobei {labels} für die verborgene Datei steht, die wie eine Abgabe aufgebaut ist:",
        "develop.eval.mse": "Die Zahl, die das ausgibt, ist der MSE: der mittlere quadratische Fehler, kleiner ist "
        "besser. Auf der Bestenliste steht er für {shown} der {all} Testbilder; gereiht wird nach dem MSE auf "
        "allen.",
        "develop.eval.hamming": "Die Zahl, die das ausgibt, ist die Hamming-Accuracy: der Anteil der Einträge, "
        "Testbild für Testbild und Klasse für Klasse, die stimmen. Auf der Bestenliste steht sie für {shown} der "
        "{all} Testbilder; gereiht wird nach ihr auf allen.",
        "develop.eval.holdout.target": "Die Werte der Testbilder bekommst du nicht. Um ein Modell vorher "
        "einzuschätzen, halte einen Teil der Trainingsbilder zurück und vergleiche darauf genauso; als {score} "
        "gespeichert, läuft das Skript mit:",
        "develop.eval.accuracy": "Die Zahl, die das ausgibt, ist die Accuracy: der Anteil der Testbilder mit "
        "der richtigen Klasse. Auf der Bestenliste steht sie für {shown} der {all} Testbilder; gereiht wird "
        "nach der Accuracy auf allen.",
        "develop.eval.holdout": "Die Klassen der Testbilder bekommst du nicht. Um ein Modell vorher "
        "einzuschätzen, halte einen Teil der Trainingsbilder zurück und vergleiche darauf genauso; als {score} "
        "gespeichert, läuft das Skript mit:",
        "develop.editor": "Dein Code ({name})",
        "develop.keys": "Die Tabulatortaste rückt ein; Esc und dann Tab verlässt den Editor. Dein Code bleibt in "
        "diesem Tab erhalten, auch wenn du die Seite neu lädst; gespeichert wird er nur in deinem Browser.",
        "develop.copy": "Kopieren",
        # Above the editor while it is empty (§51): the example goes in, nothing is replaced.
        "develop.take": "Mit dem Beispiel anfangen",
        "develop.taken": "Das Beispiel steht jetzt im Editor.",
        "develop.copied": "Im Editor steht schon Code: Das Beispiel liegt in der Zwischenablage.",
        "develop.nocopy": "Die Zwischenablage ist nicht erreichbar. Markiere das Beispiel und kopiere es von Hand.",
        "develop.save": "Code als Datei speichern",
        "develop.file": "Eigene Datei laden",
        "develop.file.hint": "Eine Python-Datei von deinem Rechner, höchstens {kb} kB. Sie wird in den Editor "
        "gelesen, nicht hochgeladen.",
        "develop.dirty": "Im Editor steht schon Code. Leere den Editor, wenn du ihn ersetzen willst.",
        "develop.toolarge": "Die Datei ist zu groß.",
        "develop.unreadable": "Die Datei ließ sich nicht lesen.",
        "develop.go": "Trainieren und vorhersagen",
        "develop.stop": "Abbrechen",
        "develop.go.hint": "Strg+Enter im Editor startet ebenfalls. Beim ersten Mal lädt der Browser etwa {mb} MB.",
        "develop.next": "Weiter zur Abgabe",
        "develop.next.hint": "Dein Code, {csv} und eine Notiz zur Umgebung gehen mit ins Formular. Abgeschickt "
        "wird erst dort.",
        "option.data": "Daten",
        "option.data.training": "Bilder für Training und Test ({name})",
        "option.data.sample": "Beispielabgabe (sample_submission.csv)",
        "option.data.pending": "Trainingsdaten und Testbilder gibt es hier noch nicht.",
        "option.data.text": "{train} Trainingsbilder mit Labels und {test} Testbilder ohne, als NumPy-Archiv.",
        "option.data.go": "Format und alle Bilder",
        "option.data.class": "Klasse {cls}: {name}",
        "option.data.preview": "{n} Trainingsbilder der Klasse {cls} ({name})",
        "option.data.first": "Die ersten {n} Trainingsbilder",
        "data.title": "Daten · {title}",
        "data.description": "Die Bilder zu „{title}“: eine Vorschau, das Format der Datei und alle Bilder zum "
        "Durchblättern.",
        "data.heading": "Daten",
        "data.crumb": "Daten",
        "data.intro": "Zuerst ein Blick auf ein paar Bilder, dann die Dateien und ihr Format, und unten alle "
        "Bilder zum Durchblättern.",
        "data.preview": "Vorschau",
        "data.preview.note": "Je Klasse die ersten {n} Trainingsbilder, vergrößert.",
        "data.preview.plain": "Die ersten {n} Trainingsbilder, vergrößert.",
        "data.files": "Dateien",
        "data.files.size": "{mb} MB",
        "data.license": "Die Bilder stehen unter der Lizenz {license}. Wer sie weitergibt oder in einer "
        "Arbeit verwendet, nennt {holder} und die Lizenz.",
        "data.dataset": "{train} Trainingsbilder mit Labels und {test} Testbilder ohne, je {height} × {width} "
        "Pixel, als NumPy-Archiv: die Daten des Wettbewerbs „{title}“ zur Vorlesung „{course}“, Durchlauf {n}.",
        "data.develop": "Auf der Seite „Entwickeln“ bekommt dein Code dieselben Bilder als {xtype}, geteilt "
        "durch {scale}, und die Labels als {ytype}.",
        "data.browse": "Alle Bilder",
        "data.browse.intro": "Zum Durchblättern lädt dein Browser die Datei mit allen Bildern, {mb} MB. "
        "Hochgeladen wird dabei nichts.",
        "data.browse.load": "Alle Bilder laden",
        "data.browse.noscript": "Zum Durchblättern braucht diese Seite JavaScript.",
        "data.browse.loading": "Wird geladen: {mb} MB …",
        "data.browse.unpacking": "Wird entpackt …",
        "data.browse.failed": "Die Datei konnte nicht geladen werden.",
        "data.browse.unsupported": "Dein Browser kann die Datei nicht entpacken. Nimm einen aktuellen Browser "
        "oder lade die Datei herunter.",
        "data.browse.broken": "Die Datei ist nicht so aufgebaut wie erwartet.",
        "data.browse.set": "Satz",
        "data.browse.train": "Training ({n} Bilder, mit Label)",
        "data.browse.test": "Test ({n} Bilder, ohne Label)",
        "data.browse.class": "Klasse",
        "data.browse.all": "alle",
        "data.browse.prev": "Zurück",
        "data.browse.next": "Weiter",
        "data.browse.jump": "Zu Index",
        "data.browse.where": "Seite {page} von {pages} ({n} Bilder)",
        "data.browse.none": "Keine Bilder.",
        "data.browse.legend.train": "Unter jedem Bild steht links sein Index in {x} und rechts seine Klasse aus "
        "{y}. Ein Klick vergrößert ein Bild.",
        "data.browse.legend.test": "Unter jedem Bild steht sein Index in {x}: der {index} der Abgabe. Labels "
        "gibt es für die Testbilder nicht. Ein Klick vergrößert ein Bild.",
        "data.browse.picture": "Bild {index}",
        "data.browse.picture.class": "Bild {index}, Klasse {cls} ({name})",
        "option.develop": "Entwickeln",
        "option.develop.text": "Schreib dein Modell im Browser oder lade deine Datei: zwei Funktionen, train "
        "und predict. Trainiert und vorhergesagt wird in deinem Browser.",
        "option.develop.go": "Zum Editor",
        "option.develop.file": "Eigene Datei laden",
        "option.develop.example": "Mit dem Beispiel anfangen",
        "option.submit": "Einreichen",
        "option.submit.text": "Vorhersagen als CSV und ein Teamname. Die Datei wird vor dem Abschicken im "
        "Browser geprüft.",
        "option.submit.go": "Zur Abgabe",
        "option.submit.closed": "Die Abgabe ist noch nicht freigeschaltet.",
        "submit.rules": "Regeln",
        "rule.name": "Unter demselben Teamnamen zählen alle deine Abgaben zusammen. Es gibt kein Passwort dazu: "
        "Wer deinen Teamnamen kennt, kann unter ihm einreichen.",
        "rule.quota": "Höchstens {team} Abgaben pro Tag und Teamname, {all} pro Tag für den ganzen Wettbewerb. "
        "Eine abgelehnte Datei zählt mit, außer der Grund liegt bei uns. Der Tag ist der Berliner Tag.",
        "rule.keep": "Je Teamname behalten wir höchstens {n} Abgaben: die {best} bestplatzierten und die zuletzt "
        "eingereichte.",
        "rule.limit": "Der Wettbewerb speichert höchstens {n} Abgaben und {mb} MB. Ist der Platz voll, nimmt er "
        "vorübergehend nichts mehr an und sagt das; das liegt dann nicht an deiner Datei.",
        "rule.delay": "Ausgewertet wird kurz nach dem Eingang. Bis dahin ist deine Datei angekommen, steht "
        "aber noch nicht auf der Bestenliste.",
        "rule.public": "Öffentlich werden der Teamname, die Kennzahlen und der Zeitpunkt, nicht deine Vorhersagen.",
        "rule.private": "Die Abgaben liegen in einem privaten Depot bei GitHub. Das Depot wird nicht veröffentlicht.",
        "rule.code": "Hochgeladenen Code gibst du gemeinfrei. Den Code der Gewinnerlösung können wir "
        "veröffentlichen, etwa am Ende eines Semesters; einen Anspruch darauf gibt es nicht.",
        "rule.nopersonal": "Lade keine personenbezogenen Daten hoch, auch nicht in Kommentaren oder Dateinamen.",
        "rule.voluntary": "Mitmachen ist freiwillig und wird nicht erwartet. Der Wettbewerb ist ein "
        "Zusatzangebot, um das Programmieren zu üben, und hat keinen Einfluss auf Prüfungen oder Bewertungen.",
        "rule.nowarranty": "Der Wettbewerb ist ohne Gewähr und ohne Preise. Wir können Teamnamen ändern und "
        "Abgaben löschen, etwa bei Anhaltspunkten für Missbrauch.",
        "rule.winner": "Beim Gewinner prüfen wir von Hand, ob aus dem eingereichten Code die eingereichte Datei "
        "herauskommt. Reich deshalb deinen Code mit ein, auch wenn er hier unter „Optional“ steht.",
        "result.title": "{heading} · {title}",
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
        "sub.foreign": "Die Abgabe kam nicht aus dem Formular dieser Seite.",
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
        "nav.label": "Site",
        "crumbs.label": "Breadcrumbs",
        "draw.current": "Run {n}",
        "draw.none": "No run yet: images and submitting come once run 1 begins.",
        "draw.none.short": "No run yet",
        "draw.ended": "Run {n} ended on {until}; the next one has not begun yet. Until then there are no "
        "images and no submitting.",
        "draw.current.since": "Run {n}, since {since}",
        "draw.earlier": "Earlier runs",
        "draw.earlier.note": "These submissions ran on the data of an earlier run, with other test images. "
        "Each run is ranked on its own.",
        "draw.span.first": "Run {n}, until {until}",
        "draw.span": "Run {n}, {since} to {until}",
        "draw.data": "These are the data of run {n}, the current one. When a new run begins, new images "
        "lie here, and from then on submissions count only for it.",
        "draw.develop": "Your code trains on the data of run {n}, the current one.",
        "draw.submit": "Submissions count for the current run {n}. The predictions have to belong to its "
        "test images.",
        "nav.about": "About",
        "nav.source": "Source code",
        "og.alt": "The mark of compete, the name of the course and nine images from a competition.",
        "og.alt.competition": "The mark of compete, the title “{title}” and nine images like those of the "
        "competition.",
        "about.title": "About this site",
        "about.description": "What happens here technically: what runs in your browser, what runs on the server, "
        "and what does not work.",
        "about.intro": "What happens technically when you take part in a competition: what runs in your "
        "browser, what runs on the server, and what does not work.",
        "about.way": "The way of a submission",
        "about.way.data": "You download the images, or you write your model right away on the page “Develop”.",
        "about.way.file": "Your model makes a file with one prediction for each test image. On “Develop” it is "
        "made in your browser; on your own machine you write it yourself.",
        "about.way.submit": "You submit the file with a team name. The server checks its form, stores it and "
        "compares it with the hidden classes of the test images.",
        "about.way.board": "The leaderboard shows each team's best result. Your code never runs on the server.",
        "about.browser": "What runs in your browser",
        "about.browser.check": "Your browser checks every submission file itself, with the same validator as on "
        "the command line, before anything is sent.",
        "about.browser.pyodide": "On “Develop” your code runs in Pyodide {pyodide}: Python {python} as "
        "WebAssembly, in a worker of its own in your browser. Nothing is uploaded; the first time, the browser "
        "loads about {mb} MB.",
        "about.browser.numpy": "The one package is {numpy}, version {version}, next to Python's standard "
        "library.",
        "about.browser.torch": "Under {torch} there is the real PyTorch {version}, built for WebAssembly: CPU "
        "only, one thread. It is an unofficial, experimental build ({source}), because PyTorch itself does not "
        "exist for the browser. Next to it lie {sympy} and {typing}, which torch needs.",
        "about.not": "What does not run",
        "about.not.torch": "What needs a graphics card or a compiler in PyTorch: {cuda}, {compile} and {func} "
        "fail with an error.",
        "about.not.packages": "Further packages. torchvision, pandas, scikit-learn, matplotlib and everything "
        "else are not here, and nothing loads them.",
        "about.not.hardware": "A graphics card, threads and processes. Browsers can compute on the graphics "
        "card through WebGPU, but this PyTorch can only predict there, not learn. One core computes, many "
        "times slower than PyTorch on your machine.",
        "about.not.net": "The network. Your code reaches no other server, and it sees no files but its own "
        "and the images.",
        "about.not.time": "A run without the page. Your code computes for as long as it needs, but only while "
        "the page is open: close or reload it and you start again.",
        "about.not.notebook": "Notebook lines like {pip} or {magic}. Your file is a Python module.",
        "about.licences": "Licences",
        "about.licences.text": "What your browser loads for “Develop” is free software, each part under its own "
        "licence: Pyodide {pyodide} under the MPL-2.0, CPython under the PSF-2.0, numpy, sympy, mpmath and "
        "typing-extensions, and PyTorch with about a hundred parts. Every licence text, in full:",
        "about.licences.file": "LICENSES.txt",
        "about.server": "What runs on the server",
        "about.server.service": "A small service takes the form, counts the submissions per team and day, and "
        "checks the file against the competition's format.",
        "about.server.store": "Every accepted submission becomes a commit in a private repository at GitHub.",
        "about.server.score": "A process of its own, without network access, compares the predictions with "
        "the hidden classes and writes the leaderboard anew. It shows the numbers on half of the test images "
        "and ranks by all of them.",
        "about.server.draw": "A new run draws the training and test images anew, on the server and from one "
        "seed that no page shows. Every submission counts for the run it arrived in, and each run is ranked "
        "on its own.",
        "about.static": "Everything else is finished files. The pages load one stylesheet and, where something "
        "is checked, drawn or computed, scripts of their own from this address. Nothing comes from other "
        "servers.",
        "about.privacy": "What happens to your data on the way is in the privacy notice.",
        "nav.imprint": "Legal notice",
        "nav.privacy": "Privacy",
        "legal.impressum.description": "Legal notice and contact.",
        "legal.datenschutz.description": "What data this website processes.",
        "nav.terms": "Terms (in German)",
        "only.de": "in German only",
        "only.en": "in English only",
        "home.title": "Competitions",
        "missing.title": "Not found",
        "missing.text": "This page does not exist. Perhaps the address is mistyped, or the page has moved.",
        "missing.home": "Go to the competitions",
        "home.description": "Machine-learning competitions for the course {course}.",
        "home.course_name": "Introduction to Deep Learning",
        "home.page_title": "Competitions for the course {course}",
        "home.about": "compete is a Kaggle-style leaderboard for students: you train a deep-learning "
        "model for a task, submit your predictions and see your rank.",
        "home.leader": "First place: {team}",
        "board.title": "{title} · Leaderboard",
        "board.description": "Leaderboard for the {title} classification challenge ({course}).",
        "board.heading": "Leaderboard",
        "board.empty": "No valid submissions yet — be the first!",
        "board.note": "The numbers are counted on {shown} of the {all} test images, the order follows "
        "all of them. We do not say which images these are.",
        "col.name": "Participant",
        "col.accuracy": "Accuracy",
        "col.f1": "Macro F1",
        "col.hamming": "Hamming accuracy",
        "col.mse": "MSE",
        "col.mae": "MAE",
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
        "err.label": "{n} line(s) with a class column that is not 0 or 1 (first: line {line})",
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
        "format.rule.lines": "Every further line is an index and {n} predictions, separated by commas, nothing "
        "else: no spaces, no quotes, no further column, no blank line.",
        "format.rule.index": "{index} is the number of the test case, a whole number from {first} to {last}. Each "
        "appears exactly once; the order is free.",
        "format.rule.binary": "{column} is the predicted class: {first} or {top}.",
        "format.rule.class": "{column} is the predicted class, a whole number from {first} to {top}.",
        "format.rule.target": "{column} is the predicted value, a decimal number that is finite as a {dtype}, such "
        "as {a}, {b} or {c}.",
        "format.rule.targets": "{first} to {last} are the {d} predicted values, each a decimal number that is finite "
        "as a {dtype}, such as {a}, {b} or {c}.",
        "format.rule.labels": "{first} to {last} are the {k} classes: in each column {one} where the test case has "
        "the class, else {zero}. A test case may have several classes or none.",
        "format.rule.whole": "A whole number is digits only: no sign, no leading zero, no decimal point. So {good} "
        "and not {padded} or {float}.",
        "format.rule.ends": "Lines end with LF or CRLF. The file does not start with a byte order mark.",
        "format.strict": "A file that deviates is rejected. Nothing is corrected silently.",
        "check.title": "Check your submission · {title}",
        "check.description": "Checks a submission file for {title} in your browser, without uploading it.",
        "check.heading": "Check your submission",
        "check.crumb": "Check",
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
        "check.toolarge": "Larger than {kb} kB: no submission is that large, and the service would not "
        "take it. It is not checked here.",
        "submit.title": "Submit · {title}",
        "submit.description": "Submit to {title}: team name, predictions and code.",
        "submit.heading": "Submit",
        "submit.crumb": "Submit",
        "submit.intro": "Pick your predictions and give a team name. A submission appears on the "
        "leaderboard once it has been evaluated.",
        "submit.team": "Team name",
        "submit.team.hint": "Shown publicly on the leaderboard. Take a pseudonym, not your name. "
        "Letters, digits, spaces, - and _, at most {n} characters. Your browser remembers the name for "
        "your next submission.",
        "submit.terms": "I accept the terms of use: I upload no personal data, "
        "I release the code I upload into the public domain, and my browser remembers the team name.",
        "submit.terms.read": "Read the terms of use (in German)",
        "submit.required": "Fields marked * are required.",
        "submit.csv.missing": "The file with the predictions is missing.",
        "submit.team.missing": "The team name is missing.",
        "submit.terms.missing": "Without your consent to the terms of use, no submission goes out.",
        "submit.csv": "Predictions (submission.csv)",
        "submit.csv.hint": "Header {header}, then one line per test case; at most {kb} kB. The file is checked "
        "here in your browser as soon as you have picked it; it is uploaded only with “Submit”.",
        "submit.noscript": "Without JavaScript the file is checked only after you have sent it.",
        "submit.badnote": "You can submit anyway. A rejected file counts towards your submissions per day, though.",
        "submit.checkonly": "Check only, without submitting",
        "submit.optional": "Optional: code and environment",
        "submit.code": "Code",
        "submit.code.hint": "Your code: at most {files} text files, {kb} kB together. No subfolders, "
        "no archives, no weights.",
        "submit.env": "UMGEBUNG.md",
        "submit.env.hint": "Versions, seed, start command and the hardware you trained on. At most {kb} kB.",
        "submit.send": "Submit",
        "run.empty": "The editor is empty.",
        "run.loading": "Loading Pyodide and torch, about {mb} MB the first time …",
        "run.training": "Your code is running: first train …",
        "run.running": "Your code is running: first train, then predict …",
        "run.done": "Done after {seconds} s. {name} has been made and is checked below.",
        "run.failed": "Your code stopped with an error.",
        "run.exit": "Your code ended with status {status}.",
        "run.stopped": "Stopped after {time}.",
        "run.cancelled": "Stopped before your code ran.",
        "run.clock": "Running for {time}.",
        "run.broken": "Pyodide could not be started.",
        "run.missing": "Your file has no function {name}.",
        "run.type": "predict did not return a tensor but {got}.",
        "run.shape": "predict returned the shape {got}. Expected is {want}: one class per test image.",
        "run.shape.target": "predict returned the shape {got}. Expected is {want}: one value per test image.",
        "run.shape.labels": "predict returned the shape {got}. Expected is {want}: one row of zeros and "
        "ones per test image.",
        "run.shape.targets": "predict returned the shape {got}. Expected is {want}: one row of values per test "
        "image.",
        "run.dtype.target": "predict returned a tensor of type {got}. Expected are floating-point numbers.",
        "run.dtype": "predict returned a tensor of type {got}. Expected are whole numbers.",
        "run.env": "The predictions were made in the browser, on the page “Develop”, from the code handed in.",
        "handover.note": "Taken over from “Develop”: {files}. Only your team name is missing.",
        "handover.drop": "Do not take over",
        "develop.crumb": "Develop",
        "develop.title": "Develop · {title}",
        "develop.description": "Write, train and check a model for “{title}” in the browser, without uploading "
        "anything.",
        "develop.heading": "Develop",
        "develop.intro": "Write your model as one Python file with two functions. Your browser trains it on the "
        "training images and lets it predict the test images; that makes the file you submit. Nothing is "
        "uploaded in the process.",
        "develop.noscript": "This page needs JavaScript: your code runs in your browser.",
        "develop.how": "What your code has to do",
        "develop.how.interface": "Your file provides two functions. {train} gets the training images and their "
        "labels and is called once. Then {predict} is called once with the test images and returns a class for "
        "each. What your model has learned is kept by your file itself, for example in a variable of the "
        "module.",
        "develop.how.x": "{x} is a torch tensor of type {xtype} with the shape (n, height, width): the images "
        "from {data}, divided by {scale}, so values from {low} to {high}.",
        "develop.how.x.data": "{x} is a torch tensor of type {xtype} with the shape {shape}: the data from "
        "{data}, as they are.",
        "develop.how.y": "{y} is a tensor of type {ytype} with n entries, the classes from {labels}.",
        "develop.how.y.target": "{y} is a tensor of type {ytype} with n entries, the values from {labels}.",
        "develop.how.y.targets": "{y} is a tensor of type {ytype} of shape {shape}, the values from {labels}.",
        "develop.how.y.labels": "{y} is a tensor of type {ytype} of shape {shape} from {labels}: in each column "
        "1 where the image has the class, else 0.",
        "develop.how.interface.labels": "Your file provides two functions. {train} gets the training images "
        "and their classes and is called once. Then {predict} is called once with the test images and returns "
        "for each which classes it has. What your model has learned is kept by your file itself, for example "
        "in a variable of the module.",
        "develop.how.interface.targets": "Your file provides two functions. {train} gets the training images "
        "and their values and is called once. Then {predict} is called once with the test images and returns "
        "the values of each. What your model has learned is kept by your file itself, for example in a "
        "variable of the module.",
        "develop.how.output.labels": "{predict} returns a tensor of whole numbers of shape {shape}: one row of 0 "
        "and 1 per test image, in the order of the images and of the classes. From it the page writes {csv} "
        "and checks it; you write no file yourself. Nothing is bent into shape: decimals, truth values or "
        "another shape are rejected.",
        "develop.how.output.targets": "{predict} returns a tensor of floating-point numbers of shape {shape}: "
        "one row of values per test image, in the order of the images. From it the page writes {csv} and "
        "checks it; you write no file yourself. Nothing is bent into shape: whole numbers, truth values or "
        "another shape are refused.",
        "develop.how.example.given": "The example model of this challenge, to start from:",
        "develop.eval.run.labels": "In your browser, the page runs your file with these lines. Before them it "
        "checks that {train} and {predict} exist, and after them that {predict} returned a tensor of whole "
        "numbers with one row for each test image. The whole script is {harness}.",
        "develop.eval.run.targets": "In your browser, the page runs your file with these lines. Before them it "
        "checks that {train} and {predict} exist, and after them that {predict} returned a tensor of "
        "floating-point numbers with one row for each test image. The whole script is {harness}.",
        "develop.how.output": "{predict} returns a tensor of whole numbers: one class per test image, in the "
        "order of the images. From it the page writes {csv} and checks it; you write no file yourself. "
        "Nothing is bent into shape: decimals, truth values or another shape are rejected.",
        "develop.how.packages": "This runs Pyodide {pyodide} with Python {python}. With {torch} you get the "
        "real PyTorch {version}, CPU only; there is also {numpy}. Further packages such as torchvision are not "
        "here.",
        "develop.how.speed": "torch computes on one core here, without a graphics card, and is therefore slower "
        "than on your computer. A small network of fully connected layers learns on all training images in a "
        "few seconds per epoch, a small convolutional network in under a minute.",
        "develop.how.limits": "A run takes as long as it needs, and “{stop}” ends it sooner. The page has to "
        "stay open for it; in the background the browser often computes more slowly. Your code has no "
        "network and sees no other files. What it prints is shown below the editor.",
        "develop.how.example": "The smallest valid model learns nothing and predicts class {first} for every image:",
        "develop.how.interface.target": "Your file provides two functions. {train} gets the training images and "
        "their values and is called once. Then {predict} is called once with the test images and returns one "
        "value for every image. What your model learnt, your file keeps itself, for instance in a variable of "
        "the module.",
        "develop.how.output.target": "{predict} returns a tensor of floating-point numbers: one value per test "
        "image, in the order of the images. From it the page writes {csv} and checks it; you write no file "
        "yourself. Nothing is bent into shape: whole numbers, truth values or another shape are refused.",
        "develop.how.example.target": "The smallest valid model learns only the mean of the training values and "
        "predicts it for every image:",
        "develop.eval": "How your code is evaluated",
        "develop.eval.run": "In your browser, the page runs your file with these lines. Before them it checks "
        "that {train} and {predict} exist, and after them that {predict} returned a tensor of whole numbers "
        "with one entry for each test image. The whole script is {harness}.",
        "develop.eval.local": "The same on your own machine, with the real PyTorch: save the lines as {run} "
        "next to {model} and {data}. This command then writes {csv}:",
        "develop.eval.differs": "The command takes the same version of PyTorch as the browser. With the same "
        "seed the same numbers come out, up to the last digits; on a graphics card or with another version they "
        "can differ.",
        "develop.eval.server": "Your code does not run on the server. Only {csv} is scored: the file is "
        "checked for its form and then compared with the hidden classes of the test images. Simplified, with "
        "{labels} standing for the hidden file, which is built like a submission:",
        "develop.eval.run.target": "In your browser, the page runs your file with these lines. Before them it "
        "checks that there are {train} and {predict}, and after them that {predict} returned a tensor of "
        "floating-point numbers with one entry per test image. The whole script is {harness}.",
        "develop.eval.server.target": "Your code does not run on the server. Only {csv} is scored: the file is "
        "checked for its form and then compared with the hidden values of the test images. Simplified, with "
        "{labels} standing for the hidden file, which is built like a submission:",
        "develop.eval.mse": "The number this prints is the MSE: the mean squared error, smaller is better. The "
        "leaderboard shows it for {shown} of the {all} test images; the ranking follows the MSE on all of them.",
        "develop.eval.hamming": "The number this prints is the Hamming accuracy: the share of entries, test image "
        "by test image and class by class, that are right. The leaderboard shows it for {shown} of the {all} "
        "test images; the ranking goes by it on all of them.",
        "develop.eval.holdout.target": "You do not get the values of the test images. To judge a model "
        "beforehand, hold back part of the training images and compare on them the same way; saved as {score}, "
        "the script runs with:",
        "develop.eval.accuracy": "The number this prints is the accuracy: the share of test images with the "
        "right class. The leaderboard shows it for {shown} of the {all} test images; the ranking goes by the "
        "accuracy on all of them.",
        "develop.eval.holdout": "You do not get the classes of the test images. To judge a model beforehand, "
        "hold back a part of the training images and compare on them in the same way; saved as {score}, the "
        "script runs with:",
        "develop.editor": "Your code ({name})",
        "develop.keys": "The tab key indents; Esc and then Tab leaves the editor. Your code stays in this tab "
        "even if you reload the page; it is stored only in your browser.",
        "develop.copy": "Copy",
        "develop.take": "Start from the example",
        "develop.taken": "The example is in the editor now.",
        "develop.copied": "There is code in the editor already: the example is on the clipboard.",
        "develop.nocopy": "The clipboard cannot be reached. Select the example and copy it by hand.",
        "develop.save": "Save the code as a file",
        "develop.file": "Load your own file",
        "develop.file.hint": "A Python file from your computer, at most {kb} kB. It is read into the editor, "
        "not uploaded.",
        "develop.dirty": "There is code in the editor already. Empty the editor if you want to replace it.",
        "develop.toolarge": "The file is too large.",
        "develop.unreadable": "The file could not be read.",
        "develop.go": "Train and predict",
        "develop.stop": "Stop",
        "develop.go.hint": "Ctrl+Enter in the editor starts it as well. The first time, the browser loads about {mb} MB.",
        "develop.next": "Go on to submit",
        "develop.next.hint": "Your code, {csv} and a note on the environment go into the form with you. "
        "Nothing is sent before you send it there.",
        "option.data": "Data",
        "option.data.training": "Images for training and test ({name})",
        "option.data.sample": "Sample submission (sample_submission.csv)",
        "option.data.pending": "Training data and test images are not here yet.",
        "option.data.text": "{train} training images with labels and {test} test images without, as a NumPy archive.",
        "option.data.go": "Format and all images",
        "option.data.class": "Class {cls}: {name}",
        "option.data.preview": "{n} training images of class {cls} ({name})",
        "option.data.first": "The first {n} training images",
        "data.title": "Data · {title}",
        "data.description": "The images of {title}: a preview, the format of the file, and all images to "
        "page through.",
        "data.heading": "Data",
        "data.crumb": "Data",
        "data.intro": "First a look at a few images, then the files and their format, and below all images "
        "to page through.",
        "data.preview": "Preview",
        "data.preview.note": "The first {n} training images of each class, enlarged.",
        "data.preview.plain": "The first {n} training images, enlarged.",
        "data.files": "Files",
        "data.files.size": "{mb} MB",
        "data.license": "The images are under the licence {license}. Whoever passes them on or uses them "
        "in a piece of work names {holder} and the licence.",
        "data.dataset": "{train} training images with labels and {test} test images without, {height} × "
        "{width} pixels each, as a NumPy archive: the data of the competition “{title}” for the lecture "
        "“{course}”, run {n}.",
        "data.develop": "On the page “Develop” your code gets the same images as {xtype}, divided by "
        "{scale}, and the labels as {ytype}.",
        "data.browse": "All images",
        "data.browse.intro": "To page through them, your browser loads the file with all images, {mb} MB. "
        "Nothing is uploaded.",
        "data.browse.load": "Load all images",
        "data.browse.noscript": "Paging through the images needs JavaScript.",
        "data.browse.loading": "Loading: {mb} MB …",
        "data.browse.unpacking": "Unpacking …",
        "data.browse.failed": "The file could not be loaded.",
        "data.browse.unsupported": "Your browser cannot unpack the file. Use a current browser or download "
        "the file.",
        "data.browse.broken": "The file is not built as expected.",
        "data.browse.set": "Set",
        "data.browse.train": "Training ({n} images, with labels)",
        "data.browse.test": "Test ({n} images, no labels)",
        "data.browse.class": "Class",
        "data.browse.all": "all",
        "data.browse.prev": "Back",
        "data.browse.next": "Next",
        "data.browse.jump": "Go to index",
        "data.browse.where": "Page {page} of {pages} ({n} images)",
        "data.browse.none": "No images.",
        "data.browse.legend.train": "Under each image, its index in {x} on the left and its class from {y} on "
        "the right. A click enlarges an image.",
        "data.browse.legend.test": "Under each image, its index in {x}: the {index} of a submission. There are "
        "no labels for the test images. A click enlarges an image.",
        "data.browse.picture": "Image {index}",
        "data.browse.picture.class": "Image {index}, class {cls} ({name})",
        "option.develop": "Develop",
        "option.develop.text": "Write your model in the browser or load your file: two functions, train and "
        "predict. Training and predicting happen in your browser.",
        "option.develop.go": "Open the editor",
        "option.develop.file": "Load your own file",
        "option.develop.example": "Start from the example",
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
        "rule.delay": "A submission is evaluated shortly after it arrives. Until then your file has arrived "
        "but is not on the leaderboard yet.",
        "rule.public": "What becomes public: the team name, the scores and the time. Not your predictions.",
        "rule.private": "Submissions are kept in a private repository at GitHub. The repository will not be "
        "made public.",
        "rule.code": "Code you upload is released into the public domain. We may publish the code of the "
        "winning solution, for example at the end of a term; there is no claim to that.",
        "rule.nopersonal": "Upload no personal data, not in comments or file names either.",
        "rule.voluntary": "Taking part is voluntary and not expected. The competition is an extra offer for "
        "practising programming and has no influence on exams or grades.",
        "rule.nowarranty": "The competition comes without warranty and without prizes. We may change team names "
        "and delete submissions, for example on signs of misuse.",
        "rule.winner": "For the winner we check by hand that the submitted code produces the submitted file. "
        "So hand in your code as well, even though it is listed under “Optional” here.",
        "result.title": "{heading} · {title}",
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
        "sub.foreign": "The submission did not come from the form of this site.",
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
class Run:
    """One run of a competition (DEVELOPMENT_PLAN.md §40): its number, and since when it counts,
    in UTC (None for run 1, which always did). What may be said of a run anywhere; its seeds are
    never part of it (service/runs.py keeps them)."""

    number: int = 1
    since: str | None = None
    # When it ended without a next one, in UTC: a challenge whose generator changed (§47.3).
    until: str | None = None

    def as_json(self) -> dict:
        found: dict = {"run": self.number, "since": self.since}
        if self.until is not None:
            found["until"] = self.until
        return found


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
    return {
        lang: f"/{slug}/" if i == 0 else f"/{slug}/{lang}/"
        for i, lang in enumerate(languages)
    }


def check_paths(slug: str, languages: tuple[str, ...]) -> dict[str, str]:
    """language -> path of the competition's check page, one level under the competition page."""
    return {
        lang: f"{path}check/"
        for lang, path in competition_paths(slug, languages).items()
    }


def submit_paths(slug: str, languages: tuple[str, ...]) -> dict[str, str]:
    """language -> path of the competition's submit page, one level under the competition page."""
    return {
        lang: f"{path}submit/"
        for lang, path in competition_paths(slug, languages).items()
    }


def develop_paths(slug: str, languages: tuple[str, ...]) -> dict[str, str]:
    """language -> path of the competition's page to develop on, one level under its page."""
    return {
        lang: f"{path}develop/"
        for lang, path in competition_paths(slug, languages).items()
    }


def data_paths(slug: str, languages: tuple[str, ...]) -> dict[str, str]:
    """language -> path of the competition's data page, one level under its page: what the
    pictures look like, how their file is built, and all of them to page through. The published
    files lie under the first of these paths, next to the page."""
    return {
        lang: f"{path}data/"
        for lang, path in competition_paths(slug, languages).items()
    }


def about_path(lang: str) -> str:
    """The page that says what runs where, in *lang*: next to the landing page of that
    language, under a word of that language."""
    return {"de": "/ueber/", "en": "/en/about/"}[lang]


def missing_path(lang: str) -> str:
    """Where the page lies that the server answers with when an address leads nowhere. The role
    picks the language by the address that was asked for (DEVELOPMENT_PLAN.md §31)."""
    return f"{home_path(lang)}404.html"


def api_path(slug: str) -> str:
    """Where the submit form posts to. The service answers there; everything else is static."""
    return f"/api/{slug}/submit"


def in_language(text: str, text_lang: str, page_lang: str) -> str:
    """Escaped *text*, marked with its own language where the page around it speaks another."""
    return (
        esc(text)
        if text_lang == page_lang
        else f'<span lang="{text_lang}">{esc(text)}</span>'
    )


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
    # distribution (18 MB).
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
        anschrift=tuple(
            part.strip() for part in env["SITE_ANSCHRIFT"].split("|")
        ),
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
        links.append(
            f'<link rel="alternate" hreflang="x-default" href="{esc(site.origin + fallback)}">'
        )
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
    return f'<nav class="lang" aria-label="{esc(t(lang, "lang.label"))}">{listed_links(items)}</nav>'


def listed_links(items: Sequence[str], tag: str = "ul") -> str:
    """Links as the list they are, so a screen reader says how many there are. The dot or slash
    between them is the stylesheet's, and it is not read out (DEVELOPMENT_PLAN.md §42.3 Nr. 1)."""
    return (
        f"<{tag}>" + "".join(f"<li>{item}</li>" for item in items) + f"</{tag}>"
    )


def crumbs(
    lang: str,
    trail: Sequence[tuple[str, str]],
    here: tuple[str, str] | None = None,
) -> str:
    """Where a page stands: the way down from the home page, *trail* as (address, text), and the
    page itself as the last link, marked as the current one (§42.3 Nr. 10). A page that is
    no step of its own (an answer, a page of the moderation) has no *here*. Texts are plain
    and escaped here."""
    items = [f'<a href="{esc(href)}">{esc(text)}</a>' for href, text in trail]
    if here:
        href, text = here
        items.append(
            f'<a href="{esc(href)}" aria-current="page">{esc(text)}</a>'
        )
    return (
        f'<nav class="crumbs" aria-label="{esc(t(lang, "crumbs.label"))}">'
        f"{listed_links(items, 'ol')}</nav>"
    )


def code_block(text: str, ident: str = "", tag: str = "code") -> str:
    """Code or a program's output as a block that scrolls sideways by itself, and that the
    keyboard can reach, so it can scroll there too (§42.3 Nr. 9). *text* is plain."""
    named = f' id="{ident}"' if ident else ""
    return f'<pre{named} tabindex="0"><{tag}>{esc(text)}</{tag}></pre>'


# Where the terms of use stand, German only.
TERMS_PATH = "/nutzungsbedingungen/"
# Imprint and privacy, in each language of the site (DEVELOPMENT_PLAN.md §43.2). The German text
# lies in texte/, the English one in texte/en/, under the same file names.
LEGAL_PATHS = {
    "impressum": {"de": "/impressum/", "en": "/en/imprint/"},
    "datenschutz": {"de": "/datenschutz/", "en": "/en/privacy/"},
}


def legal_path(name: str, lang: str) -> str:
    """Where the legal text *name* (impressum, datenschutz) stands in *lang*."""
    return LEGAL_PATHS[name][lang]


# The sharing card every page names for Open Graph (brand.card(), drawn by tools/build.py),
# and the locale each language announces there.
CARD_PATH = "/assets/og-card.png"


def card_path(slug: str, lang: str) -> str:
    """The sharing card of a competition in *lang*: its title and pictures (DEVELOPMENT_PLAN.md
    §44). Every page of the competition in that language names it."""
    return f"/{slug}/og-card-{lang}.png"


def competition_card(competition: Competition, lang: str) -> tuple[str, str]:
    """(path, alt text) of the card a page of *competition* in *lang* names."""
    return card_path(competition.slug, lang), t(
        lang, "og.alt.competition", title=competition.title[lang]
    )


OG_LOCALES = {"de": "de_DE", "en": "en_US"}
# Where security.txt lies (RFC 9116), and until when it holds: a test warns weeks before.
SECURITY_TXT = "/.well-known/security.txt"
SECURITY_EXPIRES = "2027-11-01T00:00:00Z"


def open_graph(
    site: Site,
    lang: str,
    path: str,
    title: str,
    description: str,
    alternates: dict[str, str],
    card: tuple[str, str] | None = None,
) -> str:
    """The Open Graph tags of a page: what a link shows when it is pasted into a messenger. Like
    canonical and hreflang they know no relative form, so they are the only other absolute
    addresses on the site; tools/build.py reads them back from the built pages. *card* is the
    path and alt text of the page's card: a competition's own (competition_card()), or the
    site's where it is None."""
    image, alt = card or (CARD_PATH, t(lang, "og.alt"))
    width, height = brand.CARD
    tags = [
        ("property", "og:type", "website"),
        ("property", "og:site_name", site.host),
        ("property", "og:locale", OG_LOCALES[lang]),
        *(
            ("property", "og:locale:alternate", OG_LOCALES[code])
            for code in LANG_NAMES
            if code in alternates and code != lang
        ),
        ("property", "og:url", site.origin + path),
        ("property", "og:title", title),
        ("property", "og:description", description),
        ("property", "og:image", site.origin + image),
        ("property", "og:image:type", "image/png"),
        ("property", "og:image:width", str(width)),
        ("property", "og:image:height", str(height)),
        ("property", "og:image:alt", alt),
        ("name", "twitter:card", "summary_large_image"),
    ]
    return "\n".join(
        f'<meta {kind}="{key}" content="{esc(value)}">'
        for kind, key, value in tags
    )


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


# The repository of this site, public since 2026-12-21. Linked in the footer of every page.
SOURCE_URL = "https://github.com/konradvoelkel/compete"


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
    card: tuple[str, str] | None = None,
    refresh: tuple[int, str] | None = None,
) -> str:
    """Wrap *body* (trusted HTML) into the full page at *path*. *card*: the sharing card it
    names, where it is not the site's (open_graph()). *refresh*: (seconds, own path) to load
    after that many seconds, by the browser and without a script; only the moderation page
    uses it, while the server works on something it asked for (DEVELOPMENT_PLAN.md §45.3).

    *alternates* maps language -> path for every language this page exists in, itself included.

    No inline style and no inline script: the CSP forbids both, and tests/test_build.py checks
    every built page for it. *scripts* names own files to load with defer, and only the check
    page uses it (DEVELOPMENT_PLAN.md §18.2) -- hence the two CSP matchers in the compete role:
    the narrow line for every script-free page, a second one for this one.
    """
    for src in scripts:
        if not src.startswith("/") or src.startswith("//"):
            raise ValueError(
                f"page(): script must be an own absolute path, got {src!r}"
            )
    if refresh is not None and (
        not refresh[1].startswith("/") or refresh[1].startswith("//")
    ):
        raise ValueError(
            f"page(): refresh must lead to an own absolute path, got {refresh[1]!r}"
        )
    alternates = alternates or {lang: path}
    robots = f"\n{ROBOTS_META}" if site.staging else ""
    if refresh is not None:
        robots += f'\n<meta http-equiv="refresh" content="{refresh[0]}; url={esc(refresh[1])}">'
    # What stands above every page: the note that the site is a preview, and the way to the
    # other language. Outside <main>, in the page's banner, so nothing on the page is outside
    # a landmark (§42.3 Nr. 1).
    top = [
        part
        for part in (
            f"<div {BANNER_CLASS}>{esc(t(lang, 'banner'))}</div>"
            if site.staging
            else "",
            switcher(lang, alternates),
        )
        if part
    ]
    banner = (
        '\n<header class="top">\n' + "\n".join(top) + "\n</header>"
        if top
        else ""
    )
    note = f"<p>{footer}</p>\n" if footer else ""
    legal = "" if lang == LEGAL_LANG else f' hreflang="{LEGAL_LANG}"'
    script_tags = "".join(
        f'\n<script src="{esc(src)}" defer></script>' for src in scripts
    )
    nav = listed_links(
        [
            f'<a href="{home_path(lang)}">{esc(site.host)}</a>',
            f'<a href="{about_path(lang)}">{esc(t(lang, "nav.about"))}</a>',
            f'<a href="{legal_path("impressum", lang)}">{esc(t(lang, "nav.imprint"))}</a>',
            f'<a href="{legal_path("datenschutz", lang)}">{esc(t(lang, "nav.privacy"))}</a>',
            # The terms exist only together with the form (tools/build.py, TERMS).
            *(
                [
                    f'<a href="{TERMS_PATH}"{legal}>{esc(t(lang, "nav.terms"))}</a>'
                ]
                if site.submit
                else []
            ),
            f'<a href="{SOURCE_URL}">{esc(t(lang, "nav.source"))}</a>',
        ]
    )
    return f"""<!doctype html>
<html lang="{esc(lang)}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">{robots}
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
{head_links(site, path, alternates)}
{open_graph(site, lang, path, title, description, alternates, card)}
<link rel="stylesheet" href="/assets/style.css">
{ICON_LINKS}{script_tags}
</head>
<body>{banner}
<main>
{body}
</main>
<footer>
{note}<nav aria-label="{esc(t(lang, "nav.label"))}">{nav}</nav>
</footer>
</body>
</html>
"""


# The validator speaks English on every page (DEVELOPMENT_PLAN.md §1.8, §18.4).
VALIDATOR_LANG = "en"
# The command the pages print, in every language (tests/test_i18n.py pins it), followed by the
# contract of the competition (cli_line()).
CLI_EXAMPLE = "node validate.js submission.csv"


def cli_line(contract: Contract) -> str:
    """The command that checks a file against *contract* on one's own machine: the contract
    named in full, so that it is right for every competition, also one the validator's own
    table does not know (§43.7)."""
    if contract.value_key == "target":
        told = "--regression"
        if contract.targets != 1:
            told += f" --targets {contract.targets}"
        if contract.dtype != "float32":
            told += f" --dtype {contract.dtype}"
    else:
        told = f"--classes {contract.classes}"
        if contract.value_key == "label":
            told += " --inclusive"
    return f"{CLI_EXAMPLE} --rows {contract.rows} {told}"


def format_section(contract: Contract, lang: str) -> str:
    """The contract of a submission file in words, with an example: the heading, what the file
    is, its rules one by one. The same section stands on the competition's page and on its check
    page, and every number and name in it comes from the contract.
    """

    def say(key: str, **shown: object) -> str:
        """A sentence of the catalogue, with what it names set as code."""
        code = {
            name: f"<code>{esc(value)}</code>" for name, value in shown.items()
        }
        return esc(STRINGS[lang][key]).format(**code)

    last = contract.rows - 1
    columns = contract.columns
    width = contract.width
    sample: list[str]
    if contract.value_key == "class":
        key = (
            "format.rule.binary"
            if contract.classes == 2
            else "format.rule.class"
        )
        value = say(
            key, column=contract.column, first=0, top=contract.classes - 1
        )
        sample = ["1", "0", str(contract.classes - 1), "1"]
    elif contract.value_key == "label":
        value = say(
            "format.rule.labels",
            first=columns[0],
            last=columns[-1],
            k=contract.classes,
            one=1,
            zero=0,
        )
        sample = [
            ",".join(str((at + turn) % 2) for at in range(width))
            for turn in (0, 1)
        ] + [",".join("0" * width), ",".join("1" * width)]
    else:
        # The lines show what a number may look like; the sentence above says the rest, the minus
        # sign included. No negative value here: most targets (an area, a count) have none.
        values = ["12.5", "3", "0.25", "1.5e2"]
        if width == 1:
            value = say(
                "format.rule.target",
                column=contract.column,
                dtype=contract.dtype,
                a="-1.5",
                b="3",
                c="2.5e-3",
            )
            sample = values
        else:
            value = say(
                "format.rule.targets",
                first=columns[0],
                last=columns[-1],
                d=width,
                dtype=contract.dtype,
                a="-1.5",
                b="3",
                c="2.5e-3",
            )
            sample = [
                ",".join(values[(at + turn) % 4] for at in range(width))
                for turn in range(4)
            ]
    rules_list = [
        say("format.rule.header", header=contract.header),
        say("format.rule.line")
        if width == 1
        else say("format.rule.lines", n=width),
        say("format.rule.index", index="index", first=0, last=last),
        value,
        say("format.rule.whole", good="7", padded="07", float="7.0"),
        say("format.rule.ends"),
    ]
    example = [
        contract.header,
        f"0,{sample[0]}",
        f"1,{sample[1]}",
        f"2,{sample[2]}",
        "…",
        f"{last},{sample[3]}",
    ]
    items = "\n".join(f"<li>{item}</li>" for item in rules_list)
    return f"""<h2>{esc(t(lang, "format.heading"))}</h2>
<p>{say("format.intro", lines=contract.lines, rows=contract.rows)}</p>
{code_block(chr(10).join(example))}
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
    slug = competition.slug
    title = competition.title[lang]
    comp = competition_paths(slug, competition.languages)[lang]
    paths = check_paths(slug, competition.languages)

    contract = competition.contract
    attrs = check_attributes(lang, contract)

    trail = crumbs(
        lang,
        [(home_path(lang), site.host), (comp, slug)],
        (paths[lang], t(lang, "check.crumb")),
    )
    body = f"""<header>
{trail}
<h1>{esc(t(lang, "check.heading"))}</h1>
<p>{esc(t(lang, "check.intro"))}</p>
</header>

<div id="check" {attrs}>
<p><label for="csv">{esc(t(lang, "check.pick"))}</label>
<input id="csv" type="file" accept=".csv,text/csv"></p>
<div id="result" role="status"></div>
</div>

<noscript><p>{esc(t(lang, "check.noscript"))}</p></noscript>

{format_section(contract, lang)}

<p>{esc(t(lang, "check.same"))}</p>
<p>{esc(t(lang, "check.cli"))}</p>
{code_block(cli_line(competition.contract))}"""

    return page(
        site,
        card=competition_card(competition, lang),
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
        # A file larger than any submission is not read (§42.3 Nr. 27): the service's limit.
        "max": str(rules.CSV_MAX),
        "toolarge": t(lang, "check.toolarge", kb=rules.kb(rules.CSV_MAX)),
        # The language of the validator's own messages (§1.8), for the list that shows them.
        "messages": VALIDATOR_LANG,
    }
    if bad_note:
        data["badnote"] = bad_note
    return " ".join(f'data-{key}="{esc(value)}"' for key, value in data.items())


# Where the pinned distribution lies in the built tree, and the worker that runs code in it.
PYODIDE_PATH = "/pyodide/"
RUNNER_PATH = "/assets/runner.js"
HARNESS_PATH = "/assets/harness.py"
# The name a model has: in the editor, in the worker, and as a file of the submission.
MODEL_NAME = "model.py"
PREDICTIONS_NAME = "submission.csv"
# What web/harness.py hands to train() and predict(); a test holds these against that file.
X_DTYPE = "float32"
Y_DTYPE = "int64"
# y and what predict() returns in a regression (§43.7).
TARGET_DTYPE = "float32"
# y where each of k classes is there or not: rows of 0 and 1 (§47.2).
LABELS_DTYPE = "float32"
X_SCALE = 255


def regression(contract: Contract) -> bool:
    return contract.column == "target"


def phrase(lang: str, key: str, contract: Contract) -> str:
    """The key of a sentence for *contract*: its variant for a regression (".target"), where
    the catalogue has one, else the sentence itself."""
    variants: tuple[str, ...] = ()
    if contract.value_key == "label":
        variants = (".labels",)
    elif contract.value_key == "target":
        variants = (
            (".targets", ".target") if contract.width > 1 else (".target",)
        )
    for variant in variants:
        if f"{key}{variant}" in STRINGS[lang]:
            return f"{key}{variant}"
    return key


# Where the real PyTorch for Pyodide comes from (tools/pyodide_files.py, DEVELOPMENT_PLAN.md §38).
TORCH_SOURCE = "github.com/mmtftr/pyodide-pytorch"
# What web/develop.js says about a run, and what it fills in itself, per run.
RUN_STATES = {
    "empty": (),
    "loading": ("mb",),
    "training": (),
    "running": (),
    "done": ("seconds", "name"),
    "failed": (),
    "exit": ("status",),
    "stopped": ("time",),
    "cancelled": (),
    "clock": ("time",),
    "broken": (),
    "missing": ("name",),
    "type": ("got",),
    "shape": ("got", "want"),
    "dtype": ("got",),
    "env": (),
}
# What it says about the editor: a file that is not taken, code that is not overwritten.
EDITOR_STATES = ("dirty", "toolarge", "unreadable", "taken", "copied", "nocopy")


# The names the page "Develop" gives the two scripts it shows, and the stand-in for the hidden
# labels in the second one. The labels' real place is nobody's business.
RUN_NAME = "run.py"
SCORE_NAME = "score.py"
LABELS_NAME = "labels.csv"


def data_name(competition: Competition, run: Run = Run()) -> str:
    """The name the file of pictures is saved under, with its run: geomforms1-run2.npz
    (DEVELOPMENT_PLAN.md §40.5). Its address stays the same in every run, for scripts that
    fetch it and for the pages that read it in the browser; the browser's download and every
    line a page shows that loads the file give it this name instead. So a file of an earlier
    run, still lying under its own name, does not open where a page loads the current one.
    Requires a competition with pictures; raises ValueError otherwise."""
    pictures = competition.training
    if not pictures:
        raise ValueError("data_name(): the competition has no pictures")
    stem, dot, suffix = pictures.rsplit("/", 1)[-1].rpartition(".")
    return (
        f"{stem}-run{run.number}.{suffix}"
        if dot
        else f"{suffix}-run{run.number}"
    )


def run_script(competition: Competition, run: Run = Run()) -> str:
    """The lines a model is run with, as a script for one's own machine: what web/harness.py
    does in the browser between loading the pictures and writing the file, with this
    competition's names and numbers, and without its checks of what predict() returned. The
    page shows it; a test runs it next to the harness and compares the two files. It loads the
    pictures of *run* under the name they are saved under (data_name()). Requires a
    competition with pictures; raises ValueError otherwise."""
    if not competition.training:
        raise ValueError("run_script(): the competition has no pictures")
    name = data_name(competition, run)
    x_train, y_train, x_test = PICTURE_ARRAYS
    module = MODEL_NAME.removesuffix(".py")
    contract = competition.contract
    # A class is written as the whole number it is, a value as the float32 it is, a row of them
    # joined by commas (web/harness.py).
    target = regression(contract)
    y_dtype = TARGET_DTYPE if target else Y_DTYPE
    if contract.value_key == "label":
        y_dtype = LABELS_DTYPE
    one = "np.float32(value)" if target else "int(value)"
    if contract.width == 1:
        written = (
            f'f"{{index}},{{{one}}}\\n" for index, value in enumerate(values)'
        )
    else:
        joined = f"','.join(str({one}) for value in row)"
        written = f'f"{{index}},{{{joined}}}\\n"\n        for index, row in enumerate(values)'
    # Pictures (bytes) come divided by 255, any other number type as it is (§47.2).
    scale = f" / {X_SCALE}" if competition.pixels == "uint8" else ""
    return f'''import numpy as np
import torch

import {module}

with np.load("{name}") as archive:
    {x_train} = torch.tensor(archive["{x_train}"].astype("{X_DTYPE}"){scale})
    {y_train} = torch.tensor(archive["{y_train}"].astype("{y_dtype}"))
    {x_test} = torch.tensor(archive["{x_test}"].astype("{X_DTYPE}"){scale})

{module}.train({x_train}, {y_train})
values = {module}.predict({x_test}).numpy()

with open("{PREDICTIONS_NAME}", "w", encoding="utf-8", newline="\\n") as stream:
    stream.write("{contract.header}\\n")
    stream.writelines(
        {written}
    )
'''


def score_script(competition: Competition) -> str:
    """How a submission is scored, simplified to its one comparison: the predictions and the
    labels, each put in the order of the index, and the share of places where they agree (or
    the mean squared error of a regression). The page shows it; a test holds its number against
    the evaluator's first metric."""
    contract = competition.contract
    index = contract.header.split(",")[0]
    compared = (
        "((pred - truth) ** 2).mean()"
        if regression(contract)
        else "(pred == truth).mean()"
    )
    # One column of predictions as a series; several as a table without its index.
    chosen = (
        f'["{contract.column}"]'
        if contract.width == 1
        else f'.drop("{index}").to_numpy()'
    )
    return f'''import polars as pl

pred = pl.read_csv("{PREDICTIONS_NAME}").sort("{index}"){chosen}
truth = pl.read_csv("{LABELS_NAME}").sort("{index}"){chosen}
print({compared})
'''


def uv_line(script: str, name: str) -> str:
    """The command that runs *script*, saved as *name*, with uv and nothing installed
    beforehand: one --with for each package the script imports that is not a file next to it
    (the model) and not Python's own. torch comes at the version the browser runs, so that the
    same seed gives the same numbers at home (DEVELOPMENT_PLAN.md §38)."""
    pinned = {"torch": f"torch=={pyodide_files.TORCH_VERSION}"}
    packages = sorted(
        pinned.get(package, package)
        for package in (
            {"np": "numpy", "pl": "polars"}.get(words[-1], words[1])
            for words in (line.split() for line in script.splitlines())
            if words[:1] == ["import"]
            and words[1] != MODEL_NAME.removesuffix(".py")
        )
    )
    return " ".join(
        ["uv", "run", *(f"--with {package}" for package in packages), name]
    )


def evaluated(competition: Competition, lang: str, run: Run = Run()) -> str:
    """The second fold of the page "Develop": how a model is run, how to do the same at home,
    and how the file it wrote is scored, for the pictures of *run*. Trusted HTML."""
    contract = competition.contract

    def code(value: object) -> str:
        return f"<code>{esc(value)}</code>"

    def say(key: str, **shown: str) -> str:
        return esc(STRINGS[lang][key]).format(**shown)

    script, score = run_script(competition, run), score_script(competition)
    harness = (
        f'<a href="{HARNESS_PATH}">{esc(HARNESS_PATH.rsplit("/", 1)[-1])}</a>'
    )
    parts = [
        f"<p>{say(phrase(lang, 'develop.eval.run', contract), train=code('train'), predict=code('predict'), harness=harness)}</p>",
        code_block(script, "run-script"),
        "<p>"
        + say(
            "develop.eval.local",
            run=code(RUN_NAME),
            model=code(MODEL_NAME),
            data=code(data_name(competition, run)),
            csv=code(PREDICTIONS_NAME),
        )
        + "</p>",
        code_block(uv_line(script, RUN_NAME)),
        f"<p>{say('develop.eval.differs')}</p>",
        f"<p>{say(phrase(lang, 'develop.eval.server', contract), csv=code(PREDICTIONS_NAME), labels=code(LABELS_NAME))}</p>",
        code_block(score, "score-script"),
        "<p>"
        + say(
            {
                "class": "develop.eval.accuracy",
                "label": "develop.eval.hamming",
                "target": "develop.eval.mse",
            }[contract.value_key],
            shown=str(contract.rows // 2),
            all=str(contract.rows),
        )
        + "</p>",
        f"<p>{say(phrase(lang, 'develop.eval.holdout', contract), score=code(SCORE_NAME))}</p>",
        code_block(uv_line(score, SCORE_NAME)),
    ]
    return (
        '<details class="how" id="evaluated">\n'
        f"<summary>{esc(t(lang, 'develop.eval'))}</summary>\n"
        + "\n".join(parts)
        + "\n</details>"
    )


def about_page(site: Site, *, lang: str, numpy: str = "") -> str:
    """The page that says what happens technically: the way of a submission, what runs in the
    browser, what does not, and what runs on the server. Every version it names comes from
    tools/pyodide_files.py; *numpy* is the version of the wheel the lock file pins, said only
    where the site runs code. What the site does not have (no form, no code in the browser)
    the page does not talk about."""

    def code(value: object) -> str:
        return f"<code>{esc(value)}</code>"

    def say(key: str, **shown: str) -> str:
        return esc(STRINGS[lang][key]).format(**shown)

    def listed(*sentences: str) -> str:
        return (
            "<ul>\n" + "\n".join(f"<li>{s}</li>" for s in sentences) + "\n</ul>"
        )

    way = [say("about.way.data"), say("about.way.file")]
    if site.submit:
        way += [say("about.way.submit"), say("about.way.board")]
    steps = "<ol>\n" + "\n".join(f"<li>{step}</li>" for step in way) + "\n</ol>"

    browser = [say("about.browser.check")]
    not_here = ""
    licences = ""
    if site.pyodide:
        browser += [
            say(
                "about.browser.pyodide",
                pyodide=esc(pyodide_files.VERSION),
                python=esc(pyodide_files.PYTHON),
                mb=str(pyodide_files.DOWNLOAD_MB),
            ),
            say("about.browser.numpy", numpy=code("numpy"), version=esc(numpy)),
            say(
                "about.browser.torch",
                torch=code("import torch"),
                version=esc(pyodide_files.TORCH_VERSION),
                source=esc(TORCH_SOURCE),
                sympy=code("sympy"),
                typing=code("typing-extensions"),
            ),
        ]
        licences = (
            f"<h2>{esc(t(lang, 'about.licences'))}</h2>\n"
            f"<p>{say('about.licences.text', pyodide=esc(pyodide_files.VERSION))} "
            f'<a href="{PYODIDE_PATH}{pyodide_files.LICENSES}">'
            f"{say('about.licences.file')}</a></p>\n\n"
        )
        not_here = (
            f"<h2>{esc(t(lang, 'about.not'))}</h2>\n"
            + listed(
                say(
                    "about.not.torch",
                    cuda=code("torch.cuda"),
                    compile=code("torch.compile"),
                    func=code("torch.func"),
                ),
                say("about.not.packages"),
                say("about.not.hardware"),
                say("about.not.net"),
                say("about.not.time"),
                say(
                    "about.not.notebook",
                    pip=code("!pip install"),
                    magic=code("%matplotlib"),
                ),
            )
            + "\n\n"
        )

    server = ""
    if site.submit:
        server = (
            f"<h2>{esc(t(lang, 'about.server'))}</h2>\n"
            + listed(
                say("about.server.service"),
                say("about.server.store"),
                say("about.server.score"),
                say("about.server.draw"),
            )
            + "\n\n"
        )
    body = f"""<header>
{crumbs(lang, [(home_path(lang), site.host)], (about_path(lang), t(lang, "nav.about")))}
<h1>{mark()}{esc(t(lang, "about.title"))}</h1>
<p>{say("about.intro")}</p>
</header>

<h2>{esc(t(lang, "about.way"))}</h2>
{steps}

<h2>{esc(t(lang, "about.browser"))}</h2>
{listed(*browser)}

{not_here}{licences}{server}<p>{say("about.static")}</p>
<p><a href="{legal_path("datenschutz", lang)}">{say("about.privacy")}</a></p>"""
    return page(
        site,
        lang=lang,
        path=about_path(lang),
        alternates={code_: about_path(code_) for code_ in SITE_LANGS},
        title=f"{t(lang, 'about.title')} · {site.host}",
        description=t(lang, "about.description"),
        body=body,
    )


def develops(site: Site, competition: Competition) -> bool:
    """Whether the competition has a page to develop on: the site runs code (PYODIDE in
    site.env), and the competition has pictures to train on and an example to start from."""
    return bool(site.pyodide and competition.training and competition.example)


def coded(lang: str, key: str, **shown: object) -> str:
    """A sentence of the catalogue as HTML, with what it names set as code."""
    code = {name: f"<code>{esc(value)}</code>" for name, value in shown.items()}
    return esc(STRINGS[lang][key]).format(**code)


def develop_page(
    site: Site,
    *,
    competition: Competition,
    lang: str,
    example: str,
    run: Run = Run(),
) -> str:
    """The page to develop a model on, for one competition, in one language (DEVELOPMENT_PLAN.md
    §27): what a model has to provide, an editor with *example* to start from, and a button
    that trains and predicts in the browser, in Pyodide. Nothing is uploaded here; the code
    and the file it made go to the submit page in the browser's own storage, if the visitor
    goes on.

    Like the check page, it carries every word, address and number its script needs as data-*:
    web/develop.js has no text and no rule of its own. The written file is checked on the spot
    by web/check.js with tools/validate.js, as on the check page.
    """
    pictures = competition.training
    if not pictures:
        raise ValueError(
            "develop_page(): the competition has no pictures to train on"
        )
    slug = competition.slug
    title = competition.title[lang]
    comp = competition_paths(slug, competition.languages)[lang]
    paths = develop_paths(slug, competition.languages)
    contract = competition.contract
    # The name the runner gives the fetched file inside Pyodide, for the harness; the page
    # says the saved name (data_name()), which carries the run.
    fetched = pictures.rsplit("/", 1)[-1]
    mb = pyodide_files.DOWNLOAD_MB

    data = {
        "slug": slug,
        "worker": RUNNER_PATH,
        "pyodide": PYODIDE_PATH,
        "harness": HARNESS_PATH,
        "torch": PYODIDE_PATH + pyodide_files.TORCH,
        "model": MODEL_NAME,
        "csv": PREDICTIONS_NAME,
        "header": contract.header,
        "data-name": fetched,
        "data-url": f"/{slug}/{pictures}",
        "packages": " ".join(pyodide_files.PACKAGES),
        "csv-max": rules.CSV_MAX,
        "code-max": rules.CODE_MAX,
        "mb": mb,
        **{
            key: t(
                lang,
                phrase(lang, f"run.{key}", contract),
                **{name: "{" + name + "}" for name in names},
            )
            for key, names in RUN_STATES.items()
        },
        **{f"editor-{key}": t(lang, f"develop.{key}") for key in EDITOR_STATES},
    }
    attrs = " ".join(
        f'data-{key}="{esc(value)}"' for key, value in data.items()
    )

    train, predict = "train(x, y)", "predict(x)"
    how = [
        coded(
            lang,
            phrase(lang, "develop.how.interface", contract),
            train=train,
            predict=predict,
        ),
        coded(
            lang,
            "develop.how.x"
            if competition.pixels == "uint8" and competition.picture
            else "develop.how.x.data",
            x="x",
            xtype=X_DTYPE,
            data=data_name(competition, run),
            scale=X_SCALE,
            low=0,
            high=1,
            shape="(n, …)",
        )
        + " "
        + coded(
            lang,
            phrase(lang, "develop.how.y", contract),
            y="y",
            ytype={"label": LABELS_DTYPE, "target": TARGET_DTYPE}.get(
                contract.value_key, Y_DTYPE
            ),
            labels="y_train",
            shape=f"(n, {contract.width})",
        ),
        coded(
            lang,
            phrase(lang, "develop.how.output", contract),
            predict=predict,
            csv=PREDICTIONS_NAME,
            shape=f"(n, {contract.width})",
        ),
        coded(
            lang,
            "develop.how.packages",
            pyodide=pyodide_files.VERSION,
            python=pyodide_files.PYTHON,
            torch="import torch",
            version=pyodide_files.TORCH_VERSION,
            numpy="numpy",
        ),
        esc(t(lang, "develop.how.speed")),
        esc(t(lang, "develop.how.limits", stop=t(lang, "develop.stop"))),
        esc(
            t(lang, "develop.how.example.given")
            if not competition.example_minimal
            else t(lang, "develop.how.example.target")
            if regression(contract)
            else t(lang, "develop.how.example", first=0)
        ),
    ]
    explained = "\n".join(f"<p>{sentence}</p>" for sentence in how)

    going_on = ""
    if site.submit:
        go = submit_paths(slug, competition.languages)[lang]
        going_on = (
            f'<p id="next" hidden><a class="button" id="next-go" href="{go}">{esc(t(lang, "develop.next"))}</a>\n'
            f'<span class="hint">{esc(t(lang, "develop.next.hint", csv=PREDICTIONS_NAME))}</span></p>\n'
        )

    trail = crumbs(
        lang,
        [(home_path(lang), site.host), (comp, slug)],
        (paths[lang], t(lang, "develop.crumb")),
    )
    kb = rules.kb(rules.CODE_MAX)
    body = f"""<header>
{trail}
<h1>{esc(t(lang, "develop.heading"))}</h1>
<p>{esc(t(lang, "develop.intro"))}</p>
<p class="hint">{esc(t(lang, "draw.develop", n=run.number))}</p>
</header>

<noscript><p>{esc(t(lang, "develop.noscript"))}</p></noscript>

<details class="how">
<summary>{esc(t(lang, "develop.how"))}</summary>
{explained}
<div class="example">
<button type="button" id="example-copy" hidden>{esc(t(lang, "develop.copy"))}</button>
{code_block(example, "example-code")}
<p id="example-state" class="note" role="status"></p>
</div>
</details>

{evaluated(competition, lang, run)}

<div id="develop" class="develop" hidden {attrs}>
<p id="example-start" hidden><button type="button" id="example-take">{esc(t(lang, "develop.take"))}</button></p>
<p><label for="editor">{esc(t(lang, "develop.editor", name=MODEL_NAME))}</label>
<textarea id="editor" rows="24" wrap="off" spellcheck="false" autocapitalize="off" autocomplete="off" aria-describedby="editor-keys"></textarea></p>
<p><button type="button" id="run-go" aria-describedby="run-go-hint">{esc(t(lang, "develop.go"))}</button>
<button type="button" id="run-stop" hidden>{esc(t(lang, "develop.stop"))}</button>
<span class="hint" id="run-go-hint">{esc(t(lang, "develop.go.hint", mb=mb))}</span></p>
<p id="run-state" class="note" role="status"></p>
<p id="run-clock" class="note" hidden></p>
<pre id="run-log" tabindex="0" hidden><samp id="run-out"></samp></pre>
<div id="check" {check_attributes(lang, contract)}>
<input id="csv" type="file" hidden>
<div id="result" role="status"></div>
</div>
{going_on}<p id="file"><label for="load">{esc(t(lang, "develop.file"))}</label>
<input id="load" type="file" accept=".py,text/x-python,text/plain" aria-describedby="load-hint">
<span class="hint" id="load-hint">{esc(t(lang, "develop.file.hint", kb=kb))}</span></p>
<p id="editor-state" class="note" role="status"></p>
<p class="tools"><button type="button" id="save">{esc(t(lang, "develop.save"))}</button></p>
<p class="hint" id="editor-keys">{esc(t(lang, "develop.keys"))}</p>
</div>"""

    return page(
        site,
        card=competition_card(competition, lang),
        lang=lang,
        path=paths[lang],
        alternates=paths,
        title=t(lang, "develop.title", title=title),
        description=t(lang, "develop.description", title=title),
        body=body,
        scripts=(
            "/tools/validate.js",
            "/assets/check.js",
            "/assets/develop.js",
        ),
    )


def handover_block(site: Site, *, competition: Competition, lang: str) -> str:
    """Where the submit page says that it took a model and its predictions over from the page
    "Develop", with a button to let them go. Empty unless there is such a page. Hidden until
    web/handover.js finds something to take over."""
    if not develops(site, competition):
        return ""
    data = {
        "slug": competition.slug,
        "model": MODEL_NAME,
        "csv": PREDICTIONS_NAME,
        "note": t(lang, "handover.note", files="{files}"),
        "drop": t(lang, "handover.drop"),
    }
    attrs = " ".join(
        f'data-{key}="{esc(value)}"' for key, value in data.items()
    )
    return f'<div id="handover" hidden {attrs}></div>\n'


# The arrays of a competition's file of pictures: the training pictures, their labels, and the
# test pictures. web/harness.py reads them under these names, and so does web/browse.js.
PICTURE_ARRAYS = ("x_train", "y_train", "x_test")
# The preview: one sheet per class with this many of its first training pictures, in rows,
# and a transparent gap between them. A fixed size, so that a page can name the picture's
# width and height without reading the pictures (the scorer renders the page, too).
PREVIEW_COLUMNS = 6
PREVIEW_ROWS = 2
PREVIEW_GAP = 2
# How much larger the data page shows a sheet, and how many pictures its browser shows at once.
PREVIEW_ZOOM = 2
BROWSE_PAGE = 120


def grey_png(width: int, height: int, pixels: bytes) -> bytes:
    """A PNG of 8-bit grey with alpha from *pixels*: two bytes for each pixel (grey, alpha),
    row by row from the top. Requires exactly width * height of them; raises ValueError
    otherwise. No chunk but the three a PNG needs, so the same pixels give the same file."""
    if len(pixels) != 2 * width * height:
        raise ValueError(
            f"grey_png(): {len(pixels)} bytes are not {width} x {height} pixels of two"
        )
    raw = b"".join(
        b"\0" + pixels[2 * width * row : 2 * width * (row + 1)]
        for row in range(height)
    )

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data))
        )

    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 4, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def preview_size(picture: tuple[int, int]) -> tuple[int, int]:
    """Width and height of a preview sheet for pictures of *picture* (height, width)."""
    height, width = picture
    return (
        PREVIEW_COLUMNS * width + (PREVIEW_COLUMNS - 1) * PREVIEW_GAP,
        PREVIEW_ROWS * height + (PREVIEW_ROWS - 1) * PREVIEW_GAP,
    )


def preview_sheet(pictures: Sequence[bytes], picture: tuple[int, int]) -> bytes:
    """The preview sheet as a PNG: *pictures* side by side, row by row, each the grey bytes of
    one picture of *picture* (height, width). Takes the first PREVIEW_COLUMNS * PREVIEW_ROWS;
    where there are fewer, the remaining places stay transparent, so the sheet always has the
    size preview_size() names. Raises ValueError for a picture of another size."""
    height, width = picture
    sheet_width, sheet_height = preview_size(picture)
    sheet = bytearray(2 * sheet_width * sheet_height)
    for place, grey in enumerate(pictures[: PREVIEW_COLUMNS * PREVIEW_ROWS]):
        if len(grey) != width * height:
            raise ValueError(
                f"preview_sheet(): a picture of {len(grey)} bytes is not {width} x {height}"
            )
        left = (place % PREVIEW_COLUMNS) * (width + PREVIEW_GAP)
        top = (place // PREVIEW_COLUMNS) * (height + PREVIEW_GAP)
        for row in range(height):
            start = 2 * ((top + row) * sheet_width + left)
            line = bytearray(2 * width)
            line[0::2] = grey[row * width : (row + 1) * width]
            line[1::2] = b"\xff" * width
            sheet[start : start + 2 * width] = line
    return grey_png(sheet_width, sheet_height, bytes(sheet))


def preview_names(competition: Competition) -> list[str]:
    """The preview sheets of a competition, by their paths below its directory: one for each
    class, or a single one where nothing is classified. None without pictures of a known size."""
    if not (competition.training and competition.picture):
        return []
    classes = competition.contract.classes
    if not classes:
        return ["data/preview.png"]
    return [f"data/preview-{cls}.png" for cls in range(classes)]


def previews(competition: Competition, lang: str, zoom: int = 1) -> str:
    """The preview sheets as figures, each with what it shows. *zoom* enlarges them by whole
    pixels (the stylesheet keeps them from being smoothed). Empty where there are none."""
    names = preview_names(competition)
    if not names or not competition.picture:
        return ""
    width, height = preview_size(competition.picture)
    shown = PREVIEW_COLUMNS * PREVIEW_ROWS
    called = (competition.class_names or {}).get(lang)
    figures = []
    for cls, name in enumerate(names):
        if competition.contract.classes and called:
            alt = t(
                lang, "option.data.preview", n=shown, cls=cls, name=called[cls]
            )
            caption = t(lang, "option.data.class", cls=cls, name=called[cls])
        else:
            alt = caption = t(lang, "option.data.first", n=shown)
        figures.append(
            f'<figure><img src="/{competition.slug}/{name}" width="{width * zoom}" height="{height * zoom}" '
            f'alt="{esc(alt)}"><figcaption>{esc(caption)}</figcaption></figure>'
        )
    css = "previews large" if zoom > 1 else "previews"
    return f'<div class="{css}">\n' + "\n".join(figures) + "\n</div>"


def downloads(
    competition: Competition,
    lang: str,
    size: int = 0,
    run: Run = Run(),
    marked: bool = False,
) -> str:
    """The files a participant downloads, as list items: the pictures (with their size in MB
    where *size*, in bytes, is given), saved under a name that carries *run*, and the sample
    submission. *marked*: the pictures are the distribution of the Dataset the data page marks
    up (dataset_markup())."""
    slug = competition.slug
    links = []
    pictures = competition.training
    if pictures:
        name = data_name(competition, run)
        label = esc(t(lang, "option.data.training", name=name))
        weight = (
            f", {esc(t(lang, 'data.files.size', mb=fmt_number(lang, size / 1e6, 1)))}"
            if size
            else ""
        )
        link = f'<a href="/{slug}/{esc(pictures)}" download="{esc(name)}">{label}</a>{weight}'
        if marked:
            # An .npz is a ZIP archive of .npy files (the data page says so).
            link = (
                '<li itemprop="distribution" itemscope itemtype="https://schema.org/DataDownload">'
                + link.replace("<a ", '<a itemprop="contentUrl" ', 1)
                + '<meta itemprop="encodingFormat" content="application/zip"></li>'
            )
        else:
            link = f"<li>{link}</li>"
        links.append(link)
    links.append(
        f'<li><a href="/{slug}/data/sample_submission.csv" download>{esc(t(lang, "option.data.sample"))}</a></li>'
    )
    return "\n".join(links)


def dataset_markup(
    competition: Competition,
    lang: str,
    run: Run,
    n_train: int,
    address: str,
) -> tuple[str, str]:
    """The Dataset the data page describes, as microdata for Google Dataset Search
    (DEVELOPMENT_PLAN.md §41): what opens the block before the files, with name, description,
    the page's address, the run as version, and what goes after them, the licence and its
    holder, visibly. Microdata and not JSON-LD: attributes and meta elements, no script, so
    the page keeps CLAUDE.md Nr. 5. Returns (opening, closing)."""
    height, width = competition.picture or (0, 0)
    description = t(
        lang,
        "data.dataset",
        train=n_train,
        test=competition.contract.rows,
        height=height,
        width=width,
        title=competition.title[lang],
        course=competition.course,
        n=run.number,
    )
    lines = [
        '<div itemscope itemtype="https://schema.org/Dataset">',
        f'<meta itemprop="name" content="{esc(competition.title[lang])} ({esc(competition.slug)})">',
        f'<meta itemprop="description" content="{esc(description)}">',
        f'<link itemprop="url" href="{esc(address)}">',
        f'<meta itemprop="version" content="{run.number}">',
        '<meta itemprop="isAccessibleForFree" content="true">',
    ]
    if run.since:
        lines.append(
            f'<meta itemprop="dateModified" content="{esc(run.since)}">'
        )
    closing = "</div>"
    granted = competition.data_license
    if granted:
        said = esc(STRINGS[lang]["data.license"]).format(
            license=f'<a itemprop="license" href="{esc(granted.url)}">{esc(granted.name)}</a>',
            holder='<span itemprop="creator" itemscope itemtype="https://schema.org/Person">'
            f'<span itemprop="name">{esc(granted.holder)}</span></span>',
        )
        closing = f"<p>{said}</p>\n</div>"
    return "\n".join(lines), closing


def data_page(
    site: Site,
    *,
    competition: Competition,
    lang: str,
    about: str,
    n_train: int,
    size: int,
    run: Run = Run(),
) -> str:
    """The data page of one competition, in one language: a preview that loads at once, the
    files, what the competition says about them (*about*, trusted HTML), and a browser through
    every picture with its label.

    The browser is web/browse.js: it loads the published file itself (*size* bytes, with
    *n_train* training pictures), unpacks it in the browser and draws the pictures. Like the
    other scripts it has no word of its own; everything it says is a data-* attribute from
    STRINGS. Without the script the page is whole except for the browser, which stays hidden.
    """
    pictures = competition.training
    if not pictures:
        raise ValueError("data_page(): the competition has no pictures")
    slug = competition.slug
    title = competition.title[lang]
    comp = competition_paths(slug, competition.languages)[lang]
    paths = data_paths(slug, competition.languages)
    contract = competition.contract
    x_train, y_train, x_test = PICTURE_ARRAYS
    called = (competition.class_names or {}).get(lang) or ()
    mb = fmt_number(lang, size / 1e6, 1)
    shown = PREVIEW_COLUMNS * PREVIEW_ROWS

    said = {
        "url": f"/{slug}/{pictures}",
        "x-train": x_train,
        "y-train": y_train,
        "x-test": x_test,
        "page": BROWSE_PAGE,
        "decimal": STRINGS[lang]["decimal"],
        "names": json.dumps(list(called), ensure_ascii=False),
        "loading": t(lang, "data.browse.loading", mb="{mb}"),
        "unpacking": t(lang, "data.browse.unpacking"),
        "failed": t(lang, "data.browse.failed"),
        "unsupported": t(lang, "data.browse.unsupported"),
        "broken": t(lang, "data.browse.broken"),
        "where": t(
            lang, "data.browse.where", page="{page}", pages="{pages}", n="{n}"
        ),
        "none": t(lang, "data.browse.none"),
        "picture": t(lang, "data.browse.picture", index="{index}"),
        "picture-class": t(
            lang,
            "data.browse.picture.class",
            index="{index}",
            cls="{cls}",
            name="{name}",
        ),
    }
    attrs = " ".join(
        f'data-{key}="{esc(value)}"' for key, value in said.items()
    )

    by_class = ""
    if contract.classes:
        choices = [
            f'<option value="">{esc(t(lang, "data.browse.all"))}</option>'
        ]
        for cls in range(contract.classes):
            label = (
                t(lang, "option.data.class", cls=cls, name=called[cls])
                if called
                else str(cls)
            )
            choices.append(f'<option value="{cls}">{esc(label)}</option>')
        by_class = (
            f'<label for="browse-class">{esc(t(lang, "data.browse.class"))}</label>\n'
            f'<select id="browse-class">{"".join(choices)}</select>\n'
        )

    note = t(
        lang,
        "data.preview.note" if contract.classes else "data.preview.plain",
        n=shown,
    )
    seen = previews(competition, lang, zoom=PREVIEW_ZOOM)
    preview = (
        f"<h2>{esc(t(lang, 'data.preview'))}</h2>\n{seen}\n"
        f'<p class="hint">{esc(note)}</p>\n\n'
        if seen
        else ""
    )
    developing = (
        "\n<p>"
        + coded(
            lang, "data.develop", xtype=X_DTYPE, scale=X_SCALE, ytype=Y_DTYPE
        )
        + "</p>"
        if develops(site, competition)
        else ""
    )

    opening, closing = dataset_markup(
        competition, lang, run, n_train, paths[lang]
    )
    trail = crumbs(
        lang,
        [(home_path(lang), site.host), (comp, slug)],
        (paths[lang], t(lang, "data.crumb")),
    )
    body = f"""<header>
{trail}
<h1>{esc(t(lang, "data.heading"))}</h1>
<p>{esc(t(lang, "data.intro"))}</p>
<p class="hint">{esc(t(lang, "draw.data", n=run.number))}</p>
</header>

{preview}{opening}
<h2 id="files">{esc(t(lang, "data.files"))}</h2>
<ul>
{downloads(competition, lang, size, run, marked=True)}
</ul>
{closing}

{about}{developing}

<noscript><p>{esc(t(lang, "data.browse.noscript"))}</p></noscript>

<div id="browse" class="browse" hidden {attrs}>
<h2>{esc(t(lang, "data.browse"))}</h2>
<p>{esc(t(lang, "data.browse.intro", mb=mb))}</p>
<p><button type="button" id="browse-load">{esc(t(lang, "data.browse.load"))}</button></p>
<p id="browse-state" class="note" role="status"></p>
<progress id="browse-progress" max="{size}" value="0" aria-labelledby="browse-state" hidden></progress>
<div id="browse-tools" hidden>
<search><p class="tools"><label for="browse-set">{esc(t(lang, "data.browse.set"))}</label>
<select id="browse-set"><option value="train">{esc(t(lang, "data.browse.train", n=n_train))}</option><option value="test">{esc(t(lang, "data.browse.test", n=contract.rows))}</option></select>
{by_class}<label for="browse-jump">{esc(t(lang, "data.browse.jump"))}</label>
<input id="browse-jump" type="number" min="0" step="1" inputmode="numeric"></p></search>
<p class="tools"><button type="button" id="browse-prev">{esc(t(lang, "data.browse.prev"))}</button>
<button type="button" id="browse-next">{esc(t(lang, "data.browse.next"))}</button>
<span id="browse-where" role="status"></span></p>
<p id="browse-legend-train" class="hint">{coded(lang, "data.browse.legend.train", x=x_train, y=y_train)}</p>
<p id="browse-legend-test" class="hint" hidden>{coded(lang, "data.browse.legend.test", x=x_test, index=contract.header.split(",")[0])}</p>
<div id="browse-grid"></div>
</div>
</div>"""

    return page(
        site,
        card=competition_card(competition, lang),
        lang=lang,
        path=paths[lang],
        alternates=paths,
        title=t(lang, "data.title", title=title),
        description=t(lang, "data.description", title=title),
        body=body,
        scripts=("/assets/browse.js",),
    )


def options(
    site: Site,
    *,
    competition: Competition,
    lang: str,
    n_train: int = 0,
    run: Run = Run(),
) -> str:
    """What a participant comes for, side by side: get the data, develop a model in the browser
    (where the site runs code), hand in a file. *n_train* is the number of training pictures
    in the published file, where there is one; *run* the current run, whose number the saved
    file carries.

    Each panel has the same order: its heading, right under it the button that leads on, then
    what it says and its further links. So the three buttons stand in one row where the panels
    do (the owner's wish of 2026-11-19)."""
    slug = competition.slug
    pictures = competition.training
    items = downloads(competition, lang, run=run)
    if pictures:
        look = data_paths(slug, competition.languages)[lang]
        seen = previews(competition, lang)
        about_data = (
            f'\n<p><a class="button" href="{look}">{esc(t(lang, "option.data.go"))}</a></p>\n'
            f"<p>{esc(t(lang, 'option.data.text', train=n_train, test=competition.contract.rows))}</p>"
            + (f"\n{seen}" if seen else "")
        )
        pending = ""
    else:
        about_data = ""
        pending = f'\n<p class="hint">{esc(t(lang, "option.data.pending"))}</p>'
    if site.submit:
        go = submit_paths(slug, competition.languages)[lang]
        handing_in = (
            f'<p><a class="button" href="{go}">{esc(t(lang, "option.submit.go"))}</a></p>\n'
            f"<p>{esc(t(lang, 'option.submit.text'))}</p>"
        )
    else:
        handing_in = f"<p>{esc(t(lang, 'option.submit.closed'))}</p>"
    developing = ""
    if develops(site, competition):
        editor = develop_paths(slug, competition.languages)[lang]
        developing = f"""<section id="develop">
<h2>{esc(t(lang, "option.develop"))}</h2>
<p><a class="button" href="{editor}">{esc(t(lang, "option.develop.go"))}</a></p>
<p>{esc(t(lang, "option.develop.text"))}</p>
<ul>
<li><a href="{editor}#file">{esc(t(lang, "option.develop.file"))}</a></li>
<li><a href="{editor}#example">{esc(t(lang, "option.develop.example"))}</a></li>
</ul>
</section>
"""
    return f"""<div class="options">
<section id="data">
<h2>{esc(t(lang, "option.data"))}</h2>{about_data}
<ul>
{items}
</ul>{pending}
</section>
{developing}<section id="submit">
<h2>{esc(t(lang, "option.submit"))}</h2>
{handing_in}
</section>
</div>"""


def submit_page(
    site: Site, *, competition: Competition, lang: str, run: Run = Run()
) -> str:
    """The submit page of one competition, in one language.

    A form that works without script and posts to the service (api_path). With script, the
    predictions are checked in the browser the moment they are picked, by the very code of the
    check page (web/check.js calling tools/validate.js): no second definition of "valid", and
    nothing is uploaded before "Submit". The predictions come first; everything else is optional.

    The numbers in the hints and rules are those the service enforces (tools/rules.py), and the
    field names are the ones service/app.py reads.
    """
    slug = competition.slug
    title = competition.title[lang]
    comp = competition_paths(slug, competition.languages)[lang]
    paths = submit_paths(slug, competition.languages)
    check_only = check_paths(slug, competition.languages)[lang]

    def field_row(
        name: str, key: str, attrs: str, field: str = "", **params: object
    ) -> str:
        """One field with its label and the hint under it, which the field names as its
        description (§42.3 Nr. 4). A required field has its mark and its error (required_parts)."""
        mark, error, linked = (
            required_parts(name, key) if "required" in attrs else ("", "", "")
        )
        return (
            f'<p><label for="{name}">{esc(t(lang, key))}{mark}</label>\n'
            f'<input id="{name}" name="{field or name}" {attrs} aria-describedby="{name}-hint"{linked}>\n'
            f"{error}"
            f'<span class="hint" id="{name}-hint">{esc(t(lang, key + ".hint", **params))}</span></p>'
        )

    def required_parts(name: str, key: str) -> tuple[str, str, str]:
        """What a required field has beyond the attribute: the mark behind its label, which
        screen readers skip because the attribute says it already, the sentence that says what
        is missing, shown by the stylesheet once the visitor was there (:user-invalid), and
        what links the two for web/form.js (§42.3 Nr. 2, 3). It starts as not invalid:
        Firefox and Safari would call an empty required field invalid before anybody typed."""
        return (
            '<span class="req" aria-hidden="true">*</span>',
            f'<span class="error" id="{name}-error">{esc(t(lang, key + ".missing"))}</span>\n',
            f' aria-invalid="false" data-error="{name}-error"',
        )

    # No autocomplete: the browser would offer names it knows from other forms, the visitor's
    # own among them, and the hint asks for a pseudonym. No correction and no capital either:
    # a team name is no word of a dictionary (§42.3 Nr. 19).
    text_attrs = (
        f'type="text" required maxlength="{rules.TEAM_MAX_LEN}" autocomplete="off" '
        'autocorrect="off" autocapitalize="none" spellcheck="false"'
    )
    csv_attrs = 'type="file" accept=".csv,text/csv" required'
    team = field_row("team", "submit.team", text_attrs, n=rules.TEAM_MAX_LEN)
    predictions = field_row(
        "csv",
        "submit.csv",
        csv_attrs,
        field="submission",
        header=competition.contract.header,
        kb=rules.kb(rules.CSV_MAX),
    )
    terms_mark, terms_error, terms_linked = required_parts(
        "terms", "submit.terms"
    )
    optional = "\n".join(
        [
            field_row(
                "code",
                "submit.code",
                'type="file" multiple',
                files=rules.CODE_FILES_MAX,
                kb=rules.kb(rules.CODE_MAX),
            ),
            field_row(
                "environment",
                "submit.env",
                'type="file" accept=".md,text/markdown,text/plain"',
                kb=rules.kb(rules.ENVIRONMENT_MAX),
            ),
        ]
    )
    rule_params = {
        "rule.voluntary": {},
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
    rule_items = "\n".join(
        f"<li>{esc(t(lang, key, **params))}</li>"
        for key, params in rule_params.items()
    )
    contract = competition.contract
    attrs = check_attributes(lang, contract, bad_note=t(lang, "submit.badnote"))
    terms_lang = "" if lang == LEGAL_LANG else f' hreflang="{LEGAL_LANG}"'

    taken = handover_block(site, competition=competition, lang=lang)
    trail = crumbs(
        lang,
        [(home_path(lang), site.host), (comp, slug)],
        (paths[lang], t(lang, "submit.crumb")),
    )
    # The file input is named "submission" for the service and has the id "csv" for check.js.
    body = f"""<header>
{trail}
<h1>{esc(t(lang, "submit.heading"))}</h1>
<p>{esc(t(lang, "submit.intro"))}</p>
<p class="hint">{esc(t(lang, "draw.submit", n=run.number))}</p>
</header>

<form class="submit" method="post" enctype="multipart/form-data" action="{api_path(slug)}">
<input type="hidden" name="lang" value="{esc(lang)}">
<p class="hint">{esc(t(lang, "submit.required"))}</p>
{taken}<div id="check" {attrs}>
{predictions}
<div id="result" role="status"></div>
<noscript><p class="hint">{esc(t(lang, "submit.noscript"))}</p></noscript>
</div>
{team}
<details>
<summary>{esc(t(lang, "submit.optional"))}</summary>
{optional}
</details>
<p class="consent"><input id="terms" name="terms" type="checkbox" value="{rules.TERMS_VERSION}" required{terms_linked}>
<label for="terms">{esc(t(lang, "submit.terms"))}{terms_mark}</label>
{terms_error}<span class="hint"><a href="{TERMS_PATH}"{terms_lang}>{esc(t(lang, "submit.terms.read"))}</a></span></p>
<p><button type="submit">{esc(t(lang, "submit.send"))}</button></p>
</form>

<p class="hint"><a href="{check_only}">{esc(t(lang, "submit.checkonly"))}</a></p>

<h2>{esc(t(lang, "submit.rules"))}</h2>
<ul>
{rule_items}
</ul>"""

    return page(
        site,
        card=competition_card(competition, lang),
        lang=lang,
        path=paths[lang],
        alternates=paths,
        title=t(lang, "submit.title", title=title),
        description=t(lang, "submit.description", title=title),
        body=body,
        scripts=(
            "/tools/validate.js",
            "/assets/check.js",
            "/assets/remember.js",
            "/assets/form.js",
            *(("/assets/handover.js",) if taken else ()),
        ),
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
    slug = competition.slug
    title = competition.title[lang]
    comp = competition_paths(slug, competition.languages)[lang]
    back = submit_paths(slug, competition.languages)[lang]
    heading = t(
        lang,
        "result.accepted.heading" if accepted else "result.rejected.heading",
    )
    listed = ""
    if problems:
        items = "\n".join(f"<li>{esc(p.text(lang))}</li>" for p in problems)
        listed = f'<ul class="msgs errors">\n{items}\n</ul>\n'
    # The first sentence introduces the list; what follows comes after it.
    first, rest = (
        (f"<p>{esc(line)}</p>" for line in lines[:1]),
        (f"<p>{esc(line)}</p>" for line in lines[1:]),
    )
    trail = crumbs(
        lang,
        [
            (home_path(lang), site.host),
            (comp, slug),
            (back, t(lang, "submit.crumb")),
        ],
    )
    body = f"""<header>
{trail}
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
        title=t(lang, "result.title", heading=heading, title=title),
        description=t(lang, "result.description", title=title),
        body=body,
    )
