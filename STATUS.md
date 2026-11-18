# Status

Stand 2026-11-18, nachts: Die Seite ist als Vorschau live, und man kann über das Formular
abgeben, seit 01:08 mit dem neuen Ablauf und den Nutzungsbedingungen (§20). Eine Abgabe gab es
noch nicht. Seit 02:44 ist der echte Datensatz aus dem eigenen Generator (§21) live: 16 384
Trainings- und 4 000 Testbilder in einer Datei, und der Dienst prüft gegen die 4 000 IDs.
**Seit dem 2026-11-18, 10:12 (Dienst) und 10:13 (Seite) im Netz** (`901c3bb`, Konrads Wort):
der Vertrag der Abgabedatei (§25), `index,class` mit Zahlen statt `id,label` mit Wörtern, in
Evaluator, Dienst, Validator und auf den Seiten; der Dienst mit polars statt pandas und der
Korrektur zum Task-Limit (§24.10). Die verborgenen Labels sind seit 10:01 in der neuen Form
eingesetzt, die alten liegen unter `data/retired/`.
**Der Server wertet seit dem 2026-11-18, 11:50 selbst aus** (`service/score.py`, §24.11): die
Einheit `compete-score` seit 11:15 (Server-Sitzung), der Datenschutztext mit dem Server als Ort
seit 11:27 (`BOARD=server`), die Labels dort seit etwa 11:49 (Konrad). Der erste Lauf hat die
eine Abgabe im Depot ausgewertet, „Beispiel“ mit 0,5000 und 0,3333, und die Bestenliste im Netz
ist seine.
Was es gibt, was davon geprüft ist und was nicht. Offene Aufgaben stehen in `TODO.md`, Entscheidungen samt Begründung in
`DEVELOPMENT_PLAN.md`, größere Änderungen datiert in `CHANGELOG.md`.

„Nicht geprüft“ in `TODO.md` führt nur, was davon eine Aufgabe ist; die vollständige Liste steht
hier.

## Abweichung von Playbook §5.1

§5.1 verlangt `CLAUDE.md`, `STATUS.md` und `DEVELOPMENT_PLAN.md` §1 **vor dem Code**. Hier kam diese
Datei nach den ersten beiden Commits: Der Projektstart übernahm einen fertigen Stand aus einer
Cloud-Sitzung, `CLAUDE.md` und `DEVELOPMENT_PLAN.md` §1 entstanden dabei, `STATUS.md` nicht. Die
Reihenfolge ist also einmal verletzt; die drei Dokumente sind jetzt vollständig.

## Was es gibt

Repo privat auf GitHub (`konradvoelkel/compete`). Entscheidungen §1.1–§1.13 (erster Stand),
§2–§17 (Entwurf des Einreichdienstes), §18 (Prüfseite, gebaut und live) und §19 (erster Bau des
Abgabewegs: was gebaut ist, was die Sitzung dabei festgelegt hat, was für den Betrieb fehlt).

| Teil | Datei | Umfang |
|---|---|---|
| Evaluator und Wettbewerbsseite | `geomforms1/evaluate.py` | 17,6 kB |
| Bau des ganzen Baums nach `dist/` | `tools/build.py` | 10,7 kB |
| Seitenhülle, `STRINGS`, `site.env` | `tools/sitelib.py` | 9,9 kB |
| Prüfer, Kern plus Node- und Browser-Schale | `tools/validate.js` | 13 kB |
| Browser-Schale der Prüfseite | `web/check.js` | 3,6 kB |
| Platzhalter-Labels für einen Checkout ohne die echten | `tools/placeholder_data.py` | überschreibt nie |
| Verteilung des Wettbewerbs | `geomforms1/generator.py` | eigene Fassung des Samplers aus dem Skript, nur NumPy |
| Daten erzeugen, nachprüfen, einbauen | `tools/make_data.py` | zieht in ein eigenes Verzeichnis; `--install` legt alte Labels zur Seite |
| Der Datensatz | `geomforms1/data/geomforms1.npz`, `manifest.json` | 9,3 MB; Labels und Seed daneben, gitignored |
| Tests | `tests/test_build.py`, `test_evaluate.py`, `test_i18n.py`, `test_parity.py`, `test_palette.py`, `test_hook.py`, `test_brand.py`, `test_service.py`, `test_workflow.py`, `test_deploy.py`, `conftest.py` | |
| Stylesheet | `web/style.css` | Farbblöcke aus `tools/palette.py` |
| Farben und ihre Kontraste | `tools/palette.py` | 12 Textpaare je Modus |
| Pre-push-Hook | `.githooks/pre-push` | dasselbe wie die CI |
| Logo und Favicon | `tools/brand.py`, `web/brand/` | erzeugt; drei Dateien werden ausgeliefert |
| Rechtstexte als HTML-Fragmente | `texte/impressum.html`, `texte/datenschutz.html` | Entwürfe |
| Auslieferung per rsync | `site/deploy.sh`, `site/site.env` | |
| CI | `.github/workflows/tests.yml` | Lint und Tests |
| Formularseite und Antwortseite | `sitelib.submit_page()`, `result_page()` | je Sprache, ohne Skript |
| Annahme einer Abgabe | `service/web.py`, `app.py`, `multipart.py`, `teams.py` | Web-Prozess |
| Zähler, Hauptbuch, Warteschlange | `service/store.py` | SQLite und ein Verzeichnis |
| Commit je Abgabe, Push | `service/worker.py` | hält als einziger den Schlüssel |
| Bewerten, Verwerfen, Punktetabelle | `tools/moderate.py` | bei Konrad |
| Moderationsseite (§22) | `service/mod.py`, `Desk` in `tools/moderate.py`, `tests/test_mod.py` | lokal geprüft, nicht im Netz |
| Zahlen aller Regeln | `tools/rules.py` | Seite und Dienst lesen dort |
| Lokaler Probierstand | `tools/dev.py` | unter `.dev/` |
| Was vom Dienst auf den Server geht | `tools/app_files.py`, `service/requirements.txt` | 18 Dateien, vier Pakete mit Hash |
| Auslieferung des Dienstes | `site/deploy-app.sh` | rsync, `uv pip sync`, Neustart |
| Datenschutz zur Abgabe | `texte/datenschutz-abgabe-an.html`, `-aus.html` | am Schalter `SUBMIT` |

Gebaut werden einundzwanzig Dateien, ohne `SUBMIT=1` achtzehn (`EXPECTED_FILES` in
`tests/test_build.py`): Stylesheet, Prüfer, Browser-Schale, drei Bilder des Zeichens, Startseite,
`geomforms1` und die Prüfseite je deutsch und englisch, `leaderboard.json`, die öffentliche
Beispielabgabe, die Bilder (`geomforms1.npz`, 9,3 MB), Impressum, Datenschutz, `robots.txt`; mit dem Schalter dazu die Abgabeseite
deutsch und englisch und die Nutzungsbedingungen.

**Ausgeliefert sind alle einundzwanzig**, zuletzt am 2026-11-18 um 04:09, und bytegleich mit dem
Bau zurückgelesen (Stand `bc46e39`). Vom Dienst liegen 20 Dateien auf dem Server.

## Was geprüft ist

- **Der Auswerter** (2026-11-18, `tests/test_score.py`, 14 Tests über Formular, Worker und
  Auswerter im Temp-Verzeichnis): Tabelle und Bestenliste nach einer Abgabe, dieselben Bytes wie
  der Bau, kein Label in einer geschriebenen Datei, ein Klon mit einem Link wird nicht
  ausgewertet, eine gelöschte Abgabe verschwindet, der Lauf aus den ausgelieferten Dateien ohne
  scikit-learn und pandas. Dazu `ruff`, `mypy` und alle 394 Tests grün.

- **306 Tests grün** (`uv run pytest`, 28 s, keiner übersprungen, Node, `curl` und `uv` vorhanden). Die
  zehn Testdateien prüfen: Kennzahlen gegen eine unabhängige Nachrechnung ohne gemeinsamen Code;
  Validator gegen Evaluator an 25 Fällen, mit der Zusicherung, dass der Validator nie eine Datei
  durchlässt, die der Evaluator ablehnt; gleiche Schlüssel, Platzhalter und Struktur in beiden
  Sprachkatalogen; jede Sperre des Builds einmal in der Richtung, in der sie scheitern muss; die
  Farben des Stylesheets gegen `tools/palette.py`; den Hook gegen den CI-Workflow; die Dateien
  des Zeichens gegen ihren Generator; jede Regel des Abgabedienstes in der Richtung, in der sie
  ablehnt; und den ganzen Abgabeweg über HTTP.
- **Lint grün** (`uv run ruff check .`, `uv run ruff format --check .`, 35 Dateien).
- **Der Worker lehnt ab, was ein gesunder Web-Prozess nie schreibt** (2026-11-17, nach der
  Durchsicht der Server-Sitzung, §19.10): 28 Fälle, darunter das Ziel in `.git` des Klons, Links
  als Datei, in `code/` und als Verzeichnis, fremde und ungelistete Dateien. Jeder Fall ist
  gegengeprobt gegen einen Worker, der der Schlange traut, und scheitert dort. Dazu vier Fälle,
  in denen mitten im Lesen `code/`, das Abgabeverzeichnis oder die Schlange gegen einen Link
  getauscht wird; gegengeprobt mit einem Leser über Pfade, der das Geheimnis dabei ins Depot
  bringt. Beide Lücken hat die Server-Sitzung gefunden, nicht diese.
- **Worker und Web-Prozess drucken von einer Abgabe nichts**: Zwei Tests halten den Wortlaut der
  Fehlermeldungen fest, ein dritter, dass kein Modul des Dienstes die Adresse des Absenders liest.
- **Der Abgabeweg läuft lokal von der Seite bis zur Bestenliste** (2026-11-17, diese Sitzung).
  `tests/test_workflow.py` holt die Formularseite über HTTP, schickt das Formular, das darauf
  steht, lässt den Worker in ein nacktes Depot pushen, die Moderation daraus bewerten und liest
  das Team von der neu gebauten Seite; einmal mit `curl` als Client. Unter 25 gleichzeitigen
  Anfragen halten die Kontingente; gegengeprobt mit einem Zähler, der erst prüft und dann zählt.
  Im Browser (Chromium, `tools/dev.py`): Formular bei 800 und 375 px ohne Überbreite, eine
  angenommene und zwei abgelehnte Abgaben mit dem Formular-Schreiber des Browsers, danach die
  Bestenliste. Die Dateien kamen per Skript ins Feld.
- **Das Zeichen ist erzeugt und gegen seinen Generator gehalten** (2026-11-17). Die Rasterung
  aller drei ICO-Größen ist Pixel für Pixel gegen eine Zählung ohne gemeinsamen Code verglichen,
  das PNG-Packen gegen zlib zurückgelesen (Subagent, eigene Tests). Diese Sitzung hat es auf
  Start- und Wettbewerbsseite hell und dunkel in Chromium gesehen, die Symbolgrößen als
  vergrößertes Vorschaubild. Im Reiter eines Browsers hat es noch niemand gesehen.
- **Die Kontraste sind gerechnet und gehalten** (2026-11-17, `tools/palette.py --check`, läuft in
  den Tests): zwölf Textpaare je Modus, alle über 4,5; das knappste ist `accent` auf `bg` im
  Hellmodus mit 5,48. Gerechnet aus den Bytes, die ein Bildschirm zeigt; die Rechnung selbst ist
  an den sRGB-Grundfarben geprüft. Zwei Töne liegen knapp außerhalb von sRGB und sind als Ausnahme
  benannt. Gesehen hat die Farben weiter nur Chromium.
- **Der Pre-push-Hook läuft dasselbe wie die CI** (2026-11-17): Ein Test liest die Befehle aus dem
  Workflow und verlangt jeden im Hook. Er hat am selben Tag den ersten Push begleitet (`cf7736a`,
  139 Tests), die CI lief danach mit derselben Zahl grün. Er prüft den Arbeitsbaum, nicht die
  Commits, die hinausgehen: Was nicht committet daneben liegt, läuft mit.
- **CI grün** auf `c180a72` (2026-11-17, Runner-Image `ubuntu-26.04`, Node 24, Git 2.56, Actions
  per SHA): 294 Tests, darunter der Abgabeweg über HTTP, der `curl`-Fall und die feindlichen
  Warteschlangen. Der Lauf davor (`cabfd5c`) war rot, weil ein Test ein Git-Datum als Text
  verglich; seitdem vergleicht er Sekunden.
- **`EXPECTED_ROWS = 200`** in `tools/validate.js` wird von einem Test gegen die Beispielabgabe
  gehalten, ist also keine zweite, frei driftende Definition der Testsatzgröße.
- **Jede Seite außer den zwei Prüfseiten kommt ohne Skript aus**, Inline-Style und
  Ereignis-Attribute gibt es nirgends; ein Test prüft die gebauten Seiten Seite für Seite darauf.
  Die Prüfseiten dürfen genau `tools/validate.js` und `assets/check.js` per `src` laden.
- **Die Prüfseite ist im Browser gegen `dist/` geprüft** (2026-11-17, Chromium, lokal): gültige und
  kaputte Datei, Semikolon-CSV, gemischte Label-Formen, falsche Endung — alle mit demselben
  Urteil und Wortlaut wie das CLI; beide Sprachen; keine Konsolenmeldung; im Netzmitschnitt nur
  GETs auf die eigene Herkunft, also wird nichts hochgeladen; bei 375 px keine Seitenbreite über
  dem Fenster.
- **Die Rolle sendet die dritte CSP-Zeile** (2026-11-17, 20:42, von dieser Sitzung von außen
  gemessen, nur GET): `/geomforms1/submit/` und `/geomforms1/en/submit/` bekommen
  `form-action 'self'` ohne Skript (heute noch 404, die Seiten baut erst `SUBMIT=1`),
  `/geomforms1/submit/index.html` die enge Zeile, `GET /api/geomforms1/submit` eine 404 mit
  `no-store`; jede Antwort mit genau einer CSP. Von der Server-Sitzung um 20:39:57 gemessen, nicht
  von hier: `POST /api/…` gibt 502, solange der Dienst nicht läuft, 9 MB geben 413 von Caddy,
  beide mit denselben Kopfzeilen und ohne `Server`-Zeile.
- **Der Deploy-Key ist eingetragen** (2026-11-17, 19:41 UTC): der öffentliche Teil des Schlüssels,
  den die Rolle auf der Maschine erzeugt hat, als einziger Schlüssel am Depot, mit Schreibrecht,
  Fingerabdruck `SHA256:1iSN4ORfXlVNYiGXYUirmAAnZEKrhSQd8PBcjlcXXUA`. Er kam als Text über die
  Server-Sitzung. Sie hat den Fingerabdruck gegen die Ausgabe ihres Laufs gehalten, der die Datei
  auf der Maschine gelesen hat, nicht mit `ssh-keygen` auf der Maschine selbst; er stimmt. Ein Push
  damit hat noch nicht stattgefunden, und erst der beweist es.
- **Der Abgabedienst läuft auf dem Server** (2026-11-17, 22:32, `site/deploy-app.sh`, Stand
  `7b5b3d5`, von dieser Sitzung): Probelauf und echter Lauf zeigten dieselben 17 neuen Dateien und
  keine Löschung; die vier Pakete ließen sich mit Hash installieren, der Dienst ließ sich mit dem
  Python der Umgebung laden, `compete-web` war nach fünf Sekunden aktiv und ohne automatischen
  Neustart. Von außen gemessen: Ein `POST` ohne Formular an `/api/geomforms1/submit` bekommt 400
  mit der Antwortseite des Dienstes, jede Kopfzeile genau einmal (enge CSP, `no-store`), ohne
  `Server`-Zeile; `GET /api/health` ist von außen 404, ein unbekannter Wettbewerb auch. Eine
  Abgabe ist nicht geschickt worden, und das Formular ist nicht online (`SUBMIT` ist aus).
  **Gegengeprüft von der Server-Sitzung** (22:33, eigene Messung): `compete-web` läuft in der
  Sandbox als Benutzer `compete`, 61 MB von 512, lauscht nur auf `127.0.0.1`, pandas und numpy
  laden dort; `/api/health` gibt lokal 204; 700 kB bekommen 413 mit der Seite des Dienstes, 9 MB
  bekommen 413 von Caddy. Zwölf absichtlich abgebrochene Anfragen überstand der Dienst ohne
  Neustart.
- **Der neue Ablauf ist ausgeliefert** (2026-11-18, 01:08, Stand `38fc439`, auf Konrads Wort
  „commit und deploy“): erst `site/deploy-app.sh`, eine Sekunde später `site/deploy.sh`, je mit
  Probelauf davor, der dieselben Zeilen zeigte. Dienst: 17 Dateien, acht geändert, keine
  Löschung, `compete-web` nach fünf Sekunden aktiv und ohne automatischen Neustart. Seite: alle
  20 Dateien per GET bytegleich mit dem Bau, neu `/nutzungsbedingungen/`. Je Adresse eine CSP:
  Skript und `form-action 'self'` auf den zwei Abgabeseiten, die enge Zeile auf
  `/nutzungsbedingungen/` und der Wettbewerbsseite. Das Formular trägt das Häkchen mit der
  Fassung `2026-11-17`. Eine Abgabe ohne Häkchen bekommt vom Dienst 422 mit dem Satz zu den
  Nutzungsbedingungen (vor dem Zählen, gespeichert wird dabei nichts); der alte Dienst kannte
  diese Antwort nicht. Im eingebauten Browser: Die Abgabeseite lädt `validate.js` und `check.js`,
  die Konsole bleibt leer.
  **Gegengeprüft von der Server-Sitzung** (01:11 bis 01:15, eigene Messung von innen):
  `compete-web` aktiv seit 01:08:53 ohne automatischen Neustart, 74 MB von 512; die Wache lief um
  01:10:07 nach dem Neustart und endete erfolgreich; `/api/health` innen 204, außen 404. Im
  Browser dort: Eine Probedatei, per Skript ins Feld gesetzt und nicht abgeschickt, wurde sofort
  geprüft (zwei Fehler wie erwartet), und die Seite holte dafür `sample_submission.csv` per
  `fetch`; `connect-src` trägt also. Das Journal von `compete-web` hat niemand gelesen.
- **Das Auswerten ist einmal gegen das echte Depot gelaufen** (2026-11-18, auf Konrads Wort „Ja,
  auswerten“): Klon von `compete-submissions` nach `~/files/work/compete-submissions`, dann der
  Weg des Knopfs „Holen und auswerten“ (`Desk.evaluate`: holen, den Klon auf Fremdes prüfen,
  bewerten, Tabelle schreiben). Ergebnis: eine Abgabe, Team „Sample“, gültig, Accuracy 0,5000,
  Macro-F1 0,3333; das ist, was die Beispielabgabe (alles `triangle`) bei 2 000 Dreiecken unter
  4 000 Testbildern bekommen muss. Der Bau danach zeigt sie auf Platz 1, deutsch mit Komma,
  englisch mit Punkt, und in `leaderboard.json`. Verworfen wurde nichts, gepusht nichts.
- **Die Korrektur am Hauptbuch ist ausgeliefert** (2026-11-18, 04:09, Stand `bc46e39`, auf
  Konrads Wort „Ja, alles drei“, nach grüner CI und Probelauf): `site/deploy-app.sh` brachte
  `service/store.py`, `service/worker.py` und `service/erasure.py` (20 Dateien, keine Löschung),
  `compete-web` und `compete-mod` nach fünf Sekunden aktiv und ohne automatischen Neustart; die
  Seite hatte nichts zu übertragen, alle 21 Dateien bytegleich. Von außen: die Moderationsseite
  ohne Anmeldung 401, zwei Abgaben ohne Häkchen je 422.
- **Der zweite Teil des Löschens ist ausgeliefert** (2026-11-18, 03:48, Stand `2e4ec0c`, auf
  Konrads Wort „Commit and deploy“, nach den Prüfungen des Hooks hier; gepusht war der Stand
  dabei noch nicht, die CI hat ihn also nicht gesehen): `site/deploy-app.sh` brachte
  `service/erasure.py` und `service/history.py` neu und `service/mod.py` und `service/worker.py`
  geändert (20 Dateien, keine Löschung); der Import aller Module mit dem Python des Servers ging
  durch, `compete-web` und `compete-mod` nach fünf Sekunden aktiv und ohne automatischen
  Neustart. `site/deploy.sh` hatte nichts zu übertragen; alle 21 Dateien per GET bytegleich. Von
  außen ohne Anmeldung: `/geomforms1/mod/` 401, auch mit `?step=erase` und per `POST`; eine
  Abgabe ohne Häkchen 422.
- **Der erste Teil des Löschens ist ausgeliefert** (2026-11-18, 03:42, genau der Stand `bfa30cb`,
  auf Konrads Wort „bfa30cb pushen und Dienst und Seite ausliefern“, nach grüner CI). Weil im
  Arbeitsbaum schon der uncommittete zweite Teil lag, ging der Dienst aus einem eigenen
  Arbeitsbaum auf `bfa30cb` hinaus (18 Dateien, geändert `service/mod.py` und
  `service/worker.py`, keine Löschung); der Bau der Seite war in beiden Bäumen derselbe (`diff`).
  `compete-web` und `compete-mod` neu gestartet, beide nach fünf Sekunden aktiv und ohne
  automatischen Neustart. Seite: das Stylesheet, alle 21 Dateien per GET bytegleich; es trägt
  `color-scheme: light dark` und die schmalen Leisten. `/geomforms1/mod/` gibt ohne Anmeldung
  weiter 401, auch per `POST`; eine Abgabe ohne Häkchen 422.
- **Die Moderationsseite ist ausgeliefert** (2026-11-18, 02:53, Stand `964c033`, auf Konrads
  Wort „push und deploy“, nach grüner CI): `site/deploy-app.sh` brachte `service/mod.py` und die
  neue `site.env` (18 Dateien, keine Löschung), startete `compete-web` und zum ersten Mal
  `compete-mod` neu, beide nach fünf Sekunden aktiv und ohne automatischen Neustart;
  `site/deploy.sh` brachte Stylesheet und Datenschutzseite, alle 21 Dateien per GET bytegleich.
  Von außen ohne Anmeldung: `/geomforms1/mod/`, dieselbe Adresse mit `?id=`, ohne Schrägstrich
  und mit `index.html` geben 401 mit Aufforderung, `no-store` und einer CSP-Zeile; ein `POST`
  dorthin 401; `/geomforms1/en/mod/` 404. Der berichtigte Satz zur Arbeitskopie steht auf der
  Datenschutzseite. Eine Abgabe ohne Häkchen bekommt weiter 422.
- **Der Datensatz ist ausgeliefert** (2026-11-18, 02:44, Stand `d3c13ad`, auf Konrads Wort „Ja,
  ausliefern“): erst `site/deploy-app.sh` (02:44:00 bis 02:44:07), drei Sekunden später
  `site/deploy.sh`, je mit Probelauf davor, der dieselben Zeilen zeigte. Dienst: vier geänderte
  Dateien (`evaluate.py`, die Beispielabgabe, `build.py`, `sitelib.py`), keine Löschung,
  `compete-web` nach fünf Sekunden aktiv und ohne automatischen Neustart. Seite: neun geänderte
  Dateien und neu `geomforms1/data/geomforms1.npz`; alle 21 per GET bytegleich mit dem Bau. Die
  Bilddatei kommt als `application/zip` mit 9 318 500 Bytes, `nosniff` und einer CSP-Zeile. Die
  Prüfseite trägt `data-rows="4000"`, die Beispielabgabe 4 000 Zeilen, der Aufgabentext nennt
  16384 und 4000. `manifest.json`, `ground_truth.csv`, `ground_truth.seed.json` und
  `generator.py` geben von außen 404. Eine Abgabe ohne Häkchen bekommt weiter 422.
  **Gegengeprüft von der Server-Sitzung** (eigene Messung): acht von außen abgebrochene Downloads
  der Bilddatei um 02:45:43 bis 02:45:45, über HTTP/2 und HTTP/1.1; danach hat Konrad als root
  das Journal von Caddy ab 02:42:20 auslesen lassen: 52 Zeilen, keine mit fremder Adresse, keine
  Warnung zu abgebrochenen Antworten, kein Zugriffsprotokoll. Im Fenster lagen auch die 401 der
  Moderationsseite. Der Satz im Datenschutztext zur IP-Adresse hält damit auch für die große
  Datei.
- **Das Formular ist online und zurückgelesen** (2026-11-17, 22:39, von dieser Sitzung, auf
  Konrads Wort): Probelauf und echter Lauf von `site/deploy.sh` zeigten dieselben Zeilen (fünf
  neue Dateien, neun geänderte, keine Löschung). Alle 19 Dateien sind per GET bytegleich mit dem
  Bau. Je Adresse eine CSP: `form-action 'self'` nur auf den zwei Formularseiten, die enge Zeile
  sonst, auch auf `/geomforms1/submit/index.html`. `ground_truth.csv`, `scores.json` und
  `/service/app.py` geben 404. Im Browser (Chromium): Formularseite und Bestenliste mit Zeichen,
  Konsole leer. Abgeschickt hat das Formular live noch niemand.
- **Bei einer Abgabe bleibt keine IP-Adresse im Journal von Caddy** (2026-11-17, Konrad als root,
  gemeldet von der Server-Sitzung): Zwölf abgebrochene Anfragen an diesen Dienst hinterließen
  keine Zeile, weder mit noch ohne Adresse; der Filter selbst ist an derselben Caddy-Instanz an
  `www` gemessen. Daran hängt der datierte Satz im Datenschutztext.
- **Der neue Ablauf ist lokal im Browser angesehen** (2026-11-17, spät, Chromium, `tools/dev.py`,
  von dieser Sitzung): Wettbewerbsseite mit den zwei Optionen, Startseite, Abgabeseite und
  Nutzungsbedingungen bei 800 und 375 px ohne Überbreite. Auf der Abgabeseite prüft das Wählen
  einer Datei sofort: eine kaputte Datei bekam drei Fehler samt dem Hinweis, dass man trotzdem
  abgeben kann, eine gültige „Sieht gültig aus“. Die Dateien kamen per Skript ins Feld.
- **Google Search Console** (2026-11-17, 23:14, von dieser Sitzung im eingebauten Browser, Konto
  von Konrad): Domain-Property `sc-domain:compete.konradvoelkel.com` angelegt. Vorher stand sie
  nicht in der Liste (dort: affilx, assess, code, datascience und `konradvoelkel.com` selbst).
  Bestätigt sofort als „Ownership auto verified“, Methode „Domain name provider“, also über den
  DNS-Eintrag von `konradvoelkel.com`; kein eigener Eintrag, keine Datei, am DNS nichts geändert.
  **Keine Sitemap eingereicht:** Die Seite ist Vorschau und nicht indexierbar (`robots.txt` sperrt
  alles, `X-Robots-Tag: noindex`, `noindex` im Kopf jeder Seite), und eine `sitemap.xml` gibt es
  nicht (404).
- **Die Prüfseite hat Konrad geprüft** (2026-11-17, sein Wort: „Prüfseite ist geprüft“). Das war
  der eine Schritt, den vorher nur Skripte gemacht hatten; mit welchem Browser und Gerät, steht
  hier nicht.
- **Der Bau ist deterministisch**: kein „erzeugt am“, ein Neubau ohne neue Abgabe ergibt denselben
  Baum.
- Angesehen wurde die Seite **nur in Chromium**, lokal über `python3 -m http.server` und
  ausgeliefert.
- **Ausgeliefert und zurückgelesen** (2026-11-17, zweimal): Beim ersten Deploy zeigten Probelauf
  und echter Lauf dieselben 11 neuen Dateien und keine Löschung, alle 11 per GET bytegleich mit
  `dist/`; `/en` leitet um, Unbekanntes, `ground_truth.csv` und `submissions/` geben 404; eine
  200-Antwort trägt `noindex`, die CSP und `no-cache`; die Konsole bleibt unter der CSP leer.
  Beim zweiten (die Prüfseiten, von dieser Sitzung): drei neue Dateien, vier geänderte, keine
  Löschung, alle 14 bytegleich.
- **Die CSP steht live richtig** (2026-11-17, von dieser Sitzung gemessen): weite Zeile mit
  `script-src 'self'` und `connect-src 'self'` auf `/geomforms1/check/` und
  `/geomforms1/en/check/`, enge Zeile auf allen anderen Adressen **einschließlich**
  `/geomforms1/check/index.html`; `/geomforms1/check` ohne Schrägstrich ist eine 308 auf die
  Adresse mit. Auf der laufenden Seite im Browser: beide Sprachen, gültige und kaputte CSV mit
  demselben Wortlaut wie das CLI, Konsole leer, im Netzmitschnitt nur GETs auf die eigene
  Herkunft. Der Link `check/` von der Aufgabenseite löst auf die Adresse mit Schrägstrich auf.
- **Unabhängig gegengeprüft von der Server-Sitzung** (2026-11-17, 17:14, eigene Zahlen): alle 14
  Dateien bytegleich, die zwei Prüf-Adressen mit der weiten Zeile und die zwölf anderen mit der
  engen, je genau eine CSP, die Umleitungen 308 mit enger Zeile, auf dem Server 14 Dateien als
  `admin` mit `0644`. Dazu die Gegenrichtung, die hier nur als Kopfzeile gemessen war: Unter
  `/geomforms1/check/index.html` **blockt der Browser beide Skripte** mit zwei CSP-Fehlern, und
  `window.CompeteValidator` ist dort `undefined`. Die enge Zeile wirkt also, sie steht nicht nur da.
- **Die Kontaktadresse nimmt Post an** (2026-11-17): Eine Testmail von außen an
  `mail@compete.konradvoelkel.com` ist angekommen, gemeldet von Konrad. Bei Fastmail stehen dafür
  die Routing-Option der Domain und die Sammeladresse `*@konradvoelkel.com`.

## Was nicht geprüft ist

- **Der Auswerter für den Server** (§24) ist nur hier gelaufen, in Tests und im Probierstand:
  nicht als Einheit, nicht mit den Rechten der Rolle, nicht hinter Caddy. **Polars** ist auf dem
  Server nicht erprobt; die CPU reicht nach der Messung der Server-Sitzung (x86-64-v3 mit
  AVX-512), `ProcSubset=pid` steht aus. Gegen 40 000 verstümmelte CSV-Dateien stürzte der
  neue Leser nicht ab; bewiesen ist damit nichts.
- **Die Nutzungsbedingungen sind nicht juristisch geprüft** und von Konrad nicht gelesen. Sie
  folgen dem Muster von hAInrich2; ob CC0 für Code von Studierenden trägt und ob die Klauseln
  halten, hat niemand beurteilt, der es könnte.
- **Über den Dateidialog hat im Netz noch niemand eine Datei gewählt**, und eine Abgabe mit
  Häkchen ist nicht geschickt worden. Die Prüfung beim Wählen selbst lief dort, mit einer per
  Skript ins Feld gesetzten Datei (siehe „Was geprüft ist“).
- **Die Bestenliste im Netz ist leer, obwohl eine Abgabe bewertet ist.** Zwei kamen über das
  Formular an (2026-11-18, 01:15 mit 200 Zeilen, 04:16 mit 4 000 Zeilen und 54 899 Bytes); der
  Worker lief und pushte jedes Mal. Die von 04:16 ist bewertet (siehe „Was geprüft ist“), die
  Punktetabelle nicht committet, die Seite damit nicht ausgeliefert.
- **Das Löschen aus der Geschichte hat am echten Depot getragen, und GitHub hält den Commit noch
  vor.** Konrad hat die Abgabe von 01:15 gelöscht und danach „ok, getestet“ gesagt; auf welchem
  Weg (Seite im Netz oder sein Rechner), hat er nicht gesagt. Von dieser Sitzung über die
  GitHub-API nachgesehen: Der Zweig `submissions` besteht aus „Abgabe-Depot angelegt“ (derselbe
  Commit wie vorher) und der Abgabe von 04:16; die von 01:15 kommt in seiner Geschichte nicht
  mehr vor. **Ihr alter Commit `3bbc5ea` ist über seine Kennung weiter abrufbar**, wie GitHubs
  Anleitung es beschreibt. Nicht nachgesehen: der Klon des Workers und das Hauptbuch auf dem
  Server.
- **`/api/health` ist noch nicht in der Wache.** Gebaut, nicht ausgespielt.
- **Dass ein gescheiterter Push oder ein `.refused`-Eintrag jemanden erreicht**, hängt an der
  Wache des Servers. Sie kennt die vier Einheiten von compete seit 22:09; ausgelöst hat sie für
  compete noch nie, und `GET /api/health` prüft sie erst nach dem ersten `deploy-app.sh`.
- **Die Absätze im Datenschutztext zur Abgabe sind im Netz und von Konrad nicht gelesen.** Dass der Zustand in keiner
  Sicherung liegt, sagt die Server-Sitzung aus ihrer Konfiguration; nachgemessen hat es niemand.
  Ob GitHub hier Auftragsverarbeiter ist, ist nicht geklärt; der Text behauptet es nicht.
- **Die zweite Hälfte des Abgabewegs lief nie außerhalb dieses Rechners.** Der Web-Prozess
  antwortet hinter Caddy, aber der Worker hat nie über SSH nach GitHub gepusht (in allen Tests ist das Abgabe-Depot ein nacktes
  Depot auf der Platte), `tools/moderate.py` hat nie ein echtes Depot gesehen, und sein Aufruf als
  Kommando samt `git pull` ist nicht von einem Test gedeckt, nur die Funktion dahinter.
- **Das Abgabeformular hat niemand über den Dateidialog bedient**, und kein Firefox und kein
  Safari hat es abgeschickt. Den Formular-Leser (`service/multipart.py`) haben Chromium und `curl`
  beschrieben, sonst nur der Schreiber der Tests.
- **Die Regeln des Abgabetexts hat niemand gegengelesen**, auch nicht die sieben Festlegungen der
  Sitzung in `DEVELOPMENT_PLAN.md` §19.3.

- **Den echten Datensatz hat außer einer Sitzung niemand angesehen**, und kein Mensch hat
  Testbilder gegen ihre Labels gehalten. Seit dem 2026-11-18
  liegen in `geomforms1/data/` 16 384 Trainings- und 4 000 Testbilder aus
  `geomforms1/generator.py` (3 bis 8 Kreise, verringerter Kontrast, `DEVELOPMENT_PLAN.md` §21),
  gezogen mit `tools/make_data.py`, zweimal und verglichen, danach mit `--verify` aus Manifest
  und Seed neu gezogen: dieselben Bytes. Geprüft ist die Form (Schlüssel, Größen, je Klasse die
  Hälfte, IDs 0 bis 3999) und dass Bau, Prüfer und Beispielabgabe dazu passen. **Einmal den Weg
  eines Teilnehmers gegangen** (torch aus der Umgebung des Skripts, nichts verließ den Rechner):
  das CNN aus §21.3 nur auf `x_train` trainiert (2500 Schritte, auf den Trainingsbildern 0,999),
  `x_test` vorhergesagt, als CSV geschrieben; `tools/validate.js` nennt sie gültig, der Evaluator
  gibt gegen die echten Labels Accuracy 0,9193 (323 von 4 000 falsch). Das ist die Zahl, die die
  Messung der Verteilung vorhergesagt hat (0,916), also passen Bilder und Labels zusammen. Ein
  Lauf, eine Architektur.
- **Die verborgenen Labels und ihr Seed gibt es genau einmal**, auf diesem Rechner, gitignored
  und in keiner Sicherung, von der diese Sitzung weiß. Die Platzhalter-Labels von davor liegen
  unter `geomforms1/data/retired/`.
- **Die Seite mit den Daten hat im Netz noch kein Browser gezeigt.** Gesehen ist sie lokal, im
  eingebauten Browser bei Pane-Breite und bei 375 px (Datenbox mit zwei Links, Abschnitt „Die
  Bilder“, kein seitliches Rollen); die ausgelieferten Seiten sind bytegleich mit diesem Bau.
  Über den Link heruntergeladen und mit `np.load` geöffnet hat die Datei im Netz niemand; `curl`
  bekam dieselben Bytes wie im Depot.
- **Dass der Dienst auf dem Server gegen 4 000 IDs prüft, sagt das Protokoll der Auslieferung**
  (die neue Beispielabgabe wurde übertragen, der Dienst neu gestartet) und der Test, der ihn aus
  denselben 17 Dateien startet. Eine Abgabe mit Häkchen hat es nicht gezeigt.
- **Wie schwer die Verteilung ist, hat ein Lauf je Fassung gemessen** (§21.3), mit einer
  Architektur. Wie weit ein besseres Netz kommt, weiß niemand.
- **Die Rechtstexte hat niemand außer einer Sitzung gelesen.** `texte/impressum.html` und
  `texte/datenschutz.html` sind Entwürfe nach dem Muster `assess`; `RECHTSTEXTE_FREIGEGEBEN` ist
  nicht gesetzt, also baut nur die Vorschau.
- **Die deutschen Oberflächentexte hat niemand gegengelesen** (`STRINGS` in `tools/sitelib.py`,
  `TEXT` in `geomforms1/evaluate.py`).
- **Firefox, Safari und ein echtes Telefon** haben die Seite nicht gesehen.
- **Der Stand der Cloud-Sitzung ist nicht eins zu eins nachgestellt**: deren acht Testabgaben
  liegen hier nicht vor, die Tests hier sind neu geschrieben.
- **`hreflang` und Canonical** prüft der Bau gegen die gebauten Seiten, aber kein Crawler hat die
  Seite je gesehen.

## Was es nicht gibt

- **Vom Abgabeweg nicht gebaut** (§19.4): der Rückweg vom Verwerfen zum Zähler des Dienstes,
  der statische Prüfer, Variante B und das Grandfathering.
- **Das Löschen ist nur an temporären Depots gelaufen** (§23): fünfzehn Tests, eine Gegenprobe
  mit dem alten Worker, und im eingebauten Browser am Probierstand Konrads Seite (Liste mit
  Mülleimern, Bestätigung, Löschen einer Test-Abgabe, die Seite „alles von diesem Team“, hell und
  dunkel). **Den Mülleimer im Netz hat kein Browser gesehen**; der Probierstand spielt Konrads
  Seite, die im Netz kennen nur die Tests. Den Push mit Zwang gegen GitHub hat niemand
  ausgeführt. Ob `compete-worker` auf dem Server ins Hauptbuch schreiben darf, ob Caddy `Host`
  und `Sec-Fetch-Site` unverändert durchreicht und ob der Auslöser auf einen Auftrag greift,
  hängt an der Rolle, die es dafür noch nicht gibt (§23.7). Auf dem Server liegt seit 03:48 der
  ganze Stand (`2e4ec0c`); der Worker ist dort seitdem nicht gelaufen, weil nichts in der
  Schlange lag, und `compete-mod` läuft ohne `--requests`, also ohne Mülleimer.
- **Ob das Hauptbuch auf dem Server jetzt für beide schreibbar ist, hat von hier niemand gesehen.**
  Die Korrektur aus §23.10 liegt seit 04:09 dort (`bc46e39`); `compete-web` setzt `state.sqlite`
  bei seinem Start auf `0660`, und er ist danach gestartet und aktiv geblieben. Den Modus der
  Datei, einen Lauf des Workers und eine Abgabe danach kann nur die Server-Sitzung von innen
  messen.
- **Die Moderationsseite hat hinter der Anmeldung noch niemand gesehen.** Seit dem 2026-11-18,
  02:53 ist sie ausgeliefert (siehe „Was geprüft ist“), und `compete-mod` läuft. Von außen ist
  nur das Tor gemessen: 401 mit Aufforderung zur Anmeldung. Was Caddy einem Angemeldeten
  durchreicht, ob der Dienst den Klon des Workers lesen darf und wie die Seite dort aussieht,
  weiß niemand; diese Sitzung kennt das Passwort nicht und meldet sich nirgends an. Lokal ist
  die Seite geprüft: 18 Tests, 18 Gegenproben, Chromium am Probierstand.
- **Keinen Schutz gegen Force-Push.** Das Depot `konradvoelkel/compete-submissions` gibt es seit
  dem 2026-11-17, privat und leer; Rulesets lehnt GitHub auf einem privaten Depot ohne Pro ab
  (§19.9).
- **Keine Punktetabelle.** `geomforms1/data/scores.json` entsteht mit der ersten echten Auswertung.
- **Keine Bilder, kein echter Datensatz**, also auch keinen Weg, wie Teilnehmende an die Testbilder
  kommen, und **keine Trainingsdaten**: Die Wettbewerbsseite hat den Platz dafür und sagt, dass es
  sie hier noch nicht gibt.
- **Keine Open-Graph-Karte, kein Favicon, keine `security.txt`, keine `sitemap.xml`**, keine
  eigene 404-Seite, keine englische Fassung der Rechtstexte, kein `SECURITY.md`, kein
  Versionsschema mit Tags und keinen Smoke-Test im Browser (Audit-Matrix des Playbooks, §4, Spalte
  compete seit dem 2026-11-17).
