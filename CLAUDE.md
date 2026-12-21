# compete

Bestenliste im Kaggle-Stil zur Vorlesung „Einführung in Deep Learning“: Studierende geben
Vorhersagen als CSV ab, `evaluate.py` wertet sie gegen verborgene Labels aus, die Seite zeigt die
Rangliste. Die Seite ist statisch; dazu kommt ein kleiner Dienst, der Abgaben annimmt (`service/`,
seit dem 2026-11-17 im Betrieb) und sie seit dem 2026-11-18 auf dem Server selbst auswertet. Läuft unter `compete.konradvoelkel.com`; erster Wettbewerb ist `geomforms1` (Dreiecke
gegen Quadrate), weitere entstehen auf der Moderationsseite (§43.7).

Cross-Projekt-Regeln stehen in `~/files/work/PLAYBOOK.md` (§5 Startliste, §3.10 Deploy). Den Server
verwaltet nur `~/files/work/server` (Rolle `compete`); dieses Repo liefert nur Dateien.

## Dokumente

| Datei | Aufgabe |
|---|---|
| `DEVELOPMENT_PLAN.md` | Entscheidungen mit Begründung; die Abschnittsnummern (§) im Code meinen diese Datei. Seit dem 2026-12-21 nur lokal (gitignored) und stellenweise veraltet. |
| `TODO.md` | Nur Offenes: was auf Konrad wartet, was nicht geprüft ist, was noch zu bauen ist. |
| `CHANGELOG.md` | Größere Änderungen, datiert. |
| `README.md` | Englisch: was das ist und wie man es benutzt. |
| `SECURITY.md` | Wie man eine Lücke meldet, und was dazuzählt. |

## Befehle

```bash
uv sync --frozen
```

```bash
uv run pytest
```

Die Tests laufen auf allen Kernen (`-n auto` in `pyproject.toml`), rund anderthalb Minuten; einen
einzelnen zum Debuggen mit `-n0`. `tests/test_browser.py` braucht Playwrights Chromium (die
Fassung im Lockfile nennt den Build; fehlt er, scheitern die Tests):

```bash
uv run playwright install chromium-headless-shell
```

Dieselben Browser-Tests in Firefox und WebKit, der Engine von Safari (§49.1; die beiden Browser
mit `uv run playwright install firefox webkit`):

```bash
COMPETE_BROWSERS=chromium,firefox,webkit uv run pytest tests/test_browser.py
```

```bash
uv run ruff check . && uv run ruff format --check .
```

```bash
uv run mypy .
```

Daneben läuft `ty` (seit 2026-12-03, `[tool.ty]` in `pyproject.toml`); eine Unterdrückung ist
`# ty: ignore[regel]` mit Grund, neben dem `# type: ignore[…]` für mypy:

```bash
uv run ty check
```

```bash
uv run python tools/build.py
```

```bash
uv run python tools/palette.py --check
```

```bash
uv run python tools/brand.py --check
```

Liegt die festgenagelte Pyodide-Distribution samt PyTorch-Rad in `vendor/pyodide/`? Ohne sie
bricht `tools/build.py` ab (der Schalter `PYODIDE` ist an), die Tests, die ein Modell in Pyodide
laufen lassen, überspringen, und der Probierstand hat keine Seite „Entwickeln“:

```bash
uv run python tools/pyodide_files.py --check
```

Fehlt sie, holt sie dieses Werkzeug nach ihren Hashes (rund 48 MB; CI und Hook rufen es vor den
Tests, und wo sie schon liegt, holt es nichts, §49.2):

```bash
uv run python tools/fetch_pyodide.py
```

Der Smoke-Test gegen die laufende Seite (§49.4): jede verlinkte Seite im Browser, die Kopfzeilen
der Rolle gegen den Spiegel in `tools/dev.py`, keine fremde Anfrage, nichts auf der Konsole;
liest nur und schickt kein Formular ab. `--quick` lässt das Modell in Pyodide und die Bilder weg,
`--url` nimmt eine andere Herkunft:

```bash
uv run python tools/smoke.py --browsers chromium,firefox,webkit
```

Den ganzen Abgabeweg lokal ausprobieren (alles unter `.dev/`, nichts verlässt den Rechner):

```bash
uv run python tools/dev.py serve
```

```bash
uv run python tools/dev.py moderate
```

Einmal je Checkout, damit vor jedem Push dasselbe läuft wie in der CI:

```bash
git config core.hooksPath .githooks
```

```bash
python3 -m http.server 8771 --bind 127.0.0.1 -d dist
```

Ausliefern braucht die Zustimmung des Eigentümers, zuerst immer der Probelauf:

```bash
DRY_RUN=1 site/deploy.sh
```

`DRY_RUN` wirkt, sobald es gesetzt ist, auch als `DRY_RUN=0`. Der echte Lauf:

```bash
env -u DRY_RUN site/deploy.sh
```

Der Abgabedienst hat sein eigenes Skript, mit derselben Regel (es lehnt jeden Wert außer `1` ab):

```bash
DRY_RUN=1 site/deploy-app.sh
```

Moderieren als Seite auf `127.0.0.1:8773`, über einem Klon des Abgabe-Depots (Zweig `submissions`);
im Probierstand steht dieselbe Seite unter `http://127.0.0.1:8772/geomforms1/mod/`:

```bash
uv run python tools/moderate.py --repo DIR --serve
```

## Aufbau

- **Ein Wettbewerb ist ein Objekt von `Contest`** (`tools/contest.py`, seit §43.7): Bewerten
  (Accuracy und Macro-F1 bei einer exklusiven Klassifikation, Hamming-Accuracy und Macro-F1 bei
  einer inklusiven, MSE und MAE bei einer Regression, `METRICS`, §47.2),
  Reihen und alle Seiten, für jeden Wettbewerb derselbe Code. **Seit §47.6 ist jeder Wettbewerb
  eine Challenge** (siehe unten): geomforms1 ist ein Eintrag im Repo (`geomforms1/entry.json`:
  Kürzel, Vorlage `vorlagen/geomforms1`, öffentlich, mitgebrachter Durchlauf 1, Fakten), den
  `tools/build.py` über `COMPETITIONS` und `load_competition()` macht und das Ziehen beim ersten
  Lauf ins Register legt (`draw.migrate()`); von da an ist der Eintrag im Register er.
  `geomforms1/evaluate.py` ist nur noch die Kommandozeile und reicht jeden Namen des Objekts als
  Modulnamen durch (`__getattr__`), wie die Tests ihn kennen.
- `tools/build.py` ist die einzige Stelle, die `dist/` schreibt. `tools/sitelib.py` hält Seitenhülle,
  den Sprachkatalog `STRINGS` und `site/site.env`, die eine Datei mit Adresse, Kontakt und
  Vorschau-Schalter.
- Jede Seite gibt es je Sprache unter eigener Adresse: Startseite `/` (deutsch) und `/en/`, ein
  Wettbewerb in seiner ersten Sprache unter `/<slug>/`, jede weitere unter `/<slug>/<lang>/`. Welche
  Sprachen ein Wettbewerb hat, steht in `COMPETITION.languages` seiner `evaluate.py`; eine genügt.
- **Der Vertrag einer Abgabedatei** (`DEVELOPMENT_PLAN.md` §25) steht in `tools/contract.py`: eine
  Textdatei in UTF-8, Kopfzeile `index,class`, dann je Testfall genau eine Zeile aus Index, Komma
  und Vorhersage, nur Zahlen. Ein Wettbewerb erklärt seinen als `COMPETITION.contract` in
  `evaluate.py` (geomforms1: 4 000 Zeilen, Klasse 0 oder 1); für spätere gibt es k Klassen
  (0 bis k − 1), k Klassen, von denen jede da ist oder nicht (Spalten `class_0` … mit 0 oder 1,
  `Contract.inclusive`, §47), und die Regression mit d Werten (Spalte `target` oder `target_0` …,
  endliche Dezimalzahl im Typ der Labels: float16, float32 oder float64). Seiten,
  Dienst, Auswerter und `tools/make_data.py` lesen ihn von dort; auch die verborgenen Labels
  sind eine Datei unter demselben Vertrag.
- **Variante B: Die Vorhersagen entstehen im Browser, aus dem Code** (`DEVELOPMENT_PLAN.md` §26,
  §27; Schalter `PYODIDE` in `site/site.env`). Die Wettbewerbsseite hat damit drei Panels: Daten,
  Entwickeln, Einreichen. **„Entwickeln“** (`/<slug>/develop/`, `develop_page` in `tools/sitelib.py`)
  ist ein Editor für eine Datei `model.py` mit `train(x, y)` und `predict(x)`, dazu ein
  aufklappbarer Text, was ein Modell können muss, und das kleinste gültige Modell als Beispiel
  (`COMPETITION.example`, je Sprache eine Datei unter `geomforms1/examples/`).
  `web/develop.js` ist der Editor und der Knopf (ein Lauf hat seit §46 keine Zeitgrenze, nur
  „Abbrechen“ und eine Uhr); `web/runner.js` führt das Modell in Pyodide
  aus (ein Kern mit zwei Schalen: im Browser ein Modul-Worker, unter Node die Kommandozeile der
  Tests); **`web/harness.py` ist die eine Stelle, die sagt, was ein Modell bekommt und
  zurückgibt**, und schreibt `submission.csv`, die `web/check.js` prüft wie jede andere.
  `web/handover.js` legt auf der Abgabeseite Code, Datei und `UMGEBUNG.md` ins Formular; sie
  kommen aus dem `sessionStorage` des Browsers. Am Dienst ändert sich dafür nichts.
  `tools/pyodide_files.py` nennt die Distribution beim Namen und mit Hash (Pyodide 314.0.8
  mit Python 3.14.2 und numpy 2.4.6, seit §33) und das echte PyTorch 2.13.0 als
  WebAssembly-Rad mit eigenem Pin (seit §38; vorher Konrads torch-Shim über tinygrad mit
  einem eigenen Rechenwerk, §27, §28). Alles liegt in `vendor/pyodide/` und wird nur mit dem
  Schalter nach `dist/pyodide/` gebaut. `geomforms1/examples/guess.py` ist das Modell, an
  dem der Weg geprüft wird: Es rät jede Klasse, mit einem Seed im Quelltext.
  Seit dem 2026-11-18, 23:21 im Netz, in der Vorschau (§29.1).
- **Die Bilder ansehen** (`DEVELOPMENT_PLAN.md` §32): Das Panel „Daten“ zeigt je Klasse ein
  Vorschaublatt mit den ersten zwölf Trainingsbildern (`preview_sheet()` in `tools/sitelib.py`,
  `preview_files()` in `evaluate.py`, als `data/preview-<klasse>.png`). Die Datenseite
  `/<slug>/data/` (`data_page()`) hat Vorschau, Dateien, das Format der `.npz` (`DATA_TEXT` in
  `evaluate.py`) und einen Browser durch alle Bilder: `web/browse.js` (ausgeliefert als
  `assets/browse.js`) liest die Bilddatei im Browser selbst, ein Kern mit zwei Schalen wie der
  Validator, und `tests/test_browse.py` hält seinen Leser unter Node gegen NumPy.
  `COMPETITION.picture` und `COMPETITION.class_names` sagen Größe und Klassen in Worten.
  **Die Datenseite beschreibt die Bilder als Dataset** für Google Dataset Search
  (`dataset_markup()`, `DEVELOPMENT_PLAN.md` §41): in Microdata, nicht JSON-LD, also ohne
  Skript (Nr. 5), mit dem Durchlauf als `version` und der Lizenz aus `COMPETITION.data_license`
  (CC BY 4.0, Konrad Völkel), die die Seite auch sichtbar nennt. Ein Test liest die Microdata
  zurück. Im Netz seit dem 2026-11-20, 09:10; lesbar für Crawler seit der öffentlichen Fassung
  (§48; die Rolle schickt seit dem 2026-11-26, 20:00 kein `noindex` mehr).
- **Die Startseite nennt den ersten Platz** (§32.2): `landing()` und `home_files()` in
  `tools/build.py`. Den Namen kennt nur der Auswerter, also schreibt er auch die Startseiten.
- **Die Vorschaukarten und `security.txt`** (`DEVELOPMENT_PLAN.md` §39, §44): `brand.card()`
  zeichnet Zeichen, das Wort „compete“, Titel und Kurztext in der **eigenen Strichschrift**
  (`tools/lettering.py`: Glyphen aus Linien und Bögen, gefüllt mit 8 × 8 Abtastpunkten, nur
  Standardbibliothek; was keine Glyphe hat, wird ein leeres Kästchen) und rechts neun Bilder.
  Die Website hat `/assets/og-card.png` (Vorlesung, Bilder des ersten Wettbewerbs), jeder
  Wettbewerb `/<slug>/og-card-<sprache>.png` (`Contest.card_files()`, Teil von `board_files()`,
  also schreibt sie für einen Wettbewerb aus der Moderation der Auswerter). Die Bilder einer
  Karte zieht der Generator des Wettbewerbs aus `ILLUSTRATION` (Seeds 0 und 1, die kein
  Durchlauf haben kann): Die Karte ist in jedem Durchlauf dieselbe und braucht keine Datei
  eines Durchlaufs. `open_graph()` in `tools/sitelib.py` schreibt die Tags in jede Seite, jede
  Seite eines Wettbewerbs mit dessen Karte in ihrer Sprache (`competition_card()`). `security.txt` zeigt auf
  das Impressum und läuft am `SECURITY_EXPIRES` ab; ein Test schlägt zwei Monate vorher an.
  `SECURITY.md` sagt, wie man meldet.
- **Durchläufe** (`DEVELOPMENT_PLAN.md` §40; Konrads Beschluss vom 2026-11-19): Ein Durchlauf
  ist eine Ziehung der Daten. Bei geomforms1 ist Durchlauf 1 der Satz aus dem Depot, bis Konrad
  ihn auf der Moderationsseite zurücksetzt (§43.6, `reset.json` in der Historie); danach, und bei
  jedem Wettbewerb aus der Moderation, ist jeder Durchlauf gezogen, auch der erste, und davor gibt
  es keinen. Jeden fordert die Moderationsseite an (Häkchen, Auftrag über `service/draws.py`),
  und `service/draw.py` zieht ihn auf dem Server unter dem Benutzer des Auswerters, aus einem
  Seed (seit §47.3; Durchlauf 2 von geomforms1 hatte noch zwei): was Konrad auf der
  Moderationsseite eingibt, oder es würfelt ihn selbst (§40.4), mit dem Generator der Challenge
  in dessen eigenem Prozess.
  `service/runs.py` sagt, welche Durchläufe es gibt (Seed-Historie `<seeds>/<slug>/<n>.json`), wo
  ihre Labels liegen (`<slug>.csv` für einen mitgebrachten Durchlauf 1, `<slug>.<n>.csv` für
  jeden gezogenen) und zu welchem eine Abgabe gehört (nach ihrem Eingang; 0, keiner, vor dem
  ersten gezogenen). Der Auswerter wertet jede Abgabe gegen die Labels ihres
  Durchlaufs; `board_files()` in `evaluate.py` schreibt alles, was den Durchlauf nennt oder seine
  Bilder zeigt: die Bestenliste je Durchlauf (der laufende oben, `rank_runs()`), Daten-,
  Entwickeln- und Abgabeseiten, die Vorschaublätter, seit §43.7 auch Prüfseiten und
  Beispielabgabe. Die Bilddatei eines gezogenen Durchlaufs legt das Ziehen neben die Tabellen des
  Auswerters (`<tables>/<slug>.npz`, nicht ausgeliefert), und der Auswerter gibt sie nur für einen
  öffentlichen Wettbewerb in seinen Baum, unter derselben Adresse in jedem Durchlauf;
  gespeichert wird sie als `<slug>-run<n>.npz`, und so nennen sie alle Seiten (`data_name()`,
  §40.5). Ohne Durchlauf gibt es nur Wettbewerbsseite, Prüfseiten und Beispielabgabe; was nicht
  mehr dazugehört, nimmt der Auswerter aus seinem Baum (`prune()`). Im
  Probierstand (`tools/dev.py serve`) zieht der Knopf sofort, in `.dev/seeds/`, und der
  Auswerter schreibt wie auf dem Server in einen eigenen Baum (`.dev/board/`), den die Dateien
  bevorzugen. Im Netz seit dem 2026-11-19, 19:35, eingeschaltet
  in der Rolle um 20:08 (`--seeds`, `--draws`, `compete-draw`; §40.3), die Seed-Felder seit
  23:35 (§40.4). Durchlauf 2 läuft seit dem 2026-11-20, 00:41.
- **Die Seite „Über“** (`/ueber/`, `/en/about/`; `about_page()` in `tools/sitelib.py`,
  `DEVELOPMENT_PLAN.md` §36) sagt, was im Browser läuft, was nicht, und was auf dem Server.
  Jede Fassung darin kommt aus `tools/pyodide_files.py` und der Lock-Datei, nie aus einem
  Satz. Drei Sätze hängen an der Rolle des Servers (das private Depot bei GitHub; der
  Auswerter ohne Netz; seit §40 die Durchläufe, die der Server zieht): Wer das ändert, ändert sie
  am selben Tag.
- `tools/validate.js` ist der Validator für Studierende und dieselben Regeln ein zweites Mal: ein
  Kern mit zwei Schalen, Node für die Kommandozeile und der Browser für die Prüfseite
  `/<slug>/check/`. `web/check.js` (ausgeliefert als `assets/check.js`) liest dort die Bytes der
  Datei und zeigt die Meldungen; was gültig ist, entscheidet nur der Kern, und wogegen geprüft
  wird, schreibt der Bau als `data-*` auf die Seite. Hochgeladen wird dabei nichts.
- `web/style.css`, `texte/*.html` (Rechtstexte als HTML-Fragmente mit `__KONTAKT__`, `__ANSCHRIFT__`).
  **Impressum und Datenschutz gibt es seit §43.2 auch englisch** (`/en/imprint/`,
  `/en/privacy/`): jeder Teil unter demselben Namen in `texte/en/`, und wer einen deutschen Teil
  ändert, ändert am selben Tag den englischen (ein Test hält Platzhalter und Überschriften
  gleich). Verbindlich ist die deutsche Fassung; die englische sagt das oben.
  `texte/nutzungsbedingungen.html` gibt es nur deutsch und nur zusammen mit dem Formular; ihre
  Fassung ist `TERMS_VERSION` in `tools/rules.py`.
- **Der Abgabeweg** (`DEVELOPMENT_PLAN.md` §19) hat vier Teile an drei Orten. `service/web.py` und
  `service/app.py` nehmen das Formular an, zählen und prüfen; `service/store.py` hält Zähler,
  Hauptbuch und Warteschlange; `service/worker.py` schreibt je Abgabe einen Commit in das
  Abgabe-Depot und hält als einziger den Schlüssel. `GET /api/health` ist das Lebenszeichen für
  die Wache des Servers (204, liest nichts). Bewertet wird auf dem Server:
  `service/score.py` schreibt nach jedem Lauf des Workers von selbst Punktetabelle und
  Bestenliste (Nr. 27; seit dem 2026-11-18, 11:50 im Betrieb), und Caddy liefert seine
  Bestenliste vor der aus dem Bau. Bei Konrad wird nicht mehr ausgewertet (seine Antwort vom
  2026-11-18): Der Bau liest keine Tabelle aus dem Depot mehr, sein Rückfall der Bestenliste
  trägt keinen Teamnamen. `tools/moderate.py` gibt es noch, für den Probierstand; seine Zeilen
  sind dieselben (`service/scoring.py`). `tools/dev.py`
  spielt alle Teile lokal, `tools/rules.py` hält jede Zahl der Regeln. Ein Formular, das laut
  `Sec-Fetch-Site` auf einer anderen Seite stand, weist der Dienst mit 403 ab, bevor er etwas
  zählt (§42.8 Nr. 30); ohne die Kopfzeile (curl) geht es weiter.
- **Die Moderationsseite** (`DEVELOPMENT_PLAN.md` §22, §45) ist `service/mod.py`, zwei Arten
  Adresse: **`/mod/`, die Übersicht** über alle Wettbewerbe, mit Anlegen, Umlegen, Zurücksetzen
  und Löschen (Konrads Wunsch vom 2026-11-23; seit §45.1 Schloss, Pfeil und Mülleimer in der
  Zeile, jeder öffnet einen `<dialog>` mit dem Formular, ohne Skript über `commandfor`; seit
  §45.3 lädt sie sich, solange ein Auftrag offen ist, über `<meta http-equiv="refresh">` alle
  `REFRESH` Sekunden neu; beides im Netz seit dem 2026-11-24, 14:45); und **`/<slug>/mod/`** für einen Wettbewerb, mit
  seinen Abgaben (die einzelne mit `?id=`), dem Mülleimer, den Durchläufen und den
  Vorschaublättern (`?bild=`). Über jeder Python-Datei einer Abgabe steht, was der **statische
  Prüfer** findet (`service/static_check.py`, §7, §49.3): nur AST, nichts wird ausgeführt, je
  Fund Zeile, Grund und ein paar Zeichen der Datei, und nie eine Freigabe. Jede Regel hat
  Gegenproben in `tests/test_static_check.py`, die Beispielmodelle lösen keine aus; wer eine
  Regel dazunimmt, gibt ihr beides und einen Satz `static.<regel>` in `SAYS`. Das Kürzel `mod`
  ist gesperrt. Auf dem Server liest sie den Klon
  des Workers (`python -m service.mod`, hinter Caddys `basic_auth`; im Netz seit dem
  2026-11-18, 02:53, `/mod/` seit dem 2026-11-23, 16:59) und hat dort einen Knopf, den Mülleimer: Er bittet den Worker um eine
  Löschung (Nr. 24, eingeschaltet seit 04:13 desselben Tages). Bei Konrad gibt ihr `Desk` in
  `tools/moderate.py` die zwei Knöpfe Auswerten und Verwerfen.
- **Challenges aus der Moderationsseite** (`DEVELOPMENT_PLAN.md` §47, Konrads Präzisierung vom
  2026-11-23; vorher die Arten von §43.7): Eine Challenge ist ein **Eintrag**
  `<competitions>/<slug>.json` (`tools/challenge.py`, `Entry`; `service/competitions.py`): fest
  Kürzel, Typ (`exclusive`, `inclusive`, `regression`) und Zahl (k Klassen, d Werte); änderbar
  **Generator** (Python mit numpy, `generate(seed)` gibt genau `x_train`, `y_train`, `x_test`,
  `y_test`), **Beispielmodell**, Texte je Sprache und Klassennamen; und was das Ziehen beim
  Speichern mit Seed 0 fand: die **Fakten** der Daten (Größen, Formen, dtypes) und die Bilder der
  Vorschaukarte. Vertrag, Metriken, Seiten und Texte leitet `challenge.make()` daraus ab.
  **Der Generator läuft nie im Prozess des Auswerters oder des Ziehens**, sondern in
  `service/generate.py`: lokal als Unterprozess, auf dem Server hinter einem Socket einer eigenen
  Einheit (`--generator`, §47.4). Nur das Ziehen schreibt Einträge, auf Aufträge der
  Moderationsseite (`create`, `edit`, `public`, `reset`, `delete` in `service/draws.py`); was
  daraus wurde, steht in `<tables>/requests.json`, und die Seite zeigt es. Vorlagen für „Neu
  anlegen“ liegen in `vorlagen/` (`formen`, `flaeche`, `leer`). Nicht öffentlich heißt: keine
  Seite, kein Eintrag auf der Startseite, keine Abgabe; die Moderationsseite zeigt die
  Vorschaublätter seines Durchlaufs (`?bild=`, neben den Tabellen) und den Schalter. Im
  Probierstand führt der Schreibtisch die Aufträge sofort aus (`StackDesk.carry`).
  `tools/validate.js` prüft gegen einen ganz genannten Vertrag (`--rows N --classes K
  [--inclusive]` oder `--regression [--targets D] [--dtype T]`), und das druckt jede Prüfseite
  (`cli_line()`). Im Netz seit dem 2026-11-23, 23:35 (`e5d09eb`, §47.12); das Ziehen ruft den
  Generator dort seit 23:46 über das Socket von `compete-generate` (`compete_draw_generator`).
- **Auf den Server** geht vom Dienst nur, was `tools/app_files.py` beim Namen nennt (46 Dateien,
  seit dem Löschen aus der Geschichte auch `service/erasure.py` und `service/history.py`, seit
  §24 `service/score.py` und `service/scoring.py`, seit §25 `tools/contract.py` und dafür die
  Beispielabgabe nicht mehr, seit §26 `tools/pyodide_files.py`, weil die Seitenhülle es
  importiert, seit §40 `service/runs.py`, `service/draws.py`, `service/draw.py`,
  `tools/make_data.py`, der Generator und die Beispielmodelle, seit §40.4 das Manifest von
  Durchlauf 1 für seinen Trainings-Seed, seit §43.7 `tools/contest.py` und
  `service/competitions.py`, seit §44 `tools/lettering.py`, weil der Auswerter die Karten
  zeichnet, seit §47 `tools/challenge.py`, `service/generate.py`, die Vorlagen und
  `geomforms1/entry.json`, dafür `evaluate.py`, Generator und Beispiele von geomforms1 und
  `tools/make_data.py` nicht mehr, seit §49.3 `service/static_check.py`, seit §50
  `service/discard.py`; Labels und
  verborgene Seeds nie, ein Test sucht ihren Inhalt in jeder Datei der Liste),
  geliefert von `site/deploy-app.sh` nach `/srv/compete/app`; installiert wird dort
  `service/requirements.txt`. Was die Rolle `compete` dafür bereitstellt, steht in
  `DEVELOPMENT_PLAN.md` §19.8. Die Abgaben liegen im privaten Depot
  `konradvoelkel/compete-submissions`, Zweig `submissions`.
- `geomforms1/generator.py` ist die Verteilung des Wettbewerbs, mit der sein Durchlauf 1 gezogen
  ist: unsere eigene Fassung des Samplers aus dem EiDL-Skript, mit Kreisen vor und hinter der
  Form und verringertem Kontrast (`DEVELOPMENT_PLAN.md` §21). Nur NumPy; ausgeliefert wird er
  nirgendwohin. Die Werte in `Config` hat Konrad unter gemessenen Fassungen gewählt (§21.3,
  §21.4). Seit §47.6 stehen dieselben Zeilen wörtlich in `vorlagen/geomforms1/generator.py`,
  dazu das Ziehen in Blöcken und `generate(seed)`; ein Test hält die beiden zusammen.
  `tools/make_data.py` zieht damit einen Trainings- und einen Testsatz in ein eigenes Verzeichnis
  (`--out`), prüft einen gezogenen Satz gegen sein Rezept (`--verify`), legt ihn an seinen
  Platz (`--install`) und zieht den eingebauten Satz aus seinem eigenen Rezept noch einmal
  (`--redraw`, für eine geänderte Schreibweise der Dateien). In `geomforms1/data/` liegt der
  Satz vom 2026-11-18: `geomforms1.npz`
  (16 384 Trainings- und 4 000 Testbilder, ausgeliefert), `manifest.json` (Herkunft, nicht
  ausgeliefert) und, gitignored, `ground_truth.csv` mit `ground_truth.seed.json`.
- `tools/brand.py` hält die Form des Logos und schreibt `web/brand/` (Favicon in drei Formaten,
  Logo). Der Bau liefert drei davon aus und bricht ab, wenn das Verzeichnis nicht die Ausgabe des
  Generators ist; `sitelib.mark()` zeichnet dasselbe Zeichen inline vor zwei Überschriften.
- **Barrierefreiheit** (`DEVELOPMENT_PLAN.md` §42, gebaut §42.7): `page()` legt jede Seite in
  drei Landmarken (`<header class="top">`, `<main>`, `<footer>`), Links in einer Reihe sind
  Listen (`listed_links()`), der Pfad kommt aus `crumbs()`, Code aus `code_block()` (erreichbar
  mit `tabindex="0"`), und ein Kasten mit Tabelle ist ein benannter Bereich mit `scope` an jedem
  Kopf. `test_every_page_is_landmarks_lists_and_named_boxes` hält das für jede gebaute Seite;
  wer eine Seite baut, nimmt die Helfer. Ein Pflichtfeld bekommt Marke, Satz und
  `data-error` (`required_parts()` in `submit_page`), `web/form.js` hält `aria-invalid` dazu.
  Im Netz seit dem 2026-11-22, 13:47, §42.8 seit 15:24. Seit §42.8 ist „Entwickeln“ bereit für Trusted Types:
  der Läufer startet über die Policy `compete-worker`, und keine andere Seite hat eine Senke.
  Wer ein Skript baut, nimmt kein `innerHTML` und keinen Worker aus einer Zeichenkette.
- `tools/palette.py` hält alle Farben und schreibt die zwei Farbblöcke oben in `web/style.css`.
  `.githooks/pre-push` läuft die Befehle des CI-Workflows.

## Was beißt

1. **Die verborgenen Labels dürfen nie ins Repo und nie in `dist/`.** `*/data/ground_truth.csv` ist
   gitignored, also auch nicht wiederherstellbar: nie überschreiben. Dasselbe gilt für den Seed
   daneben (`ground_truth.seed.json`) und für `data/retired/`, und auf dem Server für die
   Seed-Historie und die Labels jedes Durchlaufs (Nr. 35). Der Build bricht ab, wenn die
   öffentliche Beispielabgabe mehr als eine Klasse trägt oder der Inhalt der Labels im Baum auftaucht.
2. **`dist/` entsteht aus einer Allowlist.** Jede Datei schreibt `tools/build.py` beim Namen. Abgaben
   werden nicht ausgeliefert, nur die Rangliste. Wer eine Datei ausliefern will, trägt sie dort ein
   und in `EXPECTED_FILES` in `tests/test_build.py`.
3. **Validator und Evaluator müssen dasselbe sagen, Problem für Problem.** Gefährlich ist die
   Richtung „Validator sagt gültig, Evaluator lehnt ab“. Seit §25 sind beide dieselben Regeln
   (`tools/contract.py`, `tools/validate.js`), und `tests/test_parity.py` verlangt für jeden Fall
   dieselben Probleme mit demselben Schlüssel und derselben Zahl, dazu für tausend zufällig
   verdorbene Dateien. Jede neue Regel bekommt dort einen Fall und in beiden Dateien dieselbe
   Zeile. `CONTRACTS` im Validator ist eine zweite Niederschrift des Vertrags für die
   Kommandozeile; ein Test hält sie gegen die erste.
4. **Vorschau ist die Vorgabe.** Nur ein ausdrückliches `STAGING=0` baut die öffentliche Fassung, und
   das verlangt `RECHTSTEXTE_FREIGEGEBEN=<Datum>` in `site/site.env`. **Seit dem 2026-11-26 steht
   dort beides** (§48, im Netz seit 19:39): Konrad hat die Rechtstexte so freigegeben, wie sie waren. Wer jetzt einen
   Rechtstext ändert, ändert einen geltenden Text: am selben Tag `~/files/work/RECHTSTEXTE.md`
   nachtragen, und Zusagen darin (Löschen aus der Geschichte, Zustand am Ende löschen) sind
   Zusagen. `site/site.env` geht mit dem Dienst auf den Server: Ein Wechsel des Schalters braucht
   beide Auslieferungen.
5. **Skript nur auf den Prüf-, Entwickeln-, Daten- und Abgabeseiten; nirgends Inline-Skript, Inline-Style
   oder etwas von fremden Servern.** Die Datenseiten (`/*/data/`, `/*/*/data/`, seit §32)
   laden genau ein Skript, `web/browse.js`, und brauchen die Zeile der Prüfseiten; die Rolle
   schickt sie seit dem 2026-11-19 (gemessen 01:37), und ohne sie bliebe nur das Durchblättern
   verborgen.
   **Bilder zeigt eine Seite nur von der eigenen Herkunft und nur die Vorschaublätter**
   (`PREVIEWS` und `PICTURE_PAGES` in `tests/test_build.py`), jedes mit Breite, Höhe und
   `alt`. Die Abgabeseite prüft die gewählte Datei mit denselben zwei
   Skripten wie die Prüfseite. Die Rolle `compete` gibt die weite CSP mit `script-src 'self'` nur
   auf `/*/check/`, `/*/*/check/` und (mit `form-action 'self'`) auf den Abgabeseiten, überall
   sonst die enge ohne Skript. `/*/develop/` und `/*/*/develop/` tragen seit dem 2026-11-18,
   23:25 die Zeile der Prüfseiten, ohne Formular. Die Abgabeseiten laden zwei Skripte mehr
   (`web/remember.js`, es merkt sich den Teamnamen; seit §42.7 `web/form.js`, es sagt am Feld,
   was fehlt, und schickt einmal), mit „Entwickeln“ ein weiteres
   (`web/handover.js`). `/geomforms1/check/index.html` trifft das Muster nicht; seit dem
   2026-11-18, 23:51 leitet der Server jede `…/index.html` auf ihr Verzeichnis um, davor war
   das eine stumme Seite: Prüfseiten nur mit Schrägstrich am Ende verlinken und nie tiefer als
   zwei Ebenen bauen, zwei Tests halten das fest. Der Skript-Test gilt je Seite: Wer
   eine Seite mit Skript baut, trägt sie in `SCRIPTED_PAGES` in `tests/test_build.py` ein und
   lockert nicht die Regel für alle.
6. **„Zugriffsprotokolle werden nicht geführt“** in `texte/datenschutz.html` ist nur wahr, solange der
   Caddy-Block der Rolle `compete` keinen `log`-Block hat. Wer das eine ändert, ändert am selben Tag
   das andere (`~/files/work/RECHTSTEXTE.md`).
7. **Kein sichtbarer Text außerhalb der Kataloge.** Was die Seite sagt, steht in `STRINGS`
   (`tools/sitelib.py`) oder im `TEXT` des Wettbewerbs, jeweils für jede Sprache; `tests/test_i18n.py`
   verlangt gleiche Schlüssel, gleiche Platzhalter und gleichen Aufbau. Ein fest verdrahtetes Wort
   in `render_page` fällt nur in der anderen Sprache auf. Die Nutzungsbedingungen gibt es nur
   deutsch, der Validator meldet sich nur englisch; die Seiten sagen beides.
8. **`hreflang`, Canonical und die Open-Graph-Tags sind die einzigen absoluten Adressen der
   eigenen Herkunft**, und nur Crawler sehen sie. Der Build liest sie aus den fertigen Seiten
   zurück: eigene Herkunft, gebaute Zielseite, richtige Sprache, gegenseitig gleich; `og:url` ist
   das Canonical, die Vorschaukarte ist gebaut und hat die Größe, die die Seite erklärt, und eine
   Seite eines Wettbewerbs nennt dessen Karte in ihrer Sprache, jede andere die der Website
   (`check_cards()`, seit §39, §44). Nach außen zeigen zwei Links: seit dem 2026-12-21 auf jeder Seite der in der
   Fußzeile auf das Repo (`SOURCE_URL` in `tools/sitelib.py`), und seit §41 auf den Datenseiten der
   auf den Text der Lizenz; die Microdata nennen ihre Adressen relativ, bis auf ihn und die Schema-Typen.
   Außerhalb der Seiten nennen `sitemap.xml` und die Zeile `Sitemap:` in `robots.txt` absolute
   Adressen (§48.1). Die Sitemap entsteht aus den fertigen Seiten (`sitemap()` in
   `tools/build.py`: jede Seite mit ihrem Canonical und ihrem hreflang), also prüft sie, wer die
   Seiten prüft. Auf dem Server schreibt sie der Auswerter nach jedem vollen Lauf neu, über alles,
   was ausgeliefert wird, und ohne Wettbewerbe, die nicht öffentlich sind (`served_pages()` in
   `service/score.py`).
9. **Der Build ist deterministisch.** Kein „erzeugt am“ in der Seite; die Abgabezeit ist der letzte
   Commit der Datei, außerhalb von Git die mtime.
10. **Nichts in `web/brand/` von Hand ändern**, und kein `<style>` in eine SVG-Datei, die die Seite
    ausliefert: Die eigene CSP blockt es. Form in `tools/brand.py` ändern, Werkzeug laufen lassen.
    **Keine Farbe von Hand ins Stylesheet.** Wer einen Ton ändert oder einen neuen braucht, trägt ihn
    in `tools/palette.py` ein, mit den Textpaaren, in denen er vorkommt, und lässt das Werkzeug
    schreiben. Ein Test verbietet Hex-Werte und Farbfunktionen im übrigen Stylesheet.
11. **Ein neuer Schritt im CI-Workflow gehört am selben Tag in `.githooks/pre-push`.**
    `tests/test_hook.py` hält beide gegeneinander.
12. **Web-Prozess, Worker und Moderationsseite sehen nie ein Label, und der Dienst bekommt
    keinen eigenen Parser.** Die Form einer CSV prüft er mit `check_submission()` aus
    `evaluate.py` gegen den Vertrag des Wettbewerbs (Nr. 30). Wer dort eine Regel ändert, ändert
    sie für Dienst, Bewertung und (über `tests/test_parity.py`) den Validator. Die Labels liest
    auf dem Server nur der Auswerter (Nr. 27).
13. **Keine Zahl einer Regel in einem Satz.** Deckel und Kontingente stehen in `tools/rules.py`;
    Seite und Dienst lesen sie dort. Ein Test verbietet Ziffern in den Regelsätzen des Katalogs.
14. **Prüfen und Zählen sind eine Transaktion** (`service/store.py`). Ein Kontingent, das erst
    prüft und später zählt, hält unter gleichzeitigen Anfragen nicht; ein Test schickt 25 zugleich.
15. **`SUBMIT=1` in `site/site.env` erst, wenn der Dienst läuft.** Ohne den Schalter baut die Seite
    kein Formular. Eingeschaltet wird am selben Tag wie der dritte CSP-Matcher der Rolle
    (`form-action 'self'` nur auf `/*/submit/`). Am selben Schalter hängt der Datenschutztext:
    `texte/datenschutz-abgabe-an.html` ersetzt `-aus.html`. Wer ändert, was der Dienst speichert
    oder wohin er es gibt, ändert am selben Tag diese Datei. Für die
    Formularseiten gilt dasselbe wie für die Prüfseiten: nur mit Schrägstrich verlinken, nie
    tiefer als zwei Ebenen, eingetragen in `FORM_PAGES` in `tests/test_build.py`.
26. **Zwei Benutzer schreiben `state.sqlite`: der Web-Prozess und der Worker**
    (`DEVELOPMENT_PLAN.md` §23.10). Die Datei gehört auf `0660` (`MODE` in `service/store.py`,
    gesetzt bei jedem Start), weil SQLite `-wal` und `-shm` mit den Rechten der Datenbank anlegt.
    Der Worker öffnet sie nur über `store.forget()`, das vorher fragt, ob er Datei und
    Verzeichnis beschreiben darf: Ein Öffnen ohne Schreibrecht hinterließ in der VM der
    Server-Sitzung Nebendateien, die `compete-web` aussperrten, und jede Abgabe scheiterte. Wer
    dem Worker einen weiteren Zugriff auf das Hauptbuch gibt, nimmt denselben Weg und ruft nie
    `Store()` auf. Was er dem Hauptbuch nicht sagen konnte, steht in `.git/compete-ledger-owed`
    seines Klons und wird beim nächsten Lauf nachgeholt.
25. **Auf dem Server sehen `compete-web` und `compete-mod` von `/proc` nur Prozesse**
    (`ProcSubset=pid` in der Rolle, seit dem 2026-11-18, 03:14; Server-Sitzung). Kein
    `/proc/cpuinfo`, kein `/proc/meminfo`. Erprobt ist dort der Stand `55e3dc2` mit pandas und
    numpy: Start, eine gültige Abgabe bis zum Push, eine kaputte CSV mit 422, die
    Moderationsseite. Ein neues Paket oder eine neue Fassung, die beim Laden die Maschine
    befragt, fällt zuerst dort auf und nicht in einem Test hier. Polars (seit §24) hat die
    Server-Sitzung in ihrer VM unter denselben Einschränkungen erprobt (`7fec451`): Laden ohne
    `/proc/cpuinfo`, eine Abgabe bis zum Push, kaputte CSV mit 422. Auf dem Server ist es
    seit dem 2026-11-18, 10:12 installiert und wird geladen, und seit 11:50 liest der
    Auswerter dort damit jede Abgabe (Nr. 27).
17. **Der Dienst braucht auf dem Server nur polars und numpy.** `evaluate.py` zählt Accuracy
    und Macro-F1 selbst und importiert weder scikit-learn noch scipy (ein Test verbietet es;
    scikit-learn ist nur das Orakel der Tests). `tests/test_deploy.py` und `tests/test_score.py`
    starten Dienst und Auswerter aus den ausgelieferten Dateien, mit gesperrtem scikit-learn und
    pandas. `service/requirements.txt` ist Ausgabe: `uv lock`, dann der Befehl aus ihrem Kopf.
    CSV liest polars (`Contract.table()`), dieselbe Hauptversion wie im EiPy-Skript, und erst,
    nachdem die Datei Zeile für Zeile geprüft ist: Der native Leser bekommt nie Bytes, die keine
    gültige Datei sind. Web-Prozess und Moderationsseite prüfen nur und lesen gar nicht.
    Ein neues Modul unter `service/` oder ein neuer Import aus `tools/` gehört in
    `tools/app_files.py`.
18. **Der Worker traut der Warteschlange nicht** (`DEVELOPMENT_PLAN.md` §19.10). Er hält den
    Schlüssel, der Web-Prozess steht nach außen. Jede Angabe aus `queue/` wird gegen
    `service/shape.py` gehalten, Links werden abgelehnt, nie wird ein Baum kopiert, und nichts in
    der Schlange wird zweimal über einen Pfad erreicht: Verzeichnisse einmal öffnen, darunter nur
    mit `dir_fd` lesen (`O_NOFOLLOW` schützt allein das letzte Glied eines Pfads). Wer dem
    Web-Prozess ein neues Feld oder eine neue Datei gibt, trägt beides in `shape.py` und in
    `read_item` ein und bekommt dafür einen Fall unter `SPOILS` in `tests/test_service.py`.
    **Dasselbe gilt für die Listen des Auswerters** (`service/discard.py`, §50): Der Worker
    verwirft, was sie nennen, nur wenn es als Abgabe in seinem Baum liegt, und nie die neuste
    eines Teams; er liest das Verzeichnis nur und meldet, was keine Liste ist, mit Status 1.
    Wer der Liste ein Feld gibt, trägt es in `discard.parse()` ein und gibt ihm einen Fall unter
    `HOSTILE_LISTS` in `tests/test_discard.py`.
19. **Nichts von einer Abgabe auf den Fehlerkanal.** Was die Prozesse drucken, liegt monatelang im
    Journal. Fehler werden mit ihrer Art gemeldet, nie mit Traceback, Argumenten oder Werten; zwei
    Tests halten den Wortlaut fest. Die eine Ausnahme (§19.12): Scheitert beim Worker `fetch` oder
    `push`, stehen gits erste Zeilen dabei, gekürzt und mit „[…]“ für jeden Pfad im Baum der
    Abgaben (`said()`); wer einen weiteren Schritt dazunimmt, prüft vorher, was git dort sagt. Daran hängen zwei Sätze im Datenschutztext. Der zur
    IP-Adresse: Der Dienst bekommt sie nicht zu sehen und speichert sie nicht, und Caddys Journal
    hält sie bei einer Abgabe nicht fest. Beides ist am 2026-11-17 gemessen und hängt an der Rolle:
    Caddy streicht die Adresse vor dem Dienst, und ein Filter am Standard-Logger (Server-Repo B38)
    nimmt sie aus dem Journal. Fällt eines davon weg oder liefert der Dienst je große Antworten,
    wird neu gemessen und der Satz am selben Tag geändert; deshalb trägt er sein Datum. Der zur Sicherung gilt, solange der Zustand in `/var/lib/compete` liegt und die
    Rolle das Verzeichnis nicht sichert.
20. **Wer `texte/nutzungsbedingungen.html` ändert, ändert `TERMS_VERSION`.** Das Häkchen im
    Formular trägt die Fassung, der Dienst verlangt genau sie, und sie steht mit jeder Abgabe im
    Depot. Ein geänderter Text unter altem Datum hieße: Niemand kann mehr sagen, wem was zugesagt
    wurde. Und weil die Seite das Feld schickt und der Dienst es verlangt, gehen
    `site/deploy-app.sh` und `site/deploy.sh` nach einer Änderung an den Feldern des Formulars
    immer unmittelbar nacheinander hinaus.
16. **Die Bytes einer Abgabe werden nicht angefasst.** Vom Formular bis in den Commit bleibt jede
    Datei Byte für Byte, auch CRLF; ein Test mit `curl` hält das.
21. **Ein Seed ist ein Rezept, die erzeugte Datei ist die Wahrheit** (`DEVELOPMENT_PLAN.md`
    §16.3). Jedes Feld von `Config` in `geomforms1/generator.py`, jede Zeile dort, die eine
    Zufallszahl zieht, und `BLOCK` in `tools/make_data.py` ändern alle künftigen Ziehungen; ein
    schon erzeugter Satz bleibt, wie er ist, und `--verify` meldet dann, dass sein Rezept ihn
    nicht mehr gibt. **Solange ein Satz eingebaut ist, ist `geomforms1/generator.py` eingefroren**,
    auch für Kommentare und Formatierung: Ein Test hält die Datei gegen den Hash im Manifest.
    Ändern heißt neu ziehen, und das geschieht zwischen zwei Wettbewerben. Beim Ziehen schreibt
    `tools/make_data.py` nie nach `geomforms1/data/`; nur `--install` tut es, prüft den Satz
    vorher, legt die verborgenen Dateien, die dort liegen, nach `data/retired/` und löscht
    nichts. `ground_truth.seed.json` ist so geheim wie die Labels: Wer den Seed hat, zieht sie
    neu. Im Manifest steht deshalb weder er noch ein Hash der Labels, und das Manifest kommt
    nicht nach `dist/`, weil es `Config` nennt; auf den Server geht es seit §40.4, weil das
    Ziehen den Trainings-Seed von Durchlauf 1 kennen muss. Seit §47.6 zieht der Server neue
    Durchläufe aus dem Generator des Eintrags (Nr. 36); `tools/make_data.py` und
    `geomforms1/generator.py` gehen nicht mehr auf den Server, und ein Durchlauf von vor §47 hält
    keinen Generator: Gehen seine Dateien verloren, zieht ihn nichts wieder.
22. **Die Bilddatei ist öffentlich, und der Bau hält sie an drei Toren fest**
    (`check_public_data` in `evaluate.py`): nur die drei Felder `x_train`, `y_train`, `x_test`
    (ein viertes könnten die Antworten sein), je Label ein Testbild mit dem Index als
    Zeilennummer, und neben einem Manifest genau die Datei, die es nennt. Die Größe des
    Testsatzes erklärt der Vertrag (`rows`); Labels, Beispielabgabe, Bilddatei und `CONTRACTS`
    im Validator werden von Bau und Tests daran gehalten. Wer sie ändert, macht jede frühere
    Abgabe ungültig und liefert Dienst und Seite zusammen aus: Beide tragen den Vertrag.
    Test-Bauten nehmen eine kleine Ersatzdatei (`small_data` in `tests/conftest.py`),
    sonst kopierte jeder von ihnen neun Megabyte. **Seit §43.6 liefert der Bau für die Seite
    keine Bilddatei mehr aus** (nur mit `training=`, für Tests und Probierstand): Was im Netz gilt,
    zieht und prüft der Server, und eine Datei im Bau wäre unter derselben Adresse ein alter
    Durchlauf.
23. **Die Moderationsseite zeigt fremden Code, und auf dem Server kann sie nur um eine Löschung
    bitten** (Nr. 24). Gelesen
    wird nur mit `worker.read_item` (ein Link im Klon brächte sonst eine Datei dieser Maschine
    auf die Seite, bei Konrad die Labels), jedes Byte geht durch `esc()`, kein Skript. Knöpfe
    gibt es nur mit `Desk`, also nur dort, wo die Labels liegen; `tools/moderate.py` kommt nie
    in `tools/app_files.py`. Wer der Seite einen Knopf gibt, gibt ihm die drei Sperren (`Host`,
    Herkunft, Token) und einen Fall in `tests/test_mod.py`. Die Herkunft ist `Sec-Fetch-Site`,
    `Origin` nur als Rückfall: Unter `Referrer-Policy: no-referrer` schickt der Browser ein
    Formular mit `Origin: null` (Playbook §3.10). Die Punktetabelle
    geht nur mit `MOD_TABLE=1` auf den Server, und das erst, wenn sie dort nicht in der
    Sicherung liegt oder der Datenschutztext es sagt.
24. **Das Depot der Abgaben kann rückwärts gehen, und wer es klont, muss folgen**
    (`DEVELOPMENT_PLAN.md` §23). Der Mülleimer der Moderationsseite schreibt den Zweig ohne eine
    Abgabe neu und pusht mit Zwang. Der Worker setzt deshalb nie seine ganze Geschichte auf den
    neuen Stand (`rebase` ohne `--onto` brächte die gelöschte Abgabe zurück und pushte sie),
    sondern nur, was er seit dem letzten Blick selbst committet hat, und wirft nach jedem Lauf
    weg, was kein Zweig mehr erreicht. Wer einen weiteren Klon des Depots einführt, gibt ihm
    dieselbe Regel (`history.follow` für einen ohne eigene Commits). **In so einem Klon nie von
    Hand `git fetch` oder `git pull`:** `follow()` erkennt „nichts Eigenes“ daran, dass `HEAD`
    dort steht, wo der Zweig der Gegenseite vor seinem eigenen Holen stand; wer vorher holt,
    macht aus einer gelöschten Abgabe einen „eigenen Commit“, und es wird nicht mehr
    ausgewertet (so geschehen am 2026-11-18; behoben mit `git update-ref` auf den alten Stand
    und einem neuen Lauf). Nachsehen geht ohne Holen: `git ls-remote`. **Im Netz löscht die Seite
    nicht selbst:** Sie legt einen Auftrag ab (`service/erasure.py`), der Worker führt ihn aus,
    und er glaubt ihm so wenig wie der Warteschlange (drei geprüfte Felder, der Pfad aus ihnen
    gebaut, gelesen über den Deskriptor). Wer dem Auftrag ein Feld gibt, trägt es in `valid()`
    ein und bekommt dafür einen Fall im Test mit den feindlichen Aufträgen. Hinter `basic_auth`
    meldet der Browser ein fremdes Formular gleich mit an; die Sperren auf dem Server sind der
    `Host` der Website, `Sec-Fetch-Site: same-origin` und das Token. Was nach einem Lauf nicht
    mehr im Baum des Workers liegt, nimmt er aus dem Hauptbuch. Was der Knopf nicht erreicht,
    sagt die Seite selbst; wer eines davon schließt, streicht dort den Satz.
27. **Auf dem Server liest nur der Auswerter die Labels, und er schreibt nur in eigene
    Verzeichnisse** (`service/score.py`, `DEVELOPMENT_PLAN.md` §24): Tabellen, Bestenliste und
    seit §50 die Listen dessen, was die Regel von §4.9 verwirft (Schlüssel und Id, nichts aus den
    Labels). Er liest die Abgaben wie die
    Moderationsseite (`mod.read_clone`, nie über einen Pfad ein zweites Mal) und wertet einen
    Klon mit etwas darin, das keine Abgabe ist, gar nicht aus: Ein Link könnte auf die Labels
    zeigen. Was ihn verlässt, sind Kennzahlen und die Anzahl hinter einem Ablehnungsgrund; wer
    einer Zeile der Tabelle oder der Bestenliste ein Feld gibt, das aus den Labels kommt, gibt
    die Labels heraus. Die Bestenliste hat eine Definition (`board_files()` in `evaluate.py`),
    für den Bau und den Auswerter; ein Test hält beide Byte für Byte gegeneinander. Die Seiten
    des Wettbewerbs rendert auf dem Server der Code des Dienstes, seit §32 auch die
    Startseiten, weil sie den ersten Platz nennen, und seit §40 die Daten-, Entwickeln- und
    Abgabeseiten und die Vorschaublätter, weil sie den Durchlauf nennen oder seine Bilder zeigen (`home_files()` in `tools/build.py`, nur nach
    einem Lauf, der jeden Wettbewerb ausgewertet hat): Wer ihren Text oder ihre Hülle
    ändert, liefert `site/deploy-app.sh` und `site/deploy.sh` zusammen aus. Der Teamname auf
    der Startseite ist fremder Text wie auf der Bestenliste: nur durch `esc()`. `BOARD=server` in
    `site/site.env` erst an dem Tag, an dem der Auswerter läuft: Am Schalter hängt, was der
    Datenschutztext über den Ort der Auswertung sagt (`texte/datenschutz-auswertung-*.html`).
28. **mypy läuft in CI und im Hook, nicht `strict`, aber es verlangt Annotationen an jeder
    Funktion** (`disallow_untyped_defs`, seit dem 2026-11-18; ausgenommen ist nur der
    eingefrorene Generator), auch in Tests (`-> None`). Kein `# type: ignore` und kein
    `# noqa` ohne Grund in derselben Zeile. Ein Feld, das auch `None` sein darf, bekommt einen
    Zugriff, der den Fall prüft (`Entry.submission`, `Result.scores`), statt an jeder Stelle
    eine Annahme.

29. **Der Dienst bleibt von selbst weit unter dem Task-Limit seiner Einheit**
    (`DEVELOPMENT_PLAN.md` §24.10). polars und numpys OpenBLAS legen Threads nach der Zahl der
    CPUs an, und am Limit wartet polars auf einen Thread, den es nicht bekommt: Der Start
    stirbt oder hängt, und Abgaben bleiben ohne Antwort, bis die nächste kommt. Dagegen stehen
    drei Dinge, jedes mit seinem Test: die Deckel in `service/__init__.py` (vor jedem Import
    der Bibliotheken; was die Einheit setzt, gilt), ein Leser zur selben Zeit (`READING` in
    `tools/contract.py`; `pl.read_csv` steht nur in `Contract.table()`), und die Plätze des Servers
    (`AT_ONCE` in `service/web.py`, 8 an der Moderationsseite; wer darüber kommt, wartet). Die
    Rechnung ist `OWN_TASKS` plus Plätze gegen `TasksMax` der Rolle: 48 von 64, 24 von 32. Wer
    eine Bibliothek mit nativem Code dazunimmt, polars oder numpy anhebt oder die Plätze
    ändert, misst neu (`tests/test_deploy.py` zählt die Tasks aus den ausgelieferten Dateien)
    und sagt der Server-Sitzung die neue Zahl. `QuietServer` reicht die Verbindung durch, ohne
    die Adresse des Absenders zu nennen (Nr. 19). Seit §25 liest der Web-Prozess mit polars
    gar nicht mehr und hat vier Tasks; die Rechnung bleibt, wie sie ist, für den Tag, an dem
    das wieder anders wird.
30. **Der Vertrag einer Abgabedatei steht an einer Stelle, und nichts wird stillschweigend
    berichtigt** (`tools/contract.py`, `DEVELOPMENT_PLAN.md` §25; Konrads Vorgabe vom
    2026-11-18). Keine Klassenwörter, keine Aliase, kein Abschneiden von Leerzeichen, kein
    Umsortieren von Spalten: Was abweicht, wird abgelehnt, mit Art, Anzahl und erster Zeile.
    Wer den Vertrag ändert, ändert `contract.py` und `validate.js` in derselben Zeile, gibt
    der Regel einen Fall in `tests/test_parity.py` und den Sätzen (`format.*`, `err.*` in
    `STRINGS`) ihre Fassung in jeder Sprache; die Seiten setzen jede Zahl und jeden Namen aus
    dem Vertrag ein. Ein geänderter Vertrag macht jede frühere Abgabe und jede Punktetabelle
    ungültig: Die Tabelle nennt den Vertrag, unter dem sie entstand, und der Bau liest keine
    andere. Die verborgenen Labels sind eine Datei unter demselben Vertrag; ihre Schreibweise
    ändert nur `tools/make_data.py --redraw` und dann `--install`, auf Konrads Wort (Nr. 1,
    Nr. 21). `Contract.write()` rundet nichts: 0.5 ist keine Klasse.

31. **Pyodide läuft auf unserer Seite, also ist es festgenagelt wie jede andere Abhängigkeit,
    und WebAssembly ist nur im Worker erlaubt** (`DEVELOPMENT_PLAN.md` §26). Der Bau liefert
    genau die Dateien, die `tools/pyodide_files.py` nennt, und bricht ab, wenn eine davon etwas
    anderes ist; wer Pyodide anhebt oder ein Paket dazunimmt, ändert dort Hashes, `PACKAGES`
    und `DOWNLOAD_MB` und misst im Browser neu. **Seit Pyodide 314 (§33) ist der Läufer ein
    Modul-Worker** (`{ type: 'module' }` in `web/develop.js`, `import()` von `pyodide.mjs`):
    In einem klassischen Worker bricht Pyodide ab, und unter unserer CSP tat es das nur
    deshalb nicht, weil sie seine Probe sperrte. `packageBaseUrl` wird ihm als ganze Adresse
    gesagt, sonst fehlt numpy. Die Rolle muss `.mjs` als JavaScript ausliefern. Ein Worker wird an der CSP gemessen, mit der
    sein eigenes Skript kam (gemessen in Chromium): Die Abgabeseite behält ihre Zeile, und
    `'wasm-unsafe-eval'` steht nur in der Antwort auf `/assets/runner.js`, **seit §38 dort
    auch `'unsafe-eval'`**: Ohne lädt `torch/_C.so` nicht (§37.4). Die Rolle schickte die
    Zeile ohne `'unsafe-eval'` seit dem 2026-11-18; die mit ist am 2026-11-19 angefragt
    (`TODO.md`), und `tools/dev.py` spiegelt sie Zeichen für Zeichen. Ohne
    sie startet der Worker und lädt nichts: Die Seite meldet „Pyodide konnte nicht gestartet
    werden“ (so am selben Tag im Netz gesehen, §26.7). Der Schalter ist seit dem
    2026-11-18 an, auf Konrads Wort, und seit §48 auch öffentlich: Mit der Distribution geht
    `/pyodide/LICENSES.txt` hinaus, aus den Dateien selbst gebaut (`pyodide_files.licences()`:
    die MPL-2.0 von Pyodide und die Lizenz von CPython aus `licenses/`, dazu jede Lizenzdatei
    jedes Rads), und „Über“ verlinkt sie. Wer ein Paket dazunimmt, bekommt seine Lizenztexte
    damit von selbst. Seitdem braucht jeder Bau `vendor/pyodide/`. Der Läufer lädt
    nichts von fremden Servern: im Browser hält das `connect-src 'self'`, unter Node lädt er
    nur die Pakete aus dem Auftrag. `web/develop.js`, `web/handover.js` und `web/runner.js`
    haben wie `web/check.js` kein eigenes Wort (alles aus `STRINGS` über `data-*`) und nie
    `innerHTML`: Was ein Modell druckt, ist fremder Text. Eine Datei aus dem Browser beweist
    nichts (§15.2); der Dienst prüft sie wie jede andere. Ein Paket, das Pyodide nicht laden
    kann, beendet den Lauf in `web/runner.js`, bevor ein Modell mit halbem torch startet.
32. **Was ein Modell bekommt und zurückgibt, steht in `web/harness.py` und nirgends sonst, und
    nichts wird zurechtgebogen** (`DEVELOPMENT_PLAN.md` §27; Konrads Vorgabe vom 2026-11-18:
    `train(x, y)` und `predict(x)` mit torch-Tensoren). `x` ist float32 in der Form (n, Höhe,
    Breite), die Bytes der Bilddatei geteilt durch 255, wie der Sampler des EiDL-Skripts sie
    gibt (Daten eines anderen Zahlentyps kommen seit §47 unverändert als float32,
    `Competition.pixels`); `y` ist int64, bei einer inklusiven Klassifikation float32-Zeilen aus 0
    und 1, bei einer Regression float32 der Form (n,) oder (n, d). `predict` gibt einen Tensor
    ganzer Zahlen zurück, einen je Testbild (bei inklusiv eine Zeile je Testbild):
    Eine Liste, Kommazahlen, Wahrheitswerte oder eine andere Form werden abgelehnt und gesagt,
    nie umgewandelt. Ob die Zahlen Klassen des Wettbewerbs sind, entscheidet nicht der Harness,
    sondern die eine Prüfung jeder Datei (Nr. 3, Nr. 30). Die Seite beschreibt dasselbe aus
    `X_DTYPE`, `Y_DTYPE`, `TARGET_DTYPE`, `LABELS_DTYPE` und `X_SCALE` in `tools/sitelib.py`;
    ein Test hält beide gegeneinander.
    Seit §34 zeigt die Seite unter „Wie dein Code evaluiert wird“ die Zeilen des Harness als
    Skript für den eigenen Rechner (`run_script()`) und den Vergleich des Auswerters in fünf
    Zeilen (`score_script()`): Tests halten das erste Zeile für Zeile und Datei für Datei
    gegen den Harness, das zweite gegen die Accuracy des Auswerters.
    Wer die Schnittstelle ändert, ändert Harness, Seite, Beispiele und die Sätze in jeder
    Sprache, und sagt es den Teilnehmenden: Ihr Code hängt daran.
    Was die Seite im Browser ablegt (`sessionStorage`: der Code im Editor, die Übergabe an das
    Formular; `localStorage`: der Teamname), steht seit §42.8 im Datenschutztext
    (`texte/datenschutz-browser*.html`, je auf seinem Schalter, Entwurf). Wer einen Schlüssel
    dazunimmt oder ändert, ändert am selben Tag diese Dateien; ein Test hält die Schlüssel fest.
33. **`import torch` ist das echte PyTorch, aber ein inoffizieller Bau, und so wird er
    behandelt** (`DEVELOPMENT_PLAN.md` §37, §38; Konrads „Ja, umstellen“ vom 2026-11-19). Das Rad
    aus `mmtftr/pyodide-pytorch` (2.13.0, für Pyodide 314.0.2 gebaut, in 314.0.8 gemessen)
    hat einen Pin in `tools/pyodide_files.py` (`TORCH`, `TORCH_PIN`); ein neuer Bau ist ein
    neuer Pin, gesetzt von dem, der ihn im Browser gemessen hat. Von seinen acht Abhängigkeiten
    liefern wir zwei mit (`typing-extensions`, `sympy` samt `mpmath`; `PACKAGES`), weil ein
    Training nur die braucht; wer eine weitere braucht, misst und trägt sie ein. Ob der Code an
    der Seite und der zu Hause dasselbe rechnen, hängt an der Fassung: `uv_line()` nagelt torch
    für `run.py` auf `TORCH_VERSION` fest. Die Sätze der Seite zur Geschwindigkeit
    (`develop.how.speed`, `about.not.hardware`) sind gemessen (§37.4, §38): Im Browser schwankte
    derselbe Durchgang zwischen 16 und 30 s, je nachdem, ob das Fenster vorn lag; die Sätze
    sagen, was in beiden Fällen stimmt. Wer an der Geschwindigkeit dreht, misst neu.
34. **Öffentlich sind nur die Zahlen der gezeigten Hälfte; gereiht wird nach allen Testfällen**
    (`shown_half()` in `evaluate.py`, `DEVELOPMENT_PLAN.md` §30; Konrads Vorgabe gegen
    Label-Probing vom 2026-11-18). Seite und `leaderboard.json` tragen `shown_accuracy` und
    `shown_macro_f1`, nie die Zahlen auf allen Fällen; die stehen nur in der Tabelle des
    Auswerters und auf der Moderationsseite. Welche Fälle gezeigt werden, folgt aus den Labels
    und steht nirgends: Wer es irgendwo hinschreibt (eine Datei, eine Seite, eine Meldung),
    macht die Hälfte öffentlich. Ein Test hält fest, dass ein geändertes Label der verborgenen
    Hälfte kein Byte der Seite bewegt. **Über den Rang bleibt ein Label erratbar** (§30.3);
    wer daran dreht, ändert `Result.order` und sagt es in `board.note` in jeder Sprache.
35. **Ein Seed wird gewürfelt oder auf der Moderationsseite getippt, und er verlässt Formular
    und Auftrag nur in die Historie** (`service/draw.py`, `service/draws.py`, `service/runs.py`,
    `DEVELOPMENT_PLAN.md` §40, §40.4; Konrads Beschlüsse vom 2026-11-19). Ein getippter Seed hat
    mindestens `DIGITS` Ziffern (Konrads Wahl: 20), nichts wird an ihm berichtigt, die beiden
    sind verschieden (ein Durchlauf einer Challenge hat seit §47.3 nur einen, `seed`), und
    **keinen darf schon ein Durchlauf gehabt haben**: Ein Test-Seed, der
    einmal ein Trainings-Seed war, veröffentlicht die Testbilder samt Klassen. Das prüft nur das
    Ziehen (`draw.used()`, mit dem Trainings-Seed von Durchlauf 1 aus dem Manifest), und es
    verwirft den Auftrag. Die Seed-Historie ist so geheim wie die Labels (wer sie hat, zieht sie
    neu), liest nur der Benutzer des Auswerters, und sie geht verschlüsselt in die Sicherung.
    Keine Seite, keine Tabelle, kein Journal und keine Meldung nennt einen Seed, auch nicht die
    Antwort auf das Formular; öffentlich sind Nummer und Beginn eines Durchlaufs. Die
    Moderationsseite liest die Durchläufe aus der Tabelle des Auswerters, nie aus der Historie,
    und kann nur einen Auftrag ablegen: zwei Felder und die zwei Seeds, und wer eines dazunimmt,
    trägt es in `draws.valid()` ein und gibt ihm einen Fall unter `HOSTILE` in
    `tests/test_runs.py`. Die Reihenfolge des Ziehens ist Absicht: Seeds in eine verdeckte
    Datei, Labels, dann die Datei des Durchlaufs (ab ihr gilt er), dann die Bilddatei. So gibt
    es nie öffentliche Bilder eines Durchlaufs, der nicht begonnen hat, und was abbricht, holt
    der nächste Lauf aus den Seeds nach. Durchläufe werden nicht miteinander gereiht; eine
    Abgabe gehört zu dem Durchlauf, der vor ihrem Eingang begann. Auswerter und Ziehen schreiben
    unter derselben Sperre (`score.locked()`). `tools/moderate.py` kennt nur Durchlauf 1.
36. **Ein Generator ist ein Rezept, sein Code läuft nur in seinem eigenen Prozess, und jeder
    Durchlauf behält den Code, aus dem er gezogen ist** (`tools/challenge.py`,
    `service/generate.py`, `service/draw.py`, `DEVELOPMENT_PLAN.md` §47). Ein Generator kommt
    aus einem Formular: Wer ihn im Auswerter, im Ziehen oder auf der Moderationsseite ausführt,
    gibt ihm alle Labels und Seeds. Ausgeführt wird er nur über `generate.call()`; die Seiten
    bekommen alles, was sie brauchen, aus dem Eintrag (Fakten, Kartenbilder). Gezogen wird
    zweimal und verglichen; die Datei eines Durchlaufs in der Historie hält Seed **und**
    Generator im Wortlaut, und `complete_challenge()` zieht nach diesem, nicht nach dem
    Eintrag. **Ein neuer Generator beendet den laufenden Durchlauf** (`until` in seiner Datei,
    nur mit dem Häkchen des Formulars); danach läuft keiner, bis der nächste gezogen ist.
    Was der Generator bei Seed 0 sagt, darf auf die Moderationsseite (sonst ist niemand da, der
    ihn kennt); was er bei einem Durchlauf sagt, nur als Art, denn er kannte den Seed. Ein
    Eintrag hält nie einen Seed oder ein Label; `challenge.checked()` prüft jedes Feld, und wer
    eines dazunimmt, gibt ihm einen Fall unter `HOSTILE_ENTRIES` in `tests/test_challenge.py`
    und unter `HOSTILE` in `tests/test_runs.py`. **Nicht öffentlich ist nichts öffentlich**:
    keine Datei im Baum des Auswerters (der räumt ihn leer), auch nicht die Bilddatei; wer dem
    Auswerter für einen verdeckten Wettbewerb etwas zu schreiben gibt, schreibt es neben die
    Tabellen. **Ohne `--generator` (Socket) oder `--generator-subprocess` (Probierstand, Tests)
    führt `service/draw.py` keinen Generator aus** (§47.12). Während er läuft, lässt das Ziehen
    die Sperre des Auswerters los (`unlocked()`): Wer dort etwas schreibt, schreibt es vor dem
    Aufruf oder danach, nie mittendrin. Ein Auftrag, den die Seite als abgewiesen zeigt, endet
    mit 0; mit 1 nur, was das Ziehen selbst nicht kann (`MACHINE`, Schreiben, Auswerten), denn
    darauf hört die Wache des Servers.
37. **Ein Reset legt beiseite und löscht nichts** (§43.6). Historie nach
    `<seeds>/.retired/<slug>-<Zeitpunkt>/`, Labels nach `<labels>/retired/<slug>-<Zeitpunkt>/`,
    dazu `reset.json` (ohne Seed). Ab dann ist jeder Durchlauf gezogen. Die Seeds beiseitegelegter
    Historien zählen für `draw.used()` weiter: Ein Trainingssatz, der öffentlich war, bleibt
    öffentlich, und ein Test-Seed, der ihn wiederholt, veröffentlicht die Testbilder.

## Nur lokal, gitignored

`site/deploy.local.env` (trägt `VPS_HOST`; fehlt sie, nachfragen statt raten),
`geomforms1/data/ground_truth.csv`, `geomforms1/data/ground_truth.seed.json`,
`geomforms1/data/retired/` (abgelöste Labels), `BRANDING.md` (Farbton und sein Stand), `.dev/` (der lokale
Probierstand mit seinem Abgabe-Depot), `vendor/` (die Pyodide-Distribution mit dem PyTorch-Rad, 48 MB;
`tools/pyodide_files.py --install DIR`), dazu die erzeugten `dist/`, `.venv/`, `node_modules/`, `.claude/`.
