# Entscheidungen

Datierte Entscheidungen mit dem Warum. Die Abschnittsnummern sind stabil und werden aus Code und
Commits zitiert; eine zurückgezogene Nummer bleibt als Lücke stehen. Offenes steht in `TODO.md`,
nicht hier.

Wer entschieden hat, steht dabei: **Konrad** (hier über die Cloud-Sitzung vom 2026-11-17, die den
ersten Stand gebaut hat) oder **Sitzung** (eine Vorgabe, die Konrad noch nicht bestätigt hat und die
deshalb auch in `TODO.md` steht).

## §1 Erste Entscheidungen (2026-11-17)

### §1.1 Hosting: eigener Server hinter Caddy, nicht GitHub Pages

Konrad: nach dem Playbook, wie die anderen Projekte. Sitzung: die Umsetzung.

Die Cloud-Fassung war für GitHub Pages gebaut: Der Workflow wertete aus und committete
`index.html` und `leaderboard.json` zurück nach `main`, Pages lieferte die Wurzel des Repos aus.
Hier baut `tools/build.py` nach `dist/`, und `site/deploy.sh` liefert per rsync nach
`/srv/compete/www` (Playbook §3.10, Muster `assess`).

Was sich dadurch ändert:

- Erzeugte Dateien stehen nicht mehr im Repo. `CNAME` entfällt.
- Pages liefert alles Committete aus, also auch jede Abgabe. Jetzt geht nur hinaus, was der Build
  beim Namen schreibt: die Rangliste, nicht die Vorhersagen.
- Das Secret `GEOMFORMS1_GROUND_TRUTH` entfällt. Die Labels liegen auf der Maschine, die baut.
- Verloren geht der automatische Neubau bei jeder Abgabe und einmal täglich. Wer neu baut und wie
  Abgaben hereinkommen, ist offen (`TODO.md`). Die Seite behauptet den Automatismus deshalb nicht mehr.

### §1.2 Laufzeit und Abhängigkeiten

Sitzung. Python 3.13 mit uv und `uv.lock`, installiert wird mit `uv sync --frozen` (Playbook §3.1).
pandas und scikit-learn bleiben aus der Cloud-Fassung. Gegen einen Fehler dort rechnet
`tests/test_evaluate.py` beide Kennzahlen aus den Definitionen nach, ohne gemeinsamen Code. Der
Validator braucht nur Node und keine Pakete, weil Studierende ihn einzeln herunterladen.

### §1.3 Verborgene Labels

Konrad: `ground_truth.csv` ist gitignored. Sitzung: die Sperren im Build.

Die einzige öffentliche Datei neben den Labels ist die Beispielabgabe. Der realistische Unfall ist,
sie beim Einspielen des echten Testsets aus der Label-Datei zu erzeugen und die Labels stehen zu
lassen. Deshalb verlangt der Build, dass sie genau ein Label trägt und dieselben IDs wie die Labels
hat (sonst scheitert jede richtige Abgabe am Validator). Zusätzlich prüft er den fertigen Baum auf
den Inhalt der Label-Datei.

### §1.4 Abgabezeit

Konrad. Die Abgabezeit ist der letzte Commit, der die Datei berührt hat; außerhalb von Git die mtime.
In einem frischen Checkout tragen alle Dateien die Zeit des Checkouts, also taugt nur der Commit.

### §1.5 Deterministischer Build

Konrad. Kein „erzeugt am“ in der Seite. Ein Neubau ohne neue Abgabe ergibt denselben Baum, und ein
Deploy überträgt dann nichts.

### §1.6 Labels und Rangfolge

Konrad. Labels `triangle`/`square` oder `0`/`1` (0 = triangle). Rangfolge: Accuracy, dann Macro-F1,
dann die frühere Abgabe. Gleiche Kennzahlen teilen den Rang (1, 2, 2, 4).

### §1.7 Vorschau ist die Vorgabe

Sitzung, nach dem Muster von `assess` und hAInrich2, aber strenger: Dort baut ein fehlendes
`STAGING` die öffentliche Fassung, hier nur ein ausdrückliches `STAGING=0`, und das verlangt
`RECHTSTEXTE_FREIGEGEBEN=<Datum>`. Die Rechtstexte hat eine Sitzung entworfen, und so kann ein
Entwurf nicht versehentlich öffentlich werden.

### §1.8 Sprachen

Konrad, 2026-11-17: Die Oberfläche gibt es deutsch und englisch. `geomforms1` hat beide Sprachen,
ein späterer Wettbewerb darf nur eine haben. Sitzung: alles Weitere in diesem Abschnitt.

- **Eine Adresse je Sprache.** Die Seite hat kein Skript, also kann nichts an Ort und Stelle
  umschalten. Startseite `/` (deutsch) und `/en/`; ein Wettbewerb in seiner ersten Sprache unter
  `/<slug>/`, jede weitere unter `/<slug>/<lang>/`. So bleibt ein Wettbewerb ein Verzeichnis, und
  einer mit nur einer Sprache hat genau eine Adresse. Verworfen: ein Präfix für die ganze Seite
  (`/en/<slug>/`), weil ein rein englischer Wettbewerb dann keine Seite unter `/<slug>/` hätte, wo
  seine Daten liegen.
- **Deutsch ist die erste Sprache** der Startseite und von `geomforms1`, weil die Vorlesung deutsch
  ist. `hreflang="x-default"` zeigt auf die englische Fassung, wo es eine gibt: Wer keine der beiden
  Sprachen angibt, liest eher Englisch.
- **Die Startseite listet jeden Wettbewerb in beiden Fassungen.** Hat er die Sprache der Seite nicht,
  steht er in seiner eigenen da, mit `hreflang`, `lang` und dem Hinweis „nur auf Englisch“.
- **Der Umschalter** steht klein am Ende der obersten Zeile (Playbook §3.12) und fehlt, wo es nur eine
  Sprache gibt.
- **Zahlen und Zeiten folgen der Sprache:** deutsch `0,9750` und `17.11.2026, 13:00 UTC`, englisch
  `0.9750` und `2026-11-17 13:00 UTC`. `leaderboard.json` und die Konsole bleiben englisch.
- **Nicht übersetzt:** Impressum und Datenschutz (deutsch ist die verbindliche Fassung; die englischen
  Seiten verlinken sie mit dem Zusatz „in German“) und die Meldungen des Validators (englisch; die
  deutsche Seite sagt es). Fachwörter wie Accuracy, Macro-F1 und die Labels bleiben englisch.
- **Die Anrede ist „du“**, wie in `assess`.

### §1.9 Farbe

Sitzung, vorläufig. Farbton 295, den EiDL-Skript, hAInrich2 und `assess` teilen; alle Töne als
`oklch()` über L und C abgeleitet (Playbook §3.13). Die Cloud-Fassung hatte ein eigenes Blau in Hex.
Es gibt noch kein `BRANDING.md` und keinen Generator mit `--check`.

### §1.10 Lizenz und Versionen

MIT (aus der `package.json` der Cloud-Fassung). Die Seite trägt keine Versionsnummer.

### §1.11 Kein Skript, kein Inline-Style

Sitzung. Das Stylesheet ist eine eigene Datei statt eines `<style>`-Blocks je Seite. Damit kommt die
Seite mit einer CSP ohne `unsafe-inline` aus, und der Caddy-Block im Server-Repo muss sich nicht mit
jeder Stiländerung ändern.

### §1.12 Schmale Bildschirme

Sitzung. Mit den Tabellenregeln der Cloud-Fassung (kein Umbruch, die Karte scrollt seitlich) standen
die Kennzahlen bei 375 px Breite zunächst außerhalb des Bildschirms. Jetzt brechen Namen um, und unter
40 rem weicht die Spalte mit der Abgabezeit; sie steht weiter in `leaderboard.json`.

### §1.13 Kontaktadresse

Konrad, 2026-11-17: `mail@compete.konradvoelkel.com`. Je Projekt eine eigene Adresse, wie bei den
Geschwistern (`~/files/work/RECHTSTEXTE.md` § 1); sie steht in `site/site.env` und von dort im
Impressum.
