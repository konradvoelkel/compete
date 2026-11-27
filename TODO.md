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

## Nach der öffentlichen Fassung (§48)

- **Die Datenseite in der URL-Prüfung der Search Console ansehen** (Indexierung zulässig, Dataset
  erkannt, §41); die Rolle schickt seit dem 2026-11-26, 20:00 kein `noindex` mehr.
- **Hat die Search Console die Sitemap gelesen?** Eingereicht am 2026-11-26 um 20:30 in der Property
  `sc-domain:compete.konradvoelkel.com` (§48.1). Gleich danach stand dort „Couldn't fetch“, Typ
  „Unknown“, nichts gelesen, wie oft direkt nach dem Einreichen; mit dem Agenten von Googlebot
  antwortet sie 200. In ein, zwei Tagen sollte „Success“ mit 39 gefundenen Seiten dastehen.

## Nicht geprüft

- **Durchläufe im Netz:** Durchlauf 2 läuft seit dem 2026-11-20, 00:41 (§40.4), und eine
  Abgabe darauf steht auf der Bestenliste. Nicht gesehen: wie lange das Ziehen auf dem Server
  dauerte und wie viel Speicher es brauchte (das Journal von `compete-draw`).

- **Ob der Worker die Aussetzer zur vollen und halben Stunde jetzt übersteht** (§19.12, seit dem
  2026-11-26, 19:51): Die Server-Sitzung liest es beim nächsten Mal im Journal, mit gits Zeile.
- **Firefox warnt, dass das WebAssembly von „Entwickeln“ die alte Ausnahmebehandlung nutzt**
  (§49.4): viermal je Lauf „The WebAssembly exception handling 'try' instruction is deprecated“,
  aus Pyodide oder einem der Räder (welchem, ist nicht ermittelt). Heute läuft alles; nimmt
  Firefox die Anweisung heraus, bricht „Entwickeln“ dort ab, bis Pyodide und das torch-Rad mit
  `try_table` gebaut sind. Der Smoke-Test lässt die Warnung durch (`HARMLESS`).
- **Lizenzen in `pyodide.asm.wasm`:** Das Modul enthält die Laufzeit von Emscripten und die
  C-Bibliotheken, die CPython braucht; `LICENSES.txt` nennt nur, wo ihre Texte stehen (in der Quelle
  von Pyodide), weil die Distribution sie nicht mitbringt (§48).
- **Kein echtes Safari und kein Handy.** Seit §49.1 laufen die Browser-Tests auch in
  Playwrights Firefox und WebKit, der Smoke-Test gegen die laufende Seite ebenso (§49.4); WebKit
  ist die Engine von Safari, nicht Safari, und keiner der drei ist ein Handy. Die Dialoge der
  Übersicht von `/mod/` (§45.1) öffnen ohne Skript über `commandfor`, was Firefox erst seit 144
  und Safari seit 26.2 kann; ältere Fassungen sind nicht gesehen.
- **Eine Abgabe seit den Auslieferungen vom 2026-11-19:** Team `test123` um 12:07 UTC, über
  das Formular angekommen, bewertet und auf der Bestenliste (Platz 2, gleichauf mit
  „Codebeispiel“). Im Netz ungesehen bleiben: ob der Browser den Teamnamen behält (wenn die
  Abgabe deine war, hast du es gesehen), und ein Wechsel auf Platz 1 der Startseite.
- **Die Moderationsseite im Netz hat nur du gesehen.** Ob sie die Kennzahlen des Auswerters
  zeigt (beide Zahlenpaare, §30), und ob eine abgewiesene Anmeldung eine Zeile mit Adresse in
  Caddys Journal hinterlässt (§22.7), ist nicht gemessen.
- **Dass die Bestenliste im Netz die Zahlen der gezeigten Hälfte trägt**, ist von außen nicht
  zu sehen und nur durch die Tests gehalten.
- **Im Browser getestet sind zehn einfache Abläufe** (`tests/test_browser.py`, §43.3), im Hook
  und in der CI nur in Chromium, Firefox und WebKit von Hand (`COMPETE_BROWSERS`, §49.1). Von Hand gesehen und von keinem Test gehalten: die Netzsperre des Läufers
  im Browser (unter Node getestet), die Moderationsseite. Nie geklickt: „Kopieren“ bei
  gefülltem Editor (Zwischenablage), „Code als Datei speichern“, der Dateidialog auf
  „Entwickeln“. Seit §46 hat ein Lauf keine Grenze, aber keiner lief im Browser länger als ein
  paar Minuten: Speicher und Drosselung über Stunden sind nicht gemessen.
- **Der erste CI-Lauf mit Pyodide** (§49.2) steht aus: ob die 25 Tests, die ein Modell in Pyodide
  laufen lassen, auf dem Runner durchgehen (Node des Images, Zeit unter dem Deckel von 25
  Minuten). Zeigt sich mit dem nächsten Push.
- **Den Smoke-Test ruft niemand von selbst** (§49.4): Er läuft, wenn ihn jemand startet. Ein Job,
  den keiner liest, ist keiner (Playbook); ein Zeitplan bräuchte jemanden, der seinen Ausgang
  ansieht.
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
- **Trusted Types als Kopfzeile:** `web/develop.js` hat seine Policy `compete-worker` (§42.8
  Nr. 32); die Kopfzeile ist Sache der Server-Sitzung.
- **Die Audit-Matrix des Playbooks (§4)** führt für compete den Smoke-Test als fehlend; seit §49.4
  gibt es ihn. Die Zeile schreibt, wer die Matrix pflegt.
- **Tags zum Versionsschema**: Wir stehen bei 0.1.0 ohne Tag; der Schnitt zur veröffentlichten
  1.0.0 kommt nach deinem Wort voraussichtlich bei 0.9.0.
