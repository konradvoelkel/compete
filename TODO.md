# Offen

Nur Offenes. Was erledigt ist, fliegt hier raus; größere Änderungen stehen in `CHANGELOG.md`,
Entscheidungen in `DEVELOPMENT_PLAN.md`.

## Wartet auf Konrad

### Tun

- **Den Seed von Durchlauf 1 in die Seed-Historie legen** (§40.3 Nr. 8):
  `geomforms1/data/ground_truth.seed.json` als `1.json`; den Befehl hat dir die Server-Sitzung
  hingelegt. Bis dahin gibt es ihn nur auf diesem Rechner, und das Ziehen kennt ihn nicht: Ein
  getippter Seed könnte ihn wiederholen (§40.4 Nr. 4). Die Historie geht ab dem restic-Lauf in
  der Nacht nach dem 2026-11-19 mit in die Sicherung.
  **Bis die Rolle die Historie sichert, gilt weiter:** Den Seed von Durchlauf 1 gibt es genau
  einmal, auf diesem Rechner; die Labels liegen hier und auf dem Server, dort außerhalb der
  Sicherung.
- **Die Festlegungen in §40.2** ansehen, vor allem, ab wann ein Durchlauf gilt, und dass
  „Durchlauf 1“ schon jetzt auf den Seiten steht.
- **Das Bündel Barrierefreiheit ausliefern** (§42.7): gebaut, nicht committet, nicht im Netz.
  Zuerst `site/deploy-app.sh` (der Auswerter rendert Bestenliste und Unterseiten), gleich danach
  `site/deploy.sh` (es bringt `assets/form.js`).

### Entscheiden

2. **Label-Probing: über den Rang bleibt jedes Label erratbar** (`DEVELOPMENT_PLAN.md` §30.3).
   Die Bestenliste zeigt die Zahlen auf 2 000 der 4 000 Testbilder und ordnet nach allen, wie
   du es vorgegeben hast. Wer zwei Teamnamen benutzt und eine Abgabe in einem Label ändert,
   sieht am Platz, ob es besser wurde, auch für die verborgene Hälfte. Dicht wäre es erst, wenn
   bis zum Ende nach der gezeigten Hälfte gereiht und die Reihenfolge nach allen erst am Schluss
   gezeigt wird.
4. **Nutzungsbedingungen und Startseite** (§32.4). Die Bedingungen sagen „öffentlich … auf der
   Bestenliste“; der Teamname auf Platz 1 steht seit dem 2026-11-19 auch auf der Startseite.
   Der Datenschutztext nennt sie. Reicht das, oder soll eine neue Fassung der Bedingungen her?
5. **GitHub als Ort der Abgaben**, drei Fragen:
   - Ohne Vertrag zur Auftragsverarbeitung? Ob ein kostenloses persönliches Konto unter GitHubs
     Data Protection Agreement fällt, ist nicht geklärt; der Datenschutztext nennt GitHub
     deshalb als Ort und die USA als Land, nicht als Auftragsverarbeiter. Eine Rechtsfrage.
   - Kein Schutz gegen Force-Push (§19.9): Rulesets gibt es auf einem privaten Depot erst mit
     GitHub Pro. Hinnehmen oder Pro.
   - Ein gelöschter Commit bleibt über seine Kennung abrufbar (gemessen am 2026-11-18, §23);
     endgültig entfernt ihn nur der Support. Ob du das bei einer echten Löschbitte verlangst.
6. **Die offenen Punkte aus §14.** Wo schon etwas gebaut ist, folgt es dem Vorschlag der
   Sitzung, und du hast es nicht bestätigt: Nr. 3 (Toleranzen und Zeitschranke der Gewinnerprüfung), Nr. 4 (Tag der
   Kontingente: Berlin), Nr. 9 (Teamnamen ohne Passwort, Normalisierung, erlaubte Zeichen),
   Nr. 11 (Einzelheiten des Grandfatherings), Nr. 15 (Reserve für den Error-State), Nr. 17
   (reicht das Tageskontingent für Unbewertetes), Nr. 19 (Sprache der Prüfmeldungen: englisch
   lassen oder übersetzen).
7. **Farbton 295** bestätigen oder einen eigenen aus dem Ledger vergeben (§1.9), und das
   **Logo** ansehen (`web/brand/`): Treppchen vor einem Dreieck nach deiner Vorgabe,
   Proportionen und Töne von einer Sitzung gewählt.
8. **Die Prüfung gegen Modern Web Guidance** (§42, am 2026-11-21, auf deinen Auftrag über die
   Server-Sitzung):
   - Ob und welche der übrigen Abweichungen Nr. 18 bis 33 (§42.3) gebaut werden; Nr. 1 bis 17
     sind gebaut (§42.7).
   - Die Politik zur Browser-Unterstützung (Vorschlag §42.6: Untergrenze Widely available).
   - Die schmale Scrollleiste bleibt unter dem Kontrast, den die Leitfäden verlangen (§42.5
     Nr. 18): so lassen oder kräftiger.
   - Übergänge zwischen Seiten (§42.3 Nr. 29): ja oder nein.

### Lesen und freigeben

- **Die Seite „Über“** (§36, im Netz seit dem 2026-11-19): Ihre Sätze sagen, was technisch
  geschieht und was nicht läuft, und die Sitzung hat sie geschrieben.
- **Die Rechtstexte**, alle Entwürfe und von niemandem außer einer Sitzung gelesen:
  - `texte/impressum.html` und `texte/datenschutz.html`, nach dem Muster von `assess`.
    Übernommen ist „privat, keine Verbindung zur HHU“; die Startseite nennt zugleich die HHU
    als Ort der Vorlesung. Die Anschrift in `site/site.env` ist nicht bestätigt.
  - `texte/nutzungsbedingungen.html`: einfache Sprache nach dem Muster von hAInrich2, nicht
    juristisch geprüft.
  - Im Datenschutztext vor allem: „Wo ausgewertet wird“ (niemand sieht eine Abgabe vorher an,
    der Teamname erscheint ungeprüft), und die Absätze zur Abgabe mit zwei Zusagen, die du
    dann halten musst: Löschen auf Wunsch auch aus der Versionsgeschichte, und dass der
    Zustand des Dienstes mit dem Ende des Wettbewerbs gelöscht wird.
  - Danach `RECHTSTEXTE_FREIGEGEBEN` setzen und die Seite in `~/files/work/RECHTSTEXTE.md` § 2
    eintragen.
- **Die deutschen Texte der Oberfläche** (`STRINGS` in `tools/sitelib.py`, `TEXT`, `PICTURES`
  und `DATA_TEXT` in `geomforms1/evaluate.py`, die Löschseiten in `SAYS` in `service/mod.py`).
  Drei Vorgaben kannst du kippen (§1.8): Dezimalkomma auf der deutschen Seite, `x-default`
  englisch, die Adressen `/geomforms1/` und `/geomforms1/en/`. Neu und ungelesen: die Sätze
  unter „Wie dein Code evaluiert wird“ (§34.1), vor allem „Auf dem Server läuft dein Code
  nicht“.
- **Die Festlegungen der Sitzungen.** Wo dein Auftrag etwas offen ließ, hat eine Sitzung
  gewählt und es aufgeschrieben; widersprechen ist jetzt billig, später nicht:
  - §19.3: eine Abgabe ist ein eigenes Verzeichnis im Depot (teuer zu ändern, sobald es
    Abgaben hat), und sechs weitere.
  - §22.2: Moderationsseite mit `?id=`, Texte nur deutsch, Socket-Datei auf dem Server.
  - §25.2: der Vertrag der Abgabedatei, überall das Strenge.
  - §27.5 und §26.7: „Entwickeln“ als eigene Seite, ein `<textarea>` ohne Highlighting, eine
    Datei `model.py`, der Code im `sessionStorage`; der Schalter hängt an `STAGING`.
  - §30.2: wie die gezeigte Hälfte gewählt wird.
  - §32.1 bis §32.3: der Bild-Browser lädt erst auf einen Knopf, „Daten“ bleibt auf der
    Startseite ein Link, das Hauptwort bleibt „Abgabe“.
  - §34.1: die Skripte ohne Kommentare, `labels.csv` als Name für die verborgene Datei.

## Vor der öffentlichen Fassung

Solange `STAGING=1` gilt, ist das alles nicht eilig; `STAGING=0` verlangt es.

- Die Rechtstexte freigeben (oben).
- **Lizenztexte** für Pyodide, CPython, numpy, sympy, mpmath und PyTorch (dessen Rad nennt rund
  hundert Lizenzdateien seiner Bestandteile) auf der Seite. Ein Test
  hält `PYODIDE` an `STAGING`, bis sie da sind.
- **Der Datenschutztext sagt noch nichts zum Browser:** dass der Code dort läuft, und was der
  Browser sich merkt (Code und Übergabe im `sessionStorage`, der Teamname im `localStorage`).
- Englische Fassung von Impressum und Datenschutz.
- `sitemap.xml` mit `hreflang`, und die Sitemap in der Search Console einreichen (die Property
  `sc-domain:compete.konradvoelkel.com` gibt es seit dem 2026-11-17).
- **`X-Robots-Tag: noindex` kommt aus der Rolle**, nicht aus dem Bau: `STAGING=0` nimmt nur
  `robots.txt` und das `noindex` im Kopf weg. Die Kopfzeile streicht die Server-Sitzung am selben
  Tag. Danach die Datenseite in der URL-Prüfung der Search Console ansehen (Indexierung zulässig,
  Dataset erkannt, §41).

## Nicht geprüft

- **Durchläufe im Netz:** Durchlauf 2 läuft seit dem 2026-11-20, 00:41 (§40.4), und eine
  Abgabe darauf steht auf der Bestenliste. Nicht gesehen: wie lange das Ziehen auf dem Server
  dauerte und wie viel Speicher es brauchte (das Journal von `compete-draw`).

- **Nur Chromium.** Kein Firefox, kein Safari, kein echtes Handy, für keine Seite. Am meisten
  hängt daran bei „Entwickeln“ (der Läufer ist seit Pyodide 314 ein Modul-Worker; ob andere
  Browser ihn an die CSP seines Skripts halten, ist nicht gemessen), beim Bild-Browser der
  Datenseite (`DecompressionStream` mit `deflate-raw`) und beim Formular (Firefox und Safari
  schreiben ihr Formular selbst, gelesen wird es von eigenem Code in `service/multipart.py`).
- **Eine Abgabe seit den Auslieferungen vom 2026-11-19:** Team `test123` um 12:07 UTC, über
  das Formular angekommen, bewertet und auf der Bestenliste (Platz 2, gleichauf mit
  „Codebeispiel“). Im Netz ungesehen bleiben: ob der Browser den Teamnamen behält (wenn die
  Abgabe deine war, hast du es gesehen), und ein Wechsel auf Platz 1 der Startseite.
- **Löschen im Netz.** Der Mülleimer der Moderationsseite ist seit dem 2026-11-18, 04:13
  eingeschaltet (Server-Repo, B43). Ob über ihn je gelöscht wurde, weiß die Sitzung nicht: Du
  hast die Abgabe von 01:15 gelöscht, auf welchem Weg, hast du nicht gesagt.
- **Die Moderationsseite im Netz hat nur du gesehen.** Ob sie die Kennzahlen des Auswerters
  zeigt (beide Zahlenpaare, §30), und ob eine abgewiesene Anmeldung eine Zeile mit Adresse in
  Caddys Journal hinterlässt (§22.7), ist nicht gemessen.
- **Dass die Bestenliste im Netz die Zahlen der gezeigten Hälfte trägt**, ist von außen nicht
  zu sehen und nur durch die Tests gehalten.
- **Kein Browser in den Tests.** Getestet sind Validator, Dienst, Läufer und der Leser der
  Bilddatei, nicht die Skripte der Seiten. Von Hand gesehen und von keinem Test gehalten:
  Zeitgrenze und Netzsperre des Läufers, was `web/browse.js` zeichnet, die Übergabe an das
  Formular. Nie geklickt: „Kopieren“ bei gefülltem Editor (Zwischenablage), „Code als Datei
  speichern“, der Dateidialog auf „Entwickeln“; und kein Modell lief im Browser bis an die
  Zeitgrenze.
- **23 Tests laufen nur, wo `vendor/pyodide/` liegt**, also nicht in der CI, und ein Skip liest
  sich wie ein Erfolg: alles, was ein Modell wirklich in Pyodide laufen lässt, und die ganze
  Probe, dass ein Modell lernt. Der Workflow bräuchte einen Schritt, der Pyodides Dateien und
  das PyTorch-Rad nach Hash holt (48 MB je Lauf, oder ein Cache).
- **Das echte PyTorch ist nur an dem geprüft, was die Tests und zwei Netze tun** (§37.4, §38):
  ein Modell, das lernt, die Absagen der Schnittstelle, das Skript für zu Hause, die Zahlen
  gegen PyTorch nativ. Was ein Modell darüber hinaus braucht und der Bau nicht kann, meldet
  sich mit einem Fehler; welche Teile von PyTorch das sind, steht beim Bau (CAVEATS.md dort),
  nicht bei uns. Nicht gemessen: der Speicher auf einem Handy (811 MB nach zwei Netzen auf
  allen Bildern, auf diesem Rechner).
- **`uv run --with numpy --with torch==2.13.0 run.py`** hat niemand ausgeführt (§34.3): Die
  Zeile lädt PyTorch herunter. Das Skript selbst lief mit einem vorhandenen PyTorch 2.13.
- **Die Prüfung gegen Modern Web Guidance ist gelesen, nicht gemessen** (§42); was davon
  gebaut ist (§42.7), ist nur in Chromium gesehen. Kein Screenreader, kein Kontrastmodus, kein
  Firefox oder Safari. Ihr Werkzeug (`npx modern-web-guidance`) lief nicht; ob es darf,
  entscheidest du in der Server-Sitzung.

## Noch zu bauen

- **`tools/moderate.py` abbauen** (deine Antwort vom 2026-11-18: bei dir wird nicht mehr
  ausgewertet, §30.4). Daran hängt:
  - **Wo das Verwerfen lebt.** „Höchstens fünf Abgaben je Team“ setzt heute nur
    `tools/dev.py moderate --prune` bei dir durch; auf dem Server verwirft nichts. Dazu das
    Verwerfen nach der Zählgrenze 1000 und der Platzgrenze (§19.4).
  - Das Kommando ohne `--serve` liest die Abgaben über Pfade und folgt Links; ein Link an der
    Stelle von `submission.csv` würde die Labels als fehlerfreie Abgabe bewerten.
  - `history.follow()` verträgt kein `git fetch` von Hand (§24.11): erkennen oder in der
    Meldung sagen, wie man es behebt.
- **Der statische Prüfer** für eingereichten Code (§19.4).
- **Die übrigen Abweichungen aus der Prüfung gegen Modern Web Guidance** (§42.3 Nr. 18 bis 33),
  sobald du gewählt hast. Keine braucht den Server. Wer Abgabe-, Daten-, Entwickeln- oder
  Antwortseite oder die Bestenliste ändert, liefert beide Skripte aus (Nr. 27).
- **`Cross-Origin-Resource-Policy`** aus derselben Prüfung (§42.4 Nr. 2) fehlt im Netz noch;
  `Permissions-Policy` und `Content-Type` für `.npz` und `.whl` sind seit dem 2026-11-22 da
  (B51 im Server-Repo). Trusted Types auf den Seiten erst, wenn `web/develop.js` seine Policy hat.
- **Der Hook vor jedem Push dauert knapp sieben Minuten** (§38.4), weil jeder Test, der ein
  Modell in Pyodide laufen lässt, PyTorch neu lädt. Länger als GitHub eine stille Verbindung
  offen hält: Ohne `GIT_SSH_COMMAND="ssh -o ServerAliveInterval=30"` scheitert der Push nach
  grünem Hook. Entweder die Tests teilen sich einen Pyodide-Prozess, oder `.githooks/` und
  `CLAUDE.md` sagen den Keepalive.
- **Eine Regression oder mehr als zwei Klassen werten** (§25.2). Vertrag und Prüfer kennen
  sie; Metrik, Richtung der Rangfolge und Spalten kommen mit dem ersten Wettbewerb dieser Art.
- **Ein Smoke-Test im Browser**, der die laufende Seite misst (fremde Anfragen, Konsole, Prüf-,
  Entwickeln- und Datenseite); die Audit-Matrix des Playbooks (§4) führt ihn als fehlend.
- **Tags zum Versionsschema**: Wir stehen bei 0.1.0 ohne Tag; der Schnitt zur veröffentlichten
  1.0.0 kommt nach deinem Wort voraussichtlich bei 0.9.0.
- **Die Vorschaukarte hat keine Schrift** (§39) und zeigt die Bilder des ersten Wettbewerbs. Mit
  einem zweiten Wettbewerb sollte jeder seine eigene Karte bekommen.
