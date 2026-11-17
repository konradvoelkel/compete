# compete

Statische Bestenliste im Kaggle-Stil zur Vorlesung „Einführung in Deep Learning“: Studierende geben
Vorhersagen als CSV ab, `evaluate.py` wertet sie gegen verborgene Labels aus, die Seite zeigt die
Rangliste. Läuft unter `compete.konradvoelkel.com`; erster Wettbewerb ist `geomforms1` (Dreiecke
gegen Quadrate).

Cross-Projekt-Regeln stehen in `~/files/work/PLAYBOOK.md` (§5 Startliste, §3.10 Deploy). Den Server
verwaltet nur `~/files/work/server` (Rolle `compete`); dieses Repo liefert nur Dateien.

## Dokumente

| Datei | Aufgabe |
|---|---|
| `DEVELOPMENT_PLAN.md` | Entscheidungen mit Begründung und wer sie getroffen hat. Stabile Abschnittsnummern. |
| `TODO.md` | Nur Offenes: was auf Konrad wartet, was nicht geprüft ist, was noch zu bauen ist. |
| `CHANGELOG.md` | Größere Änderungen, datiert. |
| `README.md` | Englisch: was das ist und wie man es benutzt. |

## Befehle

```bash
uv sync --frozen
```

```bash
uv run pytest
```

```bash
uv run ruff check . && uv run ruff format --check .
```

```bash
uv run python tools/build.py
```

```bash
uv run python tools/palette.py --check
```

Einmal je Checkout, damit vor jedem Push dasselbe läuft wie in der CI:

```bash
git config core.hooksPath .githooks
```

```bash
python3 -m http.server 8771 --bind 127.0.0.1 -d dist
```

Ausliefern braucht die Zustimmung des Eigentümers, zuerst immer der Probelauf:

```bash
DRY_RUN=1 site/deploy.sh
```

`DRY_RUN` wirkt, sobald es gesetzt ist, auch als `DRY_RUN=0`. Der echte Lauf:

```bash
env -u DRY_RUN site/deploy.sh
```

## Aufbau

- `geomforms1/evaluate.py` wertet aus und rendert die Seite des Wettbewerbs. Ein Wettbewerb ist ein
  Verzeichnis mit eigener `evaluate.py`; `tools/build.py` führt sie in `COMPETITIONS`.
- `tools/build.py` ist die einzige Stelle, die `dist/` schreibt. `tools/sitelib.py` hält Seitenhülle,
  den Sprachkatalog `STRINGS` und `site/site.env`, die eine Datei mit Adresse, Kontakt und
  Vorschau-Schalter.
- Jede Seite gibt es je Sprache unter eigener Adresse: Startseite `/` (deutsch) und `/en/`, ein
  Wettbewerb in seiner ersten Sprache unter `/<slug>/`, jede weitere unter `/<slug>/<lang>/`. Welche
  Sprachen ein Wettbewerb hat, steht in `COMPETITION["languages"]` seiner `evaluate.py`; eine genügt.
- `tools/validate.js` ist der Validator für Studierende: ein Kern mit zwei Schalen, Node für die
  Kommandozeile und der Browser für die Prüfseite `/<slug>/check/`. `web/check.js` (ausgeliefert als
  `assets/check.js`) liest dort die Datei und zeigt die Meldungen; was gültig ist, entscheidet nur
  der Kern. Hochgeladen wird dabei nichts.
- `web/style.css`, `texte/*.html` (Rechtstexte als HTML-Fragmente mit `__KONTAKT__`, `__ANSCHRIFT__`).
- `tools/palette.py` hält alle Farben und schreibt die zwei Farbblöcke oben in `web/style.css`.
  `.githooks/pre-push` läuft die Befehle des CI-Workflows.

## Was beißt

1. **Die verborgenen Labels dürfen nie ins Repo und nie in `dist/`.** `*/data/ground_truth.csv` ist
   gitignored, also auch nicht wiederherstellbar: nie überschreiben. Der Build bricht ab, wenn die
   öffentliche Beispielabgabe mehr als ein Label trägt oder der Inhalt der Labels im Baum auftaucht.
2. **`dist/` entsteht aus einer Allowlist.** Jede Datei schreibt `tools/build.py` beim Namen. Abgaben
   werden nicht ausgeliefert, nur die Rangliste. Wer eine Datei ausliefern will, trägt sie dort ein
   und in `EXPECTED_FILES` in `tests/test_build.py`.
3. **Validator und Evaluator müssen dasselbe sagen.** Gefährlich ist die Richtung „Validator sagt
   gültig, Evaluator lehnt ab“. `tests/test_parity.py` hält beide an denselben Fällen gegeneinander;
   jede neue Regel bekommt dort einen Fall. `EXPECTED_ROWS` im Validator ist eine zweite Definition
   der Testset-Größe, ein Test hält sie gegen die Beispielabgabe.
4. **Vorschau ist die Vorgabe.** Nur ein ausdrückliches `STAGING=0` baut die öffentliche Fassung, und
   das verlangt `RECHTSTEXTE_FREIGEGEBEN=<Datum>` in `site/site.env`. Die Rechtstexte sind Entwürfe,
   bis Konrad sie freigibt.
5. **Skript nur auf den Prüfseiten; nirgends Inline-Skript, Inline-Style oder etwas von fremden
   Servern.** Die Rolle `compete` gibt die weite CSP mit `script-src 'self'` nur auf `/*/check/` und
   `/*/*/check/`, überall sonst die enge ohne Skript. `/geomforms1/check/index.html` trifft das
   Muster nicht und wäre eine stumme Seite: Prüfseiten nur mit Schrägstrich am Ende verlinken und
   nie tiefer als zwei Ebenen bauen, zwei Tests halten das fest. Der Skript-Test gilt je Seite: Wer
   eine Seite mit Skript baut, trägt sie in `SCRIPTED_PAGES` in `tests/test_build.py` ein und
   lockert nicht die Regel für alle.
6. **„Zugriffsprotokolle werden nicht geführt“** in `texte/datenschutz.html` ist nur wahr, solange der
   Caddy-Block der Rolle `compete` keinen `log`-Block hat. Wer das eine ändert, ändert am selben Tag
   das andere (`~/files/work/RECHTSTEXTE.md`).
7. **Kein sichtbarer Text außerhalb der Kataloge.** Was die Seite sagt, steht in `STRINGS`
   (`tools/sitelib.py`) oder im `TEXT` des Wettbewerbs, jeweils für jede Sprache; `tests/test_i18n.py`
   verlangt gleiche Schlüssel, gleiche Platzhalter und gleichen Aufbau. Ein fest verdrahtetes Wort
   in `render_page` fällt nur in der anderen Sprache auf. Die Rechtstexte gibt es nur deutsch, der
   Validator meldet sich nur englisch; die Seiten sagen beides.
8. **`hreflang` und Canonical sind die einzigen absoluten Adressen der Seite**, und nur Crawler sehen
   sie. Der Build liest sie aus den fertigen Seiten zurück: eigene Herkunft, gebaute Zielseite,
   richtige Sprache, gegenseitig gleich.
9. **Der Build ist deterministisch.** Kein „erzeugt am“ in der Seite; die Abgabezeit ist der letzte
   Commit der Datei, außerhalb von Git die mtime.
10. **Keine Farbe von Hand ins Stylesheet.** Wer einen Ton ändert oder einen neuen braucht, trägt ihn
    in `tools/palette.py` ein, mit den Textpaaren, in denen er vorkommt, und lässt das Werkzeug
    schreiben. Ein Test verbietet Hex-Werte und Farbfunktionen im übrigen Stylesheet.
11. **Ein neuer Schritt im CI-Workflow gehört am selben Tag in `.githooks/pre-push`.**
    `tests/test_hook.py` hält beide gegeneinander.

## Nur lokal, gitignored

`site/deploy.local.env` (trägt `VPS_HOST`; fehlt sie, nachfragen statt raten),
`geomforms1/data/ground_truth.csv`, `BRANDING.md` (Farbton und sein Stand), dazu die erzeugten `dist/`, `.venv/`, `node_modules/`, `.claude/`.
