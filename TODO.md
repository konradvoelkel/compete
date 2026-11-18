# Offen

Nur Offenes. Was erledigt ist, fliegt hier raus; größere Änderungen stehen in `CHANGELOG.md`,
Entscheidungen in `DEVELOPMENT_PLAN.md`.

## Wartet auf Konrad

0. **Der neue Vertrag der Abgabedatei** (`DEVELOPMENT_PLAN.md` §25, deine Vorgabe vom
   2026-11-18): `index,class` mit Zahlen, seit dem 2026-11-18, 10:13 im Netz. Von dir:
   - **Die Festlegungen der Sitzung lesen** (§25.2). Dein Text ließ die Ränder offen, gewählt
     ist überall das Strenge: Kopfzeile ohne Leerzeichen, keine Byte-Order-Mark, LF oder CRLF,
     Reihenfolge frei, keine führenden Nullen, keine Leerzeile am Ende, und für die Regression
     kein `NaN` und kein `inf`.
   - **Die eine Abgabe im Depot** (dein Testteam „Sample“, 04:16) ist im alten Format und steht
     jetzt auf der Seite im Netz unter „Abgelehnte Abgaben“, mit Namen, Zeit und Grund. Der
     Mülleimer nimmt sie heraus (bei dir: `tools/moderate.py --serve`), danach neu bauen und
     `site/deploy.sh`.
   - **Der Absatz „Wo ausgewertet wird“ im Datenschutztext** steht seit 10:13 im Netz
     (`texte/datenschutz-auswertung-rechner.html`), von dir ungelesen.
1. **Auswerten auf dem Server einschalten** (`DEVELOPMENT_PLAN.md` §24, deine Entscheidung vom
   2026-11-18: automatisch nach jeder Abgabe, und die Bestenliste folgt). Der Code liegt seit dem
   2026-11-18, 10:12 auf dem Server, **ausgewertet wird dort noch nicht**: Es fehlen diese
   Schritte, jeder mit deinem Wort:
   - **Die Rolle `compete`** bekommt den Auswerter (§24.5), dein Wort bei der Server-Sitzung:
     eine Einheit `compete-score` mit eigenem Benutzer und ohne Netz, zwei Verzeichnisse zum
     Schreiben, Caddy nimmt die drei Dateien der Bestenliste aus dem Verzeichnis des Auswerters.
     Dort als B44 geführt, mit der Bestenliste außerhalb der Sicherung (deine Entscheidung
     dort, nach ihrer Nachricht). Polars lädt in ihrer VM unter `ProcSubset=pid` (§24.10).
   - **Die Labels auf den Server bringen**, du selbst, an den Ort, den die Rolle nennt
     (`geomforms1.csv`). Kein Skript dieses Depots fasst sie an; der Seed bleibt hier.
   - **Den Schalter setzen** (§24.4), an dem Tag, an dem der Auswerter läuft: `BOARD=server` in
     `site/site.env`, bauen, `site/deploy.sh`. Dann sagt der Datenschutztext, dass der Server
     auswertet. Einmal `site/deploy-app.sh` dazu, damit `compete-score` mit diesem Code läuft.
   - **Zwei Folgen, die du kennen sollst** (§24.8): Eine Kennzahl steht dann Sekunden nach der
     Abgabe im Netz (Label-Probing, Punkt 2, wird schneller), und Teamnamen erscheinen, ohne
     dass du sie vorher gesehen hast. Der Datenschutztext sagt beides, sobald der Schalter
     steht (`texte/datenschutz-auswertung-server.html`, von dir ungelesen).
   - Bis dahin gilt der alte Weg: ausgewertet wird bei dir, und die Punktetabelle
     `geomforms1/data/scores.json` liegt lokal und ist nicht committet. Ob diese Datei ins Depot
     gehört, wenn der Server selbst auswertet, ist offen.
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
   - **Ob der Generator veröffentlicht wird.** Vorgabe der Sitzung: nein, die Seite beschreibt
     die Bilder in Worten und ohne Zahlen (§21.5). Du hast dazu nichts gesagt.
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
   - **Ob `margins.csv` bleibt.** Das Feld heißt jetzt „Modell-Ausgaben“ und erklärt sich; wenn
     es dir zu viel ist, fliegt es heraus.
   - **Die sieben Festlegungen der Sitzung** aus §19.3, vor allem: eine Abgabe ist ein eigenes
     Verzeichnis im Depot (teuer zu ändern, sobald es Abgaben hat).
2. **Label-Probing.** Mit dem Auswerten auf dem Server (§24) kommt die Antwort in Sekunden statt
   nach deinem nächsten Ausliefern; das macht diesen Punkt dringender.
   Accuracy ist bei 4 000 Bildern genau k/4000, und Abgaben sind unbegrenzt. Wer
   ein Label nach dem anderen umdreht, hat nach etwa 4 000 Abgaben alle Labels; bei 500 Abgaben am
   Tag für alle zusammen sind das acht Tage. Dagegen: der Testsatz lässt sich ohne neue IDs in einen
   öffentlich bewerteten und einen zurückgehaltenen Teil teilen (`DEVELOPMENT_PLAN.md` §16.2),
   gebaut ist das nicht. Die Kontingente halten es nicht auf, und zwar absichtlich (§4.6).
3. **Rechtstexte freigeben** (`texte/impressum.html`, `texte/datenschutz.html`). Entwürfe nach `assess`, seit dem
   2026-11-17 als Vorschau im Netz. Übernommen ist der Satz „privat, keine Verbindung zur HHU“; die Startseite nennt zugleich die
   HHU als Ort der Vorlesung. Weggelassen ist der Satz aus `assess`, die Nutzung habe keinen Einfluss
   auf Prüfungen, weil das hier niemand entschieden hat. Die Anschrift in `site/site.env` folgt dem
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

- **Das Abgabeformular hat noch niemand über den Dateidialog bedient.** Gemessen ist es mit
  Chromium, das die Dateien per Skript ins Feld bekam, und mit `curl`; beide Male nur lokal.
  Firefox und Safari schreiben ihr Formular selbst, und der Leser dafür ist eigener Code
  (`service/multipart.py`).
- **Der Stand der Cloud-Sitzung ist nicht eins zu eins nachgestellt.** Die acht Testabgaben von dort
  liegen hier nicht vor; die Tests hier sind neu geschrieben.
- **Die Seite ist nur in Chromium angesehen**, nicht in Firefox oder Safari und auf keinem echten Handy.
- **Die Rechtstexte hat niemand außer der Sitzung gelesen.**
- **Die Moderationsseite lief nie hinter Caddy** (§22.7): nicht mit `basic_auth`, nicht über die
  Socket-Datei unter systemd, nicht mit den Leserechten im Klon des Workers. Ob eine abgewiesene
  Anmeldung eine Zeile mit Adresse in Caddys Journal hinterlässt, ist nicht gemessen.
  `tools/moderate.py --serve` hat das echte Depot nie gesehen, und der Schritt für `compete-mod`
  in `site/deploy-app.sh` ist nie gelaufen. Angesehen ist die Seite nur in Chromium.

- **Der Auswerter lief nie auf dem Server** (§24.9): nicht die Einheit, nicht die Leserechte,
  nicht Caddys Vorrang für das Verzeichnis der Bestenliste. Polars ist dort seit dem 2026-11-18,
  10:12 installiert und lädt; **gelesen hat es dort noch keine Datei**, das tut erst der
  Auswerter.
- **Auf dem Server ist seit dem Ausliefern keine gültige Abgabe eingegangen.** Gemessen ist dort
  die Ablehnung (altes Format, 422) und dass beide Dienste nach dem Neustart stabil laufen. Die
  gültige Abgabe bis zum Push hat die Server-Sitzung in ihrer VM gesehen (§25.8), nicht auf der
  Maschine; ebenso die Tasks (dort will sie nachmessen).
- **Die Prüfseite hat noch niemand über den Dateidialog bedient** (§25.6): in Chromium, lokal
  und im Netz, mit Dateien, die ein Skript ins Feld legte; nicht in Firefox oder Safari.

## Noch zu bauen

- Open-Graph-Karte je Seite, erzeugt und nicht gezeichnet (Playbook §3.10). Ohne sie ist ein
  geteilter Link eine nackte Adresse.
- `/.well-known/security.txt` samt Ausnahme im Caddy-Block, `sitemap.xml` für die öffentliche
  Fassung.
- Eigene 404-Seite in beiden Sprachen. Bisher antwortet der Server mit leerem Körper; die Rolle
  `compete` braucht dann ein `handle_errors` wie bei hainrich2.
- Englische Fassung von Impressum und Datenschutz, sobald die deutsche freigegeben ist.
- Deutsche Meldungen im Validator (`tools/validate.js --lang de`), falls gewünscht. Der Paritätstest
  müsste dann beide Sprachen fahren. Mit der Prüfung im Browser (`DEVELOPMENT_PLAN.md` §18.4) wird
  das dringender: Dort sind die Meldungen sichtbarer Text auf einer deutschen Seite.
- `hreflang` auch in der `sitemap.xml`, wenn es sie gibt.
- **Zum Start der öffentlichen Fassung: die Sitemap in der Search Console einreichen.** Die
  Property `sc-domain:compete.konradvoelkel.com` gibt es seit dem 2026-11-17; eingereicht ist
  nichts, weil die Vorschau nicht indexierbar ist und es keine `sitemap.xml` gibt.
- **Gegen tröpfelnde Uploads: ein Puffer in Caddy** (§24.10, §25.8), in der Rolle, mit deinem
  Wort bei der Server-Sitzung. Der Web-Prozess beantwortet höchstens 32 Anfragen zugleich, und
  40 Verbindungen, die alle fünf Sekunden ein Byte schicken, hielten in ihrer VM alle Plätze:
  Keine von fünf echten Abgaben kam in 60 s an. Mit `request_buffers 600KB` vor dem Dienst kamen
  alle in 0,14 s an. Am Code hier ist dafür nichts zu tun.
- **Eine Regression oder mehr als zwei Klassen werten** (§25.2). Der Vertrag und beide Prüfer
  kennen sie; Metrik, Richtung der Rangfolge und die Spalten der Bestenliste kommen mit dem
  ersten Wettbewerb dieser Art, in dessen eigener `evaluate.py`.
- Am Abgabeweg (`DEVELOPMENT_PLAN.md` §19.4): Verwerfen nach der Zählgrenze 1000 und der
  Platzgrenze; der statische Prüfer; Variante B mit Pyodide; eine Formatprüfung für
  `margins.csv`.
- Stil nach dem EiPy-Skript, was noch fehlt (`DEVELOPMENT_PLAN.md` §24.7):
  - **Zeilenlänge 80.** Das Depot ist mit 120 geschrieben; umstellen formatiert jede Datei neu
    und gehört in einen eigenen Commit ohne inhaltliche Änderung. `geomforms1/generator.py` ist
    eingefroren (Nr. 21) und muss davon ausgenommen werden, mit Begründung in `pyproject.toml`.
  - **367 Funktionen ohne Annotationen**, 316 davon in den Tests. mypy prüft ihre Rümpfe nicht;
    mit `--check-untyped-defs` meldet es dort 21 Stellen in sechs Dateien.
  - **`COMPETITION` als Dataclass** statt als `TypedDict`, wenn du die Regel des Skripts
    wörtlich willst: 45 Stellen in ausgeliefertem Code.
- An der Moderationsseite (§22.4): Der Stand im Netz hinkt nach dem Verwerfen, bis die nächste
  Abgabe eintrifft, weil der Worker nur mit voller Schlange holt (ein Lauf, der nur holt, und in
  der Rolle eine Uhr dafür); die zwei Knöpfe aus §6 samt Protokollanzeige.
- `tools/moderate.py` als Kommando liest die Abgaben über Pfade und folgt dabei Links. Ein Link an
  der Stelle von `submission.csv` würde die Labels als fehlerfreie Abgabe bewerten; dazu braucht
  es Schreibrecht am Abgabe-Depot. Die Seite prüft den Klon vorher (`Desk.sound`), das Kommando
  ohne `--serve` nicht.
- Was die Audit-Matrix des Playbooks (§4) für compete als fehlend führt und hier sonst nirgends
  steht: ein Smoke-Test im Browser, der die laufende Seite wiederholt misst (fremde Anfragen,
  Konsole, Prüfseite), `SECURITY.md`, ein Versionsschema mit Tags.
