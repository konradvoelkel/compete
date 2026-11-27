# Offen

Nur Offenes. Was erledigt ist, fliegt hier raus; größere Änderungen stehen in `CHANGELOG.md`,
Entscheidungen in `DEVELOPMENT_PLAN.md`.

## Vor der Übergabe des Links an die Studierenden

Die Seite selbst ist fertig: öffentlich, Abgabe, Auswertung auf dem Server, Moderation, in
Chromium, Firefox und WebKit gegen das Netz geprüft (§49.4). Was davor noch steht, der Reihe
nach; fast alles braucht deine Hand oder dein Wort.

### Muss

1. **Eine echte Abgabe von dir aus dem Browser, im Netz** (§42.8 Nr. 30, §43.1). Seit dem
   2026-11-22 weist der Dienst ein Formular von einer fremden Seite ab, seit dem 2026-11-23
   verlangt er die Nutzungsbedingungen vom 23.11.2026; seitdem ist keine echte Abgabe
   durchgelaufen, nur die Tests im Probierstand. Danach die Abgabe auf ihrer Seite der Moderation
   ansehen (beide Zahlenpaare, §30, und seit §49.3 der statische Prüfer über dem Code) und mit
   dem Mülleimer wieder löschen, wenn sie nicht stehen bleiben soll.
2. **Welche Wettbewerbe die Studierenden sehen.** Öffentlich sind heute drei: `geomforms1`
   („Dreiecke gegen Quadrate“), `geomforms0` („Formen erkennen“) und `area51` („Die Fläche des
   Dreiecks“, Regression). Das Kürzel steht in jeder Adresse und lässt sich nicht ändern; wenn
   `area51` nach Test klingt, jetzt verdecken oder löschen und unter einem anderen Kürzel neu
   anlegen. Auf jeder Bestenliste steht eine Abgabe „Beispiel“: als Grundlinie stehen lassen oder
   löschen.
3. **GitHub als Ort der Abgaben, die Rechtsfrage.** Mit dem Link
   gehen echte Teamnamen und echter Code in ein Depot in den USA:
   - Ohne Vertrag zur Auftragsverarbeitung? Ob ein kostenloses persönliches Konto unter GitHubs
     Data Protection Agreement fällt, ist nicht geklärt; der Datenschutztext nennt GitHub
     deshalb als Ort und die USA als Land, nicht als Auftragsverarbeiter.
   - Kein Schutz gegen Force-Push (§19.9): Rulesets gibt es auf einem privaten Depot erst mit
     GitHub Pro. Hinnehmen oder Pro.
   - Ein gelöschter Commit bleibt über seine Kennung abrufbar (gemessen am 2026-11-18, §23);
     endgültig entfernt ihn nur der Support. Ob du das bei einer echten Löschbitte verlangst.
4. **Wann ein Wettbewerb endet.** Der Datenschutztext sagt, die Einträge des Dienstes bleiben,
   „bis der Wettbewerb abgeschlossen und sein Zustand gelöscht ist“, und die Gewinnerlösung kann
   „am Ende eines Semesters oder Jahres“ veröffentlicht werden. Ein Ende steht nirgends: ein Datum
   festlegen, es in der Ankündigung nennen, und für den Tag danach planen, was gelöscht wird
   (Zustand auf dem Server, Depot der Abgaben, Gewinnerprüfung §9).
### Sollte

5. **Zwei Festlegungen zum Verwerfen lesen** (§50, seit dem 2026-11-27, 14:11 im Netz):
   - Die Grenze von fünf gilt je Team über alle Durchläufe, und der laufende geht vor (§50.2).
     Startest du einen zweiten Durchlauf, verschwindet ein Team von der alten Bestenliste, sobald
     es im neuen vier gültige Abgaben hat.
   - Der Datenschutztext sagt „die übrigen verwirft der Verantwortliche, wenn er das Depot
     aufräumt“. Das bleibt wahr; genauer wäre „nach jeder Auswertung“. Ein geltender Text, also
     nur auf dein Wort und mit `~/files/work/RECHTSTEXTE.md`.
6. **Label-Probing: über den Rang bleibt jedes Label erratbar** (`DEVELOPMENT_PLAN.md` §30.3).
   Die Bestenliste zeigt die Zahlen auf 2 000 der 4 000 Testbilder und ordnet nach allen, wie
   du es vorgegeben hast. Wer zwei Teamnamen benutzt und eine Abgabe in einem Label ändert,
   sieht am Platz, ob es besser wurde, auch für die verborgene Hälfte. Dicht wäre es erst, wenn
   bis zum Ende nach der gezeigten Hälfte gereiht und die Reihenfolge nach allen erst am Schluss
   gezeigt wird. Für einen freiwilligen Wettbewerb ohne Preise kann man es hinnehmen.
7. **Die Seiten einmal lesen wie jemand aus dem Kurs:** Startseite, eine Wettbewerbsseite mit den
   Spielregeln (§14), „Entwickeln“, die Abgabeseite, „Über“ (§36). Das ist das Review der
   deutschen Texte, das bisher auf „später“ stand (§43 Nr. 2, Nr. 7). Aus der Durchsicht vom
   2026-11-27 (§51), alles Inhalt und deine Wahl:
   - Die Startseite sagt nicht, was das hier ist und wie man anfängt; ein, zwei Sätze oben.
   - Die Kurzbeschreibungen der Wettbewerbe (Moderationsseite) sind uneinheitlich: einmal mit
     Punkt, zweimal ohne; englisch „Metric: accuracy.“ neben „Metric: Accuracy“.
   - Die Reihenfolge geomforms1, geomforms0, area51; als Steigerung läge geomforms0 vorn.
   - Die Bestenlisten nennen Zeiten in UTC, die Regeln zählen den Berliner Tag.
8. **Einmal auf einem echten Handy und in echtem Safari.** Die Tests laufen in Playwrights
   Chromium, Firefox und WebKit; WebKit ist die Engine von Safari, nicht Safari, und keiner der
   drei ist ein Handy. Am meisten hängt daran bei „Entwickeln“ (rund 50 MB beim ersten Lauf, der
   Speicher eines Handys ist nicht gemessen) und beim Formular. Die Dialoge von `/mod/` (§45.1)
   brauchen Firefox ab 144 und Safari ab 26.2.
9. **Die Ankündigung** (die Sitzung schreibt dir einen Entwurf, wenn du willst): der Link;
   freiwillig und ohne Preise, wie die Spielregeln sagen; ein Teamname ohne Klarnamen; ein
   Desktop-Browser ist der sichere Weg, „Entwickeln“ lädt beim ersten Lauf rund 50 MB; zehn
   Abgaben je Tag und Team; das Ende aus Nr. 4.
10. **Unmittelbar vorher der Smoke-Test** in allen drei Browsern (`tools/smoke.py --browsers
    chromium,firefox,webkit`, drei Minuten).

### Nicht nötig dafür: das Repo öffentlich machen

Die Studierenden brauchen nur die Seite. Was sie zum Mitmachen brauchen, liefert sie schon aus:
den Validator, den Harness, das Skript für zu Hause und die fünf Zeilen des Vergleichs. Nicht
öffentlich werden darf in jedem Fall das **Depot der Abgaben** (`compete-submissions`): Seite und
Datenschutztext sagen „Das Depot wird nicht veröffentlicht“. Für das Code-Repo `compete` ist es
deine Entscheidung, am ehesten zum Blogbeitrag. Durchgesehen am 2026-11-27, 95 Commits:
- **Unbedenklich:** keine Datei mit Labels, Seeds oder lokaler Umgebung in der ganzen Geschichte,
  keine Adresse des Servers, eine Autorenadresse auf deiner Domain; MIT steht in `LICENSE`. Die
  gezeigte Hälfte (§30) hängt an einem Hash über alle Labels, offener Code schwächt sie nicht.
- **Zu entscheiden:** Die Generatoren in `vorlagen/` sind die Verteilungen aller drei Wettbewerbe,
  soweit du sie auf der Moderationsseite nicht geändert hast. Öffentlich hieße: Jeder kann
  beliebig viele Trainingsbilder genau dieser Verteilung ziehen. Die Testsätze bleiben geheim,
  ihre Seeds liegen nur auf dem Server.
- **Zu entscheiden:** `DEVELOPMENT_PLAN.md`, `TODO.md` und `CLAUDE.md` sind Arbeitsnotizen, mit
  dem ganzen Aufbau des Servers; ob sie so hinausgehen oder ein öffentlicher Stand ohne sie.
- **Vorher:** ein Scanner für Geheimnisse über die ganze Geschichte (etwa gitleaks); die Suche
  von heute war eine nach Mustern, keine vollständige.

## Wartet auf Konrad

### Tun

- **Die Festlegungen in §47.8** lesen: ein Seed je Durchlauf, Spaltennamen, Hamming-Accuracy,
  MSE, Klartext statt HTML, Grenzen des Generators. Dazu aus §43.8 die Fläche des ganzen
  Dreiecks auch hinter einem Kreis.
- **Die Festlegungen in §40.2** ansehen, vor allem, ab wann ein Durchlauf gilt, und dass
  „Durchlauf 1“ schon jetzt auf den Seiten steht.

### Lesen und freigeben

- **Die Seite „Über“** (§36, im Netz seit dem 2026-11-19): Ihre Sätze sagen, was technisch
  geschieht und was nicht läuft, und die Sitzung hat sie geschrieben.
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

- **Ob die Browser-Tests im Hook jetzt unter Last halten** (§52): Die Wartezeiten sind 30 s statt
  5 und 10 s, und ein künstlich verzögerter Server zeigt, dass genau das den Ausfall abfängt. Die
  eigentliche Ursache vom 2026-11-27 ist nicht festgehalten, und nachstellen ließ sie sich mit
  Rechenlast allein nicht. Kippt wieder einer, die ganze Ausgabe des Hooks lesen.
- **Ein echtes Verwerfen im Netz** (§50): Seit dem 2026-11-27, 14:11 eingeschaltet, aber jede
  Liste war bisher leer. Das erste kommt mit der sechsten Abgabe eines Teams; dann im Depot ein
  Commit „… verworfen“, auf der Moderationsseite fünf Abgaben des Teams, das Hauptbuch mit einer
  weniger.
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
- **Eine Abgabe seit den Auslieferungen vom 2026-11-19:** Team `test123` um 12:07 UTC, über
  das Formular angekommen, bewertet und auf der Bestenliste (Platz 2, gleichauf mit
  „Codebeispiel“). Im Netz ungesehen bleiben: ob der Browser den Teamnamen behält (wenn die
  Abgabe deine war, hast du es gesehen), und ein Wechsel auf Platz 1 der Startseite.
- **Ob eine abgewiesene Anmeldung an der Moderationsseite eine Zeile mit Adresse in Caddys
  Journal hinterlässt** (§22.7), ist nicht gemessen.
- **Dass die Bestenliste im Netz die Zahlen der gezeigten Hälfte trägt**, ist von außen nicht
  zu sehen und nur durch die Tests gehalten.
- **Im Browser getestet sind zehn einfache Abläufe** (`tests/test_browser.py`, §43.3), im Hook
  und in der CI nur in Chromium, Firefox und WebKit von Hand (`COMPETE_BROWSERS`, §49.1). Von Hand gesehen und von keinem Test gehalten: die Netzsperre des Läufers
  im Browser (unter Node getestet), die Moderationsseite. Nie geklickt: „Kopieren“ bei
  gefülltem Editor (Zwischenablage), „Code als Datei speichern“, der Dateidialog auf
  „Entwickeln“. Seit §46 hat ein Lauf keine Grenze, aber keiner lief im Browser länger als ein
  paar Minuten: Speicher und Drosselung über Stunden sind nicht gemessen.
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

- **„erst train“ und die Uhr erst mit `train()`** (§53): Heute erscheinen beide, sobald Pyodide
  geladen ist, rund zwölf Sekunden vor `train()`, solange torch noch lädt. Nur `web/develop.js`:
  bei `state` weiter „wird geladen“, bei der Phase `train` Satz und Uhr.


- **Sätze für Daten, die keine Bilder sind**: „Entwickeln“ und die Datenseite sprechen von
  Bildern, auch wo `x` andere Zahlen sind (§47.10).
- **`tools/moderate.py` abbauen** (deine Antwort vom 2026-11-18: bei dir wird nicht mehr
  ausgewertet, §30.4). Daran hängt:
  - **Das Verwerfen nach der Zählgrenze 1000 und der Platzgrenze** (§19.4); das nach dem Deckel
    je Team macht seit §50 der Server.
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
