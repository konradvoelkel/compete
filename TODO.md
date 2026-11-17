# Offen

Nur Offenes. Was erledigt ist, fliegt hier raus; größere Änderungen stehen in `CHANGELOG.md`,
Entscheidungen in `DEVELOPMENT_PLAN.md`.

## Wartet auf Konrad

1. **Den Abgabeweg live schalten.** Lokal läuft er (`uv run python tools/dev.py serve`, danach
   `tools/dev.py moderate`); die Schritte bis zum Betrieb stehen in `DEVELOPMENT_PLAN.md` §19.8,
   jeder braucht dein Wort an der Stelle, die ihn ausführt:
   1. **Auf den Filter im Server-Repo warten** (deine Entscheidung vom 2026-11-17). Caddy schreibt
      in bestimmten Fällen eine IP-Adresse in sein Journal, gemessen bei einer abgebrochenen
      weitergereichten Antwort; das träfe compete, sobald der Dienst läuft. Der Filter am
      Standard-Logger ist dort B38: bauen, in der VM proben, ausspielen, jeweils dein Wort dort.
      Danach wird neu gemessen (abgebrochene Antwort, ein Abruf über `http://` vor der Umleitung,
      ob Caddy die Adresse vor dem Dienst streicht), und der Absatz „Ihre IP-Adresse“ in
      `texte/datenschutz-abgabe-an.html` wird auf das Ergebnis gekürzt. **Bis dahin wird der
      Dienst nicht geliefert.** Stand: Der Filter läuft seit dem 2026-11-17, 22:09 (dein Wort in
      der Server-Sitzung), mit ihm die Wache für die vier Einheiten von compete. **Es fehlt die
      Messung:** Die Server-Sitzung hat um 22:10:45 fünf abgebrochene Abrufe, drei Abrufe über
      `http://` und eine 502 ausgelöst; du liest als root mit `bin/caddy-journal-adressen`. Grün
      ist es bei Exit 0 und mindestens fünf gezählten Warnungen im Fenster.
   2. **`site/deploy-app.sh`**, zuerst mit `DRY_RUN=1`. Das Skript ist noch nie gegen den Server
      gelaufen. Danach sieht die Server-Sitzung nach, ob `compete-web` in der Sandbox startet.
   3. **`SUBMIT=1` in `site/site.env`**, bauen, `site/deploy.sh`, dann messen: eine echte Abgabe,
      ein Commit im Depot (der erste Push mit dem Schlüssel), CSP je Adresse.
   Vorher von dir zu lesen und zu entscheiden:
   - **Die neuen Absätze im Datenschutztext** (`texte/datenschutz-abgabe-an.html`). Sie sagen zwei
     Dinge zu, die du dann halten musst: Löschen auf Wunsch auch aus der Versionsgeschichte des
     Depots, und dass der Zustand des Dienstes mit dem Ende des Wettbewerbs gelöscht wird.
   - **GitHub ohne Vertrag zur Auftragsverarbeitung?** GitHubs Data Protection Agreement ist Teil
     des „GitHub Customer Agreement“; ob ein kostenloses persönliches Konto darunter fällt, habe
     ich nicht klären können. Der Text nennt GitHub deshalb als Ort und die USA als Land, aber
     nicht als Auftragsverarbeiter. Das ist eine Rechtsfrage, keine technische.
   - **Kein Schutz gegen Force-Push** (§19.9): Rulesets verlangt GitHub auf einem privaten Depot
     erst mit GitHub Pro. Hinnehmen, Pro, oder das Depot öffentlich.
   - **Die sieben Festlegungen der Sitzung** aus §19.3, vor allem: eine Abgabe ist ein eigenes
     Verzeichnis im Depot (teuer zu ändern, sobald es Abgaben hat).
2. **Label-Probing.** Accuracy ist bei 200 Bildern genau k/200, und Abgaben sind unbegrenzt. Wer ein
   Label nach dem anderen umdreht, hat nach etwa 200 Abgaben alle Labels. Dagegen: Public/Private-Split
   des Testsets, ein Limit je Person, oder gröbere Anzeige. Aus der Cloud-Sitzung als offen übernommen.
   Die Kontingente des Entwurfs halten es nicht auf, und zwar absichtlich (`DEVELOPMENT_PLAN.md` §4.6).
3. **Namen auf der Bestenliste.** Der Dateiname steht öffentlich im Netz. Klarnamen, Pseudonyme oder
   freie Wahl? Die Seite sagt bisher nur, dass der Name öffentlich ist.
4. **Rechtstexte freigeben** (`texte/impressum.html`, `texte/datenschutz.html`). Entwürfe nach `assess`, seit dem
   2026-11-17 als Vorschau im Netz. Übernommen ist der Satz „privat, keine Verbindung zur HHU“; die Startseite nennt zugleich die
   HHU als Ort der Vorlesung. Weggelassen ist der Satz aus `assess`, die Nutzung habe keinen Einfluss
   auf Prüfungen, weil das hier niemand entschieden hat. Die Anschrift in `site/site.env` folgt dem
   Muster der Geschwister und ist nicht bestätigt. Danach `RECHTSTEXTE_FREIGEGEBEN` setzen und die
   Seite in `~/files/work/RECHTSTEXTE.md` § 2 eintragen.
5. **Echtes Testset** aus dem Dreiecke/Quadrate-Datensatz. Bis dahin sind die Labels Zufall
   (`tools/placeholder_data.py`), und jede Kennzahl auf der Seite ist bedeutungslos.
6. **Farbton 295** bestätigen oder einen eigenen aus dem Ledger vergeben (`DEVELOPMENT_PLAN.md` §1.9).
   Dazu das **Logo ansehen** (`web/brand/`, lokal mit `uv run python tools/dev.py serve`): Treppchen
   vor einem Dreieck nach deiner Vorgabe, Proportionen und Töne von einer Sitzung gewählt.
7. **Deutsche Texte gegenlesen.** Die deutsche Fassung der Oberfläche hat eine Sitzung geschrieben
   (`STRINGS` in `tools/sitelib.py`, `TEXT` in `geomforms1/evaluate.py`). Dabei drei Vorgaben, die du
   kippen kannst (`DEVELOPMENT_PLAN.md` §1.8): Dezimalkomma auf der deutschen Seite, `x-default`
   englisch, die Adressen `/geomforms1/` und `/geomforms1/en/`.

8. **Einreichdienst: die offenen Punkte aus §14 entscheiden.** `DEVELOPMENT_PLAN.md` §2–§17 hält
   fest, was du am 2026-11-17 festgelegt hast; §19 ist der erste Bau davon. Offen sind in §14 die
   Punkte 2 (Größe des echten Testsatzes), 3 (Toleranzen der Gewinnerprüfung), 5 (Tor für eine
   Moderationsoberfläche, sobald es eine gibt), 8 (Label-Probing), 11 (Einzelheiten des
   Grandfatherings), 16 (wo der Sampler lebt) und 19 (Sprache der Prüfmeldungen). Vor dem
   Weiterbauen lesen: **§16.3**, ein Seed ist ein Rezept, eine Datei ist die Wahrheit.

## Nicht geprüft

- **Das Abgabeformular hat noch niemand über den Dateidialog bedient.** Gemessen ist es mit
  Chromium, das die Dateien per Skript ins Feld bekam, und mit `curl`; beide Male nur lokal.
  Firefox und Safari schreiben ihr Formular selbst, und der Leser dafür ist eigener Code
  (`service/multipart.py`).
- **Der Stand der Cloud-Sitzung ist nicht eins zu eins nachgestellt.** Die acht Testabgaben von dort
  liegen hier nicht vor; die Tests hier sind neu geschrieben.
- **Die Seite ist nur in Chromium angesehen**, nicht in Firefox oder Safari und auf keinem echten Handy.
- **Die Rechtstexte hat niemand außer der Sitzung gelesen.**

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
- Am Abgabeweg (`DEVELOPMENT_PLAN.md` §19.4): der Rückweg vom Verwerfen zum Zähler des Dienstes
  (bis dahin läuft er zu früh in den Error-State, nie zu spät); Verwerfen nach der Zählgrenze 1000
  und der Platzgrenze; die Moderation als Oberfläche statt als Kommando; der statische Prüfer;
  Variante B mit Pyodide; eine Formatprüfung für `margins.csv`; scikit-learn aus dem Dienst
  herausnehmen.
- Was die Audit-Matrix des Playbooks (§4) für compete als fehlend führt und hier sonst nirgends
  steht: ein Smoke-Test im Browser, der die laufende Seite wiederholt misst (fremde Anfragen,
  Konsole, Prüfseite), `SECURITY.md`, ein Versionsschema mit Tags.
