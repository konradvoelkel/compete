# Changelog

Größere Änderungen, datiert. Offenes steht in `TODO.md`.

## 2026-12-21: Das Repo ist öffentlich

`konradvoelkel/compete` hat Konrad auf öffentlich gestellt; `compete-submissions` bleibt privat.
Davor: README und STATUS.md auf den heutigen Stand, der alte Branch gelöscht, ein Lauf von
gitleaks 8.30.1 über die Geschichte aller Branches ohne Fund.

Auf GitHub eingeschaltet: Secret Scanning mit Push-Schutz, Dependabot (Warnungen und
Sicherheits-Updates) und CodeQL (Default-Setup, ohne Workflow-Datei). Jede Seite verlinkt in der
Fußzeile das Repo („Quellcode“); im Netz seit dem 2026-12-21, 19:05.

`DEVELOPMENT_PLAN.md` ist aus dem Repo genommen und liegt nur noch lokal (gitignored); ältere
Commits enthalten es weiter.

## 2026-12-03: ty neben mypy

Dein Wunsch, nach dem ersten Vollrelease (ty 1.1.0). Eingerichtet in `pyproject.toml`
(`[tool.ty]`: derselbe Umfang wie mypy, `tools/` als Suchpfad, `torch` nur in Pyodide), in CI und
im Hook, `tests/test_hook.py` hält beide gegeneinander. Von 25 Meldungen waren echt und behoben:
die Signaturen von `process_request`, `process_request_thread` und `handle_error` im Server
(`service/web.py`, `service/mod.py`), `Iterator` statt `Generator` an zwei `@contextmanager`
(`service/score.py`) und ein ungeprüfter Typ in `service/draw.py`; der Rest sind Fehlalarme, jeder
mit `# ty: ignore[…]` und Grund an der Zeile.

## 2026-12-03: Startseite mit Kursnamen im Titel

Titel „Wettbewerbe zur Vorlesung Einführung in Deep Learning“ (englisch „Competitions for the
course Introduction to Deep Learning“) und ein Satz, was compete ist und für wen (§54, Befund
aus der SEO-Durchsicht). Im Netz seit 19:12 (beide Auslieferungen).

## 2026-11-27: „Entwickeln“ sagt, ob train oder predict läuft

Dein Wunsch (`DEVELOPMENT_PLAN.md` §53). Im Netz seit 18:16.

- Während `train()` steht „Dein Code läuft: erst train …“, ab `predict()` „Dein Code läuft: erst
  train, dann predict …“.
- Nachgeschärft, im Netz seit dem 28.11., 01:30: Bis `train()` wirklich beginnt, steht weiter
  „Pyodide und torch werden geladen“, und erst dann beginnt die Uhr.

## 2026-11-27: Browser-Tests, die unter Last kippten

Dein „Erst Tests stabilisieren“ (`DEVELOPMENT_PLAN.md` §52). Prüfungen warten jetzt so lange wie
Aktionen, 30 statt 5 und 10 Sekunden; ein bestandener Test wird dadurch nicht langsamer.

## 2026-11-27: Feinschliff nach der Durchsicht der Seite

Deine Bitte um eine gründliche Durchsicht, dann „Ja, beheben“ und „Ja, alles“
(`DEVELOPMENT_PLAN.md` §51). Im Netz seit 16:13.

- **Die Knöpfe auf dem Handy** sind 44 statt 60 Pixel hoch, das Wort steht in der Mitte.
- **Über dem leeren Editor** steht „Mit dem Beispiel anfangen“.
- **Texte:** „Über“ nennt einen Seed statt zwei; „Ausgewertet wird kurz nach dem Eingang“ statt
  „in Durchläufen“; der Pfad überall groß; „Dein Code“ statt „Inferenzcode“; „nur 0 oder 1“ bei
  zwei Klassen; die Beispielzeilen einer Regression ohne negative Werte.

## 2026-11-27: Höchstens fünf Abgaben je Team, auf dem Server

Dein „Ja, bauen“ und „Ja, alles“ (`DEVELOPMENT_PLAN.md` §50). Im Netz seit 14:11 (der Code seit
13:24, eingeschaltet von der Server-Sitzung).

- **Nach jeder Auswertung** schreibt der Auswerter auf, was die Regel verwirft: je Team bleiben
  die vier besten und die neuste. Der Worker nimmt es beim nächsten Lauf aus dem aktuellen Stand
  des Depots, in einem Commit je Wettbewerb; in der Geschichte bleibt es.
- **Der Zähler des Dienstes vergisst, was verworfen ist**, und die Grenze von 1000 Abgaben je
  Wettbewerb füllt sich nicht mehr mit Verworfenem.
- **Die neuste Abgabe eines Teams verwirft der Worker nie**, was immer eine Liste sagt.

## 2026-11-27: Andere Browser, Pyodide in der CI, der statische Prüfer, ein Smoke-Test

Dein „Ja, testen“ und „mach auch: …“ (`DEVELOPMENT_PLAN.md` §49).

- **Firefox und WebKit:** Die Browser-Tests laufen auf Wunsch in allen drei Engines
  (`COMPETE_BROWSERS`), und alle zehn Abläufe gehen in Firefox und WebKit durch, „Entwickeln“ mit
  Pyodide eingeschlossen.
- **Pyodide in der CI:** `tools/fetch_pyodide.py` holt die Distribution nach ihren Hashes; CI und
  Hook rufen es vor den Tests, also laufen die 25 Tests mit Pyodide jetzt auch in der CI.
- **Der statische Prüfer** (`service/static_check.py`): Auf der Seite einer Abgabe steht über
  jeder Python-Datei, wo man hinsehen sollte, mit Zeile und Grund (Importe für Prozesse, Dateien
  und Netz, `eval` und Verwandte, Innereien des Interpreters, Schreiben außerhalb des
  Arbeitsverzeichnisses, Spuren von Verschleierung, eine fremde Kodierung). Nur Lesen, nichts wird
  ausgeführt, und nie eine Freigabe. Im Netz seit 11:24.
- **Ein Smoke-Test gegen die laufende Seite** (`tools/smoke.py`): jede Seite im Browser, die
  Kopfzeilen gegen den Spiegel des Probierstands, keine fremde Anfrage, keine Meldung auf der
  Konsole, Prüfseite, Bilder und ein Modell in Pyodide je Wettbewerb.
- **`Cross-Origin-Resource-Policy: same-origin`** auf allen Antworten, seit 11:03 im Netz (aus der
  Server-Sitzung, auf dein Wort dort).

## 2026-11-26: Die Sitemap

Dein Auftrag für die SEO-Runde (`DEVELOPMENT_PLAN.md` §48.1). Im Netz seit 20:18.

- **`/sitemap.xml`** nennt jede öffentliche Seite mit ihren Sprachfassungen (hreflang). Sie
  entsteht aus den fertigen Seiten, und auf dem Server schreibt sie der Auswerter nach jedem
  Lauf neu, also mit jedem Wettbewerb, den du auf der Moderationsseite umlegst, und ohne die
  verdeckten.
- **`robots.txt`** nennt die Sitemap.

## 2026-11-26: Der Worker versucht fetch und push dreimal

Aus der Server-Sitzung, dein „Ja, bauen und ausliefern“ (`DEVELOPMENT_PLAN.md` §19.12). Im Netz seit 19:51.

- **Scheitert `git fetch` oder `git push`**, wartet der Worker 15 und dann 45 Sekunden und
  versucht es noch einmal. Die fünf Fehlalarme seit dem 24.11. (immer zur vollen oder halben
  Stunde) wären so durchgegangen; ein Fehler, der bleibt, endet weiter mit Status 1.
- **Im Journal steht jetzt, was git sagt**, gekürzt und ohne Pfade von Abgaben.

## 2026-11-26: Die öffentliche Fassung

Dein „Mach das“ (`DEVELOPMENT_PLAN.md` §48). Im Netz seit 19:39 (Seite 19:38).

- **Keine Vorschau mehr:** `STAGING=0`, `robots.txt` erlaubt alles, kein Banner, kein `noindex` im
  Kopf der Seiten, und seit 20:00 auch keine Kopfzeile `X-Robots-Tag: noindex` mehr aus der Rolle.
- **Die Rechtstexte sind von dir freigegeben**, so wie sie waren.
- **Die Lizenztexte** von Pyodide, CPython, numpy, sympy, mpmath, typing-extensions und PyTorch
  stehen vollständig in `/pyodide/LICENSES.txt`, und „Über“ verlinkt sie.

## 2026-11-24: Die Moderation mit Knöpfen, Dialogen, Hinweisen, und sie wartet selbst

Deine Wünsche vom selben Tag (`DEVELOPMENT_PLAN.md` §45.1 bis §45.3). Im Netz seit 14:45
(Stylesheet 14:44).

- **Jede Zeile von `/mod/`** hat ein Schloss (offen: auf der Website, zu: nicht), einen Pfeil
  zum Zurücksetzen und einen Mülleimer zum Löschen, wo es das gibt.
- **Jeder Knopf öffnet einen Dialog** mit der Erklärung, dem Häkchen und dem Knopf, die vorher
  unter der Tabelle standen; die Seite wächst nicht mehr um drei Formulare je Wettbewerb. Ohne
  Skript (`commandfor`), die Formulare sind dieselben.
- **Ein Wettbewerb, den die Website nicht zeigt, sagt es oben auf seiner Moderationsseite**, in
  einem Kasten mit dem Weg zum Schloss (§45.2), und der Pfad dort verlinkt seine Seite nicht mehr,
  die es dann nicht gibt.
- **Solange der Server an einem Auftrag arbeitet**, sagt die Seite oben, woran, und lädt sich
  alle 5 Sekunden selbst neu, ohne Skript; danach bleibt sie stehen (§45.3). Die Seite zum
  Bearbeiten nicht, damit getippter Code nicht verloren geht. Pfade in den Antworten sind Links.

## 2026-11-23: Das Ziehen nach der Probe der Rolle (Stufe 5 von §47)

Was die Server-Sitzung in der VM fand (`DEVELOPMENT_PLAN.md` §47.12). Im Netz seit 23:35 (Seite
23:36), mit allen Stufen von §47; den Generator hat die Rolle um 23:46 eingeschaltet.

- **Während ein Generator läuft, ist die Sperre des Auswerters frei.** Vorher hielt das Ziehen
  sie die ganze Zeit, und eine Abgabe in diesen bis zu zwanzig Minuten ließ den Auswerter nach
  zwei Minuten aufgeben.
- **Ein abgewiesener Auftrag ist kein Fehler des Ziehens**: Ein Generator, der scheitert, oder ein
  Seed, den ein Durchlauf schon hatte, steht auf der Moderationsseite, und das Ziehen endet mit 0.
  Die Wache des Servers meldet sich nur noch, wenn das Ziehen selbst scheitert.
- **Ohne `--generator` läuft kein Generator** (fail closed); der Probierstand und die Tests sagen
  es mit `--generator-subprocess` ausdrücklich.

## 2026-11-23: geomforms1 ist eine Challenge (Stufe 4 von §47)

Dein „Ja, weiter“ (`DEVELOPMENT_PLAN.md` §47.11). Im Netz seit 23:35.

- **geomforms1 wird aus einem Eintrag gemacht** wie jede Challenge: die Vorlage „geomforms1“
  (sein Generator wörtlich, dazu `generate(seed)`), seine Texte, sein mitgebrachter Durchlauf 1.
  Auf dem Server legt das Ziehen ihn beim ersten Lauf ins Register; danach bearbeitest du ihn auf
  der Moderationsseite wie die anderen, und er hat einen Schalter. Gelöscht wird er nie.
- **Seine Durchläufe bleiben**, wie sie sind; der nächste wird mit einem Seed aus dem neuen
  Generator gezogen. Aufgabe und Datenformat auf seinen Seiten entstehen jetzt aus dem Typ, mit
  leicht anderem Wortlaut.
- **Ein Generator, der das Abgabeformat ändert** (Zahl der Testfälle, Typ der Labels), geht nur
  nach einem Reset: Sonst würden alle früheren Abgaben ungültig.

## 2026-11-23: Challenges aus Generator, Beispiel und Texten (Stufen 2 und 3 von §47)

Dein „Push und continue“ (`DEVELOPMENT_PLAN.md` §47.10). Im Netz seit 23:35.

- **Eine Challenge ist ein Eintrag** aus Generator (Python mit numpy, `generate(seed)`),
  Beispielmodell, Texten und Klassennamen; Kürzel, Typ und Zahl stehen ab dem Anlegen fest.
  Vertrag, Bewertung, Aufgabe, Datenformat und alle Seiten entstehen daraus.
- **Anlegen und Bearbeiten im selben Formular** auf der Moderationsseite: „Neu anlegen“ füllt
  es aus einer Vorlage (Formen, Fläche, die kleinste gültige), „Bearbeiten“ auf der Seite einer
  Challenge. Was nicht passt, steht über dem Formular, und was du getippt hast, bleibt.
- **Der Generator läuft in einem Prozess für sich**, nie dort, wo Labels oder Seeds liegen. Beim
  Speichern läuft er mit Seed 0; scheitert er, sagt die Seite, was er gesagt hat.
- **Ein neuer Generator beendet den laufenden Durchlauf**, nur mit dem Häkchen dafür. Jeder
  Durchlauf hat einen Seed und behält den Code, aus dem er gezogen ist.
- Die Arten von §43.7 (`tools/kinds.py`, `tools/shapes.py`) sind gestrichen; ihre Generatoren
  sind die Vorlagen.

## 2026-11-23: Drei Arten von Aufgaben im Vertrag (Stufe 1 von §47)

Dein „Ja, anfangen“ (`DEVELOPMENT_PLAN.md` §47.9). Im Netz seit 23:35.

- **Abgabedateien für alle drei Fälle:** eine Klasse je Testfall wie bisher, k Spalten aus 0 und 1,
  wenn jede Klasse für sich da sein kann, und eine Regression mit einem oder mehreren Werten,
  endlich im Typ der Labels (float16, float32 oder float64). Validator und Dienst sagen dasselbe.
- **Gewertet wird** eine solche Klassifikation nach Hamming-Accuracy, dann Macro-F1; eine
  Regression nach **MSE** statt RMSE, dann MAE.
- **Was ein Modell bekommt**, folgt dem Typ; Daten, die keine Bilder aus Bytes sind, kommen
  unverändert, nicht durch 255 geteilt.
- Für geomforms1 ändert sich nichts: dieselbe Datei, dieselben Zahlen, dieselbe gezeigte Hälfte.

## 2026-11-23: Ein Lauf ohne Zeitgrenze

Deine Antwort „Ja, umbauen“ (`DEVELOPMENT_PLAN.md` §46). Im Netz seit 17:27 (Seite 17:26).

- **Auf „Entwickeln“ hat ein Lauf keine Grenze mehr**; die 300 Sekunden sind gestrichen. Er
  endet, wenn das Modell fertig ist, oder mit dem neuen Knopf „Abbrechen“.
- **Eine Uhr** zeigt, wie lange das Modell schon läuft, und solange es läuft, fragt der Browser,
  bevor man die Seite verlässt.
- **Die Seite „Über“** sagt jetzt, warum die Grafikkarte nicht hilft: Das PyTorch im Browser kann
  über WebGPU nur vorhersagen, nicht lernen.

## 2026-11-23: Die Moderation in zwei Adressen

Dein Wunsch nach `/mod/` (`DEVELOPMENT_PLAN.md` §45). Im Netz seit 16:59, die Rolle dafür seit
16:52.

- **`/mod/`** ist die Übersicht über alle Wettbewerbe: anlegen, auf die Website stellen oder
  herunternehmen, zurücksetzen, löschen.
- **`/<slug>/mod/`** hat nur noch, was diesen einen Wettbewerb betrifft: Abgaben, Mülleimer,
  Durchläufe, Vorschaublätter.
- **Löschen** legt einen Wettbewerb aus der Moderation beiseite, wenn er nicht auf der Website
  steht; gelöscht wird nichts, und sein Kürzel bleibt vergeben.
- Die Auslieferungsskripte nehmen ein `VPS_HOST` aus der Umgebung vor dem aus der Datei.

## 2026-11-23: Wettbewerbe aus der Moderation, Reset, Regression

Deine Antworten vom 2026-11-23 (`DEVELOPMENT_PLAN.md` §43, §44). Im Netz seit 16:17 (Dienst
16:16), Verzeichnis und Route der Rolle seit 16:35.

- **Neue Wettbewerbe entstehen auf der Moderationsseite**, aus zwei Arten: Formen erkennen (zwei
  oder drei von Dreieck, Quadrat, Kreis; Störkreise und Kontrast schaltbar) und den
  Flächeninhalt des Dreiecks schätzen (Regression, RMSE). Ein neuer Wettbewerb ist nicht
  öffentlich, bis du ihn umlegst; seine Durchläufe und Bilder siehst du vorher auf der
  Moderationsseite. Im Probierstand sind so `geomforms0` und `geomarea1` entstanden; im Netz
  legst du sie selbst an, auf `/mod/`.
- **Reset**: Die Moderationsseite setzt einen Wettbewerb auf „kein Durchlauf“ zurück, legt Historie
  und Labels beiseite und löscht nichts; Durchlauf 1 ziehst du danach mit Seeds aus der
  Oberfläche. Der Bau liefert keine Bilddatei mehr aus.
- **Eine Klasse `Contest`** trägt Bewerten, Reihen und Seiten für jeden Wettbewerb; „Entwickeln“,
  Harness, Validator und Skripte kennen die Regression.
- **Der Hook dauert anderthalb statt acht Minuten**: Die Tests laufen auf allen Kernen.
- **Integrationstests im Browser** (Playwright, Chromium): sieben Abläufe vom Prüfen bis zur
  Abgabe und „Entwickeln“.
- **Nutzungsbedingungen, neue Fassung vom 2026-11-23**: Mit dem Häkchen willigst du ein, dass
  der Browser den Teamnamen behält.
- **Impressum und Datenschutz auf Englisch**, mit `hreflang`; verbindlich bleibt die deutsche
  Fassung.
- **`modern-web-guidance` gelaufen**: 0 Funde im Scan, mit abgeschalteter Telemetrie.
- **Vorschaukarten mit eigener Schrift**: Die Karte trägt jetzt Titel und Kurztext, gesetzt in
  einer runden Strichschrift, die der Code selbst zeichnet (`tools/lettering.py`); jeder
  Wettbewerb hat je Sprache seine eigene Karte, die Website eine mit dem Namen der Vorlesung.

## 2026-11-22: Der Rest der Prüfung, Nr. 18 bis 33

Dein „Bau Nr. 18 bis 33 auch noch“ (`DEVELOPMENT_PLAN.md` §42.8). Im Netz seit 15:24.

- **Der Datenschutztext sagt, was der Browser speichert:** Teamname und Code, je auf dem
  Schalter, der sie speichert. Ein Entwurf, und eine Rechtsfrage zum Teamnamen für dich.
- **Ein Formular von einer anderen Seite wird abgewiesen**, bevor etwas zählt; die
  Moderationsseite nimmt auf dem Server nur `https://` als Herkunft an.
- **„Entwickeln“ ist bereit für Trusted Types** (eine Policy für den Läufer), lädt die Bilder
  nachrangig und speichert den Editor nicht mehr bei jeder Taste.
- **Kleineres:** Übergänge zwischen Seiten, Zeilen von höchstens 70 Zeichen, logische
  Eigenschaften im Stylesheet, die Startseite mit Überschriften je Wettbewerb, keine Tooltips,
  eine zu große Datei wird im Browser nicht gelesen.

## 2026-11-22: Barrierefreiheit, das erste Bündel aus der Prüfung

Dein „jetzt kannst du dich an die arbeit machen“ (`DEVELOPMENT_PLAN.md` §42.7). Im Netz seit
13:47.

- **Jede Seite in drei Landmarken:** Kopf, Inhalt, Fuß; Navigation und Pfad als Listen, der
  Pfad mit der Seite selbst als aktuellem Schritt.
- **Das Formular sagt am Feld, was fehlt**, nachdem man dort war, markiert Pflichtfelder mit
  `*` und geht nur einmal ab (neu: `web/form.js`).
- **Tastatur und Screenreader:** Tabellen und Codeblöcke sind erreichbar und benannt, Knöpfe
  behalten den Fokus, Hinweise hängen an ihrem Feld, die Validator-Meldungen tragen ihre Sprache.
- **Schrift in der Größe, die der Browser eingestellt hat**, Knöpfe mit Kante im Kontrastmodus,
  mehr Platz für den Finger, die Titel der Unterseiten beginnen mit der Seite.

## 2026-11-21: Geprüft gegen Googles „Modern Web Guidance“

Dein Auftrag über die Server-Sitzung (`DEVELOPMENT_PLAN.md` §42). Gelesen, nicht gemessen; am
Code nichts geändert.

- **52 Leitfäden** am festen Commit `64a6d70`, am Stand `0153576`: 33 Abweichungen, keine
  braucht den Server; 18 Stellen sind mit Grund anders.
- **Drei Wünsche an den Server:** `Permissions-Policy`, `Cross-Origin-Resource-Policy`,
  `Content-Type` für die Bilddatei und das PyTorch-Rad.

## 2026-11-20: Die Bilder als Dataset, unter CC BY 4.0

Dein Wunsch nach der SEO-Analyse und deine Lizenz (`DEVELOPMENT_PLAN.md` §41). Im Netz seit
09:10.

- **Die Datenseite beschreibt die Bilder als `Dataset`** für Google Dataset Search: Name,
  Beschreibung, Durchlauf als Version, die Datei, Lizenz und Urheber. In Microdata, also ohne
  Skript.
- **Die Lizenz steht sichtbar auf der Datenseite**: CC BY 4.0, mit deinem Namen.
- Wirksam erst mit der öffentlichen Fassung; bis dahin sperrt `robots.txt` alles.

## 2026-11-20: Die Nummer des Durchlaufs im Namen der Bilddatei

Dein „Ja, so bauen“ (`DEVELOPMENT_PLAN.md` §40.5). Im Netz seit 01:17.

- **Die Bilddatei wird als `geomforms1-run<n>.npz` gespeichert**, und so nennen sie alle Seiten,
  auch in den Zeilen, die sie laden (`np.load`, `run.py`). Mit der Datei eines früheren
  Durchlaufs scheitert das Laden laut statt still.
- **Die Adresse bleibt dieselbe**, für Skripte, die die Datei holen, und für die Rolle.

## 2026-11-19: Seeds auf der Moderationsseite eingeben

Dein „Ich will neue seeds direkt im Moderationsinterface eingeben“ und deine Wahl „mindestens
20 Ziffern“ (`DEVELOPMENT_PLAN.md` §40.4). Im Netz seit 23:35.

- **Zwei Felder im Formular „Neuen Durchlauf ziehen“**, für den Trainings- und den Test-Seed.
  Ein leeres Feld würfelt der Server wie bisher.
- **Ein getippter Seed** hat 20 bis 39 Ziffern, keine führende Null und ist kleiner als 2^128.
  Die beiden müssen verschieden sein, und keinen darf schon ein Durchlauf gehabt haben; sonst
  zieht der Server nichts und verwirft den Auftrag.
- **Kein Seed wird zurückgesagt**, auch nicht nach einem Fehler. Die Datei des Durchlaufs
  vermerkt, welche Seeds getippt waren.
- Das Manifest von Durchlauf 1 geht mit auf den Server, damit das Ziehen dessen Trainings-Seed
  kennt. Auf „Über“ heißt es jetzt „aus zwei Seeds, die keine Seite zeigt“ statt „aus
  Zufallszahlen, die niemand eingibt“.

## 2026-11-19: Durchläufe

Dein Beschluss und dein „alle Vorschläge gut, mach es so“ (`DEVELOPMENT_PLAN.md` §40). Der Code
ist seit 19:35 im Netz, die Rolle seit 20:08 eingeschaltet (§40.3). **Durchlauf 2 läuft seit
dem 2026-11-20, 00:41**, von dir auf der Moderationsseite angefordert.

- **Ein neuer Durchlauf zieht die Daten neu**, auf dem Server, aus zwei Seeds, die er selbst
  würfelt. Angefordert wird er auf der Moderationsseite, mit einem Häkchen der Zustimmung.
- **Die Seeds kommen in eine Historie**, die nur der Auswerter liest und die verschlüsselt
  gesichert werden soll. Keine Seite nennt einen Seed, nur die Nummer „Durchlauf“ und ihren
  Beginn.
- **Jede Abgabe zählt für den Durchlauf, in dem sie einging**, und wird gegen dessen Labels
  gewertet. Die Bestenliste zeigt den laufenden Durchlauf oben, jeden früheren darunter, für
  sich gereiht. Platz 1 auf der Startseite ist der des laufenden.
- Daten-, Entwickeln- und Abgabeseite nennen den laufenden Durchlauf; die Seite „Über“ sagt, dass
  der Server neue Durchläufe zieht.

## 2026-11-19: Vorschaukarte, security.txt, SECURITY.md

Deine Bitte (`DEVELOPMENT_PLAN.md` §39). Seit 14:38 im Netz.

- **Jede Seite hat eine Vorschaukarte** für Messenger und soziale Netze: das Zeichen und zwölf
  Trainingsbilder, erzeugt beim Bau, mit dem vollen Satz Open-Graph-Tags.
- **`/.well-known/security.txt`** zeigt auf das Impressum; die Rolle nimmt `/.well-known/` dafür
  von der Sperre für Punktadressen aus.
- **`SECURITY.md`**: wie man eine Lücke meldet, und was dazuzählt.
- Lokal aufgeräumt (in den Papierkorb): das alte Pyodide, der alte Shim, die alte Tabelle.

## 2026-11-19: Das echte PyTorch auf „Entwickeln“

Dein „Ja, umstellen“ (`DEVELOPMENT_PLAN.md` §38). Seit 10:16 im Netz (§38.4); die Rolle schickt
`'unsafe-eval'` am Worker seit 09:27.

- **`import torch` ist das echte PyTorch 2.13**, ein experimenteller WebAssembly-Bau, statt des
  Shims über tinygrad. Beim kleinen Netz sechsmal, beim Faltungsnetz rund vierzehnmal
  schneller, mit denselben Zahlen wie PyTorch auf dem Rechner.
- **48 statt 18 MB** beim ersten Laden.
- Das eigene Rechenwerk und seine Gegenprobe sind weg.
- Der Befehl für zu Hause nagelt torch auf dieselbe Fassung fest.

## 2026-11-19: Die Seite „Über“

Dein Wunsch (`DEVELOPMENT_PLAN.md` §36). Seit 10:16 im Netz, mit dem echten PyTorch.

- **`/ueber/` und `/en/about/`**, im Fuß jeder Seite verlinkt: der Weg einer Abgabe, was im
  Browser läuft (Pyodide, Python, numpy mit ihren Fassungen, die Teilmenge von torch), was
  nicht läuft, was auf dem Server läuft.
- Die Fassungen kommen aus den festgenagelten Dateien, nicht aus den Sätzen.
- Dazu, nur als Recherche: was es für PyTorch im Browser außer dem Shim gibt (§37).

## 2026-11-19: Dokumente aufgeräumt

`TODO.md` ist neu geschrieben: Erledigtes heraus, Verstreutes zusammengelegt, der Stand vorher
im Netz und im Server-Repo nachgemessen (`DEVELOPMENT_PLAN.md` §35). `CLAUDE.md` und `README.md`
sagen nicht mehr, die Moderationsseite und der Auswerter seien nicht im Betrieb.

## 2026-11-19: „Wie dein Code evaluiert wird“

Dein Wunsch (`DEVELOPMENT_PLAN.md` §34). Seit 08:26 im Netz (§34.4).

- **Ein zweiter Aufklapper auf „Entwickeln“:** die Zeilen, mit denen dein Code läuft (die des
  Harness), der Befehl `uv run --with numpy --with torch run.py` für den eigenen Rechner, und
  das vereinfachte Skript, das Abgabe und Labels vergleicht und die Accuracy ausgibt.
- Beide Skripte hängen an Tests: dasselbe wie der Harness, dieselbe Zahl wie der Auswerter.

## 2026-11-19: Pyodide 314.0.8 mit Python 3.14 und numpy 2.4

Auf dein „nichts wie los“ (`DEVELOPMENT_PLAN.md` §33). Seit 02:08 im Netz (§33.5).

- **„Entwickeln“ läuft auf Pyodide 314.0.8** (vorher 0.26.4): Python 3.14.2, numpy 2.4.6.
  Der Shim und tinygrad 0.14.0 sind dieselben; die Gegenprobe des Rechenwerks besteht, und
  dasselbe Modell gibt dieselben Vorhersagen.
- **Das erste Laden sind 18 statt 29 MB.** Schneller wird es um ein Zehntel.
- **Der Läufer ist ein Modul-Worker:** Pyodide 314 läuft in keinem klassischen mehr.

## 2026-11-19: Bilder ansehen, Platz 1 auf der Startseite, „Einreichen“

Deine zwei Nachrichten vom frühen Morgen (`DEVELOPMENT_PLAN.md` §32). Seit 01:36 im Netz (§32.7).

- **Daten:** Das Panel zeigt je Klasse zwölf Trainingsbilder als Vorschau. Neu ist die Seite
  „Daten“ (`/geomforms1/data/`): Vorschau, die Dateien, das Format der `.npz` Feld für Feld,
  und ein Browser durch alle 20 384 Bilder mit Index und Label, mit Filter nach Klasse und
  Sprung zu einem Index. Der Browser lädt die Bilddatei erst auf einen Knopf.
- **Startseite:** „Platz 1: *Team* · Bestenliste“ am Ende der Reihe, „Entwickeln“ als Knopf
  wie „Einreichen“. Den Namen schreibt der Auswerter auf dem Server.
- **„Einreichen“** heißt das Verb jetzt überall auf den deutschen Seiten; die „Abgabe“ bleibt.
- **Die Rolle** schickt dafür zwei Zeilen mehr (§32.5): Skript auf den Datenseiten, und die
  Startseiten aus dem Baum des Auswerters.

## 2026-11-19: „Entwickeln“ bequemer, Teamname gemerkt, 404-Seite

Deine Wünsche vom frühen Morgen (`DEVELOPMENT_PLAN.md` §31). Seit 00:50 im Netz (§31.6).

- **„Entwickeln“:** Das Beispiel hat kurze Docstrings und `pass`; „Kopieren“ sitzt im Beispiel
  und setzt es in den leeren Editor, sonst in die Zwischenablage; Strg+Enter startet den Lauf,
  und der Knopf steht direkt unter dem Editor.
- **Der Teamname** steht beim nächsten Mal wieder im Feld (`web/remember.js`, `localStorage`).
- **`/404.html` und `/en/404.html`**; die Rolle gibt sie bei einer unbekannten Adresse aus,
  englisch unter `/en/…` und `/<wettbewerb>/en/…`, sonst deutsch.
- **Tests zu deiner Liste A bis I** (§31.3): neu sind Notebook-Zeilen wie `!pip` und ein
  Modell, das ans Netz will. Endlosschleife und `fetch` sind von Hand im Browser gesehen.

## 2026-11-19: Die Bestenliste zeigt die Hälfte und reiht nach allem

Deine Vorgabe gegen Label-Probing (`DEVELOPMENT_PLAN.md` §30). Seit 00:50 im Netz (§31.6).

- **Gezeigt** werden Accuracy und Macro-F1 auf 2 000 der 4 000 Testbilder, **gereiht** wird
  nach der Accuracy auf allen. Welche Hälfte gezeigt wird, folgt aus den Labels und steht
  nirgends.
- Ein geändertes Label der verborgenen Hälfte bewegt keine Zahl auf der Seite. **Über den Rang
  bleibt es erratbar**, mit zwei Teamnamen (§30.3); das zu schließen ist deine Entscheidung.
- **Bei dir wird nicht mehr ausgewertet:** Der Bau liest `geomforms1/data/scores.json` nicht
  mehr, und der Rückfall der Bestenliste trägt keinen Teamnamen.

## 2026-11-18: Stil nach dem EiPy-Skript

Auf dein „mach das mal schnell“ (`DEVELOPMENT_PLAN.md` §24.7): Jede Funktion trägt Annotationen,
und mypy verlangt sie; `COMPETITION` ist eine Dataclass; die Zeilenlänge ist 80, als eigener
Commit ohne inhaltliche Änderung. Rund 200 seltene Parameter tragen `Any`.

## 2026-11-18: `margins.csv` entfällt, der Satz zu den Prüfungen steht

Deine Antworten vom späten Abend (`DEVELOPMENT_PLAN.md` §29). Seit 23:45 im Netz.

- **`margins.csv` ist heraus** aus Formular, Dienst, Moderationsseite, Regeln und
  Datenschutztext. Eine Anfrage mit dem Feld wird abgelehnt.
- **Freiwillig und ohne Einfluss auf Prüfungen:** im Impressum (der Satz von `assess`), in den
  Nutzungsbedingungen und als erste Regel der Abgabeseite. Die Nutzungsbedingungen tragen
  damit die Fassung 2026-11-18.
- **Entschieden, noch nicht gebaut:** die Bestenliste gegen Label-Probing (Trefferquote auf
  der Hälfte gezeigt, Rang nach allen), der Wegfall des lokalen Auswertens. Der Generator wird
  nicht veröffentlicht; die Version ist 0.1.0, 1.0.0 kommt voraussichtlich nach 0.9.0.

## 2026-11-18: „Entwickeln“ im Netz, in der Vorschau

Auf dein „Ausliefern“: Dienst um 23:20, Website um 23:21 (`DEVELOPMENT_PLAN.md` §29.1). Die
Wettbewerbsseite hat drei Panels, `/geomforms1/develop/` den Editor, und der Worker lädt das
Rechenwerk. Die CSP-Zeile der Rolle für `/*/develop/` kam kurz darauf. Im Netz gemessen, in
Chromium: das Beispiel in 3,1 s, ein Netz 1024-64-2 über drei Durchgänge in 38,4 s.

## 2026-11-18: „Entwickeln“ lokal gebaut: Editor, `train` und `predict`, torch-Shim

Deine Vorstellung vom Abend (`DEVELOPMENT_PLAN.md` §27): ein drittes Panel zwischen „Daten“ und
„Abgeben“, ein Editor im Browser, ein Erklärtext, ein Beispiel, das alles mit 0 labelt, und
`train(x, y)` und `predict(x)` mit torch-Tensoren. Seit 23:21 im Netz, in der Vorschau (§29.1).

- **Die Seite `/<slug>/develop/`**: Editor für `model.py`, „Eigene Datei laden“, „Beispiel
  einsetzen“, aufklappbarer Text zur Schnittstelle, Lauf im Browser, Prüfung der Datei, „Weiter
  zur Abgabe“ mit Code, Datei und Umgebungsnotiz im Formular.
- **Die Schnittstelle steht in `web/harness.py`**: `x` float32 (n, Höhe, Breite) zwischen 0 und
  1, `y` int64, `predict` gibt einen Tensor ganzer Zahlen zurück. Nichts wird zurechtgebogen.
- **`import torch` ist dein Shim über tinygrad 0.14.0 aus `futurecoder`**, als ein Archiv mit
  einem Pin (`tools/pyodide_files.py --shim REPO`), dazu `sqlite3`. Erstladung 29 MB.
- **Gemessen: Mit tinygrads Emulator war torch dort um Größenordnungen zu langsam.** Ein
  SGD-Schritt einer linearen Schicht auf 16 Bildern dauerte 4,4 s; numpy schafft im selben
  Pyodide einen Durchgang über alle 16 384 Bilder in 4,1 s.
- **Warum es langsam war** (§27.8): Nur tinygrads Emulator war es. Er interpretiert für
  einen Schritt auf 16 Bildern 206 960 Anweisungen einzeln, zu 5,6 µs.
- **Das Rechenwerk** (`web/npkernels.py`, §28, dein „Hier“): Es führt dieselben Kernels mit
  numpy aus, eine Achse je Zähler, Summen von Produkten über `numpy.einsum`. Ein Netz
  1024-64-2 lernt in Pyodide auf allen 16 384 Bildern in 13 s je Durchgang, im Browser drei
  Durchgänge mit Vorhersage in 37 s. Ein Faltungsnetz braucht 1,8 s je Schritt mit 128
  Bildern. Gegen den Emulator geprüft: 550 Kernels in 22 Fällen, keiner falsch, keiner
  zurückgefallen; ganze Zahlen und alles ohne Summe von Kommazahlen Bit für Bit.
- **Abgelöst:** der Knopf auf der Abgabeseite und das Programm, das selbst `submission.csv`
  schreibt (`web/run.js`).
- **Lokal durchgespielt** in Chromium, deutsch und englisch, bis auf die Bestenliste.

## 2026-11-18: Variante B im Netz, zum Ausprobieren in der Vorschau

Dein Wort vom Nachmittag: Schalter `PYODIDE` an, „wir wollen es live ausprobieren“, weil die
Seite noch Vorschau ist und kein Student die Adresse hat (`DEVELOPMENT_PLAN.md` §26.7).

- **Seit 16:20 im Netz** (`site/deploy.sh`): der Knopf auf den zwei Abgabeseiten,
  `assets/run.js`, `assets/runner.js` und Pyodide 0.26.4 mit numpy unter `/pyodide/` (sechs
  Dateien, 25,7 MB). Alles andere blieb Byte für Byte; der Dienst ging nicht hinaus.
- **Der Schalter hängt an der Vorschau:** Ein Test verlangt `STAGING`, solange `PYODIDE` an
  ist. Vor der öffentlichen Fassung fehlen die Lizenztexte.
- **Jeder Bau braucht jetzt `vendor/pyodide/`**; ohne die Dateien bricht `tools/build.py` ab.
- **Über die Leitung:** beim ersten Lauf rund 18 MB für Pyodide und numpy und 9,3 MB für die
  Bilder, danach nur Nachfragen (304).
- **Die Zeile der Rolle für `/assets/runner.js`** kam um 16:26 (Server-Sitzung, dein Wort
  dort). In den sechs Minuten davor meldete der Knopf „Pyodide konnte nicht gestartet
  werden.“
- **Der erste Lauf im Netz** (Chromium, das Rateprogramm, nichts eingereicht): 3,1 s Laden und
  2,3 s Programm, beim zweiten Mal 1,1 s und 0,8 s. Die Datei ist Byte für Byte die aus
  CPython.

## 2026-11-18: Variante B lokal gebaut: Vorhersagen im Browser, aus dem Code

Dein Auftrag vom selben Tag (`DEVELOPMENT_PLAN.md` §26): eine Abgabe, die die Labels
gleichverteilt rät, als Probe für den Weg, auf dem die CSV in Pyodide im Browser entsteht.
Diesen Weg gab es nur im Plan. **Er ist lokal gebaut und nicht ausgeliefert**; der Schalter
`PYODIDE` in `site/site.env` ist aus. (Ausgeliefert am selben Abend, siehe die Einträge darüber.)

- **`geomforms1/examples/guess.py`** zieht für jedes Testbild eine Klasse, mit einem Seed im
  Quelltext. CPython und Pyodide schreiben für denselben Seed dieselbe Datei, Byte für Byte.
- **Die Abgabeseite hat (mit Schalter) einen Knopf**, der den gewählten Code in Pyodide 0.26.4
  ausführt, mit numpy und den Bildern daneben, und die geschriebene `submission.csv` ins
  Formular legt. Hochgeladen wird dabei nichts, der Dienst bleibt, wie er ist.
- **Pyodide ist festgenagelt** (`tools/pyodide_files.py`): sechs Dateien nach Hash, 25,7 MB, in
  `vendor/pyodide/`, nicht im Depot.
- **Die CSP ist gemessen** (Chromium): Die Seite behält ihre Zeile, nur die Antwort auf
  `/assets/runner.js` braucht `'wasm-unsafe-eval'`. Kein `'unsafe-eval'`, kein COOP, kein COEP.
- **Im lokalen Stand durchgespielt:** fünf Seeds über Seite, Formular, Worker und Auswerter
  bis auf die Bestenliste, mit 0,4998 bis 0,5142.

## 2026-11-18: Der Server wertet selbst aus

Seit 11:50 (`DEVELOPMENT_PLAN.md` §24.11). Jede angenommene Abgabe steht nach dem nächsten Lauf
des Workers auf der Bestenliste, ohne dass du auslieferst.

- **Die Einheit `compete-score`** steht seit 11:15 auf dem Server (Server-Repo, dein Wort
  dort): eigener Benutzer, kein Netz, läuft nach jedem Lauf des Workers.
- **`BOARD=server`** ist gesetzt und die Seite um 11:27 ausgeliefert (dein Wort): Der
  Datenschutztext nennt den Server als Ort der Auswertung. Sonst änderte sich kein Byte.
- **Die Labels** hast du gegen 11:49 selbst hingebracht.
- **Der erste Lauf** um 11:50 hat die eine Abgabe im Depot ausgewertet: „Beispiel“, um 10:44
  über das Formular im Netz eingegangen und Byte für Byte die Beispielabgabe im neuen Format,
  mit 0,5000 und 0,3333. Die drei Dateien der
  Bestenliste im Netz sind bytegleich mit dem Bau von hier.

## 2026-11-18: Der Vertrag der Abgabedatei: `index,class`, nur Zahlen

Deine Vorgabe vom selben Tag (`DEVELOPMENT_PLAN.md` §25): keine Klassenwörter mehr, UTF-8, die
Kopfzeile `index,class`, die genaue Zeilenzahl, und für später k Klassen und die Regression.
**Ausgeliefert am 2026-11-18, Dienst 10:12 und Seite 10:13, auf dein Wort** (`901c3bb`), je mit
Probelauf davor. Im Netz zurückgelesen: alle 21 Dateien bytegleich, der Dienst lehnt das alte
Format mit 422 ab, die Prüfseite prüft unter den echten Kopfzeilen.

- **Ein Vertrag, an einer Stelle** (`tools/contract.py`): Kopfzeile, je Testfall eine Zeile aus
  Index, Komma und Vorhersage, nur Zahlen. geomforms1 erklärt 4 000 Zeilen und die Klassen 0
  und 1. Seiten, Dienst, Auswerter, Datenwerkzeug und Prüfseite lesen ihn von dort.
- **Nichts wird mehr berichtigt.** `triangle`, `1.0`, `True`, Leerzeichen, Anführungszeichen,
  eine dritte Spalte, eine Leerzeile, eine Byte-Order-Mark, `Index,Class`: alles abgelehnt, mit
  Art, Anzahl und erster Zeile.
- **Die Seite sagt den Vertrag Regel für Regel**, auf der Wettbewerbs- und auf der Prüfseite, in
  beiden Sprachen, und zeigt die Zeile, mit der polars die Datei schreibt.
- **Validator und Evaluator sind dieselben Regeln** und geben dieselbe Antwort: 108 Fälle und
  tausend zufällig verdorbene Dateien, je dieselben Probleme mit denselben Zahlen.
- **polars liest nur noch Dateien, die bestanden haben.** Der Web-Prozess liest gar nicht mehr
  und hat vier Tasks statt elf.
- **Die verborgenen Labels** sind eine Datei unter demselben Vertrag. Der eingebaute Satz ist
  dafür noch einmal gezogen (`make_data.py --redraw`, neu) und nachgemessen: dieselben Bilder,
  dieselben 4 000 Labels. Eingesetzt am selben Tag, 10:01, auf dein Wort; die alten Dateien
  liegen unter `geomforms1/data/retired/`.
- **Ungültig damit:** jede frühere Abgabe und jede Punktetabelle. Die Tabelle nennt jetzt ihren
  Vertrag, und der Bau liest keine andere.
- 502 Tests, vorher 401.

## 2026-11-18: Threads und das Task-Limit (Fund aus der VM des Server-Repos)

Die Server-Sitzung hat `7fec451` in ihrer VM geprobt, bevor etwas davon ausgeliefert war
(`DEVELOPMENT_PLAN.md` §24.10). Polars lädt dort, aber `compete-mod` starb beim Start: polars
und numpy legen Threads nach der Zahl der CPUs an, und die Einheit darf nur 32 Tasks haben.
Hier nachgemessen kam ein zweiter Fehler dazu: Ist das Limit voll, bleiben Abgaben ohne Antwort,
bis die nächste kommt. `7fec451` ging deshalb nie hinaus; **ausgeliefert ist die Korrektur mit
dem Vertrag am 2026-11-18, 10:12** (`1cf3787`, `901c3bb`). Die Server-Sitzung hat `901c3bb`
vorher in ihrer VM geprobt und am Code nichts gefunden.

- **Der Dienst deckelt seine Threads selbst** (`service/__init__.py`): 11 Tasks statt 23 auf
  4 CPUs und 71 auf 16, bei gleicher Geschwindigkeit.
- **Ein Leser zur selben Zeit** in `read_label_csv()`: Gleichzeitige Abgaben bringen höchstens
  drei Threads mehr statt bis zu einem je Abgabe.
- **Der Server beantwortet höchstens 32 Anfragen zugleich** (Moderationsseite 8); wer darüber
  kommt, wartet und wird dann beantwortet. Die Warteschlange fasst 64 statt 5; an der
  Socket-Datei der Moderationsseite gab es sonst unter zwölf gleichzeitigen Aufrufen 502.
- Nachgestellt mit dem echten Web-Prozess unter `TasksMax=64`: vorher fünf Abgaben 75 s ohne
  Antwort und 32 verlorene Verbindungen, jetzt alle nach 0,1 s beantwortet, höchstens 43 Tasks.
- **Schlechter wird:** 32 langsame Verbindungen belegen das Formular ganz (vorher etwa 40, und
  danach hing es).
- 401 Tests, sieben davon neu.

## 2026-11-18: Auswerten auf dem Server, polars, Typprüfung

Deine drei Ansagen vom selben Tag (`DEVELOPMENT_PLAN.md` §24): auch auf dem Server auswerten,
automatisch, und die Bestenliste folgt; polars statt pandas; die Stilregeln des EiPy-Skripts.
**Gebaut und getestet, nicht ausgeliefert.** Im Netz wertet noch niemand aus: Dafür fehlen die
Rolle (`compete-score`) und die Labels auf dem Server. (Im Betrieb seit 11:50 desselben Tages,
`DEVELOPMENT_PLAN.md` §24.11.)

- **Der Auswerter** (`service/score.py`): ein eigener Prozess, der als einziger auf dem Server
  die Labels liest. Nach jeder Abgabe wertet er aus, was im Klon des Workers liegt, und schreibt
  Punktetabelle und Bestenliste in zwei eigene Verzeichnisse. Die Website liest er nur.
- **Eine Definition für Tabelle und Bestenliste**, bei dir und auf dem Server
  (`service/scoring.py`, `board_files()`): Bau und Auswerter schreiben aus derselben Tabelle
  dieselben Bytes.
- **Die Moderationsseite im Netz** zeigt mit `--tables` die Kennzahlen des Auswerters.
- **polars statt pandas** im Evaluator, Accuracy und Macro-F1 selbst gezählt. Der Dienst
  braucht auf dem Server polars und numpy; scikit-learn ist nur noch das Orakel der Tests.
- **mypy in CI und im Hook**, mit der Konfiguration aus dem EiPy-Skript. 118 Meldungen im
  bestehenden Code behoben, drei mit Grund unterdrückt.
- **Der Datenschutztext** nennt den Ort der Auswertung nach dem Schalter `BOARD=server`.
- **Der Probierstand** (`tools/dev.py serve`) wertet sofort aus, wie später der Server.
- 394 Tests, 14 davon neu für den Auswerter; dazu 40 000 verstümmelte CSV-Dateien gegen den
  neuen Leser, ohne Absturz. Auf den Server gehen 22 statt 20 Dateien.

## 2026-11-18: Abgaben löschen, auch aus der Versionsgeschichte

Dein Wunsch nach dem ersten Blick auf die Moderationsseite (`DEVELOPMENT_PLAN.md` §23). Der erste
Teil (`bfa30cb`: Mülleimer bei dir, Worker folgt, Scrollleisten) ist **seit 03:42 ausgeliefert**,
der zweite (`2e4ec0c`: Mülleimer im Netz, ganzes Team, Hauptbuch) **seit 03:48** (jeweils dein
Wort). Im Netz erscheint der Mülleimer erst, wenn die Rolle ihn einschaltet.

- **Mülleimer je Abgabe**, bei dir (`tools/moderate.py --serve`): eine Seite, die fragt, ein
  Häkchen, dann wird der Zweig ohne die Abgabe neu geschrieben und mit Zwang gepusht. Dein Klon
  wirft die alten Commits sofort weg, die Punktetabelle wird neu geschrieben.
- **Der Worker folgt jetzt einer umgeschriebenen Geschichte.** Bisher hätte er eine gelöschte
  Abgabe mit der nächsten Abgabe zurück ins Depot gebracht.
- **Scrollleisten** folgen dem hellen oder dunklen Modus und sind schmal; die Liste der Moderation
  passt ohne Leiste.
- Nicht erreicht der Knopf: GitHubs eigene Aufbewahrung, andere Klone, die Bestenliste bis zum
  nächsten Bau. Die Seite sagt es.
- **Deine zwei Ja vom selben Tag** (§23.6): Der Mülleimer steht auch auf der Seite im Netz, und
  es gibt „alles von diesem Team“, das auch Verworfenes aus der Geschichte nimmt.
  - Im Netz löscht die Seite nicht selbst. Sie legt einen Löschauftrag ab, der Worker (er hält
    den Schlüssel) führt ihn aus und glaubt ihm so wenig wie der Warteschlange.
  - Der Worker nimmt, was nach einem Lauf nicht mehr im Depot liegt, aus dem Hauptbuch des
    Dienstes. Damit ist auch der Rückweg vom Verwerfen zum Zähler gebaut, der seit §19.4 fehlte.
  - Dein Klon folgt einem Löschen vom Server aus, statt am Pull zu scheitern.
  - Dabei gefunden und behoben: Ein Verzeichnis an der Stelle einer Datei ließ den Lauf des
    Workers abstürzen, statt den Eintrag beiseitezulegen, auch in der Warteschlange.
- **Nach dem Deploy von 03:48 gefunden, von der Server-Sitzung in ihrer VM** (§23.10): Der
  Worker konnte das Hauptbuch nicht schreiben (die Datei war `0640`), und sein Versuch ließ
  Nebendateien zurück, nach denen jede Abgabe mit 500 scheiterte. Auf dem echten Server ist das
  nicht passiert; es wäre mit der Rolle gekommen. Behoben in der Rolle und hier: Das Hauptbuch
  wird `0660` angelegt, der Worker öffnet es nur, wenn er es schreiben darf, und holt einen
  gescheiterten Eintrag beim nächsten Lauf nach. **Ausgeliefert um 04:09** (dein Wort), vor der
  Rolle.
- **Auf der Seite im Netz erscheint der Mülleimer erst mit der Rolle** (§23.7: Verzeichnis für
  die Aufträge, `POST` durch Caddy, Worker startet auf einen Auftrag und nach der Uhr).
- 375 Tests, dazu eine Gegenprobe mit dem alten Worker. Auf den Server gehen 20 statt 18 Dateien.

## 2026-11-18: Moderationsseite

**In `main` seit dem Merge `cd0dc86`** (dein Wort), zusammen mit dem Datensatz: 360 Tests, auf den
Server gehen damit 18 statt 17 Dateien. **Ausgeliefert um 02:53** (dein Wort), nach grüner CI:
`compete-mod` läuft, `/geomforms1/mod/` fragt nach der Anmeldung, der berichtigte Satz im
Datenschutztext steht im Netz. Hinter der Anmeldung hat die Seite noch niemand gesehen.

Dein Wunsch: eine Moderationsoberfläche unter `/geomforms1/mod/`. Deine zwei Entscheidungen dazu
(`DEVELOPMENT_PLAN.md` §22): Der Server liest, gerechnet wird bei dir; das Tor ist `basic_auth`
in Caddy. **Gebaut und lokal geprüft, nicht ausgeliefert**; im Netz gibt es die Adresse erst mit
der Rolle `compete` (§22.3). (Im Netz seit 02:53 desselben Tages.)

- **`service/mod.py`:** die Liste der Abgaben (Team, Eingang, Code, Größe, akzeptierte Fassung,
  Form, Kennzahlen) und jede Abgabe mit ihren Dateien als Text. Kein Skript; unsichtbare und
  richtungsändernde Zeichen stehen als `⟦U+…⟧` da. Gelesen wird mit dem Leser des Workers, ein
  Link im Klon kommt nicht auf die Seite.
- **Auf dem Server liest die Seite nur**, ohne Knopf und ohne Label. Bei dir hat sie zwei
  Knöpfe: „Holen und auswerten“ und, nach einer Bestätigung unter genau der gezeigten Liste,
  „Verwerfen“. Start über einem Klon: `uv run python tools/moderate.py --repo DIR --serve`; im
  Probierstand unter `http://127.0.0.1:8772/geomforms1/mod/`.
- **Die Punktetabelle geht nicht von selbst auf den Server** (`MOD_TABLE` in `site/site.env`,
  aus): `/srv` liegt in der Sicherung, und der Datenschutztext sagt, davon komme nichts hinein.
- **Gefunden dabei:** Der Datenschutztext sagte, die Dateien lägen auf dem Server nur bis zur
  Weitergabe. Der Klon des Workers behält sie. Der Satz ist als Entwurf berichtigt und von dir
  zu lesen; im Netz steht noch der alte.
- **Im Browser gefunden, nicht im Test:** Unter `Referrer-Policy: no-referrer` schickt ein
  Formular `Origin: null`; die erste Fassung der Herkunftsprüfung lehnte den eigenen Knopf ab.
  Die Regel dazu stand schon im Playbook (§3.10) und war nicht gelesen. Geprüft wird jetzt
  `Sec-Fetch-Site`, `Origin` nur als Rückfall.
- 18 Tests in `tests/test_mod.py`, 18 Gegenproben; `site/deploy-app.sh` startet `compete-mod`
  neu, sobald es die Einheit gibt.

## 2026-11-18: Eigener Generator für geomforms1

- **Gemessen:** Mit der Verteilung des Skripts trifft ein kleines CNN alle 10 000 Prüfbilder,
  schon aus 1 024 Trainingsbildern (`DEVELOPMENT_PLAN.md` §16.5). Die Spitze der Bestenliste
  hätte die Abgabezeit entschieden.
- **Deine Entscheidung daraufhin** (§21): schwerer machen, mit Kreisen davor und dahinter und
  verringertem Kontrast, in einer eigenen Fassung des Generators.
- **`geomforms1/generator.py`**, abgeleitet von `devnotes/formen.py` im EiDL-Skript, nur NumPy,
  13 Tests. Nichts verspricht, dass die Form sichtbar bleibt.
- **Sieben Fassungen gemessen** (§21.3), **gewählt hast du „viele Kreise“**: 3 bis 8, sechs von
  zehn vor der Form. Das CNN, das ohne Kreise fehlerfrei war, kommt damit auf 0,942 (aus 16 384
  Trainingsbildern auf 0,916); das MLP aus Kapitel 10 des Skripts bleibt beim Raten, mit
  Normalisierung je Bild erreicht es etwa 0,6.
- **`tools/make_data.py`** zieht Trainings- und Testsatz in ein eigenes Verzeichnis, prüft einen
  Satz gegen sein Rezept (`--verify`) und baut ihn ein (`--install`: erst prüfen, dann die alten
  Labels nach `data/retired/` legen, nichts löschen).
- **Der echte Datensatz ist gezogen und eingebaut** (dein Wort: „Ja“ zu 16 384 Trainings- und
  4 000 Testbildern): `geomforms1/data/geomforms1.npz` (9,3 MB) mit Manifest, dazu gitignored die
  Labels und ihr Seed. Die Platzhalter-Labels liegen unter `data/retired/`.
- **Seite, Bau und Prüfer nehmen ihn:** Datenbox mit der Bilddatei, Abschnitt „Die Bilder“ im
  Aufgabentext (deutsch und englisch), 21 Dateien im Bau, `EXPECTED_ROWS = 4000`. Der Bau hat
  drei neue Tore für die Bilddatei (nur die drei Felder, je ID ein Testbild, die Datei des
  Manifests). `tools/placeholder_data.py` schreibt jetzt Platzhalter-Labels für einen Checkout
  ohne die echten.
- **Einmal den Weg eines Teilnehmers gegangen:** ein CNN nur auf der Bilddatei trainiert, seine
  CSV vom Prüfer für gültig erklärt und vom Evaluator gegen die echten Labels mit 0,9193 bewertet.
- 342 Tests. Lokal im Browser angesehen.
- **Ausgeliefert um 02:44** (dein Wort), Dienst und Seite drei Sekunden nacheinander: alle 21
  Dateien bytegleich zurückgelesen, die Bilddatei mit 9,3 MB dabei; Manifest, Labels, Seed und
  Generator sind von außen nicht erreichbar.

## 2026-11-17, abends: Neuer Ablauf der Abgabe und Nutzungsbedingungen

Deine Entscheidungen nach dem ersten Blick auf das Formular (`DEVELOPMENT_PLAN.md` §20). Gebaut
und lokal angesehen am 2026-11-17, **ausgeliefert am 2026-11-18 um 01:08** (dein Wort), Dienst
und Seite eine Sekunde nacheinander; alle 20 Dateien bytegleich zurückgelesen.

- **Zwei Optionen statt drei Schritte.** Die Wettbewerbsseite zeigt vor der Bestenliste „Daten“
  und „Abgeben“; die Startseite trägt je Wettbewerb dieselben zwei Wege.
- **Trainingsdaten gibt es nicht**, auch keine Testbilder. Die Seite hat den Platz dafür
  (`COMPETITION["training"]`) und sagt bis dahin, dass es sie hier noch nicht gibt.
- **Abgabeseite:** zuerst die Vorhersagen, dann der Teamname, der Rest zugeklappt unter
  „Optional“. Die Datei wird beim Wählen im Browser geprüft, mit den zwei Skripten und dem Kern
  der Prüfseite, ohne neuen Prüfcode. Bei Fehlern sagt die Seite, dass man trotzdem abgeben kann
  und was es kostet.
- **Nutzungsbedingungen** unter `/nutzungsbedingungen/`: keine personenbezogenen Daten;
  hochgeladener Code gemeinfrei (CC0), ohne Anspruch auf Veröffentlichung; ohne Gewähr und ohne
  Preise; Teamnamen können geändert, Abgaben gelöscht werden. Entwurf nach dem Muster von
  hAInrich2, nicht juristisch geprüft.
- **Pflicht-Häkchen**, auch im Dienst: Das Feld trägt die Fassung des Texts, der Dienst verlangt
  genau sie und prüft sie vor allem anderen; die Fassung steht mit der Abgabe im Depot.
- **Das Depot wird nie öffentlich**, der Code der Gewinnerlösung kann es werden. Regeln und
  Datenschutz-Entwurf sagen beides; der Teamname ist jetzt ausdrücklich ein Pseudonym.
- **`margins.csv` heißt „Modell-Ausgaben“** und sagt, was hineingehört.
- 306 Tests. Lokal im Browser: beide Seiten bei 800 und 375 px, die Prüfung beim Wählen mit einer
  kaputten und einer gültigen Datei. Die Dateien kamen per Skript ins Feld.
- **Für den Betrieb fehlte:** die CSP der Abgabeseiten mit Skript (Server-Repo, ausgespielt am
  2026-11-17 um 23:21).

## 2026-11-17: Vorbereitung für den Betrieb des Abgabewegs

Konrads Auftrag: das Depot mit Deploy-Key, die Rolle, ein Auslieferungsskript, der
Datenschutztext. Live ist weiterhin nichts davon.

- **Depot `konradvoelkel/compete-submissions`** angelegt, privat und leer. Den Zweig `submissions`
  legt der Worker beim ersten Lauf an. **Eine Regel gegen Force-Push gibt es nicht**: GitHub lehnt
  Rulesets auf einem privaten Depot ohne GitHub Pro ab (`DEVELOPMENT_PLAN.md` §19.9).
- **`site/deploy-app.sh`** liefert den Dienst nach `/srv/compete/app`, installiert dort
  `service/requirements.txt` mit `uv pip sync --require-hashes` in das Python des Systems und
  startet `compete-web` neu. Geliefert wird eine Positivliste (`tools/app_files.py`, 17 Dateien),
  die verborgenen Labels können nicht darauf stehen. Das Skript lehnt jeden Wert von `DRY_RUN`
  außer `1` ab. **Gegen den Server ist es noch nie gelaufen.**
- **Der Dienst braucht auf dem Server nur pandas.** `evaluate.py` lädt scikit-learn erst beim
  Bewerten; ein Test startet den Dienst aus genau den ausgelieferten Dateien mit gesperrtem
  scikit-learn.
- **Datenschutztext:** Die Absätze zur Abgabe (was der Server festhält, GitHub in den USA als
  Ablage, was öffentlich wird, Fristen und Löschen) stehen in `texte/datenschutz-abgabe-an.html`
  und hängen am selben Schalter wie das Formular. Entwurf, von dir zu lesen.
- **Vorgabe für die Rolle** in `DEVELOPMENT_PLAN.md` §19.8, an die Server-Sitzung gegeben: zwei
  Benutzer, Web-Prozess ohne Netz, Worker mit Schlüssel an Flanke und Uhr, Schlüssel auf der
  Maschine erzeugt, `/api/*` hinter Caddy, dritter CSP-Matcher.
- **Der erste CI-Lauf des Abgabewegs war rot** (`cabfd5c`): Ein Test verglich ein Git-Datum als
  Text, und Git 2.56 auf dem Runner schreibt UTC als `Z`, Git 2.43 hier als `+00:00`. Der Test
  vergleicht jetzt Sekunden.
- Der Dienst liest die Adresse des Absenders nicht, und ein Test hält das fest; seine Antworten
  tragen jede Kopfzeile genau einmal.
- **Die Rolle ist bei der Server-Sitzung gebaut** (dort `e19dbb4`), aus und nicht ausgespielt; wo
  sie von der Vorgabe abweicht, steht in §19.11. Ihre Durchsicht fand drei Dinge an diesem Code:
  - **Der Worker vertraute der Warteschlange.** Er hält den Schlüssel; ein übernommener
    Web-Prozess hätte ihn über eine Pfadangabe in `meta.json` in `.git/config` des Klons schreiben
    lassen oder über einen Link den Schlüssel ins Depot bringen können. Jetzt prüft der Worker jede
    Angabe gegen `service/shape.py`, lehnt Links ab, liest nur gelistete Dateien und legt
    Abgelehntes beiseite (§19.10). 28 feindliche Fälle im Test, jeder gegengeprobt.
    Beim Gegenlesen dieser Behebung fand die Server-Sitzung noch einen Wettlauf: Geprüft wurde
    über Pfade, und zwischen Durchsehen und Lesen ließ sich `code` gegen einen Link tauschen.
    Der Worker öffnet jetzt jedes Verzeichnis einmal und liest alles darunter über den
    Deskriptor; vier Tests tauschen im schlechtesten Moment, gegengeprobt mit einem Leser über
    Pfade, der das Geheimnis dabei ins Depot bringt.
  - **Tracebacks im Journal** hätten Team-Schlüssel und Werte aus Abgaben enthalten können. Worker
    und Web-Prozess melden einen Fehler jetzt nur mit seiner Art.
  - **`uv pip sync` läuft als `admin`**: mit `--no-build` kann dabei kein Quellpaket Code ausführen.
- **Die Rolle ist ausgespielt** (20:38, dein Wort in der Server-Sitzung) und **der Deploy-Key
  eingetragen** (19:41 UTC, mit Schreibrecht, der einzige am Depot). Die dritte CSP-Zeile ist von
  außen gemessen. Der Dienst selbst läuft noch nicht: Davor stehen die Probe am Journal von Caddy
  und `site/deploy-app.sh`.
- **Die Probe am Journal von Caddy** (du als root): Die Fehler-Route wirkt, aber das Proxy-Modul
  schreibt bei einer abgebrochenen Antwort eine Warnung mit der IP-Adresse. Der Entwurf des
  Datenschutztexts behauptet deshalb nicht mehr „speichert Ihre IP-Adresse nicht“, sondern sagt,
  was belegt ist: Der Dienst wertet die Adresse nicht aus und speichert sie nicht, der Webserver
  vermerkt sie in bestimmten Fällen, zum Beispiel bei einem Abbruch. Ein Filter dagegen ist Sache des Server-Repos (B38).
- **`GET /api/health`** antwortet mit 204, ohne Zustand zu lesen: das Lebenszeichen für die Wache
  des Servers, die damit prüft, ob `compete-web` antwortet. Von außen gibt es die Adresse nicht,
  Caddy reicht nur `POST` durch. Dieselbe Wache meldet einen gescheiterten Push und einen
  beiseitegelegten Eintrag, sobald sie ausgespielt ist.
- **Der Filter gegen Adressen im Journal läuft und ist gemessen** (Server-Repo B38, du als root,
  seit 22:09:50): keine Zeile mit Adresse, bei fünf abgebrochenen Antworten und drei Abrufen über
  `http://`. Das war die Bedingung für die Auslieferung des Dienstes.
- **Der Dienst läuft auf dem Server** (22:32, `site/deploy-app.sh`, dein Wort): 17 Dateien,
  vier Pakete mit Hash, `compete-web` aktiv. Von außen antwortet er auf eine Anfrage ohne
  Formular mit seiner Seite und den richtigen Kopfzeilen. Das Formular ist nicht online, eine
  Abgabe gab es noch nicht, der Worker ist noch nie gelaufen.
- **Das Formular ist online** (22:39, dein Wort: `SUBMIT=1`, `site/deploy.sh`). Alle 19 Dateien
  sind bytegleich zurückgelesen, die CSP stimmt je Adresse. Mit dem Formular sind die Absätze des
  Datenschutztexts zur Abgabe im Netz, ebenso Logo und Favicon.
- **Der Absatz zur IP-Adresse steht in seiner gemessenen Fassung**: Zwölf abgebrochene Anfragen an
  diesen Dienst hinterließen im Journal von Caddy keine Zeile (du als root). Der Satz trägt sein
  Datum, weil er an der Rolle hängt.
- Eine Abgabe gab es noch nicht; der Worker und der Schlüssel sind bis zur ersten ungeprüft.
- 294 Tests.

## 2026-11-17: Logo und Favicon

Konrads Vorgabe: ein stilisiertes Siegertreppchen vor einem Dreieck in allgemeiner Lage.

- **`tools/brand.py`** hält die Form als Daten auf einem Raster von 64 Einheiten (Dreieck
  ungleichseitig, keine Seite waagerecht oder senkrecht; Treppchen 2–1–3) und erzeugt daraus
  `web/brand/`: `favicon.ico` (16, 32, 48 px), `favicon.svg`, `apple-touch-icon.png`,
  `icon-192.png`, `logo.svg`. Erzeugt, nicht gezeichnet; die Farben kommen aus `tools/palette.py`.
  Nur Standardbibliothek: Das Skript füllt die Flächen selbst und packt die PNG-Daten selbst, die
  Bytes hängen also weder am Rechner noch an der zlib-Fassung.
- **Ausgeliefert werden drei Dateien**, `/favicon.ico`, `/assets/favicon.svg` und
  `/assets/apple-touch-icon.png`; jede Seite nennt sie im Kopf. Der Bau bricht ab, wenn
  `web/brand/` nicht das ist, was der Generator schreibt.
- **Auf der Startseite und der Wettbewerbsseite** steht das Zeichen vor der Überschrift, inline
  gezeichnet aus derselben Geometrie und über das Stylesheet gefärbt: Es folgt dem Farbschema und
  kostet keine Anfrage. Dafür hat die Palette einen zweiten Markenton `--soft` bekommen.
- **Das Favicon ist in beiden Farbschemata die helle Kachel.** Eine dunkle Fassung über ein
  `<style>` in der SVG-Datei blockt die eigene CSP (`style-src 'self'`); im Browser gesehen.
- Erzeugt und geprüft von einem Subagenten nach Vorgabe, eingebunden und im Browser angesehen von
  dieser Sitzung (Chromium, hell und dunkel, lokal). 247 Tests, davon 26 für das Zeichen.
- **Schwach bei 16 px:** Das Treppchen liest sich, das Dreieck dahinter ist dort ein blasser,
  schräger Keil. Kachel gegen Dreieck hat 1,98 und Dreieck gegen Treppchen 2,49 Kontrast, beides
  unter den 3:1, die WCAG für Grafik nennt; Treppchen gegen Kachel hat 4,92.

## 2026-11-17: Abgabeweg, lokal lauffähig

Bisher sagte die Seite, man solle eine Datei „abgeben“, ohne dass es einen Weg gab. Jetzt gibt es
ihn von der Formularseite bis zur Bestenliste, zum Ausprobieren auf dem eigenen Rechner. Live ist
davon nichts; die ausgelieferte Seite ändert sich erst mit `SUBMIT=1`. Entscheidungen und
Begründung in `DEVELOPMENT_PLAN.md` §19.

- **Ausprobieren:** `uv run python tools/dev.py serve`, dann
  `http://127.0.0.1:8772/geomforms1/submit/`; nach einer Abgabe `uv run python tools/dev.py
  moderate` und die Bestenliste neu laden. Alles liegt unter `.dev/`, nichts verlässt den Rechner.
- **Formularseite je Sprache**, ohne Skript: Teamname, `submission.csv`, Code, `UMGEBUNG.md`,
  `margins.csv`, darunter die Regeln. Die Zahlen stehen einmal in `tools/rules.py`; die Seite
  druckt sie von dort, der Dienst hält sie von dort ein.
- **Der Dienst** (`service/`): liest das Formular, normalisiert den Teamnamen, zählt zehn am Tag
  je Team und 500 am Tag je Wettbewerb, hält die Deckel, prüft die CSV mit dem Code des Evaluators
  gegen die öffentlichen IDs und reiht ein. Ist der Platz voll, sagt er das und nimmt nichts an.
  Ein Label sieht er nie. Prüfen und Zählen sind je eine Transaktion.
- **Der Worker** schreibt je Abgabe einen Commit in ein eigenes Depot, mit der Annahmezeit als
  Datum, und räumt die Warteschlange erst nach dem Push.
- **Auswerten bei dir** (`tools/moderate.py`): bewertet gegen die Labels, schreibt die
  Punktetabelle `geomforms1/data/scores.json` und verwirft mit `--prune` nach der Regel „vier
  beste plus die neuste“ als einen Commit.
- **Die Bestenliste** liest die Tabelle und zeigt jedes Team einmal, mit seiner besten Abgabe.
  `evaluate.py` hat dafür `check_submission()` bekommen: die Formatprüfung ohne Labels, eine
  Stelle für Dienst und Bewertung.
- **Schalter `SUBMIT`** in `site/site.env`, aus als Vorgabe: Ohne ihn baut die Seite kein Formular,
  `dist/` bleibt also auslieferbar.
- **Tests:** 218 statt 139. `tests/test_service.py` hält jede Regel in der Richtung, in der sie
  ablehnt, auch unter 25 gleichzeitigen Anfragen. `tests/test_workflow.py` geht den ganzen Weg
  über HTTP: Seite holen, das Formular darauf abschicken, Commit im Depot, Auswertung, Team auf
  der gebauten Bestenliste; einmal mit `curl` als Client, den hier niemand geschrieben hat.
- **Im Browser angesehen** (Chromium, lokal): Formular bei 800 und 375 px, eine angenommene und
  zwei abgelehnte Abgaben, die Bestenliste danach. Die Dateien kamen per Skript ins Feld, nicht
  über den Dateidialog.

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
