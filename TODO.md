# Offen

Nur Offenes. Was erledigt ist, fliegt hier raus; größere Änderungen stehen in `CHANGELOG.md`,
Entscheidungen in `DEVELOPMENT_PLAN.md`.

## Wartet auf Konrad

### Tun

- **Auf der Moderationsseite, erst nach §47:** die zwei neuen Wettbewerbe aus den Vorlagen
  anlegen (im Probierstand hießen sie `geomforms0` und `geomarea1`), Durchlauf 1 ziehen, die
  Vorschaublätter ansehen, umlegen; bei geomforms1 entscheiden, ob Durchlauf 2 weiterläuft oder
  du zurücksetzt und Durchlauf 1 mit dem neuen Generator ziehst (§47.11). Wer jetzt noch aus den
  Arten von §43.7 anlegt, zieht später um.
- **Die Festlegungen in §47.8** lesen: ein Seed je Durchlauf, Spaltennamen, Hamming-Accuracy,
  MSE, Klartext statt HTML, Grenzen des Generators. Dazu aus §43.8 die Fläche des ganzen
  Dreiecks auch hinter einem Kreis.
- **Die Festlegungen in §40.2** ansehen, vor allem, ab wann ein Durchlauf gilt, und dass
  „Durchlauf 1“ schon jetzt auf den Seiten steht.
- **Eine echte Abgabe aus dem Browser** (§42.8 Nr. 30, §43.1): Seit dem 2026-11-22, 15:23 weist
  der Dienst ein Formular von einer fremden Seite ab, und seit dem 2026-11-23, 16:16 verlangt er
  die Nutzungsbedingungen vom 23.11.2026. Dass das eigene Formular durchkommt, halten die Tests
  (auch im Browser, aber im Probierstand); eine Abgabe von dir zeigt es im Netz.

### Entscheiden

2. **Label-Probing: über den Rang bleibt jedes Label erratbar** (`DEVELOPMENT_PLAN.md` §30.3).
   Die Bestenliste zeigt die Zahlen auf 2 000 der 4 000 Testbilder und ordnet nach allen, wie
   du es vorgegeben hast. Wer zwei Teamnamen benutzt und eine Abgabe in einem Label ändert,
   sieht am Platz, ob es besser wurde, auch für die verborgene Hälfte. Dicht wäre es erst, wenn
   bis zum Ende nach der gezeigten Hälfte gereiht und die Reihenfolge nach allen erst am Schluss
   gezeigt wird.
5. **GitHub als Ort der Abgaben**, drei Fragen:
   - Ohne Vertrag zur Auftragsverarbeitung? Ob ein kostenloses persönliches Konto unter GitHubs
     Data Protection Agreement fällt, ist nicht geklärt; der Datenschutztext nennt GitHub
     deshalb als Ort und die USA als Land, nicht als Auftragsverarbeiter. Eine Rechtsfrage.
   - Kein Schutz gegen Force-Push (§19.9): Rulesets gibt es auf einem privaten Depot erst mit
     GitHub Pro. Hinnehmen oder Pro.
   - Ein gelöschter Commit bleibt über seine Kennung abrufbar (gemessen am 2026-11-18, §23);
     endgültig entfernt ihn nur der Support. Ob du das bei einer echten Löschbitte verlangst.

### Lesen und freigeben

- **Die Seite „Über“** (§36, im Netz seit dem 2026-11-19): Ihre Sätze sagen, was technisch
  geschieht und was nicht läuft, und die Sitzung hat sie geschrieben.
- **Die Rechtstexte**, alle Entwürfe und von niemandem außer einer Sitzung gelesen:
  - `texte/impressum.html` und `texte/datenschutz.html`, nach dem Muster von `assess`.
    Übernommen ist „privat, keine Verbindung zur HHU“; die Startseite nennt zugleich die HHU
    als Ort der Vorlesung. Die Anschrift in `site/site.env` ist nicht bestätigt.
  - `texte/nutzungsbedingungen.html`: einfache Sprache nach dem Muster von hAInrich2, nicht
    juristisch geprüft.
  - Der neue Abschnitt „Was Ihr Browser speichert“ (`texte/datenschutz-browser*.html`, §42.8
    Nr. 33): der Teamname im `localStorage`, der Code im `sessionStorage`.
  - Im Datenschutztext vor allem: „Wo ausgewertet wird“ (niemand sieht eine Abgabe vorher an,
    der Teamname erscheint ungeprüft), und die Absätze zur Abgabe mit zwei Zusagen, die du
    dann halten musst: Löschen auf Wunsch auch aus der Versionsgeschichte, und dass der
    Zustand des Dienstes mit dem Ende des Wettbewerbs gelöscht wird.
  - Danach `RECHTSTEXTE_FREIGEGEBEN` setzen und die Seite in `~/files/work/RECHTSTEXTE.md` § 2
    eintragen.
- **Später:** die deutschen Texte der Oberfläche systematisch durchsehen und die ganzen
  Spielregeln (§14) in einem Review; beides ist bis dahin so in Ordnung (§43 Nr. 2, Nr. 7).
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
- **Die Moderationsseite im Netz hat nur du gesehen.** Ob sie die Kennzahlen des Auswerters
  zeigt (beide Zahlenpaare, §30), und ob eine abgewiesene Anmeldung eine Zeile mit Adresse in
  Caddys Journal hinterlässt (§22.7), ist nicht gemessen.
- **Dass die Bestenliste im Netz die Zahlen der gezeigten Hälfte trägt**, ist von außen nicht
  zu sehen und nur durch die Tests gehalten.
- **Im Browser getestet ist nur Chromium** (`tests/test_browser.py`, §43.3), und nur acht
  einfache Abläufe. Von Hand gesehen und von keinem Test gehalten: die Netzsperre des Läufers
  im Browser (unter Node getestet), die Moderationsseite. Nie geklickt: „Kopieren“ bei
  gefülltem Editor (Zwischenablage), „Code als Datei speichern“, der Dateidialog auf
  „Entwickeln“. Seit §46 hat ein Lauf keine Grenze, aber keiner lief im Browser länger als ein
  paar Minuten: Speicher und Drosselung über Stunden sind nicht gemessen.
- **25 Tests laufen nur, wo `vendor/pyodide/` liegt**, also nicht in der CI, und ein Skip liest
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
  Firefox oder Safari. Ihr Werkzeug lief am 2026-11-23 mit 0 Funden, prüft aber nur die
  Muster mit festen Regeln (§43.4). **Das Paket bringt 210 Leitfäden mit, gelesen sind 52**;
  die übrigen 158 sind nicht gegen die Seite gehalten.

## Noch zu bauen

- **Challenges aus Generator, Typ und Beispiel** (§47), Stufe 5 (§47.7; 1 bis 4 stehen,
  §47.9 bis §47.11): die Rolle (§47.10: Einheit des Generators hinter einem Socket,
  `--generator` für `compete-draw`, Formulare der Moderationsseite bis 700 kB, GET mit `?neu=`
  und `?bearbeiten=1`), am 2026-11-23 bei der Server-Sitzung angefragt, mit der Reihenfolge
  Einheit, Auslieferung, dann sofort `--generator` (der Stand von §46 kennt den Schalter nicht;
  bis er steht, keine Challenge anlegen oder bearbeiten). Dann ausliefern; beim ersten Lauf des
  Ziehens kommt geomforms1 ins Register (§47.11).
- **Sätze für Daten, die keine Bilder sind**: „Entwickeln“ und die Datenseite sprechen von
  Bildern, auch wo `x` andere Zahlen sind (§47.10).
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
- **`Cross-Origin-Resource-Policy`** aus derselben Prüfung (§42.4 Nr. 2) fehlt im Netz noch;
  `Permissions-Policy` und `Content-Type` für `.npz` und `.whl` sind seit dem 2026-11-22 da
  (B51 im Server-Repo). Für Trusted Types auf den Seiten hat `web/develop.js` seine Policy
  `compete-worker` (§42.8 Nr. 32); die Kopfzeile ist Sache der Server-Sitzung.
- **Ein Smoke-Test im Browser**, der die laufende Seite misst (fremde Anfragen, Konsole, Prüf-,
  Entwickeln- und Datenseite); die Audit-Matrix des Playbooks (§4) führt ihn als fehlend.
- **Tags zum Versionsschema**: Wir stehen bei 0.1.0 ohne Tag; der Schnitt zur veröffentlichten
  1.0.0 kommt nach deinem Wort voraussichtlich bei 0.9.0.
