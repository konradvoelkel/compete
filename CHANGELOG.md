# Changelog

Größere Änderungen, datiert. Offenes steht in `TODO.md`.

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
