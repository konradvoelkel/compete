# Offen

Nur Offenes. Was erledigt ist, fliegt hier raus; größere Änderungen stehen in `CHANGELOG.md`,
Entscheidungen in `DEVELOPMENT_PLAN.md`.

## Wartet auf Konrad

11. **Bilder ansehen, Platz 1 auf der Startseite, „Einreichen“** (`DEVELOPMENT_PLAN.md` §32,
    deine Nachrichten vom 2026-11-19). Gebaut und lokal geprüft. Von dir:
    - **Committen und ausliefern**, Dienst und Website zusammen (der Auswerter rendert die
      Seiten des Wettbewerbs und jetzt auch die Startseite).
    - **Dein Wort in der Server-Sitzung** für zwei Zeilen der Rolle (§32.5): die Zeile der
      Prüfseiten auf `/*/data/`, und `/` und `/en/` aus dem Baum des Auswerters. Ohne die
      erste zeigt die Datenseite im Netz kein Durchblättern, ohne die zweite die Startseite
      keinen Namen. Die Reihenfolge gegenüber dem Ausliefern ist gleich.
    - **Die Festlegungen der Sitzung lesen** (§32.1 bis §32.3): der Browser lädt die 9,3 MB
      erst auf einen Knopf; „Daten“ ist auf der Startseite ein Link geblieben; das Hauptwort
      „Abgabe“ bleibt, nur das Verb heißt „einreichen“.
    - **Die Nutzungsbedingungen** sagen „öffentlich … auf der Bestenliste“ und nennen die
      Startseite nicht (§32.4). Der Datenschutztext nennt sie. Reicht dir das, oder soll eine
      neue Fassung der Bedingungen her?
10. **„Entwickeln“: Editor, `train` und `predict` im Browser** (`DEVELOPMENT_PLAN.md` §27, §28,
    deine Vorstellung vom 2026-11-18; in der Vorschau im Netz). Von dir:
    - **Das Rechenwerk lesen** (§28, dein „Hier“): `web/npkernels.py` führt tinygrads Kernels
      mit numpy aus. Ein Netz 1024-64-2 lernt in Pyodide auf allen Bildern in 13 s je
      Durchgang (vorher über eine Stunde). **Ein Faltungsnetz bleibt langsam:** 1,8 s je
      Schritt mit 128 Bildern, also ein Durchgang in der Zeitgrenze. Ob das für die Vorlesung
      reicht oder der nächste Hebel (§28.5) gebaut werden soll, entscheidest du.
    - **Die Festlegungen der Sitzung lesen** (§27.5): eigene Seite statt Abgabeseite, ein
      `<textarea>` statt Ace (kein Highlighting), eine Datei `model.py`, `x` als float32 in
      (n, Höhe, Breite) zwischen 0 und 1, `predict` gibt Klassen als ganze Zahlen zurück, der
      Code bleibt im `sessionStorage` des Tabs. Dazu §26.7: Der Schalter hängt an `STAGING`.
    - **Vor der öffentlichen Fassung:** die Lizenztexte für Pyodide, CPython, numpy, tinygrad
      und den Shim auf der Seite, und der Datenschutztext, der den Lauf im Browser nennt und
      was der Browser sich merkt: den Code und die Übergabe im `sessionStorage`, den Teamnamen
      im `localStorage` (seit dem 2026-11-19, dein Wunsch). Unter `/srv/compete/www` liegen dann 29 MB mehr, auch in der
      Sicherung.
    - **Ein neueres Pyodide messen?** (§31.4) Aktuell ist 314.0.8 mit Python 3.14.2 und numpy
      2.4.6; wir haben 0.26.4 mit Python 3.12.1 und numpy 1.26.4. Erwartung: ein Zehntel bis
      ein Fünftel schneller, nicht mehr, solange numpy dort kein schnelleres BLAS hat (nicht
      geklärt). Messen heißt rund 30 MB herunterladen und tinygrad 0.14.0 unter Python 3.14
      erproben; dafür brauche ich dein Wort.
0. **Der neue Vertrag der Abgabedatei** (`DEVELOPMENT_PLAN.md` §25, deine Vorgabe vom
   2026-11-18): `index,class` mit Zahlen, seit dem 2026-11-18, 10:13 im Netz. Von dir:
   - **Die Festlegungen der Sitzung lesen** (§25.2). Dein Text ließ die Ränder offen, gewählt
     ist überall das Strenge: Kopfzeile ohne Leerzeichen, keine Byte-Order-Mark, LF oder CRLF,
     Reihenfolge frei, keine führenden Nullen, keine Leerzeile am Ende, und für die Regression
     kein `NaN` und kein `inf`.
1. **Der Server wertet seit dem 2026-11-18, 11:50 selbst aus** (`DEVELOPMENT_PLAN.md` §24.11).
   Was davon bei dir liegt:
   - **Den Absatz „Wo ausgewertet wird“ im Datenschutztext lesen.** Er steht seit 11:27 in der
     Server-Fassung im Netz (`texte/datenschutz-auswertung-server.html`) und sagt unter anderem,
     dass niemand eine Abgabe vorher ansieht und der Teamname ungeprüft erscheint.
   Bei der Server-Sitzung steht außerdem aus, mit deinem Wort dort: `/api/health` in die Wache.
   Von dir zu lesen und zu entscheiden:
   - **Die Nutzungsbedingungen** (`texte/nutzungsbedingungen.html`). Ein Entwurf in einfacher
     Sprache nach dem Muster von hAInrich2, **nicht juristisch geprüft**. Deine vier Punkte
     stehen darin; ob das „rechtssicher“ ist, kann ich nicht beurteilen.
   - **Die verborgenen Labels sichern.** `geomforms1/data/ground_truth.csv` und
     `ground_truth.seed.json` gibt es genau einmal, auf diesem Rechner, gitignored. Gehen sie
     verloren, kann niemand mehr bewerten. Wohin die Kopie kommt, entscheidest du; ins Depot
     gehört sie nicht. Eine zweite Fassung liegt seit dem 2026-11-18 in `.dev/redrawn` (der neu
     gezogene Satz; `tools/dev.py reset` löscht ihn), die Labels in der alten Schreibweise unter
     `geomforms1/data/retired/`. Beides ist dieselbe Platte und keine Sicherung. Mit §24 liegen die Labels auch auf dem Server, der Seed nicht; ob das
     Verzeichnis dort in die Sicherung kommt, ist deine Entscheidung bei der Rolle.
   - **Die Absätze im Datenschutztext zur Abgabe** (`texte/datenschutz-abgabe-an.html`), als
     Vorschau im Netz und von dir nicht gelesen. Sie sagen zwei Dinge zu, die du dann halten
     musst: Löschen auf Wunsch auch aus der Versionsgeschichte des Depots, und dass der Zustand
     des Dienstes mit dem Ende des Wettbewerbs gelöscht wird.
   - **GitHub ohne Vertrag zur Auftragsverarbeitung?** GitHubs Data Protection Agreement ist Teil
     des „GitHub Customer Agreement“; ob ein kostenloses persönliches Konto darunter fällt, habe
     ich nicht klären können. Der Text nennt GitHub deshalb als Ort und die USA als Land, aber
     nicht als Auftragsverarbeiter. Das ist eine Rechtsfrage, keine technische.
   - **Kein Schutz gegen Force-Push** (§19.9): Rulesets verlangt GitHub auf einem privaten Depot
     erst mit GitHub Pro. Hinnehmen oder Pro; öffentlich wird das Depot nach §20.1 nicht.
   - **Die sieben Festlegungen der Sitzung** aus §19.3, vor allem: eine Abgabe ist ein eigenes
     Verzeichnis im Depot (teuer zu ändern, sobald es Abgaben hat).
2. **Label-Probing: über den Rang bleibt jedes Label erratbar** (`DEVELOPMENT_PLAN.md` §30.3).
   Die Bestenliste zeigt Accuracy und Macro-F1 auf 2 000 der 4 000 Testbilder und ordnet nach
   allen, wie du es vorgegeben hast. Wer zwei Teamnamen benutzt und eine Abgabe in einem Label
   ändert, sieht am Platz gegenüber der anderen, ob es besser wurde, auch für die verborgene
   Hälfte. Deine Vorgabe schließt den bequemen Weg über die Zahl, nicht diesen. Dicht wäre es
   erst, wenn bis zum Ende auch nach der gezeigten Hälfte gereiht und die Reihenfolge nach
   allen erst am Schluss gezeigt wird. Dein Wort.
3. **Rechtstexte freigeben** (`texte/impressum.html`, `texte/datenschutz.html`). Entwürfe nach `assess`, seit dem
   2026-11-17 als Vorschau im Netz. Übernommen ist der Satz „privat, keine Verbindung zur HHU“; die Startseite nennt zugleich die
   HHU als Ort der Vorlesung. Die Anschrift in `site/site.env` folgt dem
   Muster der Geschwister und ist nicht bestätigt. Danach `RECHTSTEXTE_FREIGEGEBEN` setzen und die
   Seite in `~/files/work/RECHTSTEXTE.md` § 2 eintragen.
5. **Farbton 295** bestätigen oder einen eigenen aus dem Ledger vergeben (`DEVELOPMENT_PLAN.md` §1.9).
   Dazu das **Logo ansehen** (`web/brand/`, lokal mit `uv run python tools/dev.py serve`): Treppchen
   vor einem Dreieck nach deiner Vorgabe, Proportionen und Töne von einer Sitzung gewählt.
6. **Deutsche Texte gegenlesen.** Die deutsche Fassung der Oberfläche hat eine Sitzung geschrieben
   (`STRINGS` in `tools/sitelib.py`, `TEXT` in `geomforms1/evaluate.py`). Dabei drei Vorgaben, die du
   kippen kannst (`DEVELOPMENT_PLAN.md` §1.8): Dezimalkomma auf der deutschen Seite, `x-default`
   englisch, die Adressen `/geomforms1/` und `/geomforms1/en/`.

7. **Einreichdienst: die offenen Punkte aus §14 entscheiden.** `DEVELOPMENT_PLAN.md` §2–§17 hält
   fest, was du am 2026-11-17 festgelegt hast; §19 ist der erste Bau davon. Offen sind in §14 die
   Punkte 2 (Größe des echten Testsatzes), 3 (Toleranzen der Gewinnerprüfung), 8 (Label-Probing),
   11 (Einzelheiten des Grandfatherings), 16 (wo der Sampler lebt) und 19 (Sprache der
   Prüfmeldungen). Vor dem
   Weiterbauen lesen: **§16.3**, ein Seed ist ein Rezept, eine Datei ist die Wahrheit.

9. **Das Löschen zu Ende bringen** (`DEVELOPMENT_PLAN.md` §23). Ausgeliefert ist seit dem
   2026-11-18, 04:09 alles, was dieses Depot dazu liefert (`bc46e39`, mit der Korrektur am
   Hauptbuch aus §23.10): Mülleimer bei dir, „alles von diesem Team“, der Worker, der folgt,
   Aufträge ausführt und das Hauptbuch nachzieht. Von
   deinem Rechner aus kannst du löschen. **Im Netz hat die Seite noch keinen Mülleimer:** Den
   schaltet erst die Rolle ein. Von dir:
   - **Die Rolle `compete`** (§23.7), dein Wort bei der Server-Sitzung; dort steht ein Teil als
     B43. Ohne sie hat die Seite im Netz keinen Mülleimer, und der Server folgt einem Löschen von
     deinem Rechner erst mit der nächsten Abgabe. Gebraucht: ein Verzeichnis für die Aufträge,
     `POST` durch Caddy mit `form-action 'self'`, der Worker startet auf einen Auftrag und nach
     der Uhr, und er darf ins Hauptbuch schreiben.
   - **Das Passwort der Moderationsseite** ist dann der Schlüssel zum Löschen, nicht nur zum
     Lesen.
   - **GitHub** kann einen gelöschten Commit über seine Kennung noch vorhalten; endgültig
     entfernt ihn der Support. Ob du das bei einer echten Löschbitte verlangst, entscheidest du.
   - **GitHub hält den gelöschten Commit noch vor, das ist jetzt gemessen.** Du hast die Abgabe
     von 01:15 gelöscht (auf welchem Weg, hast du nicht gesagt); im Zweig `submissions` steht sie
     nicht mehr. Über seine Kennung `3bbc5ea` gab GitHubs API den Commit am 2026-11-18 gegen 04:18 weiter heraus.
     Für dein eigenes Testteam ist das gleich; bei einer echten Löschbitte ist es der Punkt, an
     dem nur der GitHub-Support hilft.
   - **Die Texte der Löschseiten** hat nur die Sitzung gelesen (`SAYS` in `service/mod.py`).

8. **Die Moderationsseite im Netz ansehen** (`DEVELOPMENT_PLAN.md` §22). Seit dem 2026-11-18,
   02:53 liegt `service/mod.py` auf dem Server und `compete-mod` läuft; unter
   `https://compete.konradvoelkel.com/geomforms1/mod/` fragt Caddy nach der Anmeldung. Dahinter
   hat sie noch niemand gesehen:
   - **Anmelden und ansehen**, du, mit dem Passwort aus der Rolle: die Liste (darin die Abgabe
     des Teams „test“ von 01:15) und eine Abgabe mit ihren Dateien.
   - **Den Satz im Datenschutztext lesen** (`texte/datenschutz-abgabe-an.html`, §22.6). Der alte
     Satz, die Dateien lägen auf dem Server nur bis zur Weitergabe, stimmt seit dem Start des
     Dienstes nicht: Der Klon des Workers behält sie. Der berichtigte Satz steht seit dem
     2026-11-18, 02:53 im Netz, von dir ungelesen.
   - **Kennzahlen auf der Seite im Netz** kommen mit dem Auswerter (§24): Er schreibt die
     Tabelle auf dem Server, außerhalb der Sicherung, und `compete-mod` liest sie mit
     `--tables`. Der Schalter `MOD_TABLE` bleibt aus.
   - **Die Festlegungen der Sitzung** aus §22.2, vor allem: eine Adresse mit `?id=`, Texte nur
     deutsch, Socket-Datei statt Port auf dem Server.

## Nicht geprüft

- **Das Abgabeformular ist nicht in jedem Browser geprüft.** Über den Dateidialog hast du es
  bedient (deine Angabe vom 2026-11-18); die Sitzung hat es in Chromium mit Dateien per Skript
  und mit `curl` gemessen. Firefox und Safari schreiben ihr Formular selbst, und der Leser
  dafür ist eigener Code (`service/multipart.py`).
- **Der Stand der Cloud-Sitzung ist nicht eins zu eins nachgestellt.** Die acht Testabgaben von dort
  liegen hier nicht vor; die Tests hier sind neu geschrieben.
- **Die Seite ist nur in Chromium angesehen**, nicht in Firefox oder Safari und auf keinem echten Handy.
- **Die Rechtstexte hat niemand außer der Sitzung gelesen.**
- **Ob eine abgewiesene Anmeldung an der Moderationsseite eine Zeile mit Adresse in Caddys
  Journal hinterlässt, ist nicht gemessen** (§22.7). Die Seite selbst lief hinter Caddy (deine
  Angabe vom 2026-11-18); die Sitzung hat sie nur in Chromium und nur lokal angesehen.

- **Vom ersten Lauf des Auswerters auf dem Server** (§24.11) sind die Kennzahlen auf der
  Moderationsseite im Netz nicht gesehen (nur mit deiner Anmeldung). Dort stehen auch die
  Zahlen auf allen Testfällen neben denen der gezeigten Hälfte (§30); dass die Bestenliste im
  Netz die der Hälfte trägt, ist von außen nicht zu sehen und nur durch die Tests gehalten.
- **Seit dem Ausliefern vom 2026-11-19, 00:50 ist keine Abgabe eingegangen** (§31.6). Der
  Dienst lief nach dem Neustart, der Auswerter hat die vier vorhandenen Abgaben neu bewertet;
  das Formular hat danach niemand abgeschickt. Dass der Browser den Teamnamen behält, ist
  deshalb nur am lokalen Stand gesehen, in Chromium.
- **Das Rechenwerk ist nur an seinen 22 Fällen geprüft** (§28.3, §28.5). Was ein Modell
  darüber hinaus tut, rechnet entweder richtig oder fällt an den Emulator zurück und ist dann
  so langsam wie vorher; ein stiller Fehler wäre ein Fall, den die Gegenprobe noch nicht hat.
  Nicht gemessen: der Speicherbedarf im Browser bei sehr großen Batches, und ein Modell, das
  die Zeitgrenze ausreizt.
- **Zeitgrenze und Netzsperre des Läufers hält kein automatischer Test** (§31.3): Beides
  geschieht im Browser (`worker.terminate()` in `web/develop.js`, `connect-src 'self'` am
  Skript des Workers) und ist am 2026-11-19 von Hand am lokalen Stand gesehen, in Chromium.
  Ebenso die Prüfseite und das Formular im Browser: Getestet sind Validator, Dienst und
  Läufer darunter, nicht die Skripte der Seiten.
- **Die Datenseite und die neue Startseite sind nur lokal und nur in Chromium gesehen**
  (§32.6), nicht im Netz, nicht in Firefox oder Safari, auf keinem echten Handy. Was das
  Skript zeichnet, hält kein automatischer Test; was es aus der Datei liest, schon. Dass die
  Seite ohne ihr Skript nur das Durchblättern verliert, ist gebaut, aber nicht gesehen.
- **„Entwickeln“ hat die Sitzung nur in Chromium gesehen** (§27.7, §29.1, §31.6), lokal und
  im Netz. Der Knopf „Kopieren“ ist nur mit leerem
  Editor geklickt (in die Zwischenablage hat die Sitzung nichts gelegt). Nicht in Firefox oder
  Safari (ob sie den Worker an die CSP seines eigenen Skripts halten wie Chromium, ist nicht
  gemessen), nicht über den Dateidialog, „Code als Datei speichern“ ist nicht geklickt, und im
  Browser lief kein Modell bis an die Zeitgrenze. Das erste Laden ist für den Stand vom
  Nachmittag über deine schnelle Leitung gemessen (rund 18 MB und 9,3 MB Bilder), mit dem Shim
  und sqlite3 sind es gut 3 MB mehr. `web/develop.js` und `web/handover.js` haben keinen
  automatischen Test; das Depot hat keinen Browser in seinen Tests.
- **Neunzehn Tests laufen nur, wo `vendor/pyodide/` liegt**, also nicht in der CI, und ein Skip
  liest sich wie ein Erfolg (§26.5, §27.7, §28.3): alles, was ein Modell wirklich in Pyodide
  laufen lässt, und die ganze Gegenprobe des Rechenwerks gegen den Emulator. Der Workflow
  bräuchte einen Schritt, der Pyodides Dateien nach Hash holt, und den torch-Shim dazu; der
  kommt aus `futurecoder` und ist von der CI aus nicht zu erreichen.

## Noch zu bauen

- Open-Graph-Karte je Seite, erzeugt und nicht gezeichnet (Playbook §3.10). Ohne sie ist ein
  geteilter Link eine nackte Adresse.
- `/.well-known/security.txt` samt Ausnahme im Caddy-Block, `sitemap.xml` für die öffentliche
  Fassung.
- Englische Fassung von Impressum und Datenschutz, sobald die deutsche freigegeben ist.
- Deutsche Meldungen im Validator (`tools/validate.js --lang de`), falls gewünscht. Der Paritätstest
  müsste dann beide Sprachen fahren. Mit der Prüfung im Browser (`DEVELOPMENT_PLAN.md` §18.4) wird
  das dringender: Dort sind die Meldungen sichtbarer Text auf einer deutschen Seite.
- `hreflang` auch in der `sitemap.xml`, wenn es sie gibt.
- **Zum Start der öffentlichen Fassung: die Sitemap in der Search Console einreichen.** Die
  Property `sc-domain:compete.konradvoelkel.com` gibt es seit dem 2026-11-17; eingereicht ist
  nichts, weil die Vorschau nicht indexierbar ist und es keine `sitemap.xml` gibt.
- **Eine Regression oder mehr als zwei Klassen werten** (§25.2). Der Vertrag und beide Prüfer
  kennen sie; Metrik, Richtung der Rangfolge und die Spalten der Bestenliste kommen mit dem
  ersten Wettbewerb dieser Art, in dessen eigener `evaluate.py`.
- **`history.follow()` verträgt kein `git fetch` von Hand** (§24.11). Es hält den Klon für einen
  mit eigenen Commits, sobald jemand vor ihm geholt hat, und `tools/moderate.py` wertet dann
  nicht mehr aus. Entweder erkennt es den Fall (was der Klon voraus hat, stand einmal auf dem
  Zweig) oder die Meldung sagt, wie man ihn behebt.
- **`tools/moderate.py` abbauen** (deine Antwort vom 2026-11-18: bei dir wird nicht mehr
  ausgewertet, §30.4). Der Bau liest die Tabelle `geomforms1/data/scores.json` nicht mehr; das
  Werkzeug kann sie noch schreiben, und der lokale Probierstand benutzt seinen Tisch mit den
  zwei Knöpfen. Die alte Datei liegt noch auf deinem Rechner und kann weg.
- Am Abgabeweg (`DEVELOPMENT_PLAN.md` §19.4): Verwerfen nach der Zählgrenze 1000 und der
  Platzgrenze; der statische Prüfer.
- An der Moderationsseite (§22.4): Der Stand im Netz hinkt nach dem Verwerfen, bis die nächste
  Abgabe eintrifft, weil der Worker nur mit voller Schlange holt (ein Lauf, der nur holt, und in
  der Rolle eine Uhr dafür); die zwei Knöpfe aus §6 samt Protokollanzeige.
- `tools/moderate.py` als Kommando liest die Abgaben über Pfade und folgt dabei Links. Ein Link an
  der Stelle von `submission.csv` würde die Labels als fehlerfreie Abgabe bewerten; dazu braucht
  es Schreibrecht am Abgabe-Depot. Die Seite prüft den Klon vorher (`Desk.sound`), das Kommando
  ohne `--serve` nicht.
- Was die Audit-Matrix des Playbooks (§4) für compete als fehlend führt und hier sonst nirgends
  steht: ein Smoke-Test im Browser, der die laufende Seite wiederholt misst (fremde Anfragen,
  Konsole, Prüfseite), `SECURITY.md`, Tags zum Versionsschema (wir stehen bei 0.1.0; der
  Schnitt zur veröffentlichten 1.0.0 kommt nach deinem Wort voraussichtlich bei 0.9.0).
