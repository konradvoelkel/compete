# Offen

Nur Offenes. Was erledigt ist, fliegt hier raus; größere Änderungen stehen in `CHANGELOG.md`,
Entscheidungen in `DEVELOPMENT_PLAN.md`.

## Wartet auf Konrad

1. **Abgabeweg und Neubau.** Die Seite sagt nur „Submit the file as `geomforms1/submissions/<name>.csv`“.
   Offen ist, wie eine Datei dorthin kommt (das Repo ist privat) und wer danach baut und ausliefert.
   Drei Wege: von Hand am Laptop (geht heute); ein CI-Job, der baut und per rsync liefert (braucht
   einen Deploy-Schlüssel auf dem Server und die Labels als Secret); ein Timer auf dem Server, der das
   Repo holt und baut (Labels liegen dann nur dort). Der Datenschutztext kann den Abgabeweg erst
   beschreiben, wenn er feststeht. Einen vierten Weg, den Einreichdienst, entwirft
   `DEVELOPMENT_PLAN.md` §2–§15; er ist nicht gebaut und wartet auf Punkt 9.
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
5. **Testmail von außen** an `mail@compete.konradvoelkel.com` schicken. MX, die Routing-Option bei
   Fastmail und die Sammeladresse `*@konradvoelkel.com` stehen, dieselbe Einrichtung, unter der
   `mail@hai.konradvoelkel.com` ankommt. Eine Zustellung an diese Adresse hat aber noch niemand
   gesehen, und eine Mail aus demselben Fastmail-Konto beweist nichts, weil sie den MX nicht berührt.
6. **Echtes Testset** aus dem Dreiecke/Quadrate-Datensatz. Bis dahin sind die Labels Zufall
   (`tools/placeholder_data.py`), und jede Kennzahl auf der Seite ist bedeutungslos.
7. **Farbton 295** bestätigen oder einen eigenen aus dem Ledger vergeben (`DEVELOPMENT_PLAN.md` §1.9).
8. **Deutsche Texte gegenlesen.** Die deutsche Fassung der Oberfläche hat eine Sitzung geschrieben
   (`STRINGS` in `tools/sitelib.py`, `TEXT` in `geomforms1/evaluate.py`). Dabei drei Vorgaben, die du
   kippen kannst (`DEVELOPMENT_PLAN.md` §1.8): Dezimalkomma auf der deutschen Seite, `x-default`
   englisch, die Adressen `/geomforms1/` und `/geomforms1/en/`.

9. **Einreichdienst: den Entwurf lesen und die zehn offenen Punkte entscheiden.**
   `DEVELOPMENT_PLAN.md` §2–§17 hält fest, was du am 2026-11-17 festgelegt hast: Teamname als
   Kennzeichen, Formular mit Upload über einen GitHub-PR, Rechnen nur in der Moderation, harte
   Platzgrenze von 500 MB als Not-Aus, Schutz nur mit Rang, Deckel von vier plus der neusten je
   Team, Error-State wenn nichts mehr zu verwerfen ist, verborgene Labels aus einem Seed statt aus
   einer Datei, Grandfathering mit Jahres-Spitzen statt eines Depots je Semester, höchstens fünf
   Abgaben je Team, und der Dienst schreibt mit einem Schreibtoken in ein eigenes
   Einreichungs-Depot `compete-submissions` (ein Pull Request braucht ein GitHub-Konto, also fällt
   er weg), nichts gezippt, und auf dem Server liegt nur eine Punktetabelle statt der Abgaben.
   §14 führt neun entschiedene Punkte (einer davon mit offener Einzelheit) und zehn offene. Die
   Prüfseite aus §18 ist seit dem 2026-11-17 gebaut (`CHANGELOG.md`); offen daran ist nur noch der
   Server-Teil oben und **in welcher Sprache die Prüfmeldungen erscheinen** (§14 Punkt 19). Zwei
   Dinge, die vor dem Bauen gelesen sein sollten: **§15.6.1** — rang-abhängiges Verwerfen passiert
   erst beim Bewerten, die Bestenliste hinkt dem Eingang also nach (und bremst damit nebenbei das
   Label-Probing), und **§16.3** — ein Seed ist ein Rezept, eine Datei ist die Wahrheit. Gebaut
   wird nichts davon vorher; `evaluate.py`, `validate.js` und `build.py` sind unangetastet.
   **Neu zu tun, wenn gebaut wird:** `compete-submissions` anlegen (privat, später eventuell
   öffentlich), mit eigener `.gitignore` gegen `ground_truth.csv`; ein Deploy-Key mit Schreibrecht
   darauf; `main` dort per Ruleset gegen Push und Force-Push schützen; das Geheimnis in `vault.yml`
   und über `LoadCredential` an den Worker (nicht an den Web-Prozess) — §15.5. Dass das Depot
   später öffentlich werden kann, muss von Anfang an im Abgabetext stehen (§12), sonst ist es
   später ein neuer Zweck für schon erhobene Daten.

## Nicht geprüft

- **Der Stand der Cloud-Sitzung ist nicht eins zu eins nachgestellt.** Die acht Testabgaben von dort
  liegen hier nicht vor; die Tests hier sind neu geschrieben.
- **Die Seite ist nur in Chromium angesehen**, nicht in Firefox oder Safari und auf keinem echten Handy.
- **Die Rechtstexte hat niemand außer der Sitzung gelesen.**

## Noch zu bauen

- **Zwei CSP-Matcher in der Rolle `compete`**, sonst bleibt die neue Prüfseite live stumm: Die
  ausgespielte Zeile ist `default-src 'none'` ohne `script-src`, der Browser blockt dort jedes
  Skript. Gebraucht wird eine zweite, nur für `/geomforms1/check/` und `/geomforms1/en/check/`,
  mit `script-src 'self'` und `connect-src 'self'` (für die Beispielabgabe); alle anderen Seiten
  behalten die enge Zeile. Server-Repo, mit deinem Wort. **Erst dann ausliefern** — ein Deploy
  davor zeigt eine Seite, auf der nichts passiert.

- Open-Graph-Karte je Seite, erzeugt und nicht gezeichnet (Playbook §3.10). Ohne sie ist ein
  geteilter Link eine nackte Adresse.
- `favicon`, `/.well-known/security.txt` samt Ausnahme im Caddy-Block, `sitemap.xml` für die
  öffentliche Fassung.
- Paletten-Generator mit `--check` und `BRANDING.md` (Playbook §3.13). Die Kontraste sind einmal im
  Browser gemessen, aber nichts hält sie fest.
- Pre-push-Hook, der dasselbe läuft wie die CI.
- Eigene 404-Seite in beiden Sprachen. Bisher antwortet der Server mit leerem Körper; die Rolle
  `compete` braucht dann ein `handle_errors` wie bei hainrich2.
- Englische Fassung von Impressum und Datenschutz, sobald die deutsche freigegeben ist.
- Deutsche Meldungen im Validator (`tools/validate.js --lang de`), falls gewünscht. Der Paritätstest
  müsste dann beide Sprachen fahren. Mit der Prüfung im Browser (`DEVELOPMENT_PLAN.md` §18.4) wird
  das dringender: Dort sind die Meldungen sichtbarer Text auf einer deutschen Seite.
- `hreflang` auch in der `sitemap.xml`, wenn es sie gibt.
- Spalte für compete in der Audit-Matrix des Playbooks (§4).
