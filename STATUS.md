# Status

Stand 2026-11-17: Die Seite ist als Vorschau live, der Abgabeweg ist lokal gebaut und nicht im
Betrieb. Was es gibt, was davon geprüft ist und was nicht. Offene Aufgaben stehen in `TODO.md`, Entscheidungen samt Begründung in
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
| Platzhalterdaten | `tools/placeholder_data.py` | 1,4 kB |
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
| Zahlen aller Regeln | `tools/rules.py` | Seite und Dienst lesen dort |
| Lokaler Probierstand | `tools/dev.py` | unter `.dev/` |
| Was vom Dienst auf den Server geht | `tools/app_files.py`, `service/requirements.txt` | 17 Dateien, vier Pakete mit Hash |
| Auslieferung des Dienstes | `site/deploy-app.sh` | rsync, `uv pip sync`, Neustart |
| Datenschutz zur Abgabe | `texte/datenschutz-abgabe-an.html`, `-aus.html` | am Schalter `SUBMIT` |

Gebaut werden siebzehn Dateien, mit `SUBMIT=1` neunzehn (`EXPECTED_FILES` in
`tests/test_build.py`): Stylesheet, Prüfer, Browser-Schale, drei Bilder des Zeichens (`favicon.ico`,
`favicon.svg`, `apple-touch-icon.png`), Startseite, `geomforms1` und die Prüfseite je deutsch und
englisch, `leaderboard.json`, die öffentliche Beispielabgabe, Impressum, Datenschutz, `robots.txt`;
mit dem Schalter dazu die Abgabeseite deutsch und englisch.

**Ausgeliefert ist der Stand vom Nachmittag des 2026-11-17, vierzehn Dateien.** Der heutige Bau
weicht davon ab (Zeichen und Favicon, der Satz zur Abgabe, das Stylesheet) und ist nicht
ausgeliefert.

## Was geprüft ist

- **294 Tests grün** (`uv run pytest`, 23 s, keiner übersprungen, Node, `curl` und `uv` vorhanden). Die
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

- **`site/deploy-app.sh` ist nie gegen den Server gelaufen**, auch nicht als Probelauf: Das Ziel
  `/srv/compete/app` gibt es erst mit der erweiterten Rolle. Geprüft sind die Liste der Dateien,
  dass der Dienst aus genau ihnen ohne scikit-learn startet, die Syntax und die Ablehnung von
  `DRY_RUN=0`. Ungeprüft: `uv` auf dem Server, die Installation dort, der Neustart.
- **Die Rolle ist ausgespielt, der Dienst läuft noch nicht** (2026-11-17, 20:38, Konrads Wort in
  der Server-Sitzung). `compete-web` ist eingerichtet und inaktiv, bis `site/deploy-app.sh`
  geliefert hat. Unerprobt nach Angabe der Server-Sitzung: ob `compete-web` mit pandas in der
  Sandbox startet, und der erste Push mit dem Schlüssel aus `LoadCredential`.
- **Caddy schreibt bei einer abgebrochenen Antwort die Adresse des Absenders ins Journal**
  (2026-11-17, Konrad als root mit `bin/caddy-journal-adressen`, gemeldet von der Server-Sitzung;
  von hier nicht gemessen): 50 Zeilen seit 20:39:30, sechs mit einer Adresse, keine von compete.
  Fünf stammen vom Proxy-Modul für `www.konradvoelkel.com` („aborting with incomplete response“),
  eine von einem Scanner an der nackten IP. Die Fehler-Route der Rolle wirkt: Die zwei 502 und die
  413 hinterließen nichts, die sechs GET dieser Sitzung auch nicht. Für compete heißt das: Sobald
  der Dienst läuft, kann eine abgebrochene Antwort eine solche Zeile erzeugen. Der Entwurf des
  Datenschutztexts sagt das jetzt; an compete selbst ist es nicht gemessen, weil der Dienst noch
  nicht läuft. **Konrad hat entschieden, mit der Auslieferung auf den Filter im Server-Repo (B38)
  zu warten.** Der Filter ist in einer VM gemessen (vier Journalzeilen mit Adresse ohne ihn, keine
  mit; `X-Forwarded-For` kommt hinter Caddy nicht an) und läuft auf der Maschine seit dem
  2026-11-17, 22:09. **Auf der Maschine gemessen ist er noch nicht**: Die Proben sind ausgelöst,
  gelesen hat sie niemand. Alles nach Angabe der Server-Sitzung.
- **Dass ein gescheiterter Push oder ein `.refused`-Eintrag jemanden erreicht**, hängt an der
  Wache des Servers. Sie kennt die vier Einheiten von compete seit 22:09; ausgelöst hat sie für
  compete noch nie, und `GET /api/health` prüft sie erst nach dem ersten `deploy-app.sh`.
- **Die neuen Absätze im Datenschutztext hat niemand gelesen.** Dass der Zustand in keiner
  Sicherung liegt, sagt die Server-Sitzung aus ihrer Konfiguration; nachgemessen hat es niemand.
  Ob GitHub hier Auftragsverarbeiter ist, ist nicht geklärt; der Text behauptet es nicht.
- **Der Abgabeweg lief nie außerhalb dieses Rechners.** Der Web-Prozess stand nie hinter Caddy,
  der Worker hat nie über SSH nach GitHub gepusht (in allen Tests ist das Abgabe-Depot ein nacktes
  Depot auf der Platte), `tools/moderate.py` hat nie ein echtes Depot gesehen, und sein Aufruf als
  Kommando samt `git pull` ist nicht von einem Test gedeckt, nur die Funktion dahinter.
- **Das Abgabeformular hat niemand über den Dateidialog bedient**, und kein Firefox und kein
  Safari hat es abgeschickt. Den Formular-Leser (`service/multipart.py`) haben Chromium und `curl`
  beschrieben, sonst nur der Schreiber der Tests.
- **Die Regeln des Abgabetexts hat niemand gegengelesen**, auch nicht die sieben Festlegungen der
  Sitzung in `DEVELOPMENT_PLAN.md` §19.3.

- **Die Kennzahlen auf der Seite sind bedeutungslos.** `geomforms1/data/ground_truth.csv` ist
  Zufall aus `tools/placeholder_data.py` (200 IDs 0–199, Seed 20261117, geschrieben am 2026-11-17).
  Es gibt keine Bilder im Repo und keinen echten Testsatz. Der Sampler für den echten Satz liegt
  **in einem anderen Depot**: `devnotes/formen.py` im EiDL-Skript
  (`/home/konrad/Sciebo/hhu/eidl-26/eidl-skript`), reines NumPy, 32×32, Klassen 50:50,
  `DREIECK, QUADRAT = 0, 1`. Hier ist er nicht eingebunden und soll es nach §16.4 auch nicht
  werden; nachgesehen am 2026-11-17, nicht ausprobiert.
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

- **Keinen Einreichdienst im Betrieb.** Gebaut ist er lokal (§19), auf dem Server läuft nichts
  davon, und `SUBMIT` in `site/site.env` ist aus: Die Seite sagt, die Abgabe sei noch nicht
  freigeschaltet. Es fehlen (§19.5) das Abgabe-Depot samt Schlüssel, die Einheiten und der dritte
  CSP-Matcher in der Rolle, ein Skript, das den Dienst ausliefert, und die neuen Absätze im
  Datenschutztext. Nicht gebaut sind (§19.4) der Rückweg vom Verwerfen zum Zähler des Dienstes,
  die Moderation als Oberfläche, der statische Prüfer, Variante B und das Grandfathering.
- **Keinen Prozess auf dem Server.** Die Rolle `compete` ist seit dem 2026-11-17 ausgespielt
  (Server-Repo, `TODO.md` B34) und liefert nur Dateien: Docroot `/srv/compete/www`, kein `log`-Block,
  `X-Robots-Tag noindex`, alles `no-cache`. Seit 16:59 trägt sie zwei CSP-Matcher (B35): die weite
  Zeile mit `script-src 'self'` nur für `/<slug>/check/` und `/<slug>/<lang>/check/`, die enge ohne
  Skript überall sonst — von der Server-Sitzung an 25 Adressen gemessen, von dieser Sitzung nicht
  selbst nachgemessen. Die Rolle kennt keinen Dienstnutzer, keinen Moderationspfad und keinen
  Container; `basic_auth` kommt im ganzen Server-Repo nicht vor.
- **Keinen Schutz gegen Force-Push.** Das Depot `konradvoelkel/compete-submissions` gibt es seit
  dem 2026-11-17, privat und leer; Rulesets lehnt GitHub auf einem privaten Depot ohne Pro ab
  (§19.9).
- **Keine Punktetabelle.** `geomforms1/data/scores.json` entsteht mit der ersten echten Auswertung.
- **Keine Bilder, kein echter Datensatz**, also auch keinen Weg, wie Teilnehmende an die Testbilder
  kommen.
- **Keine Open-Graph-Karte, kein Favicon, keine `security.txt`, keine `sitemap.xml`**, keine
  eigene 404-Seite, keine englische Fassung der Rechtstexte, kein `SECURITY.md`, kein
  Versionsschema mit Tags und keinen Smoke-Test im Browser (Audit-Matrix des Playbooks, §4, Spalte
  compete seit dem 2026-11-17).
