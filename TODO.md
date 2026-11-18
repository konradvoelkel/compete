# Offen

Nur Offenes. Was erledigt ist, fliegt hier raus; größere Änderungen stehen in `CHANGELOG.md`,
Entscheidungen in `DEVELOPMENT_PLAN.md`.

## Wartet auf Konrad

1. **Eine Abgabe mit 4 000 Zeilen schicken und sie auswerten.** Der Weg vom Formular bis ins Depot
   hat einmal getragen: Am 2026-11-18 um 01:15 kam eine Abgabe des Teams „test“ an (CSV,
   `UMGEBUNG.md`, ein Notebook), der Worker lief, der Deploy-Key pushte (Server-Sitzung; im Depot
   nachgesehen). Von dieser Sitzung kam sie nicht. Sie hat die 200 Platzhalter-IDs von damals und
   ist gegen den Testsatz von 02:44 ungültig. Offen, du:
   `https://compete.konradvoelkel.com/geomforms1/submit/` mit einer Datei über 4 000 Zeilen,
   danach hier auswerten (`tools/moderate.py` gegen einen Klon von `compete-submissions`, Zweig
   `submissions`), bauen und ausliefern. Das Auswerten lief gegen das echte Depot noch nie.
   Bei der Server-Sitzung steht dazu aus, mit deinem Wort dort: `/api/health` in die Wache.
   Von dir zu lesen und zu entscheiden:
   - **Die Nutzungsbedingungen** (`texte/nutzungsbedingungen.html`). Ein Entwurf in einfacher
     Sprache nach dem Muster von hAInrich2, **nicht juristisch geprüft**. Deine vier Punkte
     stehen darin; ob das „rechtssicher“ ist, kann ich nicht beurteilen.
   - **Die verborgenen Labels sichern.** `geomforms1/data/ground_truth.csv` und
     `ground_truth.seed.json` gibt es genau einmal, auf diesem Rechner, gitignored. Gehen sie
     verloren, kann niemand mehr bewerten. Wohin die Kopie kommt, entscheidest du; ins Depot oder
     auf den Server gehört sie nicht.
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
2. **Label-Probing.** Accuracy ist bei 4 000 Bildern genau k/4000, und Abgaben sind unbegrenzt. Wer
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
   2026-11-18, 03:48 alles, was dieses Depot dazu liefert (`2e4ec0c`): Mülleimer bei dir, „alles
   von diesem Team“, der Worker, der folgt, Aufträge ausführt und das Hauptbuch nachzieht. Von
   deinem Rechner aus kannst du löschen. **Im Netz hat die Seite noch keinen Mülleimer:** Den
   schaltet erst die Rolle ein. Von dir:
   - **Die Korrektur am Hauptbuch ausliefern, bevor die Rolle ausgespielt wird** (§23.10):
     `service/store.py`, `service/worker.py`, `service/erasure.py`. Mit dem Stand von 03:48 und
     einer Rolle, die dem Worker Schreibrecht gibt, kann ein Löschen jede spätere Abgabe
     scheitern lassen, sobald die Datenbank einmal neu und zu eng angelegt wird. Die Rolle setzt
     die Rechte zwar selbst, aber erst beim nächsten Ausspielen.
   - **Die Rolle `compete`** (§23.7), dein Wort bei der Server-Sitzung; dort steht ein Teil als
     B43. Ohne sie hat die Seite im Netz keinen Mülleimer, und der Server folgt einem Löschen von
     deinem Rechner erst mit der nächsten Abgabe. Gebraucht: ein Verzeichnis für die Aufträge,
     `POST` durch Caddy mit `form-action 'self'`, der Worker startet auf einen Auftrag und nach
     der Uhr, und er darf ins Hauptbuch schreiben.
   - **Das Passwort der Moderationsseite** ist dann der Schlüssel zum Löschen, nicht nur zum
     Lesen.
   - **GitHub** kann einen gelöschten Commit über seine Kennung noch vorhalten; endgültig
     entfernt ihn der Support. Ob du das bei einer echten Löschbitte verlangst, entscheidest du.
   - **Den Push mit Zwang gegen das echte Depot** hat niemand ausgeführt, von keiner Seite.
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
   - **Kennzahlen auf der Seite im Netz?** Dafür müsste die Punktetabelle auf den Server, und
     `/srv` liegt in der Sicherung (§22.5). Der Schalter `MOD_TABLE` in `site/site.env` ist aus.
     Entweder nimmt die Rolle die Datei aus der Sicherung, oder der Datenschutztext sagt es
     anders, oder die Seite im Netz bleibt ohne Kennzahlen.
   - **Die Festlegungen der Sitzung** aus §22.2, vor allem: eine Adresse mit `?id=`, Texte nur
     deutsch, Socket-Datei statt Port auf dem Server.
   - **Der Zweig `claude/eloquent-perlman-d004ea`** ist nicht in `main`.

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
- Am Abgabeweg (`DEVELOPMENT_PLAN.md` §19.4): der Rückweg vom Verwerfen zum Zähler des Dienstes
  (bis dahin läuft er zu früh in den Error-State, nie zu spät); Verwerfen nach der Zählgrenze 1000
  und der Platzgrenze; der statische Prüfer;
  Variante B mit Pyodide; eine Formatprüfung für `margins.csv`; scikit-learn aus dem Dienst
  herausnehmen.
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
