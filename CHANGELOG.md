# Changelog

Größere Änderungen, datiert. Offenes steht in `TODO.md`.

## 2026-11-17: Pre-push-Hook und Paletten-Werkzeug

Zwei Dinge, die bisher nur behauptet waren, hält jetzt etwas fest. An der ausgelieferten Seite
ändert sich nichts: `web/style.css` ist Byte für Byte geblieben.

- **`.githooks/pre-push`** läuft vor jedem Push dasselbe wie die CI (Lockfile, Lint, Node, Tests),
  etwa zehn Sekunden. Einrichten einmal je Checkout mit `git config core.hooksPath .githooks`.
  `tests/test_hook.py` liest die Befehle aus dem Workflow und verlangt jeden im Hook, in derselben
  Reihenfolge; gegengeprobt, indem eine Zeile im Hook fehlte.
- **`tools/palette.py`** ist die Quelle der Farben, die zwei Farbblöcke oben im Stylesheet sind
  seine Ausgabe. `--check` scheitert, wenn die Datei abweicht, ein Textpaar unter 4,5 fällt oder
  eine Farbe sRGB verlässt, ohne als Ausnahme benannt zu sein. Zwölf Paare je Modus, das knappste
  ist `accent` auf `bg` im Hellmodus mit 5,48. Die Rechnung ist an den sRGB-Grundfarben und an den
  Enden der WCAG-Skala geprüft, nicht an eigenen Werten.
- **Kein Farbwert mehr außerhalb der Tabelle**: Ein Test verlangt, dass im übrigen Stylesheet weder
  ein Hex-Wert noch eine Farbfunktion steht.
- **Zwei Töne liegen knapp außerhalb von sRGB**, der helle Grund der Familienregel bei 295° und das
  Gold im Hellmodus. Beide sind als Ausnahme mit Grund benannt; die Kontraste rechnet das Werkzeug
  aus den Bytes, die ein Bildschirm zeigt.
- `BRANDING.md` liegt lokal und gitignored, wie bei den Geschwistern. Der Farbton 295 ist darin
  weiter als vorläufig geführt.
- 139 Tests statt 123.

## 2026-11-17: Abgaben im Browser prüfen

Die Seite sagte den Studierenden, sie sollten ihre CSV mit `node validate.js` im Terminal prüfen.
Jetzt gibt es dafür eine Seite: `/geomforms1/check/` und `/geomforms1/en/check/`. Kein Node mehr
nötig, und die Datei wird dabei nicht hochgeladen (nachgemessen: nur GETs auf die eigene Herkunft).
Entscheidung und Begründung in `DEVELOPMENT_PLAN.md` §18.

- **Ein Kern, zwei Schalen.** `tools/validate.js` ist kein reines Kommandozeilenwerkzeug mehr: Die
  Prüflogik nimmt Text und IDs und gibt `{errors, warnings}` zurück, darunter sitzen eine Node- und
  eine Browser-Schale. Eine zweite Prüfung im Browser wäre eine dritte Definition von „gültig“
  gewesen (§13.6); so ist es dieselbe. Die Meldungen sind wortgleich geblieben — die 27
  Paritätsfälle liefen unverändert durch.
- **Neu ausgeliefert**: `assets/check.js` (Klebeschicht, baut Knoten und setzt `textContent`, nie
  `innerHTML`) und zwei Seiten. Beide stehen in der Positivliste und in `EXPECTED_FILES`.
- **`page()` kennt `scripts=`** und nimmt nur eigene absolute Pfade; Inline-Skript bleibt unmöglich.
- **Jedes Wort der Seite kommt aus `STRINGS`**, dem Skript als `data-*` übergeben. Die Meldungen des
  Prüfers bleiben englisch (§1.8), die Seite sagt das.
- **Der Skript-Test wurde enger, nicht lockerer**: Jede Seite außer den zwei Prüfseiten bleibt
  skriptfrei; die zwei dürfen genau zwei eigene Dateien per `src` laden, kein Inline-Skript, kein
  Ereignis-Attribut, kein Inline-Style. Dazu eine neue Gegenprobe: dieselben 25 Fälle einmal über
  das CLI und einmal über den Kern als Bibliothek, mit gleichem Urteil und gleichem Wortlaut.
  121 Tests statt 92.
- **Bei 375 px gemessen und behoben**: Ein Dateiname aus 80 Zeichen ohne Trennstelle schob die Seite
  auf 707 px Breite.
- **Live seit dem 2026-11-17.** Dafür hat die Rolle `compete` zwei CSP-Matcher bekommen
  (Server-Repo B35, ausgespielt 16:59): die weite Zeile mit `script-src 'self'` und
  `connect-src 'self'` nur für `/<slug>/check/` und `/<slug>/<lang>/check/`, die enge ohne Skript
  überall sonst. Probelauf und echter Lauf zeigten dieselben Zeilen — drei neue Dateien, vier
  geänderte, keine Löschung —, alle 14 sind per GET bytegleich mit dem Bau.
- **Live nachgemessen**: Die zwei Prüf-Adressen antworten mit der weiten Zeile, alle anderen mit
  der engen, `/geomforms1/check/index.html` ebenfalls mit der engen (dort wäre die Seite stumm,
  deshalb wird sie nie so verlinkt — ein Test hält das fest), und `/geomforms1/check` ohne
  Schrägstrich ist eine 308 auf die Adresse mit. Im Browser gegen die laufende Seite: beide
  Sprachen, gültige und kaputte CSV mit demselben Wortlaut wie das CLI, Konsole leer, im
  Netzmitschnitt nur GETs auf die eigene Herkunft.

## 2026-11-17: Projektstart

Übernommen aus einer Cloud-Sitzung: der Evaluator für `geomforms1`, der Validator für Studierende,
die Startseite und ein Workflow für GitHub Pages. Angepasst an den eigenen Server hinter Caddy
(`DEVELOPMENT_PLAN.md` §1.1).

Gegenüber der Cloud-Fassung:

- **Build nach `dist/`** (`tools/build.py`) statt erzeugter Dateien im Repo; Auslieferung per
  `site/deploy.sh`. `CNAME` und der Pages-Workflow sind entfallen, ebenso die Fußzeile, die einen
  automatischen Neubau versprach.
- **Nur eine Allowlist geht hinaus.** Abgaben werden nicht mehr ausgeliefert, nur die Rangliste.
- **Sperren im Build**: Die öffentliche Beispielabgabe muss ein einziges Label tragen und die IDs des
  Testsets haben; der Inhalt der Labels darf im Baum nicht vorkommen; kein unausgefüllter Platzhalter;
  jede Vorschauseite trägt `noindex` und Banner. Ein gescheiterter Bau lässt das alte `dist/` stehen.
- **Vorschau als Vorgabe**, öffentliche Fassung nur mit `STAGING=0` und freigegebenen Rechtstexten.
- **Impressum und Datenschutz** als Entwürfe, Fußzeile mit Links auf jeder Seite.
- **Fehler im Validator behoben**: `label in ALIASES` war auch für die Labels `constructor` und
  `__proto__` wahr. Der Validator meldete solche Dateien als gültig, der Evaluator lehnte sie ab.
  Gefunden vom neuen Paritätstest.
- **Stylesheet als eigene Datei**, Farben als `oklch()` im Farbton 295, kein Inline-Style mehr.
- **Handybreite**: Namen brechen um, die Kennzahlen sind ohne seitliches Scrollen zu sehen.
- **Python 3.13 mit uv und Lockfile** statt `requirements.txt`; `zero_division=0` beim Macro-F1.
- **Tests** (pytest): Kennzahlen gegen eine unabhängige Nachrechnung, Validator gegen Evaluator an 25
  Fällen, Escaping von Dateinamen, Rangfolge, Git-Zeitstempel, jede Sperre des Builds einmal in der
  Richtung, in der sie scheitern muss.
- **CI-Workflow** nur noch Lint und Tests, Actions per SHA, Runner-Image als Fassung.
- **Deutsch und Englisch** (Konrad, am selben Tag): jede Seite je Sprache unter eigener Adresse, mit
  `hreflang`, `x-default`, Canonical und einem Sprachumschalter; die Sprachen legt jeder Wettbewerb
  selbst fest. Die Meldungen zu abgelehnten Abgaben sind dafür Schlüssel mit Zahlen statt fertiger
  englischer Sätze. Neue Sperre im Build: Die Verweise müssen auf die eigene Herkunft und auf gebaute
  Seiten zeigen, in der angekündigten Sprache stehen und gegenseitig gleich sein.
- **Privates Repo auf GitHub** (`konradvoelkel/compete`). Der CI-Workflow lief beim ersten Push grün,
  mit allen Tests und ohne übersprungene (Runner-Image `ubuntu-26.04`, Node 24).
- **Live als Vorschau** unter `https://compete.konradvoelkel.com`: Rolle `compete` im Server-Repo, erster
  Deploy mit 11 Dateien. Probelauf und echter Lauf zeigten dieselben Zeilen, alle Dateien sind per GET
  bytegleich mit dem Bau zurückgelesen, `noindex` und CSP stehen auf den Antworten. Die Kontaktadresse
  `mail@compete.konradvoelkel.com` nimmt Post an: Eine Testmail von außen kam am selben Tag an.
