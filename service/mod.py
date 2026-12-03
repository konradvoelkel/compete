"""The moderation page: what has been submitted, readable, for the owner alone.

    uv run python -m service.mod --clone DIR [--port 8773 | --socket PATH]

One address per competition, /<slug>/mod/: the list of submissions, and with ?id=<id> one of them
with its files. It reads a clone of the submissions repository and writes nothing
(DEVELOPMENT_PLAN.md §22).

One page, two places:

* **On the server** it reads the worker's clone. It holds no label, no key and no way out. The
  gate is Caddy's basic_auth, so this process only ever hears from Caddy. Started as above, it
  has no button and a POST is not answered. Started with --requests DIR it has one thing it can
  do: ask for a submission, or everything of a team, to be erased from the repository and its
  history (the bin, DEVELOPMENT_PLAN.md §23). It leaves a request in DIR (service/erasure.py);
  the worker, which holds the key, carries it out. It still cannot score: this file has no way to.
  Started with --draws DIR it can ask for one more thing: a new run of a competition, its data
  drawn anew (DEVELOPMENT_PLAN.md §40). It leaves a request in DIR (service/draws.py); the draw,
  which runs as the scorer's user, carries it out. The owner may type the seeds into the form
  (§40.4); then they pass through this process into the request, and nowhere else: no page
  shows one, not even the answer to the form, and nothing of one reaches the journal. The page
  never reads the seed history.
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
the form (behind basic_auth the browser would even log it in): the Host must be this page's own
(on the owner's machine its local address, a name that merely resolves here is not; on the
server the site's), a POST must come from this page (Sec-Fetch-Site) and carry the token of
this process, and discarding, erasing or a new run needs the box ticked under exactly what was
shown.

The words are German only and stand in SAYS: the one reader is the owner.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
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
from typing import Any, cast

import challenge
import rules
import sitelib
from sitelib import Problem, Site, esc, fmt_number

from service import (
    competitions,
    draws,
    erasure,
    shape,
    static_check,
    web,
    worker,
)

LANG = "de"
PORT = 8773
# /<slug>/mod/ for one competition, /mod/ for all of them (DEVELOPMENT_PLAN.md §45).
ROUTE = re.compile(r"/(?:([a-z0-9]+)/)?mod/")
WITHOUT_SLASH = re.compile(r"/(?:([a-z0-9]+)/)?mod")
# Where every competition is listed and made, switched, reset and deleted.
OVERVIEW = "/mod/"
# A form of this page is a few short fields. More than this is not one.
# A form with two files of code (§47.5), percent-encoded: up to three times their bytes.
FORM_MAX = 700_000

# The answer loads the stylesheet and nothing else, like the answers of service/web.py; and it is
# nobody's search result. With a desk the page carries forms that post to itself.
READING = {**web.HEADERS, "X-Robots-Tag": "noindex, nofollow"}
ACTING = {
    **READING,
    "Content-Security-Policy": READING["Content-Security-Policy"].replace(
        "form-action 'none'", "form-action 'self'"
    ),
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
    "/assets/apple-touch-icon.png": (
        "web/brand/apple-touch-icon.png",
        "image/png",
    ),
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
    "th.macro_f1": "Macro-F1",
    "th.hamming": "Hamming-Accuracy",
    "th.mse": "MSE",
    "th.mae": "MAE",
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
    "dt.static": "Statischer Prüfer",
    "static.count": "{n} Stelle(n) zum Hinsehen in {files} Datei(en)",
    "static.count.none": "nichts gefunden",
    "static.none": "Statischer Prüfer: nichts gefunden. Das heißt nur, dass seine Regeln nichts "
    "fanden, nicht, dass der Code harmlos ist.",
    "static.some": "Statischer Prüfer: {n} Stelle(n) zum Hinsehen. Er sagt, wo man hinsieht, nie, "
    "dass Code harmlos ist.",
    "static.line": "Zeile {line}: {reason}",
    "static.coding": "erklärt eine andere Kodierung als UTF-8; Python liest die Datei anders, als "
    "sie hier steht",
    "static.unreadable": "lässt sich nicht als Python lesen; nichts darin ist geprüft",
    "static.import": "importiert ein Modul für Prozesse, Dateien, Netz oder Code aus Bytes",
    "static.dynamic": "führt Code aus einer Zeichenkette aus oder importiert nach Namen",
    "static.dunder": "greift auf die Innereien des Interpreters zu",
    "static.write": "schreibt oder löscht, und das Ziel ist kein ausgeschriebener Pfad im "
    "Arbeitsverzeichnis",
    "static.encoded": "langes Literal, das kodierte Daten sein könnten",
    "static.chr": "baut Text aus Zahlen, Zeichen für Zeichen",
    "static.getattr": "nimmt ein Attribut über einen berechneten Namen",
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
    "reading.erasing": "Diese Seite liest, und sie kann eine Löschung anfordern (der Mülleimer). Ausgewertet "
    "und verworfen wird dort, wo die Labels liegen:",
    "reading.scored": "Bewertet wird auf diesem Server nach jeder Abgabe von selbst; die Zahlen hier und "
    "die Bestenliste im Netz kommen aus derselben Tabelle. Verworfen wird weiter dort, wo du mit deinem "
    "Klon arbeitest.",
    "asked": "Löschung angefordert",
    "erase.link": "Löschen: {team}, {sid}",
    "erase.one": "Diese Abgabe löschen",
    "erase.team.link": "Alles von diesem Team löschen, auch Verworfenes",
    "erase.title": "Löschen · {team}",
    "erase.team.title": "Alles löschen · {team}",
    "erase.intro": "Diese Abgabe wird aus dem Depot genommen, und zwar auch aus seiner Versionsgeschichte: "
    "für den Fall, dass jemand die Löschung verlangt.",
    "erase.team.intro": "Alles, was dieses Team je abgegeben hat, wird aus dem Depot genommen: auch aus seiner "
    "Versionsgeschichte, und auch das, was schon verworfen wurde.",
    "erase.files": "{n} Datei(en), zusammen {size}:",
    "erase.team.listed": "{n} Abgabe(n) im Depot:",
    "erase.team.past": "Dazu {past} verworfene, die nur noch in der Versionsgeschichte liegen.",
    "erase.team.past.unknown": "Dazu alles, was von diesem Team verworfen wurde und nur noch in der "
    "Versionsgeschichte liegt; wie viel das ist, sieht diese Seite nicht.",
    "erase.what": "Löschen heißt: Der Zweig wird ohne das Gelöschte neu geschrieben und mit Zwang gepusht. Sein "
    "Commit verschwindet, alle Commits danach bekommen neue Kennungen; ihr Inhalt, ihre Zeit und ihr Text "
    "bleiben. Dieser Klon wirft die alten Commits sofort weg, die Punktetabelle wird neu geschrieben. Vorher "
    "wird noch einmal geholt. Zurücknehmen lässt es sich nicht.",
    "erase.what.asked": "Löschen heißt hier: Die Bitte geht an den Worker auf diesem Server, der den Schlüssel "
    "zum Depot hält. Er schreibt den Zweig ohne das Gelöschte neu und pusht mit Zwang; alle Commits danach "
    "bekommen neue Kennungen, ihr Inhalt, ihre Zeit und ihr Text bleiben. Er wirft die alten Commits hier weg "
    "und nimmt die Zeilen aus dem Hauptbuch des Dienstes. Das geschieht mit seinem nächsten Lauf. "
    "Zurücknehmen lässt es sich nicht.",
    "erase.others": "Von diesem Team liegen {listed} weitere Abgabe(n) im Depot und {past} verworfene nur noch "
    "in der Versionsgeschichte. Die löscht dieser Knopf nicht.",
    "erase.others.asked": "Von diesem Team liegen {listed} weitere Abgabe(n) im Depot, dazu vielleicht "
    "verworfene in der Versionsgeschichte. Die löscht dieser Knopf nicht.",
    "erase.beyond.heading": "Was dieser Knopf nicht erreicht",
    "erase.beyond.server": "Die Arbeitskopie und das Hauptbuch auf dem Server. Beide folgen beim nächsten Lauf "
    "des Workers; bis dahin zeigt die Moderationsseite im Netz die Abgabe noch.",
    "erase.beyond.home": "Deinen eigenen Klon und die Punktetabelle bei dir. Beide folgen beim nächsten „Holen "
    "und auswerten“ dort.",
    "erase.beyond.host": "GitHub. Ein Commit, den kein Zweig mehr erreicht, kann dort über seine Kennung noch "
    "eine Zeit lang abrufbar sein; endgültig entfernt ihn nur GitHub selbst.",
    "erase.beyond.board": "Die Bestenliste im Netz. Sie ändert sich mit dem nächsten Bau und seiner Auslieferung.",
    "erase.beyond.copies": "Andere Klone des Depots und Sicherungen.",
    "erase.confirm": "Ja: diese Abgabe des Teams {team} aus dem Depot und aus seiner Versionsgeschichte "
    "löschen und das pushen. Das lässt sich nicht zurücknehmen.",
    "erase.team.confirm": "Ja: alles, was das Team {team} je abgegeben hat, aus dem Depot und aus seiner "
    "Versionsgeschichte löschen und das pushen. Das lässt sich nicht zurücknehmen.",
    "button.erase": "Endgültig löschen",
    "done.erased": "Gelöscht: die Abgabe {sid} des Teams {team}. {left_out} Commit(s) entfernt, {written} danach "
    "neu geschrieben, die Punktetabelle neu geschrieben.",
    "done.erased.team": "Gelöscht: alles vom Team {team}, {n} Abgabe(n). {left_out} Commit(s) entfernt, "
    "{written} danach neu geschrieben, die Punktetabelle neu geschrieben.",
    "done.erased.beyond": "Die Arbeitskopie und das Hauptbuch auf dem Server folgen beim nächsten Lauf des "
    "Workers. Nicht erreicht hat das GitHubs eigene Aufbewahrung und andere Klone.",
    "done.asked": "Löschung angefordert: {what}. Der Worker führt sie mit seinem nächsten Lauf aus; bis dahin "
    "steht hier noch, was gelöscht wird.",
    "done.asked.again": "Diese Löschung ist schon angefordert.",
    "asked.one": "die Abgabe {sid} des Teams {team}",
    "asked.team": "alles vom Team {team}",
    "done.erase.unconfirmed": "Nichts gelöscht: Das Häkchen fehlte.",
    "done.erase.changed": "Nichts gelöscht: Die bestätigte Abgabe gibt es im Depot nicht (mehr), oder die "
    "Bestätigung galt einer anderen.",
    "runs.heading": "Durchläufe",
    "runs.first": "Durchlauf {n}",
    "runs.since": "Durchlauf {n}, seit {since}",
    "runs.current": "laufend",
    "runs.from.table": "So stehen sie in der Punktetabelle des Auswerters. Die Seeds zeigt keine Seite: Sie liegen "
    "nur in der Historie auf dem Server, die verschlüsselt gesichert wird.",
    "draw.what": "Ein neuer Durchlauf zieht Trainings- und Testdaten neu, aus zwei Seeds. Sobald die neuen "
    "Daten stehen, zählen Abgaben nur noch für ihn. Alle früheren bleiben auf der Bestenliste, unter "
    "„Frühere Durchläufe“ und für sich gereiht. Das Ziehen dauert einige Minuten.",
    "draw.seeds": "Die Seeds kannst du eingeben; ein leeres Feld würfelt der Server. Ein eingegebener Seed "
    "ist eine ganze Zahl mit mindestens {digits} Ziffern, ohne Leerzeichen und ohne führende Null, kleiner "
    "als 2^{bits}. Die beiden müssen verschieden sein, und keinen davon darf schon ein Durchlauf gehabt "
    "haben, sonst verfällt der Auftrag, und nichts wird gezogen. Halte den Test-Seed so geheim wie die "
    "Labels: Wer ihn und den Generator hat, zieht sie neu. Abgeschickt, zeigt ihn keine Seite mehr; er "
    "liegt nur in der Historie auf dem Server.",
    "draw.what.one": "Ein neuer Durchlauf zieht Trainings- und Testdaten neu, aus einem Seed, mit dem "
    "Generator, wie er jetzt ist. Sobald die neuen Daten stehen, zählen Abgaben nur noch für ihn. Alle "
    "früheren bleiben auf der Bestenliste, unter „Frühere Durchläufe“ und für sich gereiht.",
    "draw.seeds.one": "Den Seed kannst du eingeben; ein leeres Feld würfelt der Server. Ein eingegebener Seed "
    "ist eine ganze Zahl mit mindestens {digits} Ziffern, ohne Leerzeichen und ohne führende Null, kleiner "
    "als 2^{bits}. Kein Durchlauf darf ihn schon gehabt haben, sonst verfällt der Auftrag, und nichts wird "
    "gezogen. Halte ihn so geheim wie die Labels: Wer ihn und den Generator hat, zieht sie neu. "
    "Abgeschickt, zeigt ihn keine Seite mehr; er liegt nur in der Historie auf dem Server.",
    "draw.train": "Seed der Trainingsdaten",
    "draw.test": "Seed der Testdaten",
    "draw.empty": "Leer lassen: Der Server würfelt ihn.",
    "draw.seed": "Seed",
    "draw.confirm": "Ja: Trainings- und Testdaten neu berechnen und Durchlauf {n} beginnen. Alle bisherigen "
    "Abgaben gelten dann als Abgaben auf alten Daten. Zurücknehmen lässt es sich nicht.",
    "button.draw": "Neuen Durchlauf ziehen",
    "draw.waiting": "Durchlauf {n} ist angefordert. Bis der Server ihn gezogen hat, gilt Durchlauf {current}.",
    "done.draw.asked": "Angefordert: Durchlauf {n}. Der Server zieht die Daten neu; danach steht er hier "
    "und auf der Bestenliste.",
    "done.draw.again": "Dieser Durchlauf ist schon angefordert.",
    "done.draw.unconfirmed": "Nichts angefordert: Das Häkchen fehlte.",
    "done.draw.seed": "Nichts angefordert: Ein Seed ist eine ganze Zahl mit mindestens {digits} Ziffern, "
    "ohne Leerzeichen und ohne führende Null, kleiner als 2^{bits}. Gib beide Seeds noch einmal ein; "
    "die Seite behält keinen.",
    "done.draw.same": "Nichts angefordert: Trainings- und Test-Seed sind gleich. Dann wären die Testbilder "
    "Trainingsbilder, mit ihren Klassen.",
    "done.draw.repeated": "Nichts gezogen: Einen dieser Seeds hatte schon ein Durchlauf. Nimm einen anderen.",
    "done.draw.changed": "Nichts angefordert: Seit dem Laden dieser Seite hat ein anderer Durchlauf "
    "begonnen. Sieh dir die Liste noch einmal an.",
    "done.drawn": "Durchlauf {n} hat begonnen, seit {since}. Die Seiten dieses Probierstands sind neu geschrieben.",
    "step.draw": "Neuer Durchlauf",
    "runs.none": "Noch kein Durchlauf: keine Bilder, keine Abgaben. Durchlauf 1 ziehst du unten wie jeden.",
    "comps.heading": "Wettbewerbe",
    "comps.slug": "Kürzel",
    "comps.title": "Titel",
    "comps.task": "Typ",
    "comps.run": "Durchlauf",
    "comps.public": "Öffentlich",
    "comps.code": "aus dem Depot",
    "comps.yes": "ja",
    "comps.no": "nein",
    "comps.norun": "keiner",
    "comps.unread": "Nicht gelesen, liegt aber im Verzeichnis der Wettbewerbe:",
    "preview.heading": "Bilder des laufenden Durchlaufs",
    "preview.alt": "Die ersten Trainingsbilder von {slug}, {sheet}",
    "public.heading": "Auf der Website",
    "public.on": "{slug} ist öffentlich: Er steht auf der Startseite, hat seine Seiten und nimmt Abgaben an.",
    "public.off": "{slug} ist nicht öffentlich: Keine Seite nennt ihn, und der Dienst nimmt keine Abgabe an. "
    "Seine Durchläufe kannst du schon ziehen und hier ansehen.",
    "public.confirm.on": "Ja, {slug} öffentlich machen.",
    "public.confirm.off": "Ja, {slug} von der Website nehmen. Abgaben bleiben im Depot.",
    "button.public.on": "Öffentlich machen",
    "button.public.off": "Nicht mehr öffentlich",
    "public.code": "{slug} kommt aus dem Depot und ist immer öffentlich.",
    "reset.heading": "Zurücksetzen",
    "reset.what": "Legt Seed-Historie und Labels von {slug} beiseite; gelöscht wird nichts. Danach hat der "
    "Wettbewerb keinen Durchlauf, bis du Durchlauf 1 ziehst, und die Seiten sagen das. Abgaben von vorher "
    "bleiben im Depot, stehen aber auf keiner Bestenliste mehr.",
    "reset.confirm": "Ja, {slug} zurücksetzen.",
    "button.reset": "Zurücksetzen",
    "new.heading": "Neue Challenge",
    "new.what": "Eine Challenge entsteht aus einem Generator, einem Beispiel und ihren Texten. Sie ist nicht "
    "öffentlich, bis du sie umlegst; Durchlauf 1 ziehst du danach auf ihrer Seite. Kürzel, Typ und Zahl "
    "lassen sich später nicht ändern.",
    "new.from": "Anlegen aus einer Vorlage:",
    "new.title": "Moderation · neue Challenge",
    "new.slug": "Kürzel",
    "new.slug.hint": "3 bis 24 Kleinbuchstaben und Ziffern, vorn ein Buchstabe. Es steht in der Adresse.",
    "new.task": "Typ",
    "new.size": "Klassen (k) oder Werte (d)",
    "new.size.hint": "Bei exklusiv und inklusiv die Zahl der Klassen, mindestens 2; bei einer Regression die Zahl "
    "der Werte je Fall, mindestens 1.",
    "new.confirm": "Ja, diese Challenge anlegen. Der Server lässt den Generator dafür einmal mit Seed 0 laufen.",
    "task.exclusive": "exklusiv: je Fall genau eine von k Klassen",
    "task.inclusive": "inklusiv: je Fall jede von k Klassen für sich, ja oder nein",
    "task.regression": "Regression: je Fall d Werte",
    "task.short.exclusive": "exklusiv, {n} Klassen",
    "task.short.inclusive": "inklusiv, {n} Klassen",
    "task.short.regression": "Regression, {n} Wert(e)",
    "edit.heading": "Bearbeiten",
    "edit.title": "Bearbeiten · {slug}",
    "edit.go": "Generator, Beispiel und Texte bearbeiten",
    "edit.what": "Kürzel, Typ und Zahl stehen fest. Ein neuer Generator beendet den laufenden Durchlauf; danach "
    "ziehst du den nächsten. Texte, Klassennamen und Beispiel ändern sich, ohne dass ein Durchlauf endet.",
    "edit.fixed": "{slug}: {task}.",
    "edit.generator": "Generator",
    "edit.generator.hint": "Python mit numpy: eine Funktion generate(seed), die genau x_train, y_train, x_test "
    "und y_test als numpy-Arrays zurückgibt. Aus Typ und Form von y folgen Abgabeformat und Bewertung.",
    "edit.example": "Beispielmodell",
    "edit.example.hint": "Eine Datei mit train(x, y) und predict(x); sie steht auf der Seite „Entwickeln“.",
    "edit.title.de": "Titel, deutsch",
    "edit.title.en": "Titel, englisch",
    "edit.summary.de": "Kurztext, deutsch",
    "edit.summary.en": "Kurztext, englisch",
    "edit.summary.hint": "Leer: ein Satz aus Typ und Metrik.",
    "edit.description.de": "Was die Daten zeigen, deutsch",
    "edit.description.en": "Was die Daten zeigen, englisch",
    "edit.description.hint": "Klartext; eine Leerzeile trennt Absätze.",
    "edit.names.de": "Klassennamen, deutsch",
    "edit.names.en": "Klassennamen, englisch",
    "edit.names.hint": "Ein Name je Zeile, in der Reihenfolge der Klassen 0, 1, …; bei einer Regression leer.",
    "edit.end": "Läuft ein Durchlauf und ändert sich der Generator: ihn beenden.",
    "edit.confirm": "Ja, so speichern. Ein neuer Generator läuft dafür einmal mit Seed 0.",
    "button.save": "Speichern",
    "button.create": "Anlegen",
    "done.edit.unconfirmed": "Nichts gespeichert: Das Häkchen fehlte.",
    "done.edit.unfit": "Nichts gespeichert: {reason}",
    "done.edit.asked": "Angefordert: {slug} wird gespeichert. Ob es geklappt hat, steht in einigen Sekunden "
    "auf {where} unter „Letzter Auftrag“; die Seite dort lädt sich neu, bis der Server fertig ist. Diese hier "
    "bleibt stehen, damit dein Text nicht verloren geht, falls der Generator scheitert.",
    "result.heading": "Letzter Auftrag",
    "result.ok": "Erledigt",
    "result.failed": "Nicht erledigt",
    "result.at": "{action}, {at}",
    "done.reset.unconfirmed": "Nichts zurückgesetzt: Das Häkchen fehlte.",
    "done.public.unconfirmed": "Nichts umgestellt: Das Häkchen fehlte.",
    "done.create.unconfirmed": "Nichts angelegt: Das Häkchen fehlte.",
    "done.create.unfit": "Nichts angelegt: {reason}",
    "done.reset.asked": "Angefordert: {slug} wird zurückgesetzt. Danach hat er keinen Durchlauf.",
    "done.public.asked": "Angefordert: {slug} wird {state}.",
    "done.create.asked": "Angefordert: {slug} wird angelegt, nicht öffentlich. In einigen Sekunden steht er "
    "unter {where}; auf die Website stellst du ihn hier mit dem Schloss in seiner Zeile.",
    "done.change.again": "Das ist schon angefordert.",
    "done.create.go": "Zur Moderationsseite von {slug}",
    "state.public": "öffentlich",
    "state.hidden": "nicht öffentlich",
    "step.change": "Auftrag",
    "overview.title": "Moderation · alle Wettbewerbe",
    "overview.heading": "Moderation",
    "overview.intro": "Alle Wettbewerbe. Hier legst du einen an, stellst ihn auf die Website oder nimmst "
    "ihn herunter, setzt ihn zurück oder löschst ihn. Abgaben, Durchläufe und Bilder eines Wettbewerbs "
    "stehen auf seiner eigenen Seite.",
    "overview.reading": "Diese Seite kann hier nur lesen: Ohne Ort für Aufträge legt sie nichts an und "
    "ändert nichts.",
    "overview.go": "Alle Wettbewerbe verwalten",
    "own.public": "Auf der Website: {state}.",
    "comps.count": "Abgaben",
    "delete.what": "Löschen nimmt {slug} aus der Liste: Eintrag, Seed-Historie und Labels legt der Server "
    "beiseite, gelöscht wird nichts. Seine Abgaben bleiben im Depot, das Kürzel bleibt vergeben.",
    "delete.public": "{slug} steht auf der Website. Löschen kannst du ihn, wenn du ihn heruntergenommen hast.",
    "delete.confirm": "Ja, {slug} löschen.",
    "button.delete": "Löschen",
    "done.delete.unconfirmed": "Nichts gelöscht: Das Häkchen fehlte.",
    "done.delete.asked": "Angefordert: {slug} wird gelöscht.",
    # The overview's buttons in the table and the dialogs they open (§45.1).
    "comps.act": "Aktionen",
    "comps.on": "öffentlich",
    "comps.off": "nicht öffentlich",
    "act.public": "{slug}: {state}. Umstellen",
    "act.public.code": "{slug}: öffentlich, aus dem Depot",
    "act.reset": "{slug} zurücksetzen",
    "act.delete": "{slug} löschen",
    "ask.public": "{slug} auf der Website",
    "ask.reset": "{slug} zurücksetzen",
    "ask.delete": "{slug} löschen",
    "button.cancel": "Abbrechen",
    "button.close": "Schließen",
    # On the page of a competition the site does not show, at the top (§45.2).
    "hidden.head": "{slug} ist nicht öffentlich.",
    "hidden.what": "Die Seiten unter /{slug}/ gibt es noch nicht, die Startseite nennt ihn nicht, und der "
    "Dienst nimmt keine Abgabe an. Auf die Website stellst du ihn mit dem Schloss in seiner Zeile:",
    "hidden.go": "zur Übersicht",
    # While the server works on a request, the page says what, and loads itself again (§45.3).
    "wait.head": "Der Server arbeitet noch an:",
    "wait.run": "Durchlauf {n} von {slug} ziehen",
    "wait.create": "{slug} anlegen, danach unter {where}",
    "wait.edit": "{slug} speichern",
    "wait.public.on": "{slug} öffentlich machen",
    "wait.public.off": "{slug} von der Website nehmen",
    "wait.reset": "{slug} zurücksetzen",
    "wait.delete": "{slug} löschen",
    "wait.erase": "Löschungen im Depot: {n}",
    "wait.again": "Diese Seite lädt sich alle {seconds} Sekunden neu, bis alles erledigt ist. Steht ein "
    "Auftrag länger als einige Minuten hier, hängt er; warum, steht im Journal des Servers.",
}

# What the forms of a challenge send besides token, action and the box (§47.5): the fields it is
# made with, and those its page changes.
NEW_FIELDS = ("slug", "task", "size")
EDIT_FIELDS = (
    "generator",
    "example",
    "title_de",
    "title_en",
    "summary_de",
    "summary_en",
    "description_de",
    "description_en",
    "names_de",
    "names_en",
)


def drawn(lines: str) -> str:
    """An icon, drawn here in the colour of the text around it: no file, no script, no style."""
    return (
        '<svg class="icon" viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" '
        'stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">'
        f"{lines}</svg>"
    )


# The bin; the lock, shut for a competition the site does not show and open for one it shows;
# and the arrow back of a reset.
BIN = drawn('<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6"/>')
SHUT = drawn(
    '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>'
)
OPEN = drawn(
    '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 7.7-1.5"/>'
)
BACK = drawn(
    '<path d="M4 12a8 8 0 1 0 2.3-5.7L4 8.6"/><path d="M4 4v4.6h4.6"/>'
)


def owns(path: str) -> bool:
    """Whether a request path, query and all, is this page's to answer."""
    path = urllib.parse.urlsplit(path).path
    return bool(ROUTE.fullmatch(path) or WITHOUT_SLASH.fullmatch(path))


def say(key: str, **params: object) -> str:
    return esc(SAYS[key].format(**params))


def say_with(key: str, **parts: str) -> str:
    """A sentence with HTML in its places, a link say; each part is escaped by its caller."""
    return esc(SAYS[key]).format(**parts)


def mod_link(slug: str) -> str:
    """The way to a competition's page of the moderation, as a link that shows its path."""
    return f'<a href="/{slug}/mod/">/{esc(slug)}/mod/</a>'


# Seconds between two loads of a page while the server works on what it asked for (§45.3).
REFRESH = 5


@dataclass(frozen=True)
class Entry:
    """One directory below <slug>/submissions/. With a record it is a submission as the service
    writes it; without one, *refused* says why not and *files* is empty."""

    where: str
    record: dict | None = None
    files: dict[str, bytes] = field(default_factory=dict)
    refused: str = ""

    @property
    def submission(self) -> dict:
        """The record of an entry that is a submission. Whoever asks has sorted out the entries
        that are none; asking one of those is a mistake in the caller and raises LookupError.
        The message names no place: a place carries a team's key."""
        if self.record is None:
            raise LookupError("not a submission")
        return self.record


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
    good = sorted(
        (e for e in found if e.record),
        key=lambda e: (e.submission["received"], e.submission["id"]),
        reverse=True,
    )
    return good + sorted(
        (e for e in found if not e.record), key=lambda e: e.where
    )


def read_one(slug: str, team: str, name: str, team_fd: int) -> Entry:
    where = f"{team}/{name}"
    try:
        record, files = worker.read_item(name, team_fd)
        if record["key"] != team or record["competition"] != slug:
            raise worker.Refused(
                "the record does not describe the directory it lies in"
            )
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
    text, marked = HIDDEN.subn(
        lambda found: f"⟦U+{ord(found.group()):04X}⟧", text
    )
    return esc(text), marked, clean


def is_python(name: str) -> bool:
    """Whether the static checker reads this file of a submission: Python in code/."""
    return name.startswith(f"{shape.CODE_DIR}/") and name.endswith(".py")


def checked_block(found: list[static_check.Finding]) -> str:
    """What the static checker says of one file, above the file: a line and a reason for each
    place, and the few characters of the file that it names, shown like the file itself."""
    if not found:
        return f'<p class="note">{say("static.none")}</p>\n'
    items = "\n".join(
        f"<li>{say('static.line', line=f.line, reason=SAYS[f'static.{f.rule}'])} "
        f"<code>{shown(f.subject.encode())[0]}</code></li>"
        for f in found
    )
    return (
        f'<p class="note">{say("static.some", n=len(found))}</p>\n'
        f'<ul class="findings">\n{items}\n</ul>\n'
    )


def kb(size: object) -> str:
    return (
        f"{fmt_number(LANG, size / 1000, 1)} kB"
        if isinstance(size, int)
        else "–"
    )


def number(value: object) -> str:
    return fmt_number(LANG, value) if isinstance(value, float) else "–"


def when(module: Any, iso: str) -> str:
    """The competition's own way of writing a time, without the zone: the column's head names it."""
    return module.fmt_time(iso, LANG).removesuffix(" UTC")


def th(key: str, css: str = "") -> str:
    return (
        f'<th scope="col" class="{css}">{say(key)}</th>'
        if css
        else f'<th scope="col">{say(key)}</th>'
    )


def card(named: str, table: str) -> str:
    """A wide table in its box: it scrolls sideways where the page is narrow, so the keyboard
    reaches it, and the heading above names it (DEVELOPMENT_PLAN.md §42.3 Nr. 8)."""
    return f'<div class="card" role="region" tabindex="0" aria-labelledby="{named}">\n{table}\n</div>'


@dataclass(frozen=True)
class Answer:
    status: int
    html: str
    # A file instead of a page: the preview sheets of a competition the site does not show yet.
    body: bytes = b""
    content_type: str = ""


class Mod:
    """The pages. *desk* is what can score and discard (tools/moderate.py, Desk); without one
    the page only reads."""

    def __init__(
        self,
        clone: Path,
        site: Site,
        *,
        scores: dict[str, Path] | None = None,
        desk: Any = None,
        requests: Path | None = None,
        draws: Path | None = None,
        run_tables: dict[str, Path] | None = None,
        scored_here: bool = False,
        folder: Path | None = None,
        tables: Path | None = None,
    ) -> None:
        if desk is not None and requests is not None:
            raise ValueError(
                "Mod(): a desk erases itself; requests are for the page without one"
            )
        self.clone = clone
        # Where a request to erase is left for the worker (service/erasure.py). Without a desk
        # and without this the page only reads.
        self.requests = requests
        # Where a request for a new run is left for the draw (service/draws.py, §40). A desk
        # that can draw (tools/dev.py) draws itself instead.
        self.draws = draws
        # Whether the tables this page reads are written next to it, by the scorer on the server
        # (service/score.py, §24). Only changes what the page says about itself.
        self.scored_here = scored_here
        # The banner and the noindex of the preview belong to the public pages. This one is never
        # public; it says so in a header of its own.
        self.site = replace(site, staging=False)
        self.desk = desk
        # The competitions made on this page (service/competitions.py, §43.7), and the scorer's
        # directory: its tables and, next to them, the preview sheets of every current run.
        self.folder = folder
        self.tables = tables
        self.given_scores = scores or {}
        self.given_runs = run_tables or {}
        self.token = secrets.token_urlsafe(24)
        self.busy = threading.Lock()
        # What the check said, by the digest of the bytes it was said about: a submission does
        # not change, and the list is read on every visit.
        self.checked: dict[tuple[str, bytes], list[Problem]] = {}

    def contest(self, slug: str) -> Any:
        """The competition *slug*, public or not, or None where there is none. Each brings its
        contract: the form of a file is checked against it, without a label."""
        return competitions.find(self.folder, slug)

    def score_table(self, slug: str) -> Path:
        """The table the numbers come from: the scorer's on the server."""
        given = self.given_scores.get(slug)
        if given is not None:
            return given
        if self.tables is not None:
            return self.tables / f"{slug}.json"
        return self.contest(slug).SCORES

    def run_table(self, slug: str) -> Path:
        """Where the runs are read from: the scorer's table, which on the server is the one the
        numbers come from as well; at a desk its own table knows run 1 only."""
        return self.given_runs.get(slug) or self.score_table(slug)

    @property
    def can_erase(self) -> bool:
        return self.desk is not None or self.requests is not None

    @property
    def can_draw(self) -> bool:
        return self.draws is not None or callable(
            getattr(self.desk, "draw", None)
        )

    @property
    def headers(self) -> dict[str, str]:
        return ACTING if self.can_erase or self.can_draw else READING

    def runs(self, slug: str) -> list[sitelib.Run]:
        """The competition's runs as the score table names them, oldest first. Never from the
        seed history: this page does not get to read it."""
        return self.contest(slug).runs_of(self.run_table(slug))

    def drawing(self, slug: str) -> list[int]:
        """The runs asked for and not yet drawn, by the number they will have."""
        if self.draws is None:
            return []
        return sorted(
            record["after"] + 1
            for record in draws.asked(self.draws)
            # Only requests for a run; a reset, a switch or a new competition is none.
            if "action" not in record and record["competition"] == slug
        )

    def asked(self, slug: str) -> set[tuple[str, str | None]]:
        """(team key, id or None for the whole team) of every request that waits for the worker."""
        if self.requests is None:
            return set()
        waiting = erasure.asked(self.requests)
        return {
            (record["key"], record["id"])
            for record in waiting
            if record["competition"] == slug
        }

    # ------------------------------------------------------------------ reading

    def shape_of(self, slug: str, entry: Entry) -> list[Problem]:
        """What check_submission() says about the CSV: the one definition of "valid", against the
        competition's contract. From the bytes the reader returned, never from a path a second time."""
        data = entry.files["submission.csv"]
        key = (slug, hashlib.sha256(data).digest())
        if key not in self.checked:
            self.checked[key] = self.contest(slug).check_submission(data)
        return self.checked[key]

    def would_drop(self, table: dict[tuple[str, str], dict]) -> list[dict]:
        return self.desk.would_drop(list(table.values())) if self.desk else []

    # -------------------------------------------------------------------- pages

    def shell(
        self,
        slug: str,
        title: str,
        body: str,
        status: int = 200,
        refresh: tuple[int, str] | None = None,
    ) -> Answer:
        html = sitelib.page(
            self.site,
            lang=LANG,
            path=f"/{slug}/mod/",
            title=title,
            description=SAYS["description"],
            body=body,
            refresh=refresh,
        )
        return Answer(status, html)

    def crumbs(self, slug: str, leaf: bool) -> str:
        """The way here, as on every page of the site. The list is the current page (*leaf*);
        one submission or a question before acting is a step below it. While the site does not
        show the competition, its pages do not exist: the way leads through the overview, and
        nothing links to /<slug>/ (§45.2)."""
        home = (sitelib.home_path(LANG), self.site.host)
        if self.contest(slug).public:
            trail = [home, (f"/{slug}/", slug)]
            mod = (f"/{slug}/mod/", SAYS["crumb"])
        else:
            trail = [home, (OVERVIEW, SAYS["crumb"])]
            mod = (f"/{slug}/mod/", slug)
        if leaf:
            return sitelib.crumbs(LANG, trail, mod)
        return sitelib.crumbs(LANG, [*trail, mod])

    def token_field(self) -> str:
        return f'<input type="hidden" name="token" value="{esc(self.token)}">'

    def bin_link(self, slug: str, record: dict, words: bool = False) -> str:
        """The way to the page that asks before it erases. A link, not a button: nothing happens
        until that page's box is ticked."""
        href = f"/{slug}/mod/?step=erase&amp;id={esc(record['id'])}"
        if words:
            # The words it shows are its name: a second one would not be what one sees.
            return f'<a class="bin" href="{href}">{BIN} {say("erase.one")}</a>'
        # Its name, for a screen reader; no tooltip, which appears only under a mouse (§42.3 Nr. 22).
        label = say("erase.link", team=record["team"], sid=record["id"])
        return f'<a class="bin" href="{href}" aria-label="{label}">{BIN}</a>'

    def shape_cell(self, problems: list[Problem]) -> str:
        if not problems:
            return f"<td>{say('shape.ok')}</td>"
        return f'<td class="err">{esc(" ".join(p.text(LANG) for p in problems))}</td>'

    def list_page(
        self, slug: str, note: tuple[bool, list[str]] | None = None
    ) -> Answer:
        module = self.contest(slug)
        first, second = module.metrics
        entries = read_clone(self.clone, slug)
        good = [entry for entry in entries if entry.record]
        odd = [entry for entry in entries if not entry.record]
        table = read_table(self.score_table(slug))
        dropped = self.would_drop(table)
        marked = {(row["key"], row["id"]) for row in dropped}
        asked = self.asked(slug)

        rows = []
        for entry in good:
            record = entry.submission
            scored = table.get((record["key"], record["id"]), {})
            code = sum(
                1
                for name in entry.files
                if name.startswith(f"{shape.CODE_DIR}/")
            )
            # What the rule would take is said under the name: one column less, and the scores
            # stay in view without scrolling the table sideways.
            going = (
                f'<br><span class="hint">{say("rule.drop")}</span>'
                if (record["key"], record["id"]) in marked
                else ""
            )
            if (record["key"], record["id"]) in asked or (
                record["key"],
                None,
            ) in asked:
                going += f'<br><span class="hint">{say("asked")}</span>'
            link = f'<a href="/{slug}/mod/?id={esc(record["id"])}">{esc(record["team"])}</a>'
            cells = [
                f'<th scope="row" class="name">{link}{going}</th>',
                f"<td>{esc(when(module, record['received']))}</td>",
                f'<td class="num">{code or "–"}</td>',
                f'<td class="num">{esc(kb(record["bytes"]))}</td>',
                f"<td>{esc(record['terms'])}</td>",
                self.shape_cell(self.shape_of(slug, entry)),
                f'<td class="num">{esc(number(scored.get(first.key)))}</td>',
                f'<td class="num">{esc(number(scored.get(second.key)))}</td>',
            ]
            if self.can_erase:
                cells.append(
                    f'<td class="act">{self.bin_link(slug, record)}</td>'
                )
            rows.append(f"<tr>{''.join(cells)}</tr>")

        heads = [
            ("th.team", ""),
            ("th.received", ""),
            ("th.code", "num"),
            ("th.size", "num"),
            ("th.terms", ""),
            ("th.shape", ""),
            (f"th.{first.key}", "num"),
            (f"th.{second.key}", "num"),
        ]
        head = "".join(th(key, css) for key, css in heads)
        if self.can_erase:
            # The column of the bins has no heading to read, only one to hear.
            head += f'<th scope="col" class="act" aria-label="{say("th.erase")}"></th>'
        if rows:
            listing = card(
                "listed",
                f'<table class="tight">\n<thead><tr>{head}</tr></thead>\n<tbody>\n'
                + "\n".join(rows)
                + "\n</tbody>\n</table>",
            )
        else:
            listing = (
                f'<div class="card"><p class="empty">{say("empty")}</p></div>'
            )

        scored_here = sum(
            1
            for entry in good
            if (entry.submission["key"], entry.submission["id"]) in table
        )
        count = say(
            "count",
            n=len(good),
            teams=len({entry.submission["key"] for entry in good}),
            scored=scored_here,
        )
        body = [
            f"<header>\n{self.crumbs(slug, leaf=True)}\n"
            f'<h1 id="listed">{sitelib.mark()}{say("title", slug=slug)}</h1>\n<p>{count}</p>\n</header>'
        ]
        if note:
            body.append(self.note(*note))
        waiting = self.waiting(slug)
        if waiting:
            body.append(self.waiting_box(waiting))
        if hidden := self.hidden_note(slug):
            body.append(hidden)
        body.append(
            self.controls(slug, dropped) if self.desk else self.reading_note()
        )
        body.append(listing)
        body.append(self.runs_section(slug))
        body.append(self.own_section(slug))
        if odd:
            items = "\n".join(
                f"<li><code>{esc(entry.where)}</code>: <code>{esc(entry.refused)}</code></li>"
                for entry in odd
            )
            body.append(
                f'<h2>{say("odd.heading")}</h2>\n<p>{say("odd.intro")}</p>\n<ul class="msgs errors">\n{items}\n</ul>'
            )
        return self.shell(
            slug,
            SAYS["title"].format(slug=slug),
            "\n\n".join(body),
            refresh=(REFRESH, f"/{slug}/mod/") if waiting else None,
        )

    def waiting(self, slug: str | None) -> list[str]:
        """What the server has not done yet of what this page asked for, a line each in words
        (§45.3): on the overview every request for the draw, on a competition's page those about
        it and its erasures. Read like the rest, through draws.asked() and erasure.asked()."""
        lines = []
        if self.draws is not None:
            for record in draws.asked(self.draws):
                action = record.get("action")
                name = (
                    record["fields"]["slug"]
                    if action == "create"
                    else record["competition"]
                )
                if slug is not None and name != slug:
                    continue
                if action is None:
                    lines.append(
                        say("wait.run", n=record["after"] + 1, slug=name)
                    )
                elif action == "create":
                    lines.append(
                        say_with(
                            "wait.create", slug=esc(name), where=mod_link(name)
                        )
                    )
                elif action == "public":
                    on = record["public"]
                    lines.append(
                        say(
                            "wait.public.on" if on else "wait.public.off",
                            slug=name,
                        )
                    )
                else:
                    lines.append(say(f"wait.{action}", slug=name))
        if slug is not None and self.requests is not None:
            erasing = sum(
                1
                for record in erasure.asked(self.requests)
                if record["competition"] == slug
            )
            if erasing:
                lines.append(say("wait.erase", n=erasing))
        return lines

    def waiting_box(self, lines: list[str]) -> str:
        items = "\n".join(f"<li>{line}</li>" for line in lines)
        return (
            f'<div class="answer waiting" role="status">\n<p>{say("wait.head")}</p>\n'
            f"<ul>\n{items}\n</ul>\n"
            f'<p class="note">{say("wait.again", seconds=REFRESH)}</p>\n</div>'
        )

    def hidden_note(self, slug: str) -> str:
        """For a competition the site does not show, right under the heading: that its pages do
        not exist yet, and where it is switched on (§45.2). Without it, the only sign was a "nein"
        at the foot of the page, and the way above it led to a 404."""
        if self.contest(slug).public:
            return ""
        return (
            f'<div class="hidden-note">{SHUT}<p><strong>{say("hidden.head", slug=slug)}</strong> '
            f'{say("hidden.what", slug=slug)} <a href="{OVERVIEW}">{say("hidden.go")}</a></p></div>'
        )

    def runs_section(self, slug: str) -> str:
        """The runs, the current one marked, and where the page can ask for a new one, the form."""
        module = self.contest(slug)
        known = self.runs(slug)
        current = known[-1].number if known else 0
        items = []
        for run in reversed(known):
            name = (
                say(
                    "runs.since",
                    n=run.number,
                    since=module.fmt_time(run.since, LANG),
                )
                if run.since
                else say("runs.first", n=run.number)
            )
            mark = (
                f' <span class="hint">({say("runs.current")})</span>'
                if run.number == current
                else ""
            )
            items.append(f"<li>{name}{mark}</li>")
        parts = [
            f'<h2 id="runs">{say("runs.heading")}</h2>',
            "<ul>\n" + "\n".join(items) + "\n</ul>"
            if items
            else f"<p>{say('runs.none')}</p>",
            f'<p class="hint">{say("runs.from.table")}</p>',
        ]
        if not self.can_draw:
            return "\n".join(parts)
        # A challenge's run has one seed (§47.3), one of the repository's two.
        one = ".one" if self.contest(slug).origin == "challenge" else ""
        waiting = self.drawing(slug)
        if waiting:
            parts.append(
                f'<p class="note">{say("draw.waiting", n=waiting[0], current=current)}</p>'
            )
            return "\n".join(parts)
        parts.append(
            f'<form class="submit" method="post" action="/{slug}/mod/" aria-labelledby="runs">\n{self.token_field()}\n'
            f'<input type="hidden" name="after" value="{current}">\n'
            f'<p class="hint">{say("draw.what" + one)}</p>\n'
            f'<p class="hint">{say("draw.seeds" + one, digits=draws.DIGITS, bits=draws.BITS)}</p>\n'
            + "".join(
                self.seed_field(name)
                for name in ((draws.SEED,) if one else draws.SEEDS)
            )
            + '<p class="consent"><input id="draw-confirm" name="confirm" type="checkbox" value="1" required>'
            f'<label for="draw-confirm">{say("draw.confirm", n=current + 1)}</label></p>\n'
            f'<p><button type="submit" name="action" value="draw">{say("button.draw")}</button></p>\n'
            "</form>"
        )
        return "\n".join(parts)

    @staticmethod
    def seed_field(name: str) -> str:
        """One field for a typed seed. Always empty: the page never writes a seed into itself,
        and the browser is asked not to keep one."""
        label = say(
            {"train_seed": "draw.train", "test_seed": "draw.test"}.get(
                name, "draw.seed"
            )
        )
        pattern = draws.TYPED.pattern
        return (
            f'<p><label for="{name}">{label}</label>\n'
            f'<input id="{name}" name="{name}" type="text" inputmode="numeric" '
            f'pattern="{esc(pattern)}" maxlength="{draws.LONGEST}" autocomplete="off" '
            f'spellcheck="false">\n'
            f'<span class="hint">{say("draw.empty")}</span></p>\n'
        )

    def own_section(self, slug: str) -> str:
        """What this page shows of the competition beyond its submissions and runs: the pictures
        of its current run, and the way to the overview, where it is switched, reset and deleted
        (§45)."""
        contest = self.contest(slug)
        state = say("comps.yes" if contest.public else "comps.no")
        editing = (
            f'<p><a href="/{slug}/mod/?bearbeiten=1">{say("edit.go")}</a></p>'
            if contest.origin == "challenge" and self.can_draw
            else ""
        )
        return "\n".join(
            part
            for part in (
                self.result_note(slug),
                editing,
                self.preview_figures(slug),
                f'<p class="note">{say("own.public", state=state)} '
                f'<a href="{OVERVIEW}">{say("overview.go")}</a></p>',
            )
            if part
        )

    # ------------------------------------------------------------- challenges (§47.5)

    def results(self, slug: str | None = None) -> list[dict]:
        """What the draw said about the last requests (service/draw.py, report()), newest first;
        those about *slug* where it is given."""
        if self.tables is None:
            return []
        try:
            found = json.loads(
                (self.tables / "requests.json").read_text(encoding="utf-8")
            )["results"]
        except (OSError, ValueError, KeyError, TypeError):
            return []
        if not isinstance(found, list):
            return []
        return [
            item
            for item in found
            if isinstance(item, dict)
            and isinstance(item.get("said"), str)
            and (slug is None or item.get("competition") == slug)
        ]

    def result_note(self, slug: str | None, create: bool = False) -> str:
        """The last request about *slug* and what became of it; the generator's own words, where
        it failed with seed 0, as they came (escaped, in a block of their own)."""
        found = [
            item
            for item in self.results(slug)
            if not create or item.get("action") == "create"
        ]
        if not found:
            return ""
        item = found[0]
        head = say("result.ok" if item.get("ok") else "result.failed")
        at = str(item.get("at", ""))
        return (
            f'<h2 id="result-{esc(slug or "new")}">{say("result.heading")}</h2>\n'
            f'<p class="note">{head}: {say("result.at", action=item.get("action", ""), at=at)}</p>\n'
            + sitelib.code_block(item["said"])
        )

    @staticmethod
    def task_of(task: str, size: int) -> str:
        """The task in words, unescaped: whoever puts it into the page escapes it."""
        return SAYS[f"task.short.{task}"].format(n=size)

    @staticmethod
    def values_of(fields: dict) -> dict[str, str]:
        """The form's values for the fields of a challenge (challenge.EDITABLE)."""
        values = {
            "generator": fields.get("generator", ""),
            "example": fields.get("example", ""),
        }
        for lang in challenge.LANGS:
            values[f"title_{lang}"] = fields.get("title", {}).get(lang, "")
            values[f"summary_{lang}"] = fields.get("summary", {}).get(lang, "")
            values[f"description_{lang}"] = fields.get("description", {}).get(
                lang, ""
            )
            values[f"names_{lang}"] = "\n".join(
                fields.get("class_names", {}).get(lang, ())
            )
        return values

    @staticmethod
    def fields_from(one: dict[str, str]) -> dict:
        """The fields of a challenge from the form, as a request carries them. A textarea sends
        CRLF; the form is ours, so its line ends become LF here, and a name per line."""

        def lines(name: str) -> str:
            return one.get(name, "").replace("\r\n", "\n").replace("\r", "\n")

        fields: dict[str, Any] = {
            "generator": lines("generator"),
            "example": lines("example"),
            "title": {
                lang: one.get(f"title_{lang}", "").strip()
                for lang in challenge.LANGS
            },
            "summary": {
                lang: text
                for lang in challenge.LANGS
                if (text := one.get(f"summary_{lang}", "").strip())
            },
            "description": {
                lang: text
                for lang in challenge.LANGS
                if (text := lines(f"description_{lang}").strip())
            },
            "class_names": {
                lang: [
                    name.strip()
                    for name in lines(f"names_{lang}").split("\n")
                    if name.strip()
                ]
                for lang in challenge.LANGS
            },
        }
        if not any(fields["class_names"].values()):
            fields["class_names"] = {}
        return fields

    def edit_form(
        self, values: dict[str, str], slug: str | None, entry: Any = None
    ) -> str:
        """The one form of a challenge (§47.5): to make one (*slug* None, with slug, task and
        number) or to change one (*entry*, the three fixed and named). No script: textareas."""
        heading = "edit" if slug else "new"

        def text(
            key: str,
            label: str,
            hint: str = "",
            needed: bool = False,
            longest: int = 200,
        ) -> str:
            note = f'\n<span class="hint">{hint}</span>' if hint else ""
            return (
                f'<p><label for="{heading}-{key}">{label}</label>\n'
                f'<input id="{heading}-{key}" name="{key}" type="text" maxlength="{longest}"'
                f'{" required" if needed else ""} autocomplete="off" spellcheck="false" '
                f'value="{esc(values.get(key, ""))}">{note}</p>\n'
            )

        def area(
            key: str, label: str, hint: str, rows: int, code: bool = False
        ) -> str:
            return (
                f'<p><label for="{heading}-{key}">{label}</label>\n'
                f'<textarea id="{heading}-{key}" name="{key}" rows="{rows}" '
                + (
                    'wrap="off" spellcheck="false" autocapitalize="off" autocomplete="off" '
                    if code
                    else ""
                )
                + f'aria-describedby="{heading}-{key}-hint">{esc(values.get(key, ""))}</textarea>\n'
                f'<span class="hint" id="{heading}-{key}-hint">{hint}</span></p>\n'
            )

        parts = []
        if slug is None:
            options = "".join(
                f'<option value="{task}"{" selected" if values.get("task") == task else ""}>'
                f"{say(f'task.{task}')}</option>"
                for task in challenge.TASKS
            )
            parts += [
                text("slug", say("new.slug"), say("new.slug.hint"), True, 24),
                f'<p><label for="new-task">{say("new.task")}</label>\n'
                f'<select id="new-task" name="task">{options}</select></p>\n',
                f'<p><label for="new-size">{say("new.size")}</label>\n'
                f'<input id="new-size" name="size" type="number" min="1" max="{challenge.WIDTH_MAX}" '
                f'required value="{esc(values.get("size", ""))}">\n'
                f'<span class="hint">{say("new.size.hint")}</span></p>\n',
            ]
        else:
            parts.append(
                f"<p>{say('edit.fixed', slug=slug, task=self.task_of(entry.task, entry.size))}</p>\n"
                f'<input type="hidden" name="competition" value="{esc(slug)}">\n'
            )
        parts += [
            area(
                "generator",
                say("edit.generator"),
                say("edit.generator.hint"),
                30,
                True,
            ),
            area(
                "example",
                say("edit.example"),
                say("edit.example.hint"),
                18,
                True,
            ),
            text(
                "title_de",
                say("edit.title.de"),
                needed=True,
                longest=challenge.TITLE_MAX,
            ),
            text(
                "title_en",
                say("edit.title.en"),
                needed=True,
                longest=challenge.TITLE_MAX,
            ),
            text(
                "summary_de",
                say("edit.summary.de"),
                say("edit.summary.hint"),
                longest=challenge.SUMMARY_MAX,
            ),
            text(
                "summary_en",
                say("edit.summary.en"),
                say("edit.summary.hint"),
                longest=challenge.SUMMARY_MAX,
            ),
            area(
                "description_de",
                say("edit.description.de"),
                say("edit.description.hint"),
                6,
            ),
            area(
                "description_en",
                say("edit.description.en"),
                say("edit.description.hint"),
                6,
            ),
            area("names_de", say("edit.names.de"), say("edit.names.hint"), 4),
            area("names_en", say("edit.names.en"), say("edit.names.hint"), 4),
        ]
        if slug is not None:
            parts.append(
                f'<p class="consent"><input id="edit-end" name="end" type="checkbox" value="1">'
                f'<label for="edit-end">{say("edit.end")}</label></p>\n'
            )
        action = "edit" if slug else "create"
        return (
            f'<form class="submit" method="post" action="{f"/{slug}/mod/" if slug else OVERVIEW}" '
            f'aria-labelledby="{heading}">\n{self.token_field()}\n'
            + "".join(parts)
            + f'<p class="consent"><input id="{heading}-confirm" name="confirm" type="checkbox" value="1" required>'
            f'<label for="{heading}-confirm">{say("new.confirm" if slug is None else "edit.confirm")}</label></p>\n'
            f'<p><button type="submit" name="action" value="{action}">'
            f"{say('button.create' if slug is None else 'button.save')}</button></p>\n"
            "</form>"
        )

    def new_links(self) -> str:
        """Where a new challenge starts: one link per template (§47.5)."""
        found = challenge.templates()
        links = "\n".join(
            f'<li><a href="{OVERVIEW}?neu={esc(name)}">{esc(template.label)}</a></li>'
            for name, template in found.items()
        )
        return (
            f'<h2 id="new">{say("new.heading")}</h2>\n<p>{say("new.what")}</p>\n'
            f"<p>{say('new.from')}</p>\n<ul>\n{links}\n</ul>\n"
            + self.result_note(None, create=True)
        )

    def new_page(
        self,
        values: dict[str, str],
        note: tuple[bool, list[str]] | None = None,
    ) -> Answer:
        trail = [
            (sitelib.home_path(LANG), self.site.host),
            (OVERVIEW, SAYS["crumb"]),
        ]
        body = [
            f"<header>\n{sitelib.crumbs(LANG, trail, (OVERVIEW, say('new.heading')))}\n"
            f'<h1 id="new">{sitelib.mark()}{say("new.heading")}</h1>\n'
            f"<p>{say('new.what')}</p>\n</header>"
        ]
        if note:
            body.append(self.note(*note))
        body.append(self.edit_form(values, None))
        html = sitelib.page(
            self.site,
            lang=LANG,
            path=OVERVIEW,
            title=SAYS["new.title"],
            description=SAYS["description"],
            body="\n\n".join(body),
        )
        return Answer(200, html)

    def edit_page(
        self,
        slug: str,
        values: dict[str, str] | None = None,
        note: tuple[bool, list[str]] | None = None,
    ) -> Answer | None:
        entry = competitions.entry_or_repo(self.folder, slug)
        if entry is None or not self.can_draw or self.folder is None:
            return None
        trail = [
            (sitelib.home_path(LANG), self.site.host),
            (OVERVIEW, SAYS["crumb"]),
            (f"/{slug}/mod/", slug),
        ]
        body = [
            f"<header>\n{sitelib.crumbs(LANG, trail, (f'/{slug}/mod/', say('edit.heading')))}\n"
            f'<h1 id="edit">{sitelib.mark()}{esc(slug)} · {say("edit.heading")}</h1>\n'
            f"<p>{say('edit.what')}</p>\n</header>"
        ]
        if note:
            body.append(self.note(*note))
        result = self.result_note(slug)
        if result:
            body.append(result)
        body.append(
            self.edit_form(
                values or self.values_of(entry.editable()), slug, entry
            )
        )
        html = sitelib.page(
            self.site,
            lang=LANG,
            path=f"/{slug}/mod/",
            title=say("edit.title", slug=slug),
            description=SAYS["description"],
            body="\n\n".join(body),
        )
        return Answer(200, html)

    def overview(self, note: tuple[bool, list[str]] | None = None) -> Answer:
        """/mod/: every competition, and what is done to a competition as a whole (§45): make
        one, show it on the site or take it off, reset it, delete it. What is done within one,
        its submissions and its runs, is on its own page. Since §45.1 each of the three is a
        button in the competition's row, and its form, with what it does, waits in a dialog."""
        contests = competitions.every(self.folder)
        rows = []
        dialogs = []
        for contest in contests:
            slug = contest.slug
            known = contest.runs_of(self.run_table(slug))
            entry = (
                competitions.entry_or_repo(self.folder, slug)
                if contest.origin == "challenge"
                else None
            )
            kind = (
                self.task_of(entry.task, entry.size)
                if entry is not None
                else SAYS["comps.code"]
            )
            arrived = sum(
                1 for entry in read_clone(self.clone, slug) if entry.record
            )
            lock, acts, asks = self.asks(contest)
            dialogs += asks
            rows.append(
                "<tr>"
                f'<th scope="row" class="name"><a href="/{slug}/mod/">{esc(slug)}</a></th>'
                f"<td>{esc(contest.COMPETITION.title[LANG])}</td>"
                f"<td>{esc(kind)}</td>"
                f'<td class="num">{known[-1].number if known else say("comps.norun")}</td>'
                f'<td class="num">{arrived}</td>'
                f'<td class="state">{lock}</td>'
                + (f'<td class="act">{acts}</td>' if self.can_draw else "")
                + "</tr>"
            )
        head = "".join(
            th(key, css)
            for key, css in (
                ("comps.slug", ""),
                ("comps.title", ""),
                ("comps.task", ""),
                ("comps.run", "num"),
                ("comps.count", "num"),
                ("comps.public", "state"),
            )
        )
        if self.can_draw:
            # As the bins' column on a competition's page: a heading to hear, none to read.
            head += f'<th scope="col" class="act" aria-label="{say("comps.act")}"></th>'
        trail = [(sitelib.home_path(LANG), self.site.host)]
        body = [
            f"<header>\n{sitelib.crumbs(LANG, trail, (OVERVIEW, SAYS['crumb']))}\n"
            f'<h1 id="comps">{sitelib.mark()}{say("overview.heading")}</h1>\n'
            f"<p>{say('overview.intro')}</p>\n</header>"
        ]
        if note:
            body.append(self.note(*note))
        waiting = self.waiting(None)
        if waiting:
            body.append(self.waiting_box(waiting))
        body.append(
            card(
                "comps",
                f'<table class="tight">\n<thead><tr>{head}</tr></thead>\n<tbody>\n'
                + "\n".join(rows)
                + "\n</tbody>\n</table>",
            )
        )
        unread = competitions.read_all(self.folder)[1]
        if unread:
            body.append(
                f'<p class="note">{say("comps.unread")}</p>\n<ul class="msgs errors">\n'
                + "\n".join(
                    f"<li><code>{esc(line)}</code></li>" for line in unread
                )
                + "\n</ul>"
            )
        if not self.can_draw:
            body.append(f'<p class="note">{say("overview.reading")}</p>')
        else:
            body += dialogs
            if self.folder is not None:
                body.append(self.new_links())
        html = sitelib.page(
            self.site,
            lang=LANG,
            path=OVERVIEW,
            title=SAYS["overview.title"],
            description=SAYS["description"],
            body="\n\n".join(body),
            refresh=(REFRESH, OVERVIEW) if waiting else None,
        )
        return Answer(200, html)

    def asks(self, contest: Any) -> tuple[str, str, list[str]]:
        """One competition in the overview's table (§45.1): the lock, shut or open as the site
        hides or shows it; the buttons that reset and delete it; and the dialog each of them
        opens, with what it does, the form, its box and its button, as the forms stood under the
        table before. A button opens its dialog without a script (`commandfor`, `command`), and
        nothing is sent until the box is ticked and the button in the dialog pressed. Where
        nothing can be asked for, the lock is a picture and there are no buttons."""
        slug = contest.slug
        on = contest.public
        lock = OPEN if on else SHUT
        state = SAYS["comps.on" if on else "comps.off"]
        css = "lock on" if on else "lock"
        if not self.can_draw:
            return (
                f'<span class="{css}" role="img" aria-label="{esc(state)}">{lock}</span>',
                "",
                [],
            )
        made_here = contest.origin == "challenge" and self.folder is not None
        # One of this repository's has a switch, but is never deleted (§47.6).
        deletable = made_here and slug not in competitions.code_slugs()

        def button(action: str, css: str, icon: str, label: str) -> str:
            return (
                f'<button type="button" class="{css}" commandfor="ask-{action}-{slug}" '
                f'command="show-modal" aria-haspopup="dialog" aria-label="{label}">{icon}</button>'
            )

        def dialog(
            action: str, what: str, form: tuple[str, str, str] | None
        ) -> str:
            """*form* is the fields, the box's sentence and the button; without it, the dialog
            only says why there is nothing to do."""
            ident = f"ask-{action}-{slug}"
            close = (
                f'<button type="button" class="cancel" commandfor="{ident}" command="close">'
                f"{say('button.cancel' if form else 'button.close')}</button>"
            )
            if form is None:
                rest = f'<p class="buttons">{close}</p>'
            else:
                fields, label, pressed = form
                box = f"{action}-{slug}"
                rest = (
                    f'<form class="submit" method="post" action="{OVERVIEW}">\n'
                    f"{self.token_field()}\n"
                    f'<input type="hidden" name="competition" value="{esc(slug)}">\n{fields}'
                    f'<p class="consent"><input id="{box}" name="confirm" type="checkbox" value="1" required>'
                    f'<label for="{box}">{label}</label></p>\n'
                    f'<p class="buttons"><button type="submit" name="action" value="{action}">{pressed}</button>\n'
                    f"{close}</p>\n"
                    "</form>"
                )
            return (
                f'<dialog id="{ident}" class="ask" aria-labelledby="{ident}-h" closedby="any">\n'
                f'<h2 id="{ident}-h">{say("ask." + action, slug=slug)}</h2>\n'
                f"<p>{what}</p>\n{rest}\n</dialog>"
            )

        asks = []
        if made_here:
            label = say("act.public", slug=slug, state=state)
            asks.append(
                dialog(
                    "public",
                    say("public.on" if on else "public.off", slug=slug),
                    (
                        f'<input type="hidden" name="public" value="{"0" if on else "1"}">\n',
                        say(
                            "public.confirm.off" if on else "public.confirm.on",
                            slug=slug,
                        ),
                        say("button.public.off" if on else "button.public.on"),
                    ),
                )
            )
        else:
            label = say("act.public.code", slug=slug)
            asks.append(dialog("public", say("public.code", slug=slug), None))
        acts = []
        known = self.runs(slug)
        # While a run is asked for, nothing else is: the request names the run it comes after.
        if known and not self.drawing(slug):
            acts.append(
                button("reset", "back", BACK, say("act.reset", slug=slug))
            )
            asks.append(
                dialog(
                    "reset",
                    say("reset.what", slug=slug),
                    (
                        f'<input type="hidden" name="after" value="{known[-1].number}">\n',
                        say("reset.confirm", slug=slug),
                        say("button.reset"),
                    ),
                )
            )
        if deletable:
            acts.append(
                button("delete", "bin", BIN, say("act.delete", slug=slug))
            )
            asks.append(
                dialog("delete", say("delete.public", slug=slug), None)
                if on
                else dialog(
                    "delete",
                    say("delete.what", slug=slug),
                    (
                        "",
                        say("delete.confirm", slug=slug),
                        say("button.delete"),
                    ),
                )
            )
        return button("public", css, lock, label), "\n".join(acts), asks

    def preview_sheets(self, slug: str) -> list[str]:
        """The preview sheets the scorer left next to its tables for *slug*, by their names."""
        if self.tables is None:
            return []
        contest = self.contest(slug)
        return [
            name.rsplit("/", 1)[-1]
            for name in sitelib.preview_names(contest.COMPETITION)
            if (self.tables / f"{slug}.{name.rsplit('/', 1)[-1]}").is_file()
        ]

    def preview_figures(self, slug: str) -> str:
        sheets = self.preview_sheets(slug)
        if not sheets:
            return ""
        contest = self.contest(slug)
        width, height = sitelib.preview_size(contest.COMPETITION.picture)
        names = (contest.COMPETITION.class_names or {}).get(LANG, ())

        def caption(sheet: str) -> str:
            """The class and its name, from the sheet's number (preview-<class>.png)."""
            number = sheet.removeprefix("preview-").removesuffix(".png")
            if number.isdigit() and int(number) < len(names):
                return sitelib.t(
                    LANG,
                    "option.data.class",
                    cls=number,
                    name=names[int(number)],
                )
            return sitelib.t(
                LANG,
                "option.data.first",
                n=sitelib.PREVIEW_COLUMNS * sitelib.PREVIEW_ROWS,
            )

        figures = "\n".join(
            f'<figure><img src="/{slug}/mod/?bild={esc(sheet)}" width="{width}" height="{height}" '
            f'alt="{esc(say("preview.alt", slug=slug, sheet=caption(sheet)))}">'
            f"<figcaption>{esc(caption(sheet))}</figcaption></figure>"
            for sheet in sheets
        )
        return f'<h3>{say("preview.heading")}</h3>\n<div class="previews">\n{figures}\n</div>'

    def preview(self, slug: str, sheet: str) -> Answer | None:
        """One preview sheet, read from beside the tables through the directory, never through a
        link: only a name the competition has a sheet under."""
        if sheet not in self.preview_sheets(slug) or self.tables is None:
            return None
        try:
            folder = os.open(
                self.tables, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
            )
        except OSError:
            return None
        try:
            handle = os.open(
                f"{slug}.{sheet}", os.O_RDONLY | os.O_NOFOLLOW, dir_fd=folder
            )
        except OSError:
            return None
        finally:
            os.close(folder)
        try:
            if not stat.S_ISREG(os.fstat(handle).st_mode):
                return None
            data = os.read(handle, 1_000_000)
        finally:
            os.close(handle)
        return Answer(200, "", data, "image/png")

    def change(self, slug: str, action: str, one: dict) -> Answer | None:
        """Make, switch, reset or delete a competition, from the overview (§45): a request for
        the draw where the page has a place for them, carried out at once where its desk can
        (tools/dev.py). *slug* is the competition the form names; for a new one, empty."""
        if action in ("create", "edit"):
            return self.save(slug or None, action, one)
        if one.get("confirm") != "1":
            return self.overview((False, [say(f"done.{action}.unconfirmed")]))
        contest: Any = self.contest(slug) if slug else None
        if action != "create" and contest is None:
            return None
        target = slug
        if action == "reset":
            known = self.runs(slug)
            current = known[-1].number if known else 0
            if one.get("after") != str(current):
                return self.overview((False, [say("done.draw.changed")]))
            record: dict[str, Any] = {
                "action": "reset",
                "competition": slug,
                "after": current,
            }
            asked = say("done.reset.asked", slug=slug)
        elif action == "delete":
            # One of this repository's is set back by a reset, never deleted (§47.6).
            if (
                contest.origin != "challenge"
                or self.folder is None
                or slug in competitions.code_slugs()
            ):
                return None
            record = {"action": "delete", "competition": slug}
            asked = say("done.delete.asked", slug=slug)
        elif action == "public":
            if contest.origin != "challenge" or one.get("public") not in (
                "0",
                "1",
            ):
                return None
            public = one["public"] == "1"
            record = {"action": "public", "competition": slug, "public": public}
            asked = say(
                "done.public.asked",
                slug=slug,
                state=SAYS["state.public" if public else "state.hidden"],
            )
        else:
            return None
        if self.draws is None:
            return None
        try:
            fresh = draws.leave(self.draws, record)
        except (OSError, ValueError) as error:
            print(
                f"service.mod: {type(error).__name__} while asking for a change",
                file=sys.stderr,
                flush=True,
            )
            failed = say(
                "failed", step=SAYS["step.change"], kind=type(error).__name__
            )
            return self.overview((False, [failed]))
        # A new competition has a page of its own: the answer is the overview and leads there.
        there = (
            [
                f'<a href="/{target}/mod/">{say("done.create.go", slug=target)}</a>'
            ]
            if action == "create"
            else []
        )
        carry = getattr(self.desk, "carry", None)
        if callable(carry):
            with self.busy:
                lines, well = carry()
            made = [esc(line) for line in lines]
            if self.contest(target) is None:
                there = []
            return self.overview((well, made + there))
        if not fresh:
            return self.overview((True, [say("done.change.again")]))
        return self.overview((True, [asked, *there]))

    def save(
        self, slug: str | None, action: str, one: dict[str, str]
    ) -> Answer | None:
        """Make a challenge (*slug* None) or change one, from its form (§47.5): a request for the
        draw, carried out at once where the desk can (tools/dev.py). Whatever is wrong is said
        above the form, and the form keeps what was typed into it."""
        if self.folder is None or not self.can_draw:
            return None
        entry = competitions.entry_or_repo(self.folder, slug) if slug else None
        if slug is not None and entry is None:
            return None
        values = {
            name: one.get(name, "") for name in (*NEW_FIELDS, *EDIT_FIELDS)
        }

        def again(line: str) -> Answer | None:
            if slug is None:
                return self.new_page(values, (False, [line]))
            return self.edit_page(slug, values, (False, [line]))

        if one.get("confirm") != "1":
            return again(say(f"done.{action}.unconfirmed"))
        fields = self.fields_from(one)
        try:
            if slug is None:
                size = one.get("size", "")
                if not size.isdigit() or len(size) > 4:
                    raise challenge.Unfit("size: a whole number")
                fields = challenge.request_fields(
                    {
                        "slug": one.get("slug", "").strip(),
                        "task": one.get("task", ""),
                        "size": int(size),
                        **(
                            {**fields, "class_names": {}}
                            if one.get("task") == "regression"
                            else fields
                        ),
                    },
                    new=True,
                )
                taken = frozenset(
                    {c.slug for c in competitions.every(self.folder)}
                    | competitions.retired_slugs(self.folder)
                )
                challenge.slug_of(fields["slug"], taken)
                record: dict[str, Any] = {"action": "create", "fields": fields}
                target = fields["slug"]
            else:
                assert entry is not None
                if entry.task == "regression":
                    fields["class_names"] = {}
                challenge.request_fields(fields, new=False)
                challenge.edited(entry, fields)
                record = {
                    "action": "edit",
                    "competition": slug,
                    "fields": fields,
                    "end": one.get("end") == "1",
                }
                target = slug
        except challenge.Unfit as unfit:
            return again(say(f"done.{action}.unfit", reason=str(unfit)))
        if self.draws is None:
            return None
        try:
            draws.leave(self.draws, record)
        except (OSError, ValueError) as error:
            print(
                f"service.mod: {type(error).__name__} while asking for a change",
                file=sys.stderr,
                flush=True,
            )
            return again(
                say(
                    "failed",
                    step=SAYS["step.change"],
                    kind=type(error).__name__,
                )
            )
        carry = getattr(self.desk, "carry", None)
        if callable(carry):
            with self.busy:
                lines, well = carry()
            if well and competitions.entry(self.folder, target) is not None:
                return self.edit_page(
                    target, None, (True, [esc(line) for line in lines])
                )
            return again(say(f"done.{action}.unfit", reason="; ".join(lines)))
        asked = say_with(
            "done.create.asked" if slug is None else "done.edit.asked",
            slug=esc(target),
            where=mod_link(target),
        )
        if slug is None:
            return self.overview((True, [asked]))
        return self.edit_page(slug, values, (True, [asked]))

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
        reading = say("reading.erasing" if self.can_erase else "reading")
        scored = (
            f'\n<p class="note">{say("reading.scored")}</p>'
            if self.scored_here
            else ""
        )
        return f'<p class="note">{reading} {command}</p>{scored}\n<p class="note">{say("reading.stale")}</p>'

    def controls(self, slug: str, dropped: list[dict]) -> str:
        after = (
            f'<p><a href="/{slug}/mod/?step=discard">{say("link.discard", n=len(dropped))}</a></p>'
            if dropped
            else ""
        )
        return (
            f'<form class="submit" method="post" action="/{slug}/mod/" aria-labelledby="acting">\n{self.token_field()}\n'
            f'<p class="hint" id="acting">{say("acting")}</p>\n'
            f'<p><button type="submit" name="action" value="evaluate">{say("button.evaluate")}</button></p>\n'
            f"{after}</form>"
        )

    def one_page(self, slug: str, sid: str) -> Answer:
        module = self.contest(slug)
        entries = [
            e
            for e in read_clone(self.clone, slug)
            if e.record and e.record["id"] == sid
        ]
        if not entries:
            body = (
                f"<header>\n{self.crumbs(slug, leaf=False)}\n<h1>{say('one.missing.title')}</h1>\n</header>\n"
                f'<p>{say("one.missing")}</p>\n<p><a href="/{slug}/mod/">{say("back")}</a></p>'
            )
            return self.shell(slug, SAYS["one.missing.title"], body, status=404)
        table = read_table(self.score_table(slug))
        marked = {(row["key"], row["id"]) for row in self.would_drop(table)}

        # Two teams can, once in millions, draw the same id in the same second: then both are shown.
        parts = [f"<header>\n{self.crumbs(slug, leaf=False)}\n</header>"]
        for entry in entries:
            record = entry.submission
            scored = table.get((record["key"], record["id"]), {})
            problems = self.shape_of(slug, entry)
            facts = [
                ("dt.team", esc(record["team"])),
                ("dt.key", f"<code>{esc(record['key'])}</code>"),
                ("dt.id", f"<code>{esc(record['id'])}</code>"),
                ("dt.received", esc(when(module, record["received"]))),
                ("dt.size", esc(kb(record["bytes"]))),
                ("dt.terms", esc(record["terms"])),
                (
                    "dt.shape",
                    say("shape.ok")
                    if not problems
                    else esc(" ".join(p.text(LANG) for p in problems)),
                ),
                (
                    "dt.scores",
                    f"{esc(number(scored.get('accuracy')))} / {esc(number(scored.get('macro_f1')))}"
                    if scored
                    else say("unscored"),
                ),
            ]
            if scored.get("commit"):
                facts.append(
                    ("dt.commit", f"<code>{esc(scored['commit'])}</code>")
                )
            if (record["key"], record["id"]) in marked:
                facts.append(("dt.rule", say("rule.drop")))
            checked = {
                name: static_check.check(data)
                for name, data in entry.files.items()
                if is_python(name)
            }
            if checked:
                total = sum(len(found) for found in checked.values())
                facts.append(
                    (
                        "dt.static",
                        say(
                            "static.count",
                            n=total,
                            files=sum(1 for found in checked.values() if found),
                        )
                        if total
                        else say("static.count.none"),
                    )
                )
            listed = "\n".join(
                f'<tr><th scope="row">{say(key)}</th><td class="name">{value}</td></tr>'
                for key, value in facts
            )
            files = "\n".join(
                self.file_block(name, entry.files[name])
                for name in self.reading_order(entry.files)
            )
            parts.append(
                f"<h1>{esc(record['team'])}</h1>\n"
                f'<div class="card">\n<table>\n<tbody>\n{listed}\n</tbody>\n</table>\n</div>\n'
                f'<h2>{say("files.heading")}</h2>\n<p class="note">{say("files.note")}</p>\n'
                f'<div class="files">\n{files}\n</div>'
            )
        if self.can_erase:
            parts.extend(
                f"<p>{self.bin_link(slug, entry.submission, words=True)}</p>"
                for entry in entries
            )
        parts.append(f'<p><a href="/{slug}/mod/">{say("back")}</a></p>')
        first = entries[0].submission
        return self.shell(
            slug,
            SAYS["one.title"].format(team=first["team"], sid=sid),
            "\n\n".join(parts),
        )

    @staticmethod
    def reading_order(files: dict[str, bytes]) -> list[str]:
        """What one comes to read first: the code, then the note on the environment, then the table."""
        code = sorted(
            name for name in files if name.startswith(f"{shape.CODE_DIR}/")
        )
        rest = [
            name for name in ("UMGEBUNG.md", "submission.csv") if name in files
        ]
        return code + rest

    def file_block(self, name: str, data: bytes) -> str:
        text, marked, clean = shown(data)
        lines = data.count(b"\n") + (
            1 if data and not data.endswith(b"\n") else 0
        )
        notes = []
        if marked:
            notes.append(say("file.hidden", n=marked))
        if not clean:
            notes.append(say("file.undecodable"))
        note = f'<p class="note">{" ".join(notes)}</p>\n' if notes else ""
        if is_python(name):
            note += checked_block(static_check.check(data))
        opened = "" if name.endswith(".csv") else " open"
        return (
            f"<details{opened}>\n<summary>{say('file.summary', name=name, size=kb(len(data)), lines=lines)}</summary>\n"
            f'{note}<pre tabindex="0"><code>{text}</code></pre>\n</details>'
        )

    def team_print(self, slug: str, key: str, team: list[dict]) -> str:
        """A name for everything of one team, as far as this page sees it: with a desk the
        history too, without one the submissions in the clone."""
        if self.desk:
            return self.desk.team_print(slug, key)
        return erasure.fingerprint([*team, {"key": key, "id": "*"}])

    def erase_page(self, slug: str, sid: str, whole: bool = False) -> Answer:
        """What will go, what that means, what it does not reach, and a box to tick. *whole*:
        everything of the team this submission belongs to."""
        module = self.contest(slug)
        everything = [
            entry for entry in read_clone(self.clone, slug) if entry.record
        ]
        entries = [
            entry for entry in everything if entry.submission["id"] == sid
        ]
        back = f'<p><a href="/{slug}/mod/">{say("back")}</a></p>'
        if not entries:
            body = (
                f"<header>\n{self.crumbs(slug, leaf=False)}\n<h1>{say('one.missing.title')}</h1>\n</header>\n"
                f"<p>{say('one.missing')}</p>\n{back}"
            )
            return self.shell(slug, SAYS["one.missing.title"], body, status=404)
        acting = self.desk is not None
        kind = "erase.team" if whole else "erase"
        parts = [f"<header>\n{self.crumbs(slug, leaf=False)}\n</header>"]
        for number_, entry in enumerate(entries):
            record = entry.submission
            team = [
                other.submission
                for other in everything
                if other.submission["key"] == record["key"]
            ]
            past = self.desk.past(slug, record["key"]) if acting else None
            facts = [
                ("dt.team", esc(record["team"])),
                ("dt.key", f"<code>{esc(record['key'])}</code>"),
            ]
            if whole:
                listed = "\n".join(
                    f'<li><a href="/{slug}/mod/?id={esc(one["id"])}"><code>{esc(one["id"])}</code></a>, '
                    f"{esc(when(module, one['received']))}</li>"
                    for one in sorted(
                        team, key=lambda one: (one["received"], one["id"])
                    )
                )
                more = (
                    say("erase.team.past", past=past)
                    if past
                    else ("" if acting else say("erase.team.past.unknown"))
                )
                what_goes = (
                    f"<p>{say('erase.team.listed', n=len(team))}</p>\n<ul>\n{listed}\n</ul>\n"
                    + (f"<p>{more}</p>\n" if more else "")
                )
                mark = self.team_print(slug, record["key"], team)
            else:
                facts += [
                    ("dt.id", f"<code>{esc(record['id'])}</code>"),
                    ("dt.received", esc(when(module, record["received"]))),
                ]
                names = [*self.reading_order(entry.files), shape.META]
                weight = sum(len(data) for data in entry.files.values())
                files = "\n".join(
                    f"<li><code>{esc(name)}</code></li>" for name in names
                )
                what_goes = f"<p>{say('erase.files', n=len(names), size=kb(weight))}</p>\n<ul>\n{files}\n</ul>\n"
                mark = erasure.fingerprint([record])
            table = "\n".join(
                f'<tr><th scope="row">{say(key)}</th><td class="name">{value}</td></tr>'
                for key, value in facts
            )
            others = ""
            if not whole and (len(team) > 1 or past or not acting):
                counted = (
                    say("erase.others", listed=len(team) - 1, past=past)
                    if acting
                    else say("erase.others.asked", listed=len(team) - 1)
                )
                link = f'<a href="/{slug}/mod/?step=erase&amp;id={esc(sid)}&amp;all=1">{say("erase.team.link")}</a>'
                others = f"<p>{counted} {link}</p>\n"
            beyond = "\n".join(
                f"<li>{say(f'erase.beyond.{what}')}</li>"
                for what in (
                    "server" if acting else "home",
                    "host",
                    "board",
                    "copies",
                )
            )
            box = f"confirm-{number_}"
            all_field = (
                '<input type="hidden" name="all" value="1">\n' if whole else ""
            )
            parts.append(
                f"<h1>{say(f'{kind}.title', team=record['team'])}</h1>\n<p>{say(f'{kind}.intro')}</p>\n"
                f'<div class="card">\n<table>\n<tbody>\n{table}\n</tbody>\n</table>\n</div>\n'
                f"{what_goes}<p>{say('erase.what' if acting else 'erase.what.asked')}</p>\n{others}"
                f"<h2>{say('erase.beyond.heading')}</h2>\n<ul>\n{beyond}\n</ul>\n"
                f'<form class="submit" method="post" action="/{slug}/mod/">\n{self.token_field()}\n'
                f'<input type="hidden" name="id" value="{esc(record["id"])}">\n'
                f'<input type="hidden" name="key" value="{esc(record["key"])}">\n{all_field}'
                f'<input type="hidden" name="set" value="{esc(mark)}">\n'
                f'<p class="consent"><input id="{box}" name="confirm" type="checkbox" value="1" required>'
                f'<label for="{box}">{say(f"{kind}.confirm", team=record["team"])}</label></p>\n'
                f'<p><button type="submit" name="action" value="erase">{say("button.erase")}</button></p>\n'
                "</form>"
            )
        parts.append(back)
        title = SAYS[f"{kind}.title"].format(team=entries[0].submission["team"])
        return self.shell(slug, title, "\n\n".join(parts))

    def discard_page(self, slug: str) -> Answer:
        module = self.contest(slug)
        dropped = self.would_drop(read_table(self.score_table(slug)))
        head = f'<header>\n{self.crumbs(slug, leaf=False)}\n<h1 id="dropped">{say("discard.title", slug=slug)}</h1>\n</header>'
        back = f'<p><a href="/{slug}/mod/">{say("back")}</a></p>'
        if not dropped:
            body = f"{head}\n<p>{say('nothing.to.drop', best=rules.KEEP_BEST)}</p>\n{back}"
            return self.shell(
                slug, SAYS["discard.title"].format(slug=slug), body
            )
        rows = "\n".join(
            "<tr>"
            f'<th scope="row" class="name"><a href="/{slug}/mod/?id={esc(row["id"])}">{esc(row["team"])}</a></th>'
            f"<td>{esc(when(module, row['submitted']))}</td>"
            f'<td class="num">{esc(number(row.get("accuracy")))}</td>'
            f'<td class="num">{esc(number(row.get("macro_f1")))}</td>'
            "</tr>"
            for row in dropped
        )
        head_row = (
            th("th.team")
            + th("th.received")
            + th("th.accuracy", "num")
            + th("th.f1", "num")
        )
        body = (
            f"{head}\n<p>{say('discard.intro', n=len(dropped), best=rules.KEEP_BEST)}</p>\n"
            + card(
                "dropped",
                f"<table>\n<thead><tr>{head_row}</tr></thead>\n<tbody>\n{rows}\n</tbody>\n</table>",
            )
            + "\n"
            f'<form class="submit" method="post" action="/{slug}/mod/">\n{self.token_field()}\n'
            f'<input type="hidden" name="set" value="{esc(erasure.fingerprint(dropped))}">\n'
            f"<p>{say('discard.what')}</p>\n"
            f'<p class="consent"><input id="confirm" name="confirm" type="checkbox" value="1" required>'
            f'<label for="confirm">{say("discard.confirm", n=len(dropped))}</label></p>\n'
            f'<p><button type="submit" name="action" value="discard">{say("button.discard")}</button></p>\n'
            f"</form>\n{back}"
        )
        return self.shell(slug, SAYS["discard.title"].format(slug=slug), body)

    # ------------------------------------------------------------------ answers

    def get(
        self, slug: str | None, query: dict[str, list[str]]
    ) -> Answer | None:
        """The page for one address, or None where there is none. *slug* None: the overview."""
        if slug is None:
            if not query:
                return self.overview()
            if (
                set(query) == {"neu"}
                and len(query["neu"]) == 1
                and self.can_draw
                and self.folder is not None
            ):
                template = challenge.templates().get(query["neu"][0])
                if template is None:
                    return None
                return self.new_page(
                    {
                        "task": template.task,
                        "size": str(template.size),
                        **self.values_of(template.fields),
                    }
                )
            return None
        if self.contest(slug) is None:
            return None
        if not query:
            return self.list_page(slug)
        if query == {"bearbeiten": ["1"]}:
            return self.edit_page(slug)
        if set(query) == {"bild"} and len(query["bild"]) == 1:
            return self.preview(slug, query["bild"][0])
        if (
            set(query) == {"id"}
            and len(query["id"]) == 1
            and shape.SID.fullmatch(query["id"][0])
        ):
            return self.one_page(slug, query["id"][0])
        if self.desk and query == {"step": ["discard"]}:
            return self.discard_page(slug)
        if (
            self.can_erase
            and query.get("step") == ["erase"]
            and set(query) in ({"step", "id"}, {"step", "id", "all"})
        ):
            whole = "all" in query
            if (
                len(query["id"]) == 1
                and shape.SID.fullmatch(query["id"][0])
                and (not whole or query["all"] == ["1"])
            ):
                return self.erase_page(slug, query["id"][0], whole)
        return None

    def post(
        self, slug: str | None, fields: dict[str, list[str]]
    ) -> Answer | None:
        """One of the buttons. Only ever reached where the page can do something, and only by a
        form of this process (the handler has checked Host and Sec-Fetch-Site, this checks the
        token). *slug* None: a button of the overview."""
        if slug is None:
            return self.post_overview(fields)
        if not (self.can_erase or self.can_draw) or self.contest(slug) is None:
            return None
        one = {
            name: values[0]
            for name, values in fields.items()
            if len(values) == 1
        }
        if len(one) != len(fields) or not hmac.compare_digest(
            one.get("token", "").encode(), self.token.encode()
        ):
            return Answer(403, "")
        action = one.get("action")
        fields_of = {
            "evaluate": {"token", "action"},
            "discard": {"token", "action", "set", "confirm"},
            "erase": {"token", "action", "set", "confirm", "id", "key", "all"},
            # The seed fields its form has: one for a challenge, two for the repository's.
            "draw": {
                "token",
                "action",
                "after",
                "confirm",
                *(
                    (draws.SEED,)
                    if self.contest(slug).origin == "challenge"
                    else draws.SEEDS
                ),
            },
            "edit": {
                "token",
                "action",
                "competition",
                "confirm",
                "end",
                *EDIT_FIELDS,
            },
        }
        if (
            action not in fields_of
            or set(one) - fields_of[action]
            or one.get("all", "1") != "1"
        ):
            return None
        if action == "draw":
            return self.draw(slug, one) if self.can_draw else None
        if action == "edit":
            if one.get("competition") != slug:
                return None
            return self.save(slug, "edit", one)

        if action == "erase" and not self.can_erase:
            return None
        # Scoring and discarding need the labels: only with a desk.
        if action != "erase" and self.desk is None:
            return None
        if action == "discard" and one.get("confirm") != "1":
            return self.list_page(slug, (False, [say("done.unconfirmed")]))
        if action == "erase":
            if one.get("confirm") != "1":
                return self.list_page(
                    slug, (False, [say("done.erase.unconfirmed")])
                )
            # The key becomes a path. It is taken from what the reader found in the clone, never
            # from the form: the form only says which of them is meant.
            records = [
                entry.submission
                for entry in read_clone(self.clone, slug)
                if entry.record
            ]
            meant = [
                r
                for r in records
                if (r["key"], r["id"]) == (one.get("key"), one.get("id"))
            ]
            if len(meant) != 1:
                return self.list_page(
                    slug, (False, [say("done.erase.changed")])
                )
            record, whole = meant[0], "all" in one
            if self.desk is None:
                return self.ask(
                    slug,
                    record,
                    whole,
                    [r for r in records if r["key"] == record["key"]],
                    one,
                )
        with self.busy:
            try:
                if action == "erase":
                    result = self.desk.erase(
                        slug,
                        record["key"],
                        None if whole else record["id"],
                        one.get("set", ""),
                    )
                    if result is None:
                        return self.list_page(
                            slug, (False, [say("done.erase.changed")])
                        )
                    counts = {
                        "left_out": result["left_out"],
                        "written": result["written"],
                    }
                    if whole:
                        done = say(
                            "done.erased.team",
                            team=record["team"],
                            n=len(result["ids"]),
                            **counts,
                        )
                    else:
                        done = say(
                            "done.erased",
                            sid=record["id"],
                            team=record["team"],
                            **counts,
                        )
                    return self.list_page(
                        slug,
                        (
                            True,
                            [done, say("done.erased.beyond"), self.what_next()],
                        ),
                    )
                if action == "evaluate":
                    rows, dropped = self.desk.evaluate(slug)
                    lines = [
                        say(
                            "done.evaluated",
                            n=len(rows),
                            teams=len({row["key"] for row in rows}),
                        )
                    ]
                    if dropped:
                        lines.append(say("done.would", n=len(dropped)))
                    return self.list_page(
                        slug, (True, [*lines, self.what_next()])
                    )
                gone = self.desk.discard(slug, one.get("set", ""))
                if gone is None:
                    return self.list_page(slug, (False, [say("done.changed")]))
                left = len(read_table(self.score_table(slug)))
                return self.list_page(
                    slug,
                    (
                        True,
                        [
                            say("done.discarded", n=len(gone), left=left),
                            self.what_next(),
                        ],
                    ),
                )
            except (Exception, SystemExit) as error:  # noqa: BLE001
                # The kind and nothing of it, here and on the page: the desk has said the rest
                # where the owner started it, and what it says may quote a file.
                print(
                    f"service.mod: {type(error).__name__} while {action}",
                    file=sys.stderr,
                    flush=True,
                )
                lines = [
                    say(
                        "failed",
                        step=SAYS[f"step.{action}"],
                        kind=type(error).__name__,
                    )
                ]
                if any(
                    not entry.record for entry in read_clone(self.clone, slug)
                ):
                    lines.append(say("failed.odd"))
                return self.list_page(slug, (False, lines))

    def post_overview(self, fields: dict[str, list[str]]) -> Answer | None:
        """A button of the overview: make, switch, reset or delete a competition (§45), each
        with its own fields and nothing else."""
        if not self.can_draw:
            return None
        one = {
            name: values[0]
            for name, values in fields.items()
            if len(values) == 1
        }
        if len(one) != len(fields) or not hmac.compare_digest(
            one.get("token", "").encode(), self.token.encode()
        ):
            return Answer(403, "")
        action = one.get("action", "")
        fields_of = {
            "create": {"token", "action", "confirm", *NEW_FIELDS, *EDIT_FIELDS},
            "public": {"token", "action", "competition", "public", "confirm"},
            "reset": {"token", "action", "competition", "after", "confirm"},
            "delete": {"token", "action", "competition", "confirm"},
        }
        if action not in fields_of or set(one) - fields_of[action]:
            return None
        if action == "create":
            return self.change("", action, one)
        slug = one.get("competition", "")
        if not shape.SLUG.fullmatch(slug) or self.contest(slug) is None:
            return None
        return self.change(slug, action, one)

    def draw(self, slug: str, one: dict) -> Answer:
        """A new run: asked for where the page has a place for requests, drawn where its desk
        can draw. Only if the box is ticked and the run the form was shown under is still the
        current one: a form sent twice draws once."""
        if one.get("confirm") != "1":
            return self.list_page(slug, (False, [say("done.draw.unconfirmed")]))
        known = self.runs(slug)
        current = known[-1].number if known else 0
        if one.get("after") != str(current):
            return self.list_page(slug, (False, [say("done.draw.changed")]))
        # What the owner typed; an empty field is rolled by the draw. Never said back.
        chosen = {
            name: one[name]
            for name in (*draws.SEEDS, draws.SEED)
            if one.get(name)
        }
        if not all(draws.typed(seed) for seed in chosen.values()):
            return self.list_page(
                slug,
                (
                    False,
                    [
                        say(
                            "done.draw.seed",
                            digits=draws.DIGITS,
                            bits=draws.BITS,
                        )
                    ],
                ),
            )
        if len(set(chosen.values())) < len(chosen):
            return self.list_page(slug, (False, [say("done.draw.same")]))
        desk_draw = getattr(self.desk, "draw", None)
        try:
            if callable(desk_draw):
                with self.busy:
                    try:
                        made = desk_draw(slug, current, chosen)
                    except draws.Repeated:
                        return self.list_page(
                            slug, (False, [say("done.draw.repeated")])
                        )
                if made is None:
                    return self.list_page(
                        slug, (False, [say("done.draw.changed")])
                    )
                since = self.contest(slug).fmt_time(made.since, LANG)
                return self.list_page(
                    slug,
                    (True, [say("done.drawn", n=made.number, since=since)]),
                )
            if self.draws is None:
                raise RuntimeError("draw(): this page can neither draw nor ask")
            fresh = draws.ask(self.draws, slug, current, chosen)
        except (Exception, SystemExit) as error:  # noqa: BLE001  (the kind and nothing of it)
            print(
                f"service.mod: {type(error).__name__} while asking for a new run",
                file=sys.stderr,
                flush=True,
            )
            failed = say(
                "failed", step=SAYS["step.draw"], kind=type(error).__name__
            )
            return self.list_page(slug, (False, [failed]))
        if not fresh:
            return self.list_page(slug, (True, [say("done.draw.again")]))
        return self.list_page(
            slug, (True, [say("done.draw.asked", n=current + 1)])
        )

    def ask(
        self, slug: str, record: dict, whole: bool, team: list[dict], one: dict
    ) -> Answer:
        """Without a desk: leave the request for the worker, if what was confirmed is what is
        there. The worker has the key; this process has none."""
        if self.requests is None:
            raise RuntimeError(
                "ask(): this page was started without a place for requests"
            )
        shown = (
            self.team_print(slug, record["key"], team)
            if whole
            else erasure.fingerprint([record])
        )
        if not hmac.compare_digest(one.get("set", "").encode(), shown.encode()):
            return self.list_page(slug, (False, [say("done.erase.changed")]))
        try:
            fresh = erasure.ask(
                self.requests,
                slug,
                record["key"],
                None if whole else record["id"],
            )
        except OSError as error:
            print(
                f"service.mod: {type(error).__name__} while asking to erase",
                file=sys.stderr,
                flush=True,
            )
            failed = say(
                "failed", step=SAYS["step.erase"], kind=type(error).__name__
            )
            return self.list_page(slug, (False, [failed]))
        if not fresh:
            return self.list_page(slug, (True, [say("done.asked.again")]))
        what = SAYS["asked.team" if whole else "asked.one"].format(
            team=record["team"], sid=record["id"]
        )
        return self.list_page(slug, (True, [say("done.asked", what=what)]))


def make_handler(
    mod: Mod,
    base: type[BaseHTTPRequestHandler] = BaseHTTPRequestHandler,
    assets: Path | None = None,
) -> type:
    """The handler for /<slug>/mod/. Everything else goes to *base* where it answers (tools/dev.py
    puts the site and the submit service there); *assets* is the repository, for a start that has
    neither and must serve the stylesheet itself."""

    class Handler(base):  # type: ignore[valid-type,misc]  # ty: ignore[unsupported-base]  # the base class is the caller's choice
        timeout = 30

        def version_string(self) -> str:
            return "compete"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            pass

        def bare(
            self, status: int, extra: dict[str, str] | None = None
        ) -> None:
            self.send_response(status)
            for name, value in {
                "Content-Length": "0",
                "Cache-Control": "no-store",
                **(extra or {}),
            }.items():
                self.send_header(name, value)
            self.end_headers()

        def page(self, answer: Answer | None) -> None:
            if answer is not None and answer.body:
                self.send_response(answer.status)
                for name, value in {
                    "Content-Type": answer.content_type,
                    "Content-Length": str(len(answer.body)),
                    "Cache-Control": "no-store",
                    "X-Content-Type-Options": "nosniff",
                }.items():
                    self.send_header(name, value)
                self.end_headers()
                self.wfile.write(answer.body)
                return None
            if answer is None or not answer.html:
                return self.bare(404 if answer is None else answer.status)
            data = answer.html.encode("utf-8")
            self.send_response(answer.status)
            for name, value in {
                **mod.headers,
                "Content-Length": str(len(data)),
            }.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(data)

        def local(self, posting: bool = False) -> bool:
            """Where there are buttons: was this address typed as this page's own? With a desk
            that is this machine's own address: a page elsewhere can make a name resolve to
            127.0.0.1; it cannot make the browser say so. On the server, where the page can only
            ask for an erasure, a POST must name the site's own host."""
            if mod.desk is None:
                return (
                    not posting or self.headers.get("Host", "") == mod.site.host
                )
            port = self.server.server_address[1]
            return self.headers.get("Host", "") in (
                f"127.0.0.1:{port}",
                f"localhost:{port}",
            )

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
            host = self.headers.get("Host", "")
            # On the server the page is only ever served over https, so a form from http is
            # another page's; plain http is the desk's, on this machine (§42.3 Nr. 31).
            own = (
                (f"https://{host}",)
                if mod.desk is None
                else (f"http://{host}", f"https://{host}")
            )
            return origin is None or origin in own

        def do_GET(self) -> Any:  # noqa: N802
            url = urllib.parse.urlsplit(self.path)
            found = ROUTE.fullmatch(url.path)
            if found is None:
                if WITHOUT_SLASH.fullmatch(url.path) and not url.query:
                    return self.bare(308, {"Location": url.path + "/"})
                if base is not BaseHTTPRequestHandler:
                    return super().do_GET()
                if assets is not None and self.path in ASSETS:
                    return self.asset(assets, *ASSETS[self.path])
                return self.bare(404)
            if not self.local():
                return self.bare(403)
            try:
                query = urllib.parse.parse_qs(
                    url.query,
                    keep_blank_values=True,
                    strict_parsing=bool(url.query),
                )
            except ValueError:
                return self.bare(404)
            try:
                answer = mod.get(found.group(1), query)
            except Exception as error:  # noqa: BLE001  (a traceback would quote what was submitted)
                print(
                    f"service.mod: {type(error).__name__} while reading",
                    file=sys.stderr,
                    flush=True,
                )
                return self.bare(500)
            self.page(answer)

        def do_POST(self) -> Any:  # noqa: N802
            url = urllib.parse.urlsplit(self.path)
            found = ROUTE.fullmatch(url.path)
            if found is None:
                if base is not BaseHTTPRequestHandler:
                    return super().do_POST()
                self.close_connection = True
                return self.bare(404, {"Connection": "close"})
            self.close_connection = True
            # Where the page can do nothing there is nothing to post to: not answered, whatever
            # was sent.
            acts = mod.can_erase or mod.can_draw
            if not acts or url.query:
                return self.bare(
                    405 if not acts else 404,
                    {"Allow": "GET", "Connection": "close"},
                )
            if not self.local(posting=True) or not self.from_here():
                return self.bare(403, {"Connection": "close"})
            length = self.headers.get("Content-Length", "")
            if not length.isdigit() or int(length) > FORM_MAX:
                return self.bare(
                    413 if length.isdigit() else 411, {"Connection": "close"}
                )
            try:
                body = self.rfile.read(int(length)).decode("ascii")
                fields = urllib.parse.parse_qs(
                    body, keep_blank_values=True, strict_parsing=True
                )
            except ValueError:
                return self.bare(400, {"Connection": "close"})
            self.page(mod.post(found.group(1), fields))

        def asset(self, root: Path, rel: str, kind: str) -> None:
            try:
                data = (root / rel).read_bytes()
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
    # One reader, behind a password: fewer handlers at a time than the form's process gets, so
    # that this one stays below its smaller limit on tasks (24 at most under the unit's 32, see
    # web.py).
    at_once = 8

    def handle_error(self, request: Any, sender: Any, /) -> None:
        print(
            f"service.mod: {type(sys.exception()).__name__} in a request",
            file=sys.stderr,
            flush=True,
        )


class SocketServer(Server):
    """The same behind a socket file instead of a port. Who may connect is then a matter of the
    file's mode and group -- on the server: Caddy and nobody else, in particular not the web
    process, which could otherwise ask this page for every team's code."""

    address_family = socket.AF_UNIX

    def server_bind(self) -> None:
        # Not HTTPServer's: that one asks for a host name and a port, and a file has neither.
        # For a socket file the address is its path, which the type of the base class does not say.
        path = cast(str, self.server_address)
        try:
            if stat.S_ISSOCK(os.lstat(path).st_mode):
                os.unlink(path)
        except FileNotFoundError:
            pass
        socketserver.TCPServer.server_bind(self)
        os.chmod(path, 0o660)
        self.server_name, self.server_port = "localhost", 0


def serve(
    mod: Mod,
    port: int = PORT,
    socket_path: Path | None = None,
    assets: Path | None = None,
) -> Server:
    """The page behind 127.0.0.1 and nothing else, or behind a socket file. There is no way to
    ask for another address."""
    handler = make_handler(mod, assets=assets)
    if socket_path is not None:
        if mod.desk is not None:
            raise ValueError(
                "serve(): the buttons are for this machine's own address, not for a socket"
            )
        return SocketServer(str(socket_path), handler)
    return Server(("127.0.0.1", port), handler)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument(
        "--clone",
        type=Path,
        required=True,
        help="clone of the submissions repository, read only",
    )
    where = p.add_mutually_exclusive_group()
    where.add_argument("--port", type=int, default=PORT, help="on 127.0.0.1")
    where.add_argument(
        "--socket", type=Path, help="a socket file instead of a port"
    )
    p.add_argument(
        "--requests",
        type=Path,
        help="where to leave requests to erase, for the worker to carry out",
    )
    p.add_argument(
        "--draws",
        type=Path,
        help="where to leave requests for a new run, for the draw to carry out (service/draw.py)",
    )
    p.add_argument(
        "--tables",
        type=Path,
        help="where the scorer writes its tables, <slug>.json (service/score.py)",
    )
    p.add_argument(
        "--competitions",
        type=Path,
        help="the competitions made on this page, <slug>.json (read; the draw writes them)",
    )
    args = p.parse_args(argv)
    # No desk: started like this, the page reads, and with --requests it can ask for an erasure.
    # With --tables it shows the numbers the scorer on this server counted.
    page = Mod(
        args.clone,
        sitelib.load_site(),
        requests=args.requests,
        draws=args.draws,
        scored_here=bool(args.tables),
        folder=args.competitions,
        tables=args.tables,
    )
    server = serve(page, args.port, args.socket)
    place = args.socket or f"127.0.0.1:{args.port}"
    asking = (
        f", requests to erase go to {args.requests}" if args.requests else ""
    )
    asking += f", requests for a new run to {args.draws}" if args.draws else ""
    print(f"service.mod: {place}, reading {args.clone}{asking}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
