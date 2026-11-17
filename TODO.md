# Offen

Nur Offenes. Was erledigt ist, fliegt hier raus; größere Änderungen stehen in `CHANGELOG.md`,
Entscheidungen in `DEVELOPMENT_PLAN.md`.

## Wartet auf Konrad

1. **Abgabeweg und Neubau.** Die Seite sagt nur „Submit the file as `geomforms1/submissions/<name>.csv`“.
   Offen ist, wie eine Datei dorthin kommt (das Repo ist privat) und wer danach baut und ausliefert.
   Drei Wege: von Hand am Laptop (geht heute); ein CI-Job, der baut und per rsync liefert (braucht
   einen Deploy-Schlüssel auf dem Server und die Labels als Secret); ein Timer auf dem Server, der das
   Repo holt und baut (Labels liegen dann nur dort). Der Datenschutztext kann den Abgabeweg erst
   beschreiben, wenn er feststeht.
2. **Label-Probing.** Accuracy ist bei 200 Bildern genau k/200, und Abgaben sind unbegrenzt. Wer ein
   Label nach dem anderen umdreht, hat nach etwa 200 Abgaben alle Labels. Dagegen: Public/Private-Split
   des Testsets, ein Limit je Person, oder gröbere Anzeige. Aus der Cloud-Sitzung als offen übernommen.
3. **Namen auf der Bestenliste.** Der Dateiname steht öffentlich im Netz. Klarnamen, Pseudonyme oder
   freie Wahl? Die Seite sagt bisher nur, dass der Name öffentlich ist.
4. **Rechtstexte freigeben** (`texte/impressum.html`, `texte/datenschutz.html`). Entwürfe nach `assess`.
   Übernommen ist der Satz „privat, keine Verbindung zur HHU“; die Startseite nennt zugleich die
   HHU als Ort der Vorlesung. Weggelassen ist der Satz aus `assess`, die Nutzung habe keinen Einfluss
   auf Prüfungen, weil das hier niemand entschieden hat. Anschrift und `mail@compete.konradvoelkel.com`
   in `site/site.env` folgen dem Muster der Geschwister. Danach `RECHTSTEXTE_FREIGEGEBEN` setzen und
   die Seite in `~/files/work/RECHTSTEXTE.md` § 2 eintragen.
5. **Server.** Im Server-Repo gibt es noch nichts für `compete`: DNS (A, AAAA; MX nur für die
   Mailadresse, dazu die Routing-Option bei Fastmail), Rolle `compete` nach dem Muster `assess`, Schalter
   im Inventory. Der Caddy-Block darf keinen `log`-Block haben, solange der Datenschutztext
   „Zugriffsprotokolle werden nicht geführt“ sagt, und braucht `X-Robots-Tag noindex`, solange die
   Seite Vorschau ist. CSP: `default-src 'none'; style-src 'self'; base-uri 'none'; form-action 'none';
   frame-ancestors 'none'` genügt, die Seite lädt nur ihr Stylesheet. Erst DNS, dann Caddy.
6. **Echtes Testset** aus dem Dreiecke/Quadrate-Datensatz. Bis dahin sind die Labels Zufall
   (`tools/placeholder_data.py`), und jede Kennzahl auf der Seite ist bedeutungslos.
7. **GitHub-Repo** (privat) anlegen und pushen. Es gibt noch keinen Commit und kein Remote.
8. **Farbton 295** bestätigen oder einen eigenen aus dem Ledger vergeben (`DEVELOPMENT_PLAN.md` §1.9).
9. **Deutsche Texte gegenlesen.** Die deutsche Fassung der Oberfläche hat eine Sitzung geschrieben
   (`STRINGS` in `tools/sitelib.py`, `TEXT` in `geomforms1/evaluate.py`). Dabei drei Vorgaben, die du
   kippen kannst (`DEVELOPMENT_PLAN.md` §1.8): Dezimalkomma auf der deutschen Seite, `x-default`
   englisch, die Adressen `/geomforms1/` und `/geomforms1/en/`.

## Nicht geprüft

- **Der CI-Workflow ist nie gelaufen** (`.github/workflows/tests.yml`). Die beiden Action-SHAs sind aus
  bubatzblick übernommen, nicht selbst aufgelöst. Am Tag des ersten Push einen trivialen Commit
  schieben und zusehen.
- **Der Deploy ist nie gegen den Server gelaufen**, auch nicht als Probelauf. `site/deploy.sh` ist nur
  gegen ein Ersatz-rsync geprüft.
- **Der Stand der Cloud-Sitzung ist nicht eins zu eins nachgestellt.** Die acht Testabgaben von dort
  liegen hier nicht vor; die Tests hier sind neu geschrieben.
- **Die Seite ist nur in Chromium angesehen**, nicht in Firefox oder Safari und auf keinem echten Handy.
- **Die Rechtstexte hat niemand außer der Sitzung gelesen.**

## Noch zu bauen

- Open-Graph-Karte je Seite, erzeugt und nicht gezeichnet (Playbook §3.10). Ohne sie ist ein
  geteilter Link eine nackte Adresse.
- `favicon`, `/.well-known/security.txt` samt Ausnahme im Caddy-Block, `sitemap.xml` für die
  öffentliche Fassung.
- Paletten-Generator mit `--check` und `BRANDING.md` (Playbook §3.13). Die Kontraste sind einmal im
  Browser gemessen, aber nichts hält sie fest.
- Pre-push-Hook, der dasselbe läuft wie die CI.
- Englische Fassung von Impressum und Datenschutz, sobald die deutsche freigegeben ist.
- Deutsche Meldungen im Validator (`tools/validate.js --lang de`), falls gewünscht. Der Paritätstest
  müsste dann beide Sprachen fahren.
- `hreflang` auch in der `sitemap.xml`, wenn es sie gibt.
- Spalte für compete in der Audit-Matrix des Playbooks (§4).
