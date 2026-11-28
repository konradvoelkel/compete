# Entscheidungen

Datierte Entscheidungen mit dem Warum. Die Abschnittsnummern sind stabil und werden aus Code und
Commits zitiert; eine zurückgezogene Nummer bleibt als Lücke stehen. Offenes steht in `TODO.md`,
nicht hier.

Wer entschieden hat, steht dabei: **Konrad** (hier über die Cloud-Sitzung vom 2026-11-17, die den
ersten Stand gebaut hat) oder **Sitzung** (eine Vorgabe, die Konrad noch nicht bestätigt hat und die
deshalb auch in `TODO.md` steht).

## §1 Erste Entscheidungen (2026-11-17)

### §1.1 Hosting: eigener Server hinter Caddy, nicht GitHub Pages

Konrad: nach dem Playbook, wie die anderen Projekte. Sitzung: die Umsetzung.

Die Cloud-Fassung war für GitHub Pages gebaut: Der Workflow wertete aus und committete
`index.html` und `leaderboard.json` zurück nach `main`, Pages lieferte die Wurzel des Repos aus.
Hier baut `tools/build.py` nach `dist/`, und `site/deploy.sh` liefert per rsync nach
`/srv/compete/www` (Playbook §3.10, Muster `assess`).

Was sich dadurch ändert:

- Erzeugte Dateien stehen nicht mehr im Repo. `CNAME` entfällt.
- Pages liefert alles Committete aus, also auch jede Abgabe. Jetzt geht nur hinaus, was der Build
  beim Namen schreibt: die Rangliste, nicht die Vorhersagen.
- Das Secret `GEOMFORMS1_GROUND_TRUTH` entfällt. Die Labels liegen auf der Maschine, die baut.
- Verloren geht der automatische Neubau bei jeder Abgabe und einmal täglich. Wer neu baut und wie
  Abgaben hereinkommen, ist offen (`TODO.md`). Die Seite behauptet den Automatismus deshalb nicht mehr.

### §1.2 Laufzeit und Abhängigkeiten

Sitzung. Python 3.13 mit uv und `uv.lock`, installiert wird mit `uv sync --frozen` (Playbook §3.1).
pandas und scikit-learn bleiben aus der Cloud-Fassung. Gegen einen Fehler dort rechnet
`tests/test_evaluate.py` beide Kennzahlen aus den Definitionen nach, ohne gemeinsamen Code. Der
Validator braucht nur Node und keine Pakete, weil Studierende ihn einzeln herunterladen.

### §1.3 Verborgene Labels

Konrad: `ground_truth.csv` ist gitignored. Sitzung: die Sperren im Build.

Die einzige öffentliche Datei neben den Labels ist die Beispielabgabe. Der realistische Unfall ist,
sie beim Einspielen des echten Testsets aus der Label-Datei zu erzeugen und die Labels stehen zu
lassen. Deshalb verlangt der Build, dass sie genau ein Label trägt und dieselben IDs wie die Labels
hat (sonst scheitert jede richtige Abgabe am Validator). Zusätzlich prüft er den fertigen Baum auf
den Inhalt der Label-Datei.

### §1.4 Abgabezeit

Konrad. Die Abgabezeit ist der letzte Commit, der die Datei berührt hat; außerhalb von Git die mtime.
In einem frischen Checkout tragen alle Dateien die Zeit des Checkouts, also taugt nur der Commit.

### §1.5 Deterministischer Build

Konrad. Kein „erzeugt am“ in der Seite. Ein Neubau ohne neue Abgabe ergibt denselben Baum, und ein
Deploy überträgt dann nichts.

### §1.6 Labels und Rangfolge

Konrad. Labels `triangle`/`square` oder `0`/`1` (0 = triangle). Rangfolge: Accuracy, dann Macro-F1,
dann die frühere Abgabe. Gleiche Kennzahlen teilen den Rang (1, 2, 2, 4).

### §1.7 Vorschau ist die Vorgabe

Sitzung, nach dem Muster von `assess` und hAInrich2, aber strenger: Dort baut ein fehlendes
`STAGING` die öffentliche Fassung, hier nur ein ausdrückliches `STAGING=0`, und das verlangt
`RECHTSTEXTE_FREIGEGEBEN=<Datum>`. Die Rechtstexte hat eine Sitzung entworfen, und so kann ein
Entwurf nicht versehentlich öffentlich werden.

### §1.8 Sprachen

Konrad, 2026-11-17: Die Oberfläche gibt es deutsch und englisch. `geomforms1` hat beide Sprachen,
ein späterer Wettbewerb darf nur eine haben. Sitzung: alles Weitere in diesem Abschnitt.

- **Eine Adresse je Sprache.** Die Seite hat kein Skript, also kann nichts an Ort und Stelle
  umschalten. Startseite `/` (deutsch) und `/en/`; ein Wettbewerb in seiner ersten Sprache unter
  `/<slug>/`, jede weitere unter `/<slug>/<lang>/`. So bleibt ein Wettbewerb ein Verzeichnis, und
  einer mit nur einer Sprache hat genau eine Adresse. Verworfen: ein Präfix für die ganze Seite
  (`/en/<slug>/`), weil ein rein englischer Wettbewerb dann keine Seite unter `/<slug>/` hätte, wo
  seine Daten liegen.
- **Deutsch ist die erste Sprache** der Startseite und von `geomforms1`, weil die Vorlesung deutsch
  ist. `hreflang="x-default"` zeigt auf die englische Fassung, wo es eine gibt: Wer keine der beiden
  Sprachen angibt, liest eher Englisch.
- **Die Startseite listet jeden Wettbewerb in beiden Fassungen.** Hat er die Sprache der Seite nicht,
  steht er in seiner eigenen da, mit `hreflang`, `lang` und dem Hinweis „nur auf Englisch“.
- **Der Umschalter** steht klein am Ende der obersten Zeile (Playbook §3.12) und fehlt, wo es nur eine
  Sprache gibt.
- **Zahlen und Zeiten folgen der Sprache:** deutsch `0,9750` und `17.11.2026, 13:00 UTC`, englisch
  `0.9750` und `2026-11-17 13:00 UTC`. `leaderboard.json` und die Konsole bleiben englisch.
- **Nicht übersetzt:** Impressum und Datenschutz (deutsch ist die verbindliche Fassung; die englischen
  Seiten verlinken sie mit dem Zusatz „in German“) und die Meldungen des Validators (englisch; die
  deutsche Seite sagt es). Fachwörter wie Accuracy, Macro-F1 und die Labels bleiben englisch.
- **Die Anrede ist „du“**, wie in `assess`.

### §1.9 Farbe

Sitzung, vorläufig. Farbton 295, den EiDL-Skript, hAInrich2 und `assess` teilen; alle Töne als
`oklch()` über L und C abgeleitet (Playbook §3.13). Die Cloud-Fassung hatte ein eigenes Blau in Hex.
Seit dem 2026-11-17 hält `tools/palette.py` die Töne und schreibt die Farbblöcke in `web/style.css`;
`--check` läuft in den Tests. `BRANDING.md` liegt lokal und gitignored. Der Farbton selbst bleibt
vorläufig, bis Konrad ihn bestätigt.

### §1.10 Lizenz und Versionen

MIT (aus der `package.json` der Cloud-Fassung). Die Seite trägt keine Versionsnummer.

### §1.11 Kein Skript, kein Inline-Style

Sitzung. Das Stylesheet ist eine eigene Datei statt eines `<style>`-Blocks je Seite. Damit kommt die
Seite mit einer CSP ohne `unsafe-inline` aus, und der Caddy-Block im Server-Repo muss sich nicht mit
jeder Stiländerung ändern.

### §1.12 Schmale Bildschirme

Sitzung. Mit den Tabellenregeln der Cloud-Fassung (kein Umbruch, die Karte scrollt seitlich) standen
die Kennzahlen bei 375 px Breite zunächst außerhalb des Bildschirms. Jetzt brechen Namen um, und unter
40 rem weicht die Spalte mit der Abgabezeit; sie steht weiter in `leaderboard.json`.

### §1.13 Kontaktadresse

Konrad, 2026-11-17: `mail@compete.konradvoelkel.com`. Je Projekt eine eigene Adresse, wie bei den
Geschwistern (`~/files/work/RECHTSTEXTE.md` § 1); sie steht in `site/site.env` und von dort im
Impressum.

---

# §2–§18 Einreichdienst (Entwurf, 2026-11-17)

Konrad hat den Dienst am 2026-11-17 in vier Runden mit der Sitzung im Depot `futurecoder`
festgelegt; diese Sitzung hat den Entwurf aufgeschrieben. **Nichts davon ist gebaut.** Kein
Dienst-Code existiert, und `evaluate.py`, `validate.js` und `build.py` sind unangetastet, bis Konrad
den Entwurf gelesen und das Bauen freigegeben hat.

Zwei Konventionen dieses Dokuments gelten weiter: Bei jeder Entscheidung steht, wer sie getroffen
hat (**Konrad** oder **Sitzung**), und die Abschnittsnummern sind stabil. Die Nummern §2 bis §18
sind neu; §1 bleibt, was es ist, auch wenn der Auftrag an diese Sitzung die Architektur-Entscheidung
„§1“ nannte — das war seine eigene Zählung, und eine schon zitierte Nummer wird nicht neu belegt.

Eine Abweichung von der Kopfzeile dieses Dokuments („Offenes steht in `TODO.md`, nicht hier“): Die
Zahlen und Schalter, die Konrad noch entscheiden muss, stehen hier **bei der Entscheidung, zu der
sie gehören**, jeweils als **Offen (Konrad)**, und §14 listet sie noch einmal. Was Konrad
entschieden hat, bleibt an seiner Nummer stehen und wird als entschieden markiert, nicht
gelöscht. Ohne ihren Zusammenhang sind sie nicht beurteilbar. `TODO.md` trägt dafür einen
Punkt, der hierher zeigt.

## §2 Architektur: Teilnehmercode läuft beim Client, der Server sieht nur CSV

**Konrad.** Das ist die tragende Entscheidung, und alles Weitere hängt daran.

Ausgewertet wird nur die abgegebene CSV. Teilnehmercode wird eingereicht (§3), gespeichert und
gelesen, aber für die Rangliste nicht ausgeführt. Trainieren und Vorhersagen passieren auf den
Rechnern der Teilnehmenden.

Daraus folgt:

- **Der clientseitige Checker ist nicht vertrauenswürdig.** `tools/validate.js` läuft bei den
  Studierenden — ab §18 auch im Browser statt nur im Terminal — und ist eine Lesehilfe, keine
  Instanz. `score_submission()` in
  `geomforms1/evaluate.py` prüft weiter alles selbst: doppelte IDs, fehlende IDs, unbekannte IDs,
  ungültige Labels, fehlende Spalten, unlesbare Datei. Hier ist nichts zu ändern; es steht als
  Entscheidung da, damit niemand später die doppelte Prüfung als Redundanz entfernt.
- **Die Richtung bleibt die Regel, die `tests/test_parity.py` schon benennt:** Der Validator darf
  strenger sein als der Evaluator, nie lockerer. Gefährlich ist „Validator sagt gültig, Evaluator
  lehnt ab“, denn dann wurde der Studierenden gesagt, die Datei sei in Ordnung. Jede neue Regel
  bekommt dort einen Fall; der Test prüft das heute an 25 Fällen und hält zusätzlich fest, dass
  kein Fall die verbotene Richtung zeigt.
- **Der Dienst prüft dasselbe noch einmal**, bevor er eine Abgabe speichert — nicht weil der
  Validator schwach ist, sondern weil der Dienst die Grenze nach außen ist. Er darf dafür keinen
  eigenen Parser bekommen: Es ist derselbe Code wie der des Evaluators, sonst entsteht eine dritte
  Definition von „gültig“ (§13.6).

## §3 Was eingereicht wird

**Konrad** für Aufbau und Deckel, **Sitzung** für die drei Deckel, die er nicht genannt hat.

```
geomforms1/submissions/<team>/
  submission.csv      das Bewertete, diskret (id,label) — wie heute
  margins.csv         empfohlen: id,score (die Sigmoid-Ausgabe)
  code/               Inferenzcode, läuft auf CPU ohne Netz
  UMGEBUNG.md         Fassungen, Seed, Startbefehl, Trainingshardware
```

Harte Deckel, weil bis zu 1000 Einreichungen gespeichert werden (§4):

| Teil | Deckel | Wer |
|---|---|---|
| `submission.csv` | 100 kB | Konrad |
| `code/` zusammen | 256 kB | Konrad |
| Archive (`.zip`, `.tar*`, …) | nicht annehmen | Konrad |
| Gewichte beim Einreichen | nicht annehmen | Konrad |
| `margins.csv` | 100 kB | Sitzung |
| `UMGEBUNG.md` | 16 kB | Sitzung |
| Dateien in `code/` | höchstens 20, flach | Sitzung |

Begründung fürs Protokoll (Konrad): 1000 × Gewichte sind Gigabytes, und `/srv` steht in
`restic_paths` (`ansible/group_vars/all.yml`), liegt also in der Sicherung. Gewichte verlangt Konrad
nur vom Gewinner, separat und außerhalb des Dienstes (§9).

Gerechnet: im schlimmsten Fall rund 472 kB je Einreichung, 1000 Einreichungen also knapp eine halbe
Gigabyte in `/srv` und damit in restic (`--keep-daily 7 --keep-weekly 4 --keep-monthly 6`, restic
dedupliziert, der Zuwachs ist also kleiner als das Produkt). `margins.csv` ist bei 200 Zeilen etwa
4 kB, bei 1000 Zeilen etwa 20 kB; der Deckel von 100 kB ist bequem.

**Lücke, die die Sitzung gefüllt hat, und zwar unbefriedigend:** „keine Archive“ und „kein Skript“
(`CLAUDE.md`, Was beißt 5) lassen offen, wie ein Verzeichnis `code/` überhaupt hochkommt. Ohne
Skript kann ein Formular keinen Verzeichnisbaum lesen (`webkitdirectory` ist Skript und außerdem
kein Standard). Vorschlag: ein `<input type="file" multiple>`, damit ist `code/` **flach**, kein
Baum, und die Teilnehmenden wählen ihre Dateien einzeln aus. Wer Unterverzeichnisse braucht, hat
keinen Weg — das ist der Preis und muss im öffentlichen Text stehen (§12).

**`margins.csv` ist empfohlen, nicht verlangt** (Konrad). Sein Zweck steht in §9: Ohne die Ränder
ist „die Abweichung lag an der Entscheidungsschwelle“ eine Behauptung statt einer Messung. Der
öffentliche Text sagt das, damit die Empfehlung einen Grund hat.

### §3.1 Was das für `evaluate.py` bedeutet (noch nicht gemacht)

`geomforms1/evaluate.py` liest heute flach `submissions/*.csv` und nimmt `path.stem` als Namen auf
der Bestenliste. Das Verzeichnislayout aus §3 verlangt:

- Gelesen wird `submissions/<team>/submission.csv`, der Name auf der Bestenliste ist `<team>`.
- Der Abgabezeitpunkt kommt weiter aus Git (§1.4), weil Abgaben über einen Pull Request als
  Commits landen (Konrad, 2026-11-17, §15.1). Hier ist also **nichts** zu ändern; §13.7 ist
  hinfällig. Zu beachten bleibt, dass die Committer-Zeit auf Konrads Seite entstehen muss und nicht
  die Autorenzeit eines fremden Commits sein darf.
- `submission_time()` ruft `git log -1 --format=%ct -- <name>` mit `cwd=path.parent` auf. Mit
  `submissions/<team>/submission.csv` heißt der Pfadfilter dann in jedem Team-Verzeichnis
  `submission.csv` — das ist richtig, weil `cwd` mitwandert, aber es ist eine Stelle, die bei einer
  Umbenennung still falsch wird. Ein Test dafür gehört dazu.
- Der Bau bleibt deterministisch (§1.5): Der Zeitpunkt ist gespeicherte Angabe, nie „jetzt“.
- **`evaluate.py` fällt in zwei Stücke** (Konrad, 2026-11-17, §15.6): **Bewerten** braucht die
  Labels und läuft in der Moderation; **Rendern** braucht nur die Punktetabelle und läuft dort, wo
  die Seite gebaut wird. Das ist kleiner, als es klingt — die Tabelle, die dabei entsteht, ist im
  Wesentlichen das `leaderboard.json`, das `build()` heute schon schreibt. Aus „Quelle sind die
  CSVs plus Labels“ wird „Quelle ist die Tabelle“, und `check_public_sample()` bleibt beim
  Bewerten.

Diese Änderung wird erst gemacht, wenn Konrad den Dienst freigibt.

## §4 Grenzen, Kontingente und die Verwerf-Regel

**Konrads Vorgaben, wörtlich:**

- Pro Tag darf jeder Nutzer **10 Mal** Code und CSV einreichen. Wer einen frischen Browser
  aufmacht, umgeht das — **ausdrücklich egal**.
- Die Competition nimmt pro Tag höchstens **500 Einreichungen** an.
- Ab mehr als **1000 Einreichungen** werden ältere so verworfen, dass von jedem Teamnamen
  **mindestens die neuste und die beste** übrig bleibt, der Rest nach Alter.
- Wer ständig Teamnamen wechselt, umgeht das — **auch egal**.

Dazu, seit dem 2026-11-17: Das Kennzeichen des Nutzers **ist** der Teamname (§4.1), und ein
Wettbewerb hat außerdem eine **harte Platzgrenze** (§4.7). Die beiden hingenommenen Umgehungen
fallen damit in eine zusammen — ein neuer Name —, und genau das macht §4.8 zum Problem: Die
Untergrenze „mindestens die neuste und die beste je Team“ hängt an derselben Zeichenkette wie das
Kontingent.

**Was dazu festgelegt werden muss (Sitzung, Vorschläge):**

### §4.1 Wer ein „Nutzer“ ist: der Teamname

**Konrad, 2026-11-17.** Das Kennzeichen ist der **Teamname**, ein Freitextfeld im Abgabeformular.
Kein Konto, kein Fingerprinting, **kein `localStorage` und kein Cookie**. Gezählt wird serverseitig
je Teamname.

Damit ist der Konflikt aus §13.1 weg: Die Abgabeseite braucht Skript nur noch für die
Pyodide-Variante (§15.2), nicht für das Zählen, und der Satz „keine Cookies“ in
`texte/datenschutz.html` bleibt stehen. Das Kontingent ist über einen neuen Namen umgehbar —
dieselbe Umgehung, die Konrad bei der Verwerf-Regel schon ausdrücklich hinnimmt. Beide Umgehungen
fallen jetzt in eine zusammen: ein Freitextfeld.

Was damit **neu zu entscheiden** ist, und zwar vor dem Bauen: Der Teamname ist ab jetzt
**dreierlei zugleich** — Kennzeichen für das Kontingent, Verzeichnisname unter
`submissions/<team>/` (§3) und öffentlicher Text auf der Bestenliste. Daraus folgt eine
Normalisierungs- und Prüfregel, die es im Entwurf vorher nicht brauchte, weil das Kennzeichen ein
opakes Zeichen war:

- **Normalisieren, sonst zählt der Zähler nicht.** `Team Alpha`, `team alpha`, `Team  Alpha` und
  `Team Alpha ` müssen ein Team sein, sonst ist das Kontingent schon durch einen Tippfehler weg und
  die Untergrenze „zwei je Team“ (§4.4) vervielfacht sich. Vorschlag (Sitzung): Unicode-NFC,
  trimmen, Folgen von Leerraum zu einem Leerzeichen, Vergleich ohne Groß- und Kleinschreibung
  (`casefold`). Angezeigt wird die Schreibweise der ersten Abgabe dieses Teams.
- **Als Verzeichnisname prüfen, nicht hoffen.** Erlaubt nur eine Positivliste (Vorschlag:
  Buchstaben, Ziffern, Leerzeichen, `-` und `_`, höchstens 40 Zeichen, nicht leer); kein `/`, kein
  `..`, kein NUL, keine reservierten Namen. Der Pfad entsteht aus dem normalisierten Namen, nicht
  aus der Eingabe. Auf einem Dateisystem, das Groß- und Kleinschreibung nicht unterscheidet, sind
  `Alpha` und `alpha` ohnehin dasselbe Verzeichnis — das ist ein Grund, `casefold` auch als
  Schlüssel zu nehmen und nicht nur zum Vergleichen.
- **Als öffentlicher Text escapen.** `render_page()` schickt den Namen schon durch `esc()`; das
  bleibt so und bekommt mit dem Freitextfeld einen Testfall, der es verlangt.
- **Fremde Namen.** Ein Freitextfeld ohne Geheimnis heißt: Jeder kann unter jedem Namen einreichen.
  Im Kurs ist das ein Streich und kein Angriff, aber er hat zwei Wirkungen — er verbraucht das
  Kontingent des Teams, und seine Abgabe ist als „neuste des Teams“ vor dem Verwerfen geschützt
  (§4.4), während die echte ältere wegfällt. Die Moderation sieht alles und kann löschen (§6); mehr
  als das ist ohne Konto nicht zu haben, und ein Konto will dieses Projekt nicht. Hinnehmen oder
  nicht ist Konrads Entscheidung, **offen (§14 Punkt 9)**.
- **DSGVO.** Ein Freitextfeld lädt zum Klarnamen ein. Neben dem Feld muss stehen, dass der Name
  öffentlich auf der Bestenliste erscheint und ein Pseudonym empfohlen ist. Das ist derselbe offene
  Punkt wie `TODO.md` Punkt 3, nur jetzt mit einem Eingabefeld daran.

Die Normalisierung ist eine Regel über Gültigkeit und gehört deshalb unter die Parität aus §13.6:
Was der Dienst als Teamnamen annimmt, muss `evaluate.py` als Verzeichnis wiederfinden, und jede
Regel bekommt einen Fall in `tests/test_parity.py`.

### §4.2 Was gegen welches Kontingent zählt

Eine formal abgelehnte Einreichung (falsche Spalten, fehlende IDs, Deckel überschritten) zählt
**gegen die 10 des Nutzers**, damit eine kaputte Schleife den Endpunkt nicht hämmert, aber **nicht
gegen die 500**, weil sie nicht gespeichert wird. Zwei Zähler, zwei Bedeutungen.

**Eine Ausnahme, die dazugehört (Sitzung, aus §4.10):** Eine Einreichung, die der Dienst wegen
**Platzmangels** ablehnt, zählt gegen **keinen** der beiden Zähler. Sie ist nicht der Fehler der
Einreichenden, und ihr Kontingent zu verbrauchen wäre eine zweite Strafe für ein Problem, das sie
nicht verursacht haben. Dasselbe gilt für jede Ablehnung, die am Dienst liegt und nicht an der
Datei.

### §4.3 Tag und Zeitstempel sind zwei verschiedene Dinge

Der **Tag** der Kontingente ist **Europe/Berlin** (Kurskontext: „pro Tag“ heißt für Studierende der
Tag, den sie erleben). **Zeitstempel** bleiben **UTC** wie überall in `evaluate.py` und
`leaderboard.json`. Der Zähler speichert deshalb das Berliner **Datum als Zeichenkette**, nicht
einen Versatz: Bei der Zeitumstellung verschiebt sich die Tagesgrenze, und ein gespeicherter
Versatz wäre dann falsch. **Offen (Konrad)** ist nur, ob Berlin die richtige Wahl ist; UTC für
beides wäre einfacher und zur Umstellung weniger überraschend.

### §4.4 Was „beste“ heißt

Die Rangfolge, die `evaluate.py` schon hat: Accuracy, dann Macro-F1, dann die frühere Abgabe
(§1.6). Ungültige Einreichungen haben keinen Rang (`rank is None` in `rank()`) und fallen zuerst.

**Geändert am 2026-11-17 (Konrad, §4.8):** Hier stand, „mindestens die neuste“ gelte ohne
Bedingung, eine ungültige Einreichung sei also geschützt, wenn sie die neuste ihres Teams ist. Das
gilt nicht mehr: Geschützt ist nur ein Team **mit Rang**. Ein Team, dessen einzige Einreichung
ungültig ist, hat keinen und wird verworfen wie jede andere ungültige.

Die Nebenwirkung gehört dazu: Die Tabelle „Abgelehnte Abgaben“ auf der Wettbewerbsseite ist für
Studierende der Weg zu erfahren, **warum** ihre Datei abgelehnt wurde. Wird die Einreichung
verworfen, verschwindet auch diese Auskunft. Solange es nichts zu verwerfen gibt, passiert das nie;
wenn doch, sollte der Dienst die Begründung (die `Problem`-Schlüssel, nicht die Datei) behalten,
auch wenn die Dateien gehen — das ist ein paar Byte je Einreichung.

### §4.5 Die Verwerf-Regel braucht eine Abbruchbedingung

Bei mehr als 500 Teams ist die Untergrenze „zwei je Team“ größer als 1000, und es gibt nichts mehr
zu verwerfen. Eine Regel, die dann weiter verwerfen will, terminiert nicht.

**Teilweise entschieden am 2026-11-17 (Konrad):** Unantastbar sind zwei je Team **nur für Teams
mit Rang** (§4.8). Damit terminiert die Regel in dem Fall, der hier stand — ein Schwarm von
Namen ohne gültige Abgabe wird verworfen —, aber nicht in dem Fall, den §4.8 beschreibt. Was offen
bleibt, ist nur noch ein Ja oder Nein: Wenn **alles** Verbliebene geschützt ist und eine Grenze
dennoch überschritten wird, fallen die ältesten geschützten Einreichungen trotzdem (protokolliert)
— oder die Grenze weicht? **Offen (Konrad), §14 Punkt 6.**

### §4.6 Was die Kontingente nicht leisten

`TODO.md` Punkt 2 nennt das Label-Probing: Accuracy ist bei 200 Bildern genau k/200, wer ein Label
nach dem anderen umdreht, hat nach etwa 200 Abgaben alle Labels. Die Kontingente aus §4 halten das
**nicht** auf, und zwar nicht aus Versehen: 500 Abgaben am Tag für die Competition reichen für 200
Umdrehungen an einem Tag, und das Nutzerkontingent von 10 ist laut Konrad ausdrücklich durch ein
frisches Browserprofil umgehbar. Wer probing verhindern will, braucht etwas anderes — einen
Public/Private-Split des Testsatzes, eine gröbere Anzeige oder eine Begrenzung, die an einer
Identität hängt, die der Dienst nicht hat und nach §4.1 nicht haben soll. Das ist ein Widerspruch
zwischen zwei Zielen und wird hier nicht aufgelöst (§13.2).

**Seit dem 2026-11-17 ist eine der Antworten billig geworden:** Weil die Labels aus einem Generator
kommen (§16), kostet ein Public/Private-Split des Testsatzes nichts mehr — vorher hätte er den
knappen Satz halbiert. Siehe §16.2.

### §4.7 Harte Speichergrenze je Wettbewerb

**Konrad, 2026-11-17.** Nicht erst die Anzahl löst das Verwerfen aus, sondern auch der belegte
Platz: Ein Wettbewerb hat eine **harte Obergrenze** (genannt: 500 MB), und wer sie überschreitet,
verwirft, auch wenn es noch keine 1000 Einreichungen sind. Zwei Auslöser, derselbe Mechanismus,
dieselbe Untergrenze „mindestens die neuste und die beste je Team“ (§4.4).

**Gerechnet:** Bei den Deckeln aus §3 ist eine Einreichung im schlimmsten Fall 472 kB
(100 + 256 + 100 + 16). 1000 × 472 kB ≈ **472 MB**. Die Zählgrenze 1000 und eine Platzgrenze von
500 MB sind also fast dieselbe Linie, und die Platzgrenze greift nie zuerst.

**Entschieden am 2026-11-17 (Konrad): Die 500 MB bleiben bewusst so.** Sie sind nicht die laufende
Bremse, sondern der Not-Aus (§4.10) — die laufende Bremse sind die Deckel aus §3, die Zählgrenze
1000 und ab jetzt der Deckel je Team (§4.9). Damit ist §14 Punkt 10 beantwortet, und der Satz
„500 MB greift praktisch nie“ ist keine Lücke mehr, sondern die Absicht.

**Entschieden, Konrad, 2026-11-17: nichts wird gezippt, wir verlassen uns auf Gits
Speicherstrategie.** Damit ist §14 Punkt 10 geschlossen, und der Widerspruch, der hier stand, ist
in die richtige Richtung aufgelöst: Git komprimiert jeden Blob mit zlib und bildet im Packfile
Deltas zwischen ähnlichen Textdateien — zwei Abgaben desselben Teams sind fast gleich und kosten
zusammen kaum mehr als eine. Ein Zip ist für Git ein undurchsichtiger Binärklumpen: kein Delta, und
die Kompression ist schon passiert. Gezippt wäre das Depot also **größer** geworden, nicht kleiner.

Zwei Dinge gehören zu dieser Entscheidung dazu:

- **Deltas entstehen beim Packen, nicht beim Pushen.** Lose Objekte sind nur zlib-komprimiert. Der
  Klon in der Moderation braucht deshalb gelegentlich ein `git gc`; GitHub packt die Gegenseite von
  sich aus. Wer die Größe des Depots für die Grenze aus §4.7 heranzieht, misst vor einem `gc`
  deutlich mehr als danach.
- **Gemessen wird deshalb nicht das Depot.** Der Dienst zählt mit, wie viele **Bytes** er je
  Wettbewerb in Einreichungen geschrieben hat, und zieht ab, was verworfen wurde (§15.6). Das ist
  eine Zahl, die er selbst kennt, ohne das Depot zu befragen — und die Zahl, an der der Error-State
  aus §4.10 hängt.

### §4.8 Wo die Untergrenze und die Deckel sich beißen

**Sitzung.** Das ist die Stelle, an der Konrads drei Vorgaben zusammenstoßen, und sie ist der Grund,
warum §4.5 eine Abbruchbedingung braucht.

Jeder neue Teamname erzeugt **zwei unantastbare** Einreichungen („mindestens die neuste und die
beste“, §4.4). Ein Name ist ein Freitextfeld (§4.1), und die Umgehung über neue Namen ist
hingenommen. Also:

- Mit **einer** Einreichung je Name ist diese Einreichung sowohl die neuste als ihre beste, also
  geschützt.
- Der Tagesdeckel von 500 (§4) erlaubt **500 neue Namen an einem Tag**. Nach einem Tag sind 500
  Einreichungen unantastbar, nach zwei Tagen 1000 — die ganze Zählgrenze, und **nichts** ist mehr
  zu verwerfen.
- In Platz: 1000 × 472 kB ≈ 472 MB, also genau an der Platzgrenze aus §4.7, und auch dort ist
  nichts prunebar.

Das ist nicht der Fall „mehr als 500 echte Teams“ aus §4.5, der im Kurs nie eintritt, sondern
**eine Person in zwei Tagen**. Eine harte Platzgrenze, die von einer Untergrenze ausgehebelt werden
kann, ist keine harte Grenze. Eines von beiden muss weichen. Drei Wege lagen vor:

1. **Die Untergrenze weicht der harten Grenze**, und das wird protokolliert: Ist der Platz voll und
   alles geschützt, fallen die ältesten geschützten Einreichungen trotzdem. Dann ist die harte
   Grenze wirklich hart, und „mindestens die neuste und die beste“ ist eine Zusage mit Sternchen.
2. **Die Untergrenze gilt nur für Teams mit Rang.**
3. **Eine Obergrenze für die Zahl der Teams** je Wettbewerb (etwa 200). Einfach zu bauen, aber sie
   verschiebt das Problem: Wer 200 Namen belegt, sperrt echte Teilnehmende aus, und das ist
   schlimmer als voller Speicher.

**Entschieden am 2026-11-17 (Konrad): Weg 2, Schutz nur mit Rang.** Unantastbar sind die neuste und
die beste Einreichung eines Teams nur, wenn das Team einen Rang hat; §4.4 ist entsprechend geändert.

### §4.8.1 Was Weg 2 schließt und was nicht (nachgemessen)

**Das muss dastehen, bevor jemand es baut**, denn „mit Rang“ ist eine schwächere Bedingung, als sie
klingt. In `rank()` bekommt **jede gültige** Einreichung einen Rang; ohne Rang ist nur, was
`score_submission()` ablehnt (doppelte, fehlende, unbekannte IDs, ungültige Labels, kaputte Datei).
„Mit Rang“ heißt also schlicht „formal gültig“.

Nachgemessen am 2026-11-17: Die **öffentliche** `geomforms1/data/sample_submission.csv` — die Datei,
die jede und jeder von der Seite herunterlädt — ist **unverändert eine gültige Einreichung** und
bekommt einen Rang (gegen die Platzhalter-Labels: Accuracy 0,47, Macro-F1 0,32, Rang 1, weil sie
allein stand). Eine Datei herunterladen und unter 500 Namen wieder hochladen genügt also, um 500
geschützte Teams zu erzeugen.

Daraus folgt klar:

- **Geschlossen** ist die Variante mit **ungültigen** Einreichungen: Ein Schwarm kaputter Dateien
  unter frischen Namen ist nicht mehr geschützt und wird verworfen. Das ist der Fall, den eine
  kaputte Schleife von selbst erzeugt, und damit der häufigere.
- **Offen** bleibt die Variante mit **gültigen** Einreichungen, und sie kostet einen Download. Die
  Rechnung aus §4.8 gilt unverändert: 500 Namen am Tag, nach zwei Tagen 1000 geschützte
  Einreichungen, ≈ 472 MB, nichts zu verwerfen.

Deshalb bleibt die Frage aus §4.5 offen, jetzt als Ja oder Nein: **Darf die harte Grenze die
Untergrenze brechen, wenn alles geschützt ist?** Ohne dieses Ja ist die Platzgrenze aus §4.7 nicht
hart, und hart zu sein ist die Eigenschaft, um die Konrad sie gebeten hat. Empfehlung der Sitzung:
Weg 1 **unter** Weg 2 als Not-Aus, protokolliert, mit einer Zeile im öffentlichen Text (§12).

Zwei kleine Zahlen hängen noch daran: **wie lange** ein Team ohne Rang seine Einreichung behält,
bevor sie verworfen werden darf (Vorschlag: 7 Tage, damit die Begründung lesbar bleibt, §4.4), und
ob der Schutz zusätzlich eine **Mindestgüte** verlangt — eine konstante Vorhersage liegt bei
Accuracy ≈ 0,5, echte Abgaben darüber. Eine Schwelle macht das Karussell teurer, schließt es aber
nicht, sobald der Angreifer **eine** gute CSV hat. Die Sitzung empfiehlt sie deshalb **nicht**: Sie
kostet eine Regel und kauft wenig.

### §4.9 Deckel je Teamname: vier plus die neuste

**Konrad, 2026-11-17.** Hat ein Teamname mehr als vier Einreichungen, werden bei jeder neuen so
lange die mit dem schlechtesten Rang verworfen, bis nur noch vier und die zuletzt eingereichte
übrig sind.

**Bestätigt am 2026-11-17 (Konrad): fünf.** Ein Team hält höchstens **fünf** Einreichungen — die
vier bestplatzierten und die neuste. Ist die neuste selbst unter den vier besten, bleiben vier. Die
andere Lesart („vier **einschließlich** der neusten“) ist damit verworfen.

Als Regel, wie sie zu bauen ist: Behalte die **vier mit dem besten Rang** (Accuracy, Macro-F1,
frühere Abgabe — §1.6) und zusätzlich die **zuletzt eingereichte**, verwirf den Rest. Ungültige
haben keinen Rang und fallen deshalb zuerst, außer der neusten.

**Wann die Regel greift, hat sich am 2026-11-17 verschoben** (§15.6.1): Sie braucht Ränge, Ränge
brauchen die Labels, und die hat nur die Moderation. Angewendet wird sie deshalb **beim Bewerten**,
nicht beim Eingang. Zwischen zwei Auswertungen hält das Tageskontingent aus §4 die Zahl in
Schranken.

Was der Deckel leistet:

- **Er bindet den Platz je Team**, und zwar an eine kleine Zahl. Ein eifriges Team mit 60 Abgaben
  im Semester lagert fünf. Das ist die Regel, die den Platz wirklich bremst, nicht die 500 MB.
- **Er ersetzt die Untergrenze aus §4.4** („mindestens die neuste und die beste“) nicht, sondern
  enthält sie: Wer die vier besten und die neuste behält, behält die beste und die neuste. §4.4
  bleibt als Zusage stehen, §4.9 ist die scharfere Fassung derselben Idee.
- **Er behebt die Nebenwirkung aus §4.4**: Die neuste bleibt immer, auch wenn sie ungültig ist.
  Wer eine kaputte Datei abgibt, findet ihre Begründung also weiter in der Tabelle „Abgelehnte
  Abgaben“ — die Auskunft geht nicht verloren.
- **Ungültige Einreichungen haben keinen Rang** (`rank is None`, §4.4) und fallen deshalb zuerst,
  außer der neusten. Das ist genau das gewünschte Verhalten und braucht keine eigene Regel.

Was er **nicht** leistet, und das muss hier stehen, weil es leicht verwechselt wird: Er bindet den
Platz **je Team**, nicht die Zahl der Teams. Das Namenskarussell aus §4.8 ist damit unberührt — 500
Namen mit je einer gültigen Einreichung sind 500 Einreichungen, jede unter dem Deckel von vier.
Dagegen hilft nur §4.10.

### §4.10 Ist alles voll: Error-State statt stillem Bruch

**Konrad, 2026-11-17**, und das ist die Antwort auf die Frage, die seit §4.5 offen war — und eine
dritte Möglichkeit, die in den drei Wegen aus §4.8 nicht vorkam.

Ist die harte Grenze überschritten und erlauben die Regeln kein weiteres Verwerfen, dann geht die
App in einen **Error-State**: Sie nimmt keine neuen Einreichungen mehr an und sagt das —
„nicht genug Speicherplatz für weitere Einreichungen“ / „not enough space for further submissions“.
Sie bricht **nicht** die Untergrenze und verwirft **nichts** Geschütztes.

Das ist die richtige Wahl für ein Lehrwerkzeug: Der Fehler fällt auf, statt dass im Hintergrund
Abgaben verschwinden, und Konrad greift in der Moderation ein. Fail closed, sichtbar.

Was dazugehört:

- **Die Meldung ist sichtbarer Text** und steht damit in `STRINGS`, je Sprache (`CLAUDE.md`,
  Was beißt 7). Sie muss klar sagen, dass es **nicht** an der Datei der Einreichenden liegt, sonst
  suchen sie den Fehler bei sich.
- **Sie zählt gegen kein Kontingent** (§4.2).
- **Konrad muss es merken**, bevor es ihm jemand schreibt: Der Zustand gehört in die Liste der
  Moderation (§6), sichtbar an erster Stelle.
- **Die Zahl, an der er hängt, ist der Bytezähler des Dienstes** (§4.7, §15.6): geschriebene
  minus verworfene Bytes je Wettbewerb. Der Dienst kennt sie selbst und muss dafür weder das Depot
  noch das Dateisystem befragen.
- **Eine Reserve oberhalb der Grenze** (Konrad: „vielleicht lassen wir für diesen Error-State noch
  eine geringfügig größere Grenze zu“). Vorschlag der Sitzung: Zwei Zahlen, nicht eine — bei
  **500 MB** nimmt der Dienst nichts Neues mehr an, und bis **550 MB** darf der Speicher noch
  wachsen, damit eine Einreichung, die gerade läuft, zu Ende geschrieben wird und der Error-State
  selbst nicht am Platz scheitert. Die Reserve ist also kein zweiter Deckel für Einreichungen,
  sondern Luft für den geordneten Halt. **Offen (Konrad), §14 Punkt 15.**

## §5 Die verborgenen Labels bleiben, wo sie sind (entschieden 2026-11-17)

**Entschieden, Konrad, 2026-11-17: Die verborgenen Labels müssen nicht auf den Server.** Gerechnet
wird nur im Moderations-Interface (§15), und das läuft dort, wo Konrad ist. Damit findet die
Risikoverschiebung, die dieser Abschnitt beschrieb, **nicht statt** — die größte Vereinfachung
dieses Entwurfs, und sie war billig zu haben.

Die Begründung, die hier stand, bleibt als Begründung lesbar, weil sie die Richtung erklärt:
„Mindestens die beste je Team“ (§4) setzt eine Bewertung voraus, bewerten kann nur, wer die Labels
hat, also müssten sie dorthin, **wo verworfen wird**. Verworfen wird nun in der Moderation, also
bei Konrad. Das folgte aus dem Deckel, nicht aus der Bestenliste — wer den Deckel einmal auf den
Server zieht, zieht die Labels mit.

**Dazu kommt eine zweite Entscheidung, die den Begriff „verborgene Labels“ ändert: Die Labels
werden erzeugt, nicht gelagert; geheim ist nur der Seed (§16).**

### §5.1 Falls die Moderation doch je auf den Server kommt

Dann gilt das Folgende, und nur dann. Es steht hier, damit niemand es neu erfinden muss:

- **Außerhalb des Webroots**, nicht unter `/srv/compete/www`. Der Docroot wird von `site/deploy.sh`
  mit `--delete` beschrieben; was dort liegt, ist zum Ausliefern da.
- **`0600`**, Eigentümer der Dienstnutzer, oder dem Dienst per `LoadCredential` zugänglich (Muster:
  `hainrich2-web.service.j2` holt sich so den Kurscode-Hash).
- **Der `.gitignore`-Eintrag und das Gate in `tools/build.py` bleiben unangetastet.** `check_tree()`
  liest den Inhalt der Label-Datei und verweigert jeden Baum, in dem er vorkommt; dazu scheitert der
  Bau, wenn die öffentliche Beispielabgabe mehr als ein Label trägt. Diese Sperren werden nicht
  gelockert, weil der Server die Labels jetzt auch hat — sie schützen `dist/`, nicht den Server.
- **Neuer Leckweg, den es heute nicht gibt:** die Antworten des Dienstes. Eine Fehlermeldung, die
  ein erwartetes Label nennt, oder eine Rückmeldung, die mehr als die Kennzahlen verrät, ist ein Weg
  nach draußen, den `check_tree()` nicht sieht, weil er nie durch `dist/` geht. Regel: Der Dienst
  gibt je Abgabe nur das zurück, was auch auf der Bestenliste steht. Und selbst das ist der Kanal
  aus §4.6.
- **Teilnehmercode liegt in `/srv` und damit in der Sicherung.** Das **gehört in
  `texte/datenschutz.html`** (§13.3).

## §6 Moderationsoberfläche

**Konrad** für „Code muss lesbar sein“ und die zwei Knöpfe, **Sitzung** für das Übrige.

- **Liste der Einreichungen** mit Team, Zeit, Kennzahlen, Gültigkeit, Größe.
- **Code lesbar**, HTML-escaped und ohne Ausführung. Kein `innerHTML`: Im Playbook steht zweimal
  die Lehre, dass `innerHTML` in einer „statischen“ Seite XSS ist (bb `743f986`, hai `80b30ce` und
  `08cc6bf`). Hier ist die Eingabe fremder Python-Code, also der schlechteste denkbare Fall.
  Serverseitig escapen, als `<pre>` ausgeben, nichts hervorheben, was dafür Skript bräuchte.
- **Zwei Knöpfe, die nur auf Abruf laufen**: „statisch prüfen“ (§7) und „auf dem Server laufen
  lassen“ (§8). Nichts läuft von selbst, wenn eine Abgabe hereinkommt.
- **Protokollanzeige der Läufe**: wer wann was gestartet hat, Ausgabe, Exitcode, Laufzeit,
  Speicherspitze, ob ein Deckel gegriffen hat.
- **Der Moderationspfad wird vom Dienst ausgeliefert, nicht aus `dist/`.** Sonst müsste
  Teilnehmercode in den gebauten Baum, und die Positivliste in `tools/build.py` (`CLAUDE.md`, Was
  beißt 2) wäre nicht mehr die Wahrheit über das, was hinausgeht.

**Das Tor für `/mod` ist offen (Konrad), siehe §14.** Zwei Wege, beide aus dem eigenen Server-Repo:

1. **`basic_auth` im Caddy-Block.** Kommt im ganzen Server-Repo **nirgends** vor — es wäre das erste
   Mal, also eine neue Sache im Betrieb, mit einem Geheimnis in `vault.yml`.
2. **Wie `hainrich2`**: Der Caddy-Block reicht `/eidl/mod` und `/eidl/api/*` einfach an den Dienst
   durch (`hainrich2.caddy.j2`, die Matcher `@public`, `@mod`, `@revalidate`), und für den Fragepfad
   hält der Dienst einen Kurscode-Hash als `LoadCredential`. Das Tor sitzt dann im Dienst, nicht in
   Caddy.

Der zweite Weg ist das Muster, das hier schon läuft und geprüft ist; der erste ist das kürzere. Die
Entscheidung gehört Konrad, weil sie darüber entscheidet, wo ein Geheimnis liegt.

**Entschieden am 2026-11-18: der erste Weg.** Was von diesem Abschnitt gebaut ist und wo es
läuft, steht in §22.

## §7 Der statische Prüfer (auf Abruf)

**Sitzung.** **Über den AST, nicht über Regex.** Die Begründung war heute im Depot `futurecoder`
teuer: Eine Prüfung, die Dateinamen oder Textmuster kennt statt der Struktur, findet genau das
nicht, was sie finden soll.

Gemeldet wird:

- **Importe**: `os`, `subprocess`, `socket`, `ctypes`, `shutil`, `urllib`, `requests`,
  `multiprocessing`.
- **`eval`, `exec`, `compile`, `__import__`.**
- **Attributketten**: `__builtins__`, `__subclasses__`, `__globals__`.
- **Schreibzugriffe außerhalb des Arbeitsverzeichnisses.**
- **Verschleierungssignale**: lange base64- oder hex-Literale, `chr()`-Ketten, `getattr` mit
  berechnetem Namen.

Ausgabe: **Zeile plus Grund, zum Lesen, nie als Freigabe.** Der Prüfer sagt „sieh hier hin“, nicht
„das ist sicher“. Zu jeder Regel gehört eine Gegenprobe-Datei, die sie auslösen **muss**; sonst
verrottet die Regel unbemerkt, wenn sich der AST oder die Python-Fassung ändert.

## §8 Der Lauf auf dem Server

**Sitzung.** Hier lag die eigentliche Sprengkraft: fremder Python auf Konrads VPS.

**Seit dem 2026-11-17 nicht mehr auf dem VPS** (§15.6.2): Teilnehmercode geht durch den Dienst
hindurch in das Abgabe-Depot und bleibt auf dem Server nicht liegen; bewertet und gelesen wird in
der Moderation, bei Konrad. Alles unten gilt deshalb für **Konrads Rechner** — die Sandbox-Frage
ist dieselbe, der Ort ist ein anderer, und die Rolle `compete` ist nicht mehr beteiligt. Sollte die
Moderation je auf den Server wandern (§5.1), gilt es dort wieder wörtlich.

### §8.1 Das Vorbild im eigenen Depot

`~/files/work/server/ansible/roles/hainrich2/templates/` zeigt die Mechanik:

- Ein Web-Dienst auf `127.0.0.1` hinter Caddy, mit `IPAddressDeny=any` (der Prozess redet nur mit
  Caddy) und harter systemd-Sandbox: `ProtectSystem=strict`, `CapabilityBoundingSet=`,
  `SystemCallFilter=@system-service` und `SystemCallFilter=~@privileged`, `ReadWritePaths` nur aufs
  Nötige, `MemoryMax`.
- Ein **oneshot-Worker, den eine `.path`-Einheit startet, sobald etwas im Schlangenverzeichnis
  liegt**: `DirectoryNotEmpty=/run/hainrich2/schlange/eingang` — Pegel statt Flanke, also geht kein
  Auftrag verloren, der während eines Laufs hereinkommt. Dazu `TimeoutStartSec=15min` und
  `MemoryMax`.

Das ist genau die Mechanik für „auf Abruf“ und wird übernommen.

### §8.2 Eine Schicht mehr für Teilnehmercode

Die systemd-Sandbox aus §8.1 ist für **unseren** Code gedacht. Fremder Code bekommt zusätzlich
**rootless podman** — die Rolle `podman` ist vorhanden (rootless, je Projekt ein Nutzer mit
Quadlet-Einheiten, nach außen nur über Caddy):

- `--network=none`
- rootfs read-only, Ausgabe nur in ein tmpfs
- `--memory`, `--pids-limit`, `--cpus`, Zeitdeckel
- nicht root im Container
- Eingabe read-only gemountet

**Kein Netz heißt kein pip zur Laufzeit:** Die Abhängigkeiten liegen im Image. Welche Fassungen das
Image mitbringt, ist dieselbe Frage wie die nach `UMGEBUNG.md` (§3) — ein Lauf, dessen Fassungen von
denen der Teilnehmenden abweichen, prüft etwas anderes als deren Code.

### §8.3 Die Haltung

**Der Sandkasten ist die Grenze; Lesen und statischer Prüfer sind Lesehilfen.** Konrads „erst
lesen“ ist richtig und reicht nicht: verschleierter Code liest sich harmlos. Umgekehrt ist ein
Container, dem man zutraut, dass er hält, der einzige Grund, überhaupt fremden Code zu starten.

### §8.4 Gegenproben in der Testsuite, nicht in der Doku

Einreichungen, die

- Netz öffnen,
- `/etc/passwd` lesen,
- forken,
- außerhalb von tmp schreiben,
- 4 GB fordern,
- endlos laufen,

**müssen alle scheitern**, und zwar als Test, nicht als Absatz (Playbook §3.6, „enforce, do not
declare“). Ein Deckel, den niemand gegen einen echten Versuch gemessen hat, ist eine Behauptung.

## §9 Die Gewinnerprüfung

**Konrads Verfahren:** einmal, lokal, nur beim Gewinner wird geprüft, ob aus dem eingereichten Code
die eingereichte CSV herauskommt. Daraus folgt:

### §9.1 Nie Floats auf Gleichheit prüfen

Zwischen tinygrad und PyTorch, CPU und GPU gibt es keine Bit-Gleichheit. Das Glück ist, dass das
Einreichformat **diskret** ist (`triangle`/`square`): Verglichen werden **Labels**, nicht Zahlen.
Die Rechenungenauigkeit beißt nur an der Entscheidungsschwelle (Sigmoid ≈ 0,5, Gleichstand beim
argmax) — genau dafür ist `margins.csv` da.

### §9.2 Seeds reichen nicht

Seeds sind zu fixieren und in `UMGEBUNG.md` anzugeben, aber sie genügen nicht: nichtdeterministische
cuDNN- und cuBLAS-Kernel, Reduktionen mit Atomics, Thread-Zahl, Reihenfolge der DataLoader-Worker,
`PYTHONHASHSEED`; und bei tinygrad wählt die Kernel-Suche je Maschine andere Kernel. Deshalb:
**Gewichte mitabgeben und die Inferenz reproduzierbar machen, nicht das Training.** Nachgelaufen
wird die Vorhersage, nicht der Lauf, der zu den Gewichten führte.

Zeitschranke für den Nachlauf: **≤ 10 min, CPU, kein Netz** (Vorschlag Sitzung). **Offen (Konrad).**

### §9.3 Toleranz vorher als Zahl

Sonst wird sie beim Gewinner zur Verhandlung. Vorschlag (Sitzung):

- **≥ 99 %** der Labels reproduziert: in Ordnung;
- die beim Nachlauf erreichte Genauigkeit darf die eingereichte **nicht übersteigen** (sonst kam die
  eingereichte CSV auch nicht aus diesem Code);
- **< 95 %**: ungültig;
- dazwischen: nachfragen.

**Der Nachlauf bestätigt die Urheberschaft und ändert die Rangfolge nicht.** Das ist die Regel, die
den Rest zusammenhält, und sie gehört in den öffentlichen Text (§12).

### §9.4 Die Zahl, die schief hängt

Konrads Beobachtung: Bei 200 Testbildern ist ein Bild 0,5 Prozentpunkte, eine Toleranz von 1 % also
zwei Bilder — breiter als der vermutliche Abstand zwischen Platz 1 und 2.

Nachgerechnet, mit einem Ergebnis, das der Empfehlung einen anderen Grund gibt: Eine Toleranz, die
als **Anteil der Labels** formuliert ist, entspricht immer **1 Prozentpunkt Genauigkeit**, egal wie
groß der Testsatz ist (200 Bilder: 1 % = 2 Labels = bis zu 1,0 pp; 1000 Bilder: 1 % = 10 Labels =
bis zu 1,0 pp). Ein größerer Testsatz macht die Toleranz also **nicht** schmaler. Was er macht: Die
Bestenliste wird feiner (0,1 pp je Bild statt 0,5 pp), Gleichstände werden seltener, und
Label-Probing teurer (§4.6). Beides sind gute Gründe, aber andere als der genannte.

Wer die Toleranz schmaler als 1 pp haben will, muss sie **als absolute Zahl von Labels** angeben
(etwa „höchstens 2 Labels dürfen abweichen“) — oder sich darauf verlassen, dass der Nachlauf die
Rangfolge nach §9.3 ohnehin nicht ändert, und dann ist die Toleranz nur noch die Grenze, ab der
Konrad nachfragt.

**Offen (Konrad):** Größe des echten Testsatzes (Empfehlung der Sitzung: deutlich größer, ≥ 1000)
und die Toleranzwerte. Wer die Testsatzgröße ändert, ändert `ground_truth.csv`,
`sample_submission.csv` und `EXPECTED_ROWS` in `tools/validate.js`; ein Test hält die drei
zusammen, scheitert also, wenn nur eines davon wandert.

## §10 Der Pyodide-Container (ab 2026-11-17: für Variante B tragend)

> **Stand 2026-11-18:** Variante B ist lokal gebaut (§26), ohne den Container aus `futurecoder`:
> Pyodide und numpy, kein tinygrad, kein Shim. Von den Kopfzeilen unten braucht dieser Bau nur
> `'wasm-unsafe-eval'`, und nur für das Skript des Workers (§26.4, gemessen).

**Konrads ursprüngliche Idee** war, den Pyodide-Container von `code.konradvoelkel.com` (Depot
`~/files/work/__drafts/futurecoder`, dort `eidl/`) mitzuliefern, damit Teilnehmende ihren Code im
Browser laufen lassen.

**Mit §2 ruhte darauf zunächst nichts mehr** — er wäre Bequemlichkeit für Leute ohne lokales
Python geblieben. **Das hat Konrad am 2026-11-17 geändert:** In Abgabevariante B (§15.2) entsteht
die CSV in Pyodide im Browser, aus dem eingereichten Code. Für diesen Weg ist der Container der
Abgabeweg, und die Kopfzeilen unten sind Voraussetzung, nicht Vorsorge. Die Zahlen, am 2026-11-17
gemessen:

```
pyodide.asm.wasm 10 088 051 | .asm.js 1 042 715 | python_stdlib.zip 2 341 872 | lock 106 335
  => 13,6 MB Kern (sqlite3.zip 1 454 039 optional)
numpy-1.26.4 wasm32-Rad  11 959 269  (~12 MB)
tinygrad 0.14.0 aus dem eidl-Tar  1 734 730 | torch-Shim über tinygrad  45 057 (1 401 Zeilen)
```

Also **~25 MB Erstladung** mit numpy. Pyodide 0.26.4 kennt 310 Pakete (scikit-learn, pandas, scipy,
pillow, opencv), **torch und tensorflow nicht** — deshalb der torch-Shim auf tinygrad in
`futurecoder/eidl/shim/torch/`, und das ist nur eine Lehr-Teilmenge (`nn`, `functional`, `optim`,
`autograd`, `linalg`, `utils.data`). Wer darauf ein Wettbewerbsmodell baut, stößt an Grenzen, die
der Shim nicht ankündigt.

Falls der Container kommt, aus `roles/code/templates/code.caddy.j2` zu übernehmen:

- COOP `same-origin` und COEP `require-corp` für SharedArrayBuffer;
- CSP mit `'unsafe-eval'` **und** `'wasm-unsafe-eval'`, `worker-src 'self'` **ohne** `blob:`;
- **kein `immutable` auf `/pyodide/*`** — das war am 2026-11-16 ein live gemessener Fehler: Die
  Dateinamen tragen keine Fassung, `immutable` ist eine Zusage über den Namen;
- die Lizenztexte liegen fertig in `futurecoder/deploy/lizenztexte/` (MPL 2.0 für Pyodide, PSF für
  CPython, tinygrad MIT).

**Der Punkt, der billig war und es seit heute nicht mehr ist:** Hier stand, die Rolle `compete` sei
vorbereitet und nicht ausgespielt — COOP, COEP und die Caching-Matcher seien also drei Zeilen in
einer Datei, die noch niemand angewendet hat, und das Fenster schließe mit dem ersten `make site`.
**Genau das ist am 2026-11-17 passiert**, während diese Sitzung schrieb: Die Seite läuft als
Vorschau, die Rolle ist ausgespielt (`CHANGELOG.md`). Die Kopfzeilen für die Abgabeseite sind damit
eine Änderung an einer laufenden Seite — Änderung, Deploy und Messung, wie es hier angekündigt war.
Es ist eine Vorschau mit `noindex` und ohne Nutzer, also kostet es diesmal wenig. Die Lehre gilt
trotzdem und gehört ins Playbook: **Wer weiß, dass eine Kopfzeile kommt, schreibt sie in die Rolle,
bevor die Rolle zum ersten Mal läuft.** Mit Variante B ist das keine Empfehlung mehr,
sondern Teil der Rolle. **Wichtig:** COOP und COEP gehören **nur auf die Abgabeseite**, nicht auf
die ganze Seite — COEP `require-corp` bricht jede eingebettete fremde Ressource, und die
Bestenliste soll skriptfrei und ohne diese Kopfzeilen bleiben (§13.1). Zwei Matcher, nicht einer.

## §11 Reihenfolge und Aufwand

| Stück | Aufwand |
|---|---|
| Dienst: Einreichung, Kontingente, Deckel, Verwerfen, Speicherlayout, Tests | 1,5–2 Tage |
| Moderation: Liste, Code lesen, zwei Knöpfe, Protokoll | 1 Tag |
| Lauf im Container: Image, oneshot an der Schlange, Deckel, Gegenproben | 1,5–2 Tage |
| Statischer Prüfer samt Gegenproben | 0,5–1 Tag |
| Rolle `compete`: Caddy, Dienstnutzer, Einheiten, Tor, Backup, Datenschutz | 1 Tag |
| Labels auf den Server, Gate behalten | 0,5 Tag |

**Reihenfolge:**

1. **Einreichung samt Kontingenten und Moderation nur zum Lesen** — damit läuft die Competition.
2. **Der statische Prüfer.**
3. **Zuletzt der Container-Knopf.** Er verschiebt als einziger die Sicherheitsgrenze, und bis dahin
   liest Konrad den Gewinnercode und lässt ihn bei sich laufen (§9).

Vor Schritt 1 steht, was schon in `TODO.md` wartet und nichts mit dem Dienst zu tun hat: DNS, die
Rolle `compete`, die Freigabe der Rechtstexte. Ohne eine ausgelieferte Seite hat der Dienst keinen
Ort.

## §12 Abgaberegeln, Entwurf des öffentlichen Textes

**Entwurf, nicht eingebaut.** Dieser Text gehört später nach `STRINGS` oder in das `TEXT` des
Wettbewerbs, je Sprache (`CLAUDE.md`, Was beißt 7), und ersetzt den heutigen Schritt 3 in
`geomforms1/evaluate.py` („Gib die Datei als `geomforms1/submissions/<deinname>.csv` ab“). Bis
Konrad den Dienst freigibt, bleibt er hier stehen.

- **Teamname.** Du trägst im Formular einen Teamnamen ein. Er **steht öffentlich auf der
  Bestenliste**, wähle also einen, den du dort lesen möchtest — ein Pseudonym genügt, dein Name
  muss es nicht sein. Unter demselben Teamnamen zählen alle deine Abgaben zusammen. Es gibt kein
  Passwort dazu: Wer deinen Namen kennt, kann unter ihm abgeben.
- **Zwei Wege.** Entweder du gibst Teamname, Code und deine fertige `submission.csv` ab — oder du
  gibst Teamname und Code ab und lässt die Vorhersagen hier im Browser laufen; die CSV und die
  Ränder entstehen dann von selbst. Der zweite Weg braucht keine Python-Installation, lädt aber
  etwa 25 MB, und es gibt dort **kein torch und kein tensorflow**, nur eine Lehr-Teilmenge über
  tinygrad.
- **Prüfen vor dem Abschicken.** Zieh deine CSV auf die Prüfseite — sie wird in deinem Browser
  geprüft und dabei nicht hochgeladen. Wer lieber ein Terminal benutzt, nimmt denselben Prüfer als
  Kommandozeile (`node validate.js deinname.csv --sample sample_submission.csv`, Node.js ≥ 16).
  Eine geprüfte Datei spart dir eine abgelehnte Abgabe.
- **Format.** `submission.csv` ist `id,label` mit Labels `triangle`/`square` oder `0`/`1`. Dazu
  dein Inferenzcode und `UMGEBUNG.md` mit Fassungen, Seed, Startbefehl und der Hardware, auf der du
  trainiert hast. `margins.csv` (`id,score`) ist empfohlen: Weicht ein Nachlauf an der
  Entscheidungsschwelle ab, ist das mit den Rändern messbar und ohne sie nur behauptbar.
- **Deckel.** `submission.csv` höchstens 100 kB, der Code zusammen höchstens 256 kB und höchstens
  20 Dateien ohne Unterverzeichnisse, `margins.csv` höchstens 100 kB, `UMGEBUNG.md` höchstens 16 kB.
  Keine Archive. **Keine Gewichte** — die verlangen wir nur vom Gewinner, und dann separat.
- **Kontingente.** Zehn Abgaben pro Tag und Teamname, 500 Abgaben pro Tag für den ganzen
  Wettbewerb. Eine abgelehnte Abgabe zählt gegen deine zehn — außer wir lehnen sie aus einem Grund
  ab, der bei uns liegt. Der Tag ist der Berliner Tag; die Zeiten auf der Bestenliste sind UTC.
- **Wie viele von dir wir behalten.** Höchstens **fünf** Abgaben je Teamname: die vier
  bestplatzierten und die zuletzt eingereichte. Gibst du mehr ab, fallen die schlechteren weg.
  Deine neuste bleibt immer — auch wenn sie abgelehnt wurde, damit du nachlesen kannst, woran es
  lag.
- **Grenzen des Wettbewerbs.** Insgesamt speichern wir höchstens 1000 Abgaben und höchstens <N> MB.
  Ist eine der Grenzen erreicht, fallen die ältesten weg, soweit die Regel darüber es erlaubt.
- **Wenn gar nichts mehr geht.** Ist der Platz voll und nach diesen Regeln nichts mehr zu
  verwerfen, nimmt der Wettbewerb vorübergehend keine Abgaben mehr an und sagt das. Das liegt dann
  **nicht an deiner Datei**; melde dich, dann räumen wir auf.
- **Wann deine Abgabe erscheint.** Nicht sofort. Abgaben werden in Durchläufen ausgewertet; bis
  dahin ist deine Datei angekommen, steht aber noch nicht auf der Bestenliste.
- **Jahrgänge.** Am Ende eines Jahrgangs behalten wir die Spitze, markiert als „top of <Jahr>“. Die
  Jahres-Spitzen bleiben dauerhaft stehen.
- **Gewinnerprüfung.** Beim Gewinner prüfen wir einmal von Hand, ob aus dem eingereichten Code die
  eingereichte CSV herauskommt: gleiche Labels, nicht gleiche Zahlen, mit einer vorher
  festgelegten Toleranz. Dafür brauchen wir dann auch die Gewichte. **Diese Prüfung bestätigt die
  Urheberschaft und ändert die Rangfolge nicht.**
- **Was öffentlich wird.** Auf der Bestenliste: der Teamname, die Kennzahlen und der Zeitpunkt.
  Nicht deine Vorhersagen und nicht dein Code.
- **Was später öffentlich werden kann.** Abgaben liegen in einem privaten Depot. Wir behalten uns
  vor, es später zu veröffentlichen — dann wären Code und Vorhersagen aller Abgaben lesbar, auch
  älterer. <Falls das zu weit geht, hier stattdessen: Veröffentlicht würden dann nur die
  Jahres-Spitzen.>

## §13 Was dem heutigen Stand widerspricht

Gefunden beim Lesen von `CLAUDE.md`, `tools/build.py`, `tools/validate.js`,
`geomforms1/evaluate.py`, `tests/test_parity.py`, `texte/datenschutz.html` und `README.md`. **Nicht
aufgelöst**, nur aufgeschrieben.

### §13.1 Kein Skript, keine Cookies — und ein Kontingent je Nutzer (erledigt 2026-11-17)

**Entschieden, Konrad, 2026-11-17: Das Kennzeichen ist der Teamname, ein Freitextfeld (§4.1).**
Kein `localStorage`, kein Cookie. Der Widerspruch, der hier stand, ist damit weg, und zwar der
schärfste des Entwurfs. Der Abschnitt bleibt als Nummer stehen, weil zwei Dinge von ihm übrig sind:

- **`form-action 'none'` muss fallen.** Konrad will das Abschicken eines Formulars (Code, CSV und
  Teamname). Die CSP steht inzwischen nicht mehr als Vorschlag in `TODO.md`, sondern in
  `roles/compete/templates/compete.caddy.j2` im Server-Repo, als eine Zeile für die ganze Seite:
  `default-src 'none'; style-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none';
  frame-ancestors 'none'`. Der Kommentar darüber sagt es selbst — „`form-action 'none'` gilt für den
  heutigen Stand; ein Einreichdienst bräuchte es anders“. Mit dem Dienst wird daraus **mehr als ein
  Matcher**: eine Zeile für die skriptfreien Seiten, eine für die Abgabeseite.
- **Der Test, der das heute durchsetzt, muss genauer werden, nicht lockerer.**
  `tests/test_build.py` verbietet in **jeder** gebauten Seite `<script`, `<style`, `style=`,
  `<img`, `<iframe`, `<form` und `on…=`. Mit Prüfseite (§18) und Abgabeformular trifft das zwei
  Seiten, die es brauchen — also eine eigene, engere Liste für diese zwei und die heutige für alle
  anderen (§18.2).
- **Skript bleibt nötig, aber nur auf zwei Seiten:** der Prüfseite (§18) und der Abgabeseite mit
  der Pyodide-Variante (§15.2). Die Bestenliste, die
  Startseite und die Rechtstexte bleiben skriptfrei, und `CLAUDE.md` Was beißt 5 gilt für sie
  unverändert. Die Formulierung dort („Kein Skript, kein Inline-Style, nichts von fremden
  Servern“) stimmt dann nicht mehr für das ganze Projekt und muss sagen, für welche Seiten sie
  gilt (§13.4).

### §13.2 Die Kontingente halten das Label-Probing nicht auf

`TODO.md` Punkt 2 will das Probing eindämmen, §4 nimmt die Umgehung ausdrücklich hin. Beides
zusammen geht nicht auf; siehe §4.6. Der Deckel von 500 am Tag reicht, um 200 Labels an einem Tag
umzudrehen.

### §13.3 „Zugriffsprotokolle werden nicht geführt“ und die Sicherung

`texte/datenschutz.html` sagt diesen Satz, und `CLAUDE.md` (Was beißt 6) bindet ihn an den
Caddy-Block der Rolle `compete`: kein `log`-Block, solange der Satz steht. Der Dienst führt kein
Zugriffsprotokoll im Sinne von Caddy, **speichert aber** Abgaben mit Zeitstempel, Teamnamen,
Zähler je Nutzerkennzeichen und ein Protokoll der Läufe (§6). Dazu liegt `/srv` in `restic_paths`,
also liegt **Teilnehmercode in der Sicherung**, mit `--keep-monthly 6` bis zu ein halbes Jahr.

**Am 2026-11-17 kleiner geworden** (§15.6.2): Teilnehmercode liegt **nicht** auf dem Server und
damit nicht in `restic`. In `/srv` liegt künftig die Punktetabelle — Teamname, Commit-Hash, Zeit,
zwei Kennzahlen, Gültigkeit, Bytes. Zu nennen bleibt GitHub als Ablage der Abgaben (§15.3), und zu
nennen bleiben die Zähler je Teamname und das Protokoll der Läufe.

Nichts davon ist ein Widerspruch im Wortsinn, aber ein Leser des heutigen Textes würde es nicht
erwarten. `texte/datenschutz.html` braucht mit dem Dienst neue Absätze: was gespeichert wird, wie
lange, dass Code und CSV in die Sicherung gehen, und wer sie liest. Am selben Tag wie der Dienst,
nach der Regel aus `CLAUDE.md` (Was beißt 6) und `~/files/work/RECHTSTEXTE.md`.

### §13.4 „There is no server-side code“ — die Reichweite ist jetzt geklärt

`README.md` sagt: „There is no server-side code: the site is a tree of static files.“ `CLAUDE.md`
nennt das Projekt eine „Statische Bestenliste“.

**Konrad, 2026-11-17: Der Satz gilt weiter, aber nur für den Bestenlisten-Teil und für den
Pyodide-Teil (Code → CSV).** Es gibt einen Upload über ein Formular, und gerechnet wird im
Moderations-Interface (§15). Damit ist der Satz nicht falsch, sondern zu weit gefasst: Beide Texte
müssen sagen, **wofür** er gilt. Dasselbe gilt für „Kein Skript“ in `CLAUDE.md` Was beißt 5 (§13.1)
und für die CSP-Zeile der Rolle `compete`, die heute für die ganze Seite gilt. Geändert wird das mit
dem ersten Dienst-Commit, nicht vorher.

### §13.5 Die Positivliste und der Moderationspfad

`tools/build.py` schreibt jede ausgelieferte Datei beim Namen, und `check_tree()` verweigert einen
Baum, in dem eine Datei liegt, die niemand so geschrieben hat (`CLAUDE.md`, Was beißt 2). Solange
`/mod` vom Dienst kommt (§6) und nicht aus `dist/`, bleibt das unberührt. Wer den Moderationspfad
jemals statisch bauen will, müsste Teilnehmercode in `dist/` legen und damit die Positivliste
entwerten — das ist der Grund, warum §6 die Entscheidung ausdrücklich festhält.

### §13.6 Eine dritte Definition von „gültig“

Heute gibt es zwei: `tools/validate.js` und `score_submission()`, und `tests/test_parity.py` hält
sie an 25 Fällen gegeneinander. Weder der Dienst noch die Prüfung im Browser darf eine dritte
werden — für den Browser heißt das: **ein Kern, zwei Schalen**, nicht eine zweite Fassung der
Prüflogik (§18.1). Er ruft denselben Code wie der
Evaluator; wenn er aus Laufzeitgründen eine eigene Vorprüfung braucht (Deckel, Dateianzahl), gehört
jede ihrer Regeln als Fall in `tests/test_parity.py` — dieselbe Vorschrift, die dort schon für jede
neue Regel steht.

### §13.7 Abgabezeit, zum dritten Mal (hinfällig, 2026-11-17)

§1.4 entschied: Abgabezeit ist der letzte Commit, der die Datei berührt, sonst die mtime. Der
Widerspruch hier war, dass Abgaben aus einem Dienst nicht committet sind.

**Mit dem Abgabeweg über einen Pull Request (§15) ist er hinfällig:** Abgaben landen als Commits,
§1.4 greift unverändert, und `evaluate.py` braucht keine dritte Zeitquelle. Was bleibt, ist eine
Feinheit und keine Lücke: Die **Autorenzeit** eines Commits kommt von der Uhr des Autors und
entscheidet bei Gleichstand über den Rang (§1.6). Zu nehmen ist die Zeit, die auf Konrads Seite
entsteht (§15.1). `submission_time()` liest heute `git log -1 --format=%ct`, also die Committer-Zeit
— das ist schon die richtige, solange der PR auf Konrads Seite committet wird, und wäre die falsche,
wenn fremde Commits unverändert übernommen werden.

### §13.8 Was der Auftrag an diese Sitzung anders beschrieb

Der Auftrag sagte, das Depot habe keinen einzigen Commit und `DEVELOPMENT_PLAN.md` müsse neu
entstehen. Tatsächlich gab es beim Beginn dieser Sitzung zwei Commits (`46ea8f0`, `b8680fd`), ein
`DEVELOPMENT_PLAN.md` mit §1.1–§1.12, ein `TODO.md`, ein `CHANGELOG.md` und vier statt drei
Testdateien (`tests/test_i18n.py` kam hinzu). Deshalb ist §1 nicht die Architektur-Entscheidung,
sondern bleibt „Erste Entscheidungen“, und der Entwurf des Dienstes beginnt bei §2. Fehlte
tatsächlich nur `STATUS.md` (Playbook §5.1); die Datei existiert jetzt.

Während diese Sitzung schrieb, kam `a5736a3` dazu (§1.13, Kontaktadresse bestätigt, und eine
genauere CSP-Zeile in `TODO.md` Punkt 5). Der Entwurf §2–§15 ist danach angehängt, die
Abschnittsnummern stoßen sich also nicht; wer parallel weiterarbeitet, hängt an §15 an.

## §14 Offene Fragen: Konrads Entscheidungen

Keine davon löst diese Sitzung. Entschiedenes bleibt an seiner Nummer stehen, damit Verweise
gelten. **Stand 2026-11-19: offen sind 3, 4, 9, 15, 17 und 19, dazu die Einzelheiten von 11.**
Entschieden sind 1, 2, 5, 6, 7, 8, 10, 12, 13, 14, 16 und 18; zwei davon gelten inzwischen
anders, als sie hier stehen (7 und 12, jeweils mit einem Nachsatz). Am 2026-11-17, nach sieben
Runden, waren es acht entschiedene und zehn offene.

1. ~~**Nutzerkennzeichen**~~ — **entschieden: der Teamname, ein Freitextfeld** (§4.1, §13.1).
   Daraus neu: Punkt 9.
2. ~~**Größe des echten Testsatzes**~~ — **entschieden: 4 000** (§21.6, 2026-11-18). Der frühere
   Text: (§9.4, §16.4). Mit §16 ist das ein Schalter im
   Moderations-Interface statt einer einmaligen Festlegung — aber der **erste Wert** ist zu wählen.
   Empfehlung: ≥ 1000. Jede Änderung erzeugt `ground_truth.csv` und `sample_submission.csv` neu,
   ändert `EXPECTED_ROWS` in `tools/validate.js` und macht alle bestehenden Abgaben ungültig; sie
   gehört deshalb zwischen Semester, nie in einen laufenden Wettbewerb.
3. **Die Toleranzwerte der Gewinnerprüfung** (§9.3, §9.4): 99 % / 95 % als Anteil, oder eine
   absolute Zahl von Labels. Dazu die Zeitschranke des Nachlaufs (Vorschlag ≤ 10 min, CPU, kein
   Netz).
4. **Zeitzone der Kontingente** (§4.3): Europe/Berlin, wie vorgeschlagen, oder UTC für alles.
5. ~~**Das Tor für `/mod`**~~ (§6) — **entschieden am 2026-11-18: `basic_auth` im Caddy-Block**
   (§22). Zur Wahl stand das Muster `hainrich2` mit dem Tor im Dienst und einem `LoadCredential`.
6. ~~**Die Abbruchbedingung der Verwerf-Regel**~~ — **entschieden in zwei Schritten:** Schutz nur
   mit Rang (§4.8), und ist danach nichts mehr zu verwerfen, geht die App in einen **Error-State**
   (§4.10), statt Geschütztes zu brechen. Daraus neu: Punkt 15.
7. ~~**Ob der Pyodide-Container je kommt**~~ — **entschieden mit Variante B** (§15.2): tragend,
   COOP/COEP/`wasm-unsafe-eval` nur für die Abgabeseite (§10). *Gebaut ist es anders (§26 bis
   §28, §33): eine eigene Seite „Entwickeln“, `'wasm-unsafe-eval'` nur am Skript des Workers,
   kein COOP und kein COEP.*
8. ~~**Ob das Label-Probing eingedämmt werden soll**~~ (§4.6, §13.2) — **entschieden am
   2026-11-18: ja, gezeigt wird die Hälfte, gereiht nach allem** (§30). Offen bleibt daran der
   Weg über den Rang (§30.3). Der frühere Text: und wenn ja, **jetzt billig**:
   Mit dem Generator (§16) kostet ein Public/Private-Split nichts mehr (§16.2). Empfehlung: diesen
   Weg, falls überhaupt.
9. **Teamnamen ohne Passwort** (§4.1): Dass jeder unter jedem Namen abgeben kann, hinnehmen — oder
   ein Geheimnis je Team, womit das Projekt bei einem Konto wäre, das es nicht will. Dazu die
   Normalisierung (NFC, trimmen, `casefold`) und die erlaubten Zeichen bestätigen.
10. ~~**Die Platzgrenze und wo gezippt wird**~~ — **ganz entschieden** (§4.7): Die 500 MB bleiben
    bewusst so, als Not-Aus und nicht als laufende Bremse, und **nichts wird gezippt** — wir
    verlassen uns auf Gits Speicherstrategie, die Textabgaben desselben Teams delta-komprimiert,
    was ein Zip verhindert hätte. Gemessen wird der Bytezähler des Dienstes, nicht das Depot
    (§15.6).
11. **Grandfathering** (§17) — **entschieden: ja, und kein Depot je Semester.** Offen sind die
    Einzelheiten: wann es läuft (zum Semesterende von Hand in der Moderation, wie der Seed?), was
    „Spitze“ bei mehreren Wettbewerben heißt, und ob eine Jahres-Spitze ihren Code behält oder nur
    ihre Zeile auf der Bestenliste.
12. ~~**Wo das Moderations-Interface läuft / ob die Labels auf den Server müssen**~~ —
    **entschieden: nein, die Labels bleiben, wo sie sind** (§5). Gerechnet wird in der Moderation,
    bei Konrad. *Seit dem 2026-11-18 anders (§24, §30.4): Der Server wertet selbst aus, die
    Labels liegen dort bei einem eigenen Benutzer, und bei Konrad wird nicht mehr gerechnet.*
13. ~~**Wer den Pull Request anlegt**~~ — **entschieden: der Dienst, mit einem Schreibtoken auf ein
    eigenes Einreichungs-Depot** (§15.5). Einen PR kann nur ein angemeldetes Konto anlegen, also
    fiel der Weg „Teilnehmende legen ihn selbst an“ weg — und mit dem Token fällt der Pull Request
    als Mechanismus gleich mit: Der Dienst committet auf einen eigenen Zweig. Empfehlung der
    Sitzung für die Art der Zugangsdaten: ein **Deploy-Key** (eng von Bauart, kann keinen PR
    anlegen, was hier kein Verlust ist), `main` per Ruleset geschützt, das Token beim **Worker**
    und nicht beim Web-Prozess (§15.5.3). Das Depot heißt **`compete-submissions`**, vorerst
    privat, später eventuell öffentlich (§15.5.2) — was heute schon im öffentlichen Text stehen
    muss, weil eine Git-Geschichte sich nicht halb veröffentlichen lässt.
14. ~~**Die Lesart von „vier plus die neuste“**~~ — **entschieden: fünf** (§4.9). Vier beste plus
    die neuste; vier, wenn die neuste schon unter den besten ist.
15. **Die Reserve für den Error-State** (§4.10): Vorschlag zwei Zahlen — bei 500 MB nichts Neues
    mehr annehmen, bis 550 MB darf der Speicher noch wachsen, damit ein laufender Schreibvorgang
    zu Ende kommt und der Halt selbst nicht am Platz scheitert.
16. ~~**Wo der Sampler lebt**~~ — **entschieden** (§21, 2026-11-18): eine eigene Fassung hier.
    Die erzeugte Datei bleibt die Wahrheit (§16.3). Die frühere Empfehlung der Sitzung war:
    außerhalb erzeugen, nur das Erzeugnis hereinlegen (compete bleibt ML-frei, wie die
    Playbook-Zeile es führt), der Seed ist die Herkunft, die erzeugte Datei die Wahrheit, und ein
    Test hält für einen festen Seed den Hash fest.
17. **Reicht das Tageskontingent als Schranke für Unbewertetes?** (§15.6.1) Weil rang-abhängiges
    Verwerfen erst beim Bewerten passiert, kann ein Team zwischen zwei Auswertungen anhäufen. Zehn
    am Tag je Teamname ist dann die einzige Schranke. Die Sitzung hält das für genug — zu
    bestätigen, oder ein eigener Deckel für Unbewertetes je Team.
18. ~~**Prüfseite jetzt oder mit der Abgabeseite?**~~ — **entschieden: jetzt, und am 2026-11-17
    gebaut** (§18.5, §18.6). Offen bleibt daran nur noch der Server-Teil: die **zwei CSP-Matcher**
    in der Rolle `compete`. Ohne sie blockt die ausgespielte CSP (`default-src 'none'`) das Skript,
    und die Prüfseite bliebe live stumm.
19. **Die Sprache der Prüfmeldungen** (§18.4): Im Terminal englisch (§1.8) war in Ordnung; auf einer
    deutschen Prüfseite sind es sichtbare Texte und gehören damit nach `STRINGS`, je Sprache. Also
    übersetzen — dann fährt `tests/test_parity.py` beide Sprachen — oder englisch lassen und es auf
    der Seite sagen.

## §15 Abgabeweg: Formular, eigenes Depot, und wo gerechnet wird

**Konrad, 2026-11-17.** Drei Sätze, die den Entwurf an mehreren Stellen umstellen:

1. Es gibt ein **Formular**, über das Teamname, Code und CSV hochgeladen werden.
2. Der Upload geht **über einen GitHub-Pull-Request**.
3. **„Richtig gerechnet“ wird nur im Moderations-Interface.**

Daraus folgt Angenehmes und ein paar Fragen, die vor dem Bauen beantwortet sein müssen.

**Satz 2 ist am selben Tag überholt worden, und zwar durch seine eigene Folge:** Einen Pull Request
kann nur ein angemeldetes GitHub-Konto anlegen. Weil Konrad kein Konto von Studierenden verlangen
will, schreibt der Dienst selbst — mit einem hinterlegten Schreibtoken, in ein eigenes
Einreichungs-Depot, auf einen eigenen Zweig. Der Pull Request entfällt damit als Mechanismus; was
an ihm hing (Commit-Zeit, Depot als Ablage, Moderation als Durchsicht), bleibt. Die Begründung
steht in §15.5, und was unten „PR-Weg“ heißt, ist ab dort der Commit des Dienstes.

### §15.1 Was damit einfacher wird

- **Der Abgabezeitpunkt ist wieder eine Commit-Zeit** (§1.4), und §13.7 löst sich auf: Abgaben
  landen als Commits, also greift die Regel, die schon da ist. Eine Einschränkung bleibt — die
  Autorenzeit eines Commits kommt von der Uhr des Autors, und sie entscheidet bei Gleichstand über
  den Rang (§1.6). Zu nehmen ist die Zeit, die **auf Konrads Seite** entsteht (Commit-Zeit auf dem
  Zielzweig bzw. die Zeit, zu der der Dienst den PR anlegt), nicht die Autorenzeit.
- **Die Labels müssen vielleicht nicht auf den Server.** §5 schloss „der Server muss bewerten, also
  müssen die Labels dorthin“ — aus dem Deckel, nicht aus der Bestenliste. Wenn das Bewerten im
  Moderations-Interface passiert und das dort läuft, wo Konrad ist, dann bleiben die Labels, wo sie
  heute sind, und die Risikoverschiebung aus §5 findet nicht statt. **Das hängt an einer Frage, die
  offen ist (§15.3).**
- **Kein eigener Speicherdienst.** Der Ablageort ist das Depot, mit Geschichte, Diff und Review.
  Die Moderation kann ein PR-Review sein, bevor sie eine eigene Oberfläche ist (§6).

### §15.2 Zwei Abgabevarianten

- **A: Code, CSV und Teamname.** Die CSV entsteht bei den Teilnehmenden, wie bisher gedacht.
- **B: Code und Teamname, die CSV entsteht in Pyodide im Browser.** Damit ist §10 **nicht mehr
  optional**: Für Variante B ist der Pyodide-Container der Abgabeweg, und seine Kopfzeilen (COOP
  `same-origin`, COEP `require-corp`, CSP mit `'unsafe-eval'` und `'wasm-unsafe-eval'`,
  `worker-src 'self'` ohne `blob:`) sind nicht Vorsorge, sondern Voraussetzung — auf dieser einen
  Seite. Die Empfehlung aus §10, die Zeilen gleich in die Rolle `compete` zu schreiben, wird damit
  zur Notwendigkeit.

Was Variante B mitbringt:

- `margins.csv` und ein Manifest **entstehen von selbst** (§3), die Empfehlung wird zur Vorgabe für
  diesen Weg.
- Die Variante braucht die **Testbilder im Browser**. Sie müssen also ausliefert werden — was
  ohnehin nötig ist, damit überhaupt jemand vorhersagen kann —, aber zu den ~25 MB Erstladung
  (§10) kommen die Bilder dazu. Bei einem Testsatz von 1000 Bildern ist das die Zahl, die über die
  Brauchbarkeit dieses Wegs entscheidet, und sie hängt an §14 Punkt 2.
- **Kein Beweis der Urheberschaft.** Eine im Browser erzeugte CSV *sieht* aus wie das Ergebnis des
  eingereichten Codes, ist aber clientseitig und manipulierbar. Sie macht die Gewinnerprüfung (§9)
  billiger, weil sie eine Spur mitbringt („im Browser aus diesem Code erzeugt, Fassungen X“), aber
  sie ersetzt sie nicht. Der Satz aus §9.3 bleibt: Der Nachlauf bestätigt die Urheberschaft und
  ändert die Rangfolge nicht.
- Pyodide hat **kein torch und kein tensorflow** (§10). Wer in Variante B abgibt, hängt am
  torch-Shim über tinygrad, und der ist eine Lehr-Teilmenge. Das muss im öffentlichen Text stehen,
  sonst baut jemand ein Modell, das dort nicht läuft.

### §15.3 Fragen am Abgabeweg (zwei davon am 2026-11-17 entschieden)

Sie entscheiden über Aufwand und über §5.

- ~~**Wer legt den PR an?**~~ — **entschieden am 2026-11-17 (Konrad): der Dienst, mit einem
  hinterlegten Schreibtoken, beschränkt auf das Einreichungs-Depot.** Siehe §15.5; damit entfällt
  der Pull Request als Mechanismus gleich mit.
- **Wo läuft das Moderations-Interface?** Auf dem Server (dann müssen die Labels dorthin, §5 gilt
  wie geschrieben) oder lokal bei Konrad (dann gilt §5 nicht, und der Containerlauf aus §8 ist
  keine Frage des VPS, sondern von Konrads Rechner — was die Sicherheitslage ändert, nicht
  auflöst). Die vorbereitete Rolle `compete` kennt heute **keinen Prozess**: Sie liefert elf
  statische Dateien aus und antwortet auf alles Unbekannte mit 404. Ein Dienst, ein
  Moderationspfad und ein Container sind dort noch nichts — das ist der Aufwand aus §11, Zeile
  „Rolle `compete`“, und er ist mit der vorbereiteten Rolle nicht erledigt, sondern unberührt.
- **Wer prunet?** Verwerfen heißt bei einem Depot: einen Commit schreiben, der Dateien löscht. Das
  braucht Schreibrecht und eine Entscheidung, ob die Geschichte mitgeht (§15.4).
- **Geht GitHub in den Datenschutztext?** Ja, aber weniger als vorher. Mit dem Token-Weg (§15.5)
  brauchen Teilnehmende **kein Konto bei einem Dritten** und werden auch nicht dorthin geleitet —
  ihr Browser spricht nur mit `compete.konradvoelkel.com`. Der Satz, die Seite lade nichts von
  fremden Servern nach, bleibt damit wahr. Gespeichert werden die Abgaben aber bei GitHub, also
  bleibt ein Auftragsverarbeiter in den USA, und das gehört in `texte/datenschutz.html`, zusammen
  mit der Sicherung (§13.3). `TODO.md` Punkt 1 sagt genau das.

### §15.4 Der Fallstrick: eine Platzgrenze auf einem Depot

`git rm` schrumpft die Geschichte nicht. Wer 1000 Einreichungen aufgenommen und 500 verworfen hat,
hat die 500 weiter im Depot — in jedem Klon, in jeder Sicherung, und die Platzgrenze aus §4.7
gemessen am Arbeitsbaum sagt das Gegenteil. Drei Haltungen (Sitzung):

1. **Die Platzgrenze gilt für den Arbeitsbaum**, und die Geschichte wächst, bis irgendwann
   `git gc --aggressive` oder ein Neuanfang des Depots nötig ist. Ehrlich nur, wenn es dasteht.
2. **Abgaben kommen nicht ins Depot**, sondern in ein Verzeichnis neben ihm, und der PR trägt nur
   die Rangliste. Dann ist der Abgabeweg kein PR mehr, sondern wieder ein Speicherdienst — und
   §15.1 gilt nicht.
3. **Ein eigenes Depot je Semester**, das am Ende archiviert und neu angelegt wird. Die Geschichte
   bleibt endlich, ohne dass jemand sie umschreibt.

**Entschieden am 2026-11-17 (Konrad): nicht Weg 3.** Kein Depot je Semester. An seine Stelle tritt
das **Grandfathering** aus §17: Am Ende eines Jahrgangs überlebt die Spitze, markiert als „top of
2026“, und die Jahres-Spitzen überleben künftige Grandfatherings.

Damit gilt für die Geschichte **Weg 1**: Sie wächst, auch um Verworfenes, und irgendwann ist ein
Repack oder ein Neuanfang nötig. Das kostet heute nichts, muss aber dastehen. Und es ist der Grund,
warum im Depot **nicht** gezippt werden sollte (§4.7): Zwei Textabgaben desselben Teams
delta-komprimiert Git fast auf eine, zwei Zips nicht.

### §15.5 Der Token-Weg, und warum damit der Pull Request wegfällt

**Konrad, 2026-11-17**, auf die Frage, ob man für einen Pull Request ein GitHub-Konto braucht.

**Antwort: ja.** Einen Pull Request kann nur ein angemeldetes Konto anlegen; anonyme Pull Requests
gibt es bei GitHub nicht. Bei einem **privaten** Depot kommt dazu, dass Außenstehende es nicht
einmal sehen, geschweige denn forken können — sie bräuchten erst eine Einladung. Für einen Kurs
heißt das: jede und jeder ein GitHub-Konto, und Konrad verwaltet die Einladungen. Das ist der Weg,
den Konrad verworfen hat, zu Recht.

**Entschieden: Der Dienst hält ein Schreibtoken, beschränkt auf das Einreichungs-Depot.** Konrad
ausdrücklich: „es darf auf jeden Fall ein Schreibtoken im Server rumliegen, das kann ja restricted
auf das Einreichungs-Repo sein.“

**Daraus folgt sofort: Der Pull Request fällt weg.** Ein PR ist der Weg, eine Änderung von außen
zur Durchsicht vorzulegen. Wenn der Dienst selbst schreibt, gibt es niemanden von außen und nichts
vorzulegen — die Durchsicht ist das Moderations-Interface (§6), nicht ein PR-Review. Der Dienst
**committet** also, und zwar auf einen eigenen Zweig. Was §15.1 bringt (Abgabezeit ist eine
Commit-Zeit, §13.7 hinfällig), gilt dabei unverändert und sogar sauberer: Die Committer-Zeit setzt
der Dienst, sie kommt also von Konrads Seite und nicht von der Uhr eines Fremden.

### §15.5.1 Welche Art von Zugangsdaten

Drei kommen in Frage, von eng nach weit:

| | Umfang | Kann committen | Kann einen PR anlegen |
|---|---|---|---|
| **Deploy-Key** (SSH, je Depot) | genau **ein** Depot, von Bauart | ja | **nein** (nur Git, keine API) |
| **Fine-grained Token** | ausgewählte Depots, einzelne Rechte | ja | ja |
| **GitHub App** | installiert auf ausgewählte Depots | ja | ja |

**Empfehlung der Sitzung: ein Deploy-Key mit Schreibrecht auf ein eigenes Einreichungs-Depot.** Er
ist das engste, was überhaupt pushen kann — die Beschränkung auf ein Depot ist seine Bauart und
nicht eine Einstellung, die man falsch setzen kann. Dass er keinen Pull Request anlegen kann, ist
nach dem Absatz oben kein Verlust, sondern erspart das Nachdenken darüber. Ein Fine-grained Token
hängt an einem Benutzerkonto, handelt also als Konrad und läuft ab, muss also erneuert werden; eine
GitHub App wäre die saubere Fassung mit kurzlebigen Token, hat aber mehr Teile, als dieses Projekt
braucht.

Zwei Dinge, die ein Deploy-Key **nicht** von selbst einschränkt und die deshalb dazugehören:

- Er darf auf **jeden** Zweig pushen und auch mit Gewalt (`--force`), solange nichts es verbietet.
  Also: ein eigener Zweig für Einreichungen, und `main` per Ruleset gegen Push und Force-Push
  geschützt.
- Er darf das Depot **lesen**. Darin dürfen also keine Geheimnisse liegen — was zutrifft, weil die
  verborgenen Labels bei Konrad bleiben (§5, §16) und `*/data/ground_truth.csv` gitignored ist.

### §15.5.2 Ein eigenes Einreichungs-Depot

Konrads Wort „Einreichungs-Repo“ ist mehr als eine Benennung, und diese Sitzung nimmt es als
Entscheidung: **Einreichungen gehen nicht in `konradvoelkel/compete`, sondern in ein eigenes
Depot.** Das ist gleich dreifach gut:

- Der Schreibschlüssel kommt an den **Code** nicht heran. Fällt der Server, ist der Schaden auf
  Abgabedaten begrenzt.
- Die Geschichte, die unbegrenzt wächst (§15.4, §17), wächst in einem Depot, das man **unabhängig**
  repacken oder archivieren kann, ohne die Geschichte des Codes anzufassen. Damit ist ein Stück des
  Vorteils zurück, den das verworfene „Depot je Semester“ gehabt hätte — ohne es je Semester zu tun.
- `konradvoelkel/compete` bleibt, was die Playbook-Zeile von ihm sagt: Code, elf gebaute Dateien,
  kein ML und keine Abgaben.

**Entschieden, Konrad, 2026-11-17: Das Depot heißt `compete-submissions` und bleibt vorerst
privat; später eventuell öffentlich.**

Das „später eventuell öffentlich“ ist kein Nachsatz, sondern eine Vorgabe für heute, denn eine
Git-Geschichte kann man nicht halb veröffentlichen. Was je in dieses Depot committet wird, wird im
Fall der Veröffentlichung lesbar — **auch das, was längst verworfen ist** (§15.4: `git rm`
schrumpft die Geschichte nicht). Drei Folgen, alle billig, wenn sie von Anfang an gelten:

- **Der öffentliche Text muss es von Anfang an sagen** (§12). Abgaben später zu veröffentlichen,
  die unter der Erwartung „wird nicht veröffentlicht“ eingereicht wurden, wäre ein neuer Zweck für
  Daten, die für einen anderen erhoben wurden. Wer es vorher sagt, hat das Problem nicht. Die
  mildere Fassung, falls das zu weit geht: nur die Jahres-Spitzen veröffentlichen (§17) — die sind
  ohnehin die einzigen, die bleiben, und ihre Urheberschaft ist geprüft (§9).
- **Das neue Depot braucht seine eigene `.gitignore`.** Die von `konradvoelkel/compete` gilt dort
  nicht, und das Gate in `tools/build.py` schützt `dist/`, nicht ein fremdes Depot.
  `ground_truth.csv` darf dort nie landen — heute kein Problem, weil die Labels bei Konrad bleiben
  (§5, §16), aber genau deshalb muss der Eintrag da sein, bevor jemand auf die Idee kommt, zum
  Bewerten „kurz“ eine Kopie hineinzulegen.
- **Teamnamen sind schon öffentlich** (Bestenliste), hier ändert sich nichts. Der Unterschied
  betrifft Code und Vorhersagen.

### §15.5.3 Wo das Token liegt und wer es anfassen darf

Hier gibt es ein Vorbild im eigenen Server-Repo, und es ist genau der richtige Zuschnitt
(nachgesehen am 2026-11-17 in `roles/hainrich2/templates/`):

- **`hainrich2-web.service.j2`** hat `IPAddressDeny=any` mit `IPAddressAllow=localhost`, denn „der
  Web-Prozess redet nur mit Caddy“ — und der Kommentar sagt weiter, er habe **keinen API-Key**, „so
  käme er auch mit einem nicht nach außen“. Zwei Riegel, nicht einer.
- **`hainrich2-worker.service.j2`** hat **kein** `IPAddressDeny`, „er muss nach außen
  (api.anthropic.com)“, und er ist der, der `LoadCredential=anthropic` hält.

**Also für compete:** Der Web-Prozess nimmt die Formulare an, ist damit die Fläche nach außen — und
bekommt **kein Token und kein Netz** (`IPAddressDeny=any`, `IPAddressAllow=localhost`). Das Pushen
macht ein **oneshot-Worker** an der `.path`-Einheit (§8.1), der das Token per `LoadCredential`
bekommt und als einziger nach `github.com` darf. Wer den Web-Prozess übernimmt, hat damit weder den
Schlüssel noch einen Weg hinaus.

Dazu die Hygiene, die aus dem Server-Repo ohnehin gilt: Das Geheimnis steht in
`ansible/host_vars/server/vault.yml`, liegt auf der Maschine als Datei mit `0600` unter
`/etc/compete/`, kommt über `LoadCredential` in die Einheit, steht nie im Arbeitsbaum und nie in
einer Protokollzeile. Erneuern gehört in den Betriebsablauf, auch bei einem Deploy-Key (dann als
Austausch des Schlüssels).

**Was damit der Aufwand aus §11 wird:** Die Zeile „Rolle `compete`“ wächst um den Worker mit
Netzausnahme und das Geheimnis — eine halbe bis ein Tag mehr, und es ist der Teil, der Konrads
Zustimmung für jeden echten Lauf braucht.

### §15.5.4 Der Weg von Hand bleibt als Rückfall

Falls das Token doch nicht sein soll: Dann ist der Abgabeweg eine Datei, die bei Konrad ankommt,
und er committet sie von Hand — das ist `TODO.md` Punkt 1, Weg eins („von Hand am Laptop, geht
heute“). Der Dienst entfällt damit, die Kontingente und das Verwerfen aus §4 entfallen mit ihm, und
übrig bleibt die Seite, die es heute schon gibt. Das ist kein kleinerer Dienst, sondern keiner;
es gehört hierher, damit die Alternative benannt ist und nicht als Zwischenstufe missverstanden
wird.

### §15.6 Was im Depot liegt und was auf dem Server

**Konrad, 2026-11-17:** Im Abgabe-Depot liegen Code und `submission.csv`; auf dem Server braucht es
nur den Punktwert je Teamname und Commit-Hash. Nichts gezippt.

**Im Kern richtig, mit vier Zusätzen.** Der Commit-Hash als Schlüssel ist gut gewählt: Er benennt
genau die Bytes, die bewertet wurden. Wird je umgeschrieben oder mit Gewalt gepusht, passt der Hash
nicht mehr, und das fällt auf statt durchzurutschen. Dazu gehört die Konvention: **ein Commit je
Einreichung**, sonst benennt der Hash keine Einreichung.

Was in der Tabelle neben Teamname und Hash stehen muss:

1. **Zwei Kennzahlen, nicht eine.** Die Rangfolge ist Accuracy, dann Macro-F1, dann die frühere
   Abgabe (§1.6). Mit nur einem Punktwert ist der zweite Schlüssel weg und Gleichstände werden
   anders aufgelöst als angekündigt.
2. **Der Abgabezeitpunkt.** Er ist der dritte Rangschlüssel und entscheidet, welche Einreichung die
   „neuste“ ist (§4.9). Ableitbar wäre er aus dem Commit — aber nur mit dem Depot in der Hand, und
   das hat der Server nach dieser Aufteilung gerade nicht. Der Dienst **setzt** die Zeit, wenn er
   committet (§15.5), also schreibt er sie mit.
3. **Gültig oder nicht, und bei ungültig die Begründung.** Die Seite zeigt „Abgelehnte Abgaben“ mit
   Grund, und §4.9 behält die neuste auch dann. Gespeichert werden die `Problem`-Schlüssel samt
   Zahlen, nicht die Datei — ein paar Byte, und `Problem(key, params)` ist genau dafür gebaut, weil
   es in jeder Sprache ausgegeben werden kann (§6, §4.4).
4. **Die Bytezahl der Einreichung.** Sie ist, was der Dienst für die Grenze aus §4.7 mitzählt, und
   sie ist die einzige der vier Angaben, die mit dem Bewerten nichts zu tun hat.

Damit ist die Tabelle je Einreichung etwa: Teamname, Commit-Hash, Zeit (UTC), Accuracy, Macro-F1,
gültig, Problem-Schlüssel, Bytes. Das sind Größenordnungen von hundert Byte je Zeile, bei 1000
Einreichungen also ein Nichts — die Tabelle ist kein Speicherthema.

### §15.6.1 Die Folge, die etwas verschiebt: geprunt wird beim Bewerten

**Der Server hat keine Labels** (§5, §16) und kann deshalb nichts bewerten. Also kann er auch die
Regeln nicht anwenden, die einen Rang brauchen: den Deckel von fünf je Team (§4.9) und „die beste
je Team“ (§4.4). Die Aufteilung trennt damit zwei Dinge, die bisher in einem Satz standen:

- **Der Server** macht, was ohne Labels geht: Format prüfen (die Test-IDs sind öffentlich, dafür
  braucht er die Labels nicht, §2), die Kontingente zählen (10 am Tag je Teamname, 500 am Tag),
  die Zählgrenze und die Bytegrenze führen, committen, die Seite ausliefern und den Error-State
  zeigen.
- **Die Moderation** bewertet, schreibt die Tabelle und **verwirft**. Rang-abhängiges Verwerfen
  passiert also bei Konrad, nicht beim Eingang.

Daraus folgt eine Eigenschaft, die man sehen will, bevor sie auffällt: **Die Bestenliste hinkt dem
Eingang nach.** Eine Einreichung liegt im Depot, unbewertet, bis Konrad auswertet; bis dahin steht
sie nicht auf der Liste und zählt für den Deckel je Team nicht. Für einen Kurs ist das in Ordnung,
wenn es dasteht (§12).

**Und es ist zugleich die wirksamste Bremse gegen das Label-Probing** (§4.6, §13.2), ohne dass
jemand sie dafür gebaut hat: Probing braucht Rückmeldung je Versuch. Kommt die Rückmeldung nur,
wenn Konrad auswertet, ist das Orakel so langsam wie seine Hand. Das ersetzt den
Public/Private-Split aus §16.2 nicht als Zusage, nimmt ihm aber die Dringlichkeit.

Was der Server **zwischen** zwei Auswertungen braucht, damit die Grenzen trotzdem halten: eine Zahl
für unbewertete Einreichungen je Team (sonst kann ein Team zwischen zwei Auswertungen beliebig viele
anhäufen, jede unter dem Deckel von fünf, weil keine einen Rang hat). Vorschlag der Sitzung: Die
Kontingente aus §4 tun das schon — zehn am Tag je Teamname ist genau diese Schranke. **Zu
bestätigen (Konrad), §14 Punkt 17.**

### §15.6.2 Was dadurch wegfällt

Diese Aufteilung streicht Arbeit und Risiko, und das sollte dastehen, weil es den Aufwand aus §11
ändert:

- **Teilnehmercode liegt nie auf dem Server.** Er geht durch den Dienst hindurch in das Depot und
  bleibt nicht liegen. Damit:
  - **§13.3 wird kleiner.** `/srv` steht in `restic_paths`, aber dort liegt künftig nur die
    Punktetabelle, nicht fremder Code. Der Datenschutztext muss GitHub als Ablage nennen (§15.3),
    nicht mehr die eigene Sicherung als Ort fremden Codes.
  - **§6 und §7 laufen bei Konrad.** Code lesen und der statische Prüfer brauchen den Code, und der
    ist dort, wo bewertet wird. Die Gefahr, die `innerHTML` in einer Moderationsoberfläche wäre,
    bleibt dieselbe — aber sie trifft Konrads Browser, nicht eine öffentliche Seite.
  - **§8 verliert seinen schärfsten Satz.** „Fremder Python auf Konrads VPS“ steht nicht mehr zur
    Debatte: Der VPS hat den Python nicht. Übrig bleibt „fremder Python auf Konrads Rechner“, und
    dafür gilt §8.2 unverändert — rootless podman, `--network=none`, Deckel, Gegenproben. Nur ist
    es keine Frage der Rolle `compete` mehr.
- **Der Dienst braucht keinen Speicher für Abgaben**, nur eine kleine Tabelle und die Schlange für
  den Worker (§15.5.3). `ReadWritePaths` in der systemd-Einheit wird entsprechend klein.

## §16 Die verborgenen Labels werden erzeugt, nicht gelagert

**Konrad, 2026-11-17.** Die Verteilung ist bekannt — es gibt einen Dreiecks- und einen
Quadrate-Sampler —, also sind die Labels leicht zu erzeugen. **Geheim ist nur der Seed**, mit dem
der Testsatz gezogen wurde. Den ändert Konrad von Semester zu Semester von Hand im
Moderations-Interface, und dort ändert er bei Bedarf auch die **Größe** des Test- bzw.
Validierungssatzes.

Nachgesehen: Der Sampler ist `devnotes/formen.py` im EiDL-Skript
(`/home/konrad/Sciebo/hhu/eidl-26/eidl-skript`). Reines NumPy, kein torch, 32×32 Graustufen; eine
`ShapeConfig` hält alles, was die Verteilung festlegt; gerendert wird über die vorzeichenbehaftete
Distanzfunktion des Polygons; die Klassen kommen 50:50 und in zufälliger Reihenfolge;
`DREIECK, QUADRAT = 0, 1`. Das passt zu `ALIASES = {"0": "triangle", "1": "square"}` in
`evaluate.py`.

### §16.1 Was der Seed schützt und was nicht

**Der Seed schützt den billigen Weg, nicht den offensichtlichen.** Die Testbilder müssen
veröffentlicht werden, sonst kann niemand vorhersagen — und ein Dreieck sieht aus wie ein Dreieck.
Wer die Labels will, schaut hin: von Hand bei 200 Bildern in einer Stunde, mit irgendeinem
Standardmodell in einer Minute. Der geheime Seed verhindert nur, den Satz **mit Labels direkt neu
zu ziehen**, ohne überhaupt ein Bild anzusehen.

Das ist für eine Lehrveranstaltung in Ordnung, aber es muss dastehen, damit später niemand glaubt,
die Labels seien geschützt. Was die Rangfolge wirklich verteidigt, ist nicht die Geheimhaltung,
sondern die Gewinnerprüfung (§9): Dort muss aus dem eingereichten Code die eingereichte CSV
herauskommen. Wer die Bilder von Hand labelt, hat keinen Code, der das erklärt.

### §16.2 Die Gelegenheit, die der Generator eröffnet

**Damit wird die eine echte Antwort auf das Label-Probing billig** (§4.6, §13.2, §14 Punkt 8): Ein
Generator kann beliebig viele Bilder liefern. Also kostet es nichts,

- einen **öffentlichen, gelabelten** Trainings- und Validierungssatz mitzugeben (Studierende
  brauchen ihn ohnehin, und er muss nicht knapp sein), und
- den **geheimen** Testsatz in einen öffentlich bewerteten und einen zurückgehaltenen Teil zu
  schneiden (Public/Private-Split), sodass die Zahl auf der Bestenliste nicht mehr die Zahl ist,
  die am Ende zählt.

Bisher war der Split teuer, weil er den knappen Testsatz halbiert hätte. Mit dem Generator ist er
eine Zeile. **Empfehlung der Sitzung:** diesen Weg nehmen, wenn das Probing überhaupt eingedämmt
werden soll — er ist der einzige, der nicht an einer Identität hängt, die das Projekt nicht hat.

### §16.3 Der Fallstrick: ein Seed ist ein Rezept, eine Datei ist die Wahrheit

**Das ist der Punkt, an dem diese Entscheidung teuer werden kann.** Heute ist
`ground_truth.csv` eine Datei: unveränderlich, und was einmal bewertet wurde, bleibt bewertet. Ein
Seed ist dagegen eine **Anleitung**, und sie ist nur so stabil wie ihre Umsetzung:

- Jedes Feld von `ShapeConfig` ändert den ganzen Strom. Der Sampler weiß das von sich selbst — sein
  Docstring sagt, wer an der Verteilung etwas ändert, ändert damit auch die Abbildung im Skript und
  eine Messung, „beide neu erzeugen“.
- Er zieht **mit Verwerfen** („was nirgends hineinpasst, wird neu gezogen“, bei dieser
  Konfiguration 4,4 %). Wie viele Zufallszahlen verbraucht werden, hängt also von der
  Konfiguration ab; eine kleine Änderung verschiebt alles danach.
- NumPy garantiert den Bitstrom eines Bitgenerators, aber nicht, dass jede Methode darauf über alle
  Fassungen denselben Strom liefert — und der Sampler ist mehr als eine Methode.

Geht eines davon unbemerkt kaputt, verschiebt sich die Bestenliste **rückwirkend**, ohne dass
jemand etwas geändert zu haben glaubt. Deshalb:

**Empfehlung der Sitzung: Der Seed ist die Herkunft, die erzeugte Datei ist die Wahrheit.** Einmal
erzeugen, `ground_truth.csv` und die Bilder als Erzeugnis ablegen, den Seed und die
`ShapeConfig` daneben protokollieren, und einen Test, der für einen festen Seed den Hash des
erzeugten Satzes festhält. Genau dieses Muster hat `tools/placeholder_data.py` schon: ein fester
Seed, und die Datei wird nie überschrieben, weil sie nicht wiederherstellbar ist. Dieselbe Lehre
steht in der Nachbarsitzung zum Tar in `futurecoder` — fünf Läufe, ein fester Hash, und erst dann
ist „reproduzierbar“ eine Messung.

### §16.4 Was daran hängt

- *Überholt am 2026-11-18 durch §21: Der Generator lebt jetzt hier, weiter ohne ML.*
  **Kein ML in diesem Depot.** Die Playbook-Zeile zu compete (§7 dort) nennt „**kein ML im Repo**“
  als Eigenschaft. `formen.py` hierher zu holen würde das aufgeben, und der Sampler lebt außerdem
  in einem anderen Depot, müsste also gepinnt werden. **Empfehlung:** außerhalb erzeugen, nur das
  Erzeugnis hereinlegen — Bilder öffentlich, Labels gitignored wie heute. Dann bleibt compete
  ML-frei und der Build braucht nur, was er heute braucht.
- **Die Größe im Moderations-Interface zu ändern, berührt drei Dateien.** `ground_truth.csv`,
  `sample_submission.csv` und `EXPECTED_ROWS` in `tools/validate.js` — ein Test hält sie
  zusammen. Ein Schalter in der Oberfläche muss deshalb Erzeugen, Bauen und Ausliefern auslösen,
  sonst erzählt der Validator den Studierenden eine falsche Zeilenzahl. Und weil sich mit N auch
  die IDs ändern, sind danach **alle** bestehenden Abgaben ungültig: N ändert sich zwischen
  Semestern, nie während eines Wettbewerbs.
- **Die Klassenzuordnung steht an drei Stellen**: `DREIECK, QUADRAT = 0, 1` in `formen.py`,
  `ALIASES` in `evaluate.py`, `ALIASES` in `validate.js`. Dreht der Sampler je um, kippt die
  Bestenliste still. Ein Test, der die Zuordnung am Erzeugnis prüft, kostet wenig.

### §16.5 Nachgemessen: Ein kleines CNN löst die Aufgabe ganz

**Messung der Sitzung, 2026-11-18.** Vor einem Vorschlag für die Größen war zu klären, wie schwer
die Verteilung des Skripts ist. Gezogen mit `formen.py` (Stand `7ccf9c9` im EiDL-Skript,
`ShapeConfig` unverändert), auf `uint8` gerundet, ein CNN mit fünf Faltungsschichten und
BatchNorm, 3000 Schritte Adam mit Batch 128, ein Lauf je Zeile, geprüft auf 10 000 frischen
Bildern aus einem anderen Seed:

| Trainingsbilder | Augmentation | richtig von 10 000 |
|---|---|---|
| 1 024 | Drehen um 90°, Spiegeln, Invertieren | 10 000 |
| 4 096 | keine | 10 000 |
| 4 096 | wie oben | 10 000 |
| 16 384 | keine | 10 000 |
| 16 384 | wie oben | 10 000 |

Zum Vergleich das MLP aus Kapitel 10 des Skripts bei gleichem Budget
(`formen-stichprobengroesse.json` dort): 0,760 aus 4 096 Bildern, 0,879 aus 16 384, 0,922 aus dem
endlosen Strom; die handgebauten Merkmale zusammen 0,707.

Was daraus folgt: **Mit dieser Verteilung entscheidet die Genauigkeit die Spitze nicht.** Wer ein
CNN baut, steht bei 1,000, und unter Gleichen ordnet die Abgabezeit. Die Größe des
Trainingssatzes ist dafür keine Stellschraube, auch 1 024 Bilder reichen. Nicht gemessen: weniger
als 1 024 Bilder, andere Architekturen, mehr als ein Seed je Zeile.

Dazu zwei Messungen am Erzeugnis selbst: 16 384 Bilder wiegen als `.npz` mit `uint8` 3,0 MB,
4 000 Bilder 0,73 MB; und derselbe Seed gibt unter NumPy 2.5.4 und 2.5.5 dieselben Bytes. Das
sind zwei benachbarte Fassungen, mehr sagt die Messung nicht (§16.3 bleibt).

## §17 Grandfathering statt Depot je Semester

**Konrad, 2026-11-17.** Ein Depot je Semester (§15.4, Weg 3) will er nicht. Statt dessen, später:
**Grandfathering** — am Ende eines Jahrgangs überlebt nur die Spitzen-Einreichung, markiert als
„top of 2026“, und in Zukunft überleben genau diese Jahres-Spitzen das Grandfathering.

Das ist ein dritter Auslöser zum Verwerfen, neben Anzahl (§4) und Platz (§4.7), und der erste, der
an der **Zeit** hängt statt an einer Grenze. Er terminiert von selbst: Die Menge des dauerhaft
Geschützten wächst um etwa einen Eintrag je Jahr.

Was dazugehört:

- **Die Bestenliste bekommt einen Jahrgang.** „top of 2026“ ist sichtbarer Text, also `STRINGS`,
  je Sprache (`CLAUDE.md`, Was beißt 7). Ob die Jahres-Spitzen in derselben Tabelle stehen oder in
  einer eigenen darunter („Bestenliste“ und „Ruhmeshalle“), ist eine Gestaltungsfrage und offen.
- **Die Spitze ist genau die Einreichung, die die Gewinnerprüfung durchlaufen hat** (§9). Ihr Code
  ist damit der einzige im Depot, von dem jemand nachgesehen hat, dass er die CSV erklärt — ein
  guter Grund, gerade ihn zu behalten.
- **Mit Weg 3 abgelehnt ist auch dessen Vorteil:** Die Git-Geschichte bleibt nicht endlich. Was per
  Pull Request hereinkam, steht weiter drin, auch wenn es verworfen ist (§15.4). Das ist dann Weg 1
  dort — die Geschichte wächst, und irgendwann ist ein Repack oder ein Neuanfang nötig. Es kostet
  heute nichts und sollte dastehen, statt später zu überraschen. Die Entscheidung gegen das
  Zippen im Depot (§4.7) hängt daran.
- **Offen:** wann das Grandfathering läuft (zum Semesterende von Hand in der Moderation, wie der
  Seed?), was „Spitze“ bei mehreren Wettbewerben heißt (je Wettbewerb eine), und ob eine
  Jahres-Spitze auch ihren Code behält oder nur ihre Zeile. **§14 Punkt 11.**

## §18 Validierung im Browser

**Konrad, 2026-11-17**, nach dem Lesen der Vorschauseite: Dort steht „Prüfe deine Datei lokal
(Node.js ≥ 16, ohne Installation): `node validate.js deinname.csv --sample sample_submission.csv`“
— gedacht war aber eine Prüfung **im Browser**, clientseitig.

**Das geht, es ist der bessere Ort, und es ist weniger Arbeit als es aussieht.** Der Grund, warum es
heute nicht so ist, ist Reihenfolge und nicht Absicht: Die Seite hatte kein Skript, also musste die
Prüfung in ein Terminal. Mit dem Formular und der Pyodide-Variante bekommt die Abgabeseite ohnehin
Skript (§13.1, §15.2), und damit fällt der Grund weg.

Was es bringt:

- **Kein Node mehr nötig.** „Node.js ≥ 16, ohne Installation“ ist für jemanden mit Node schon
  installiert wahr und für alle anderen eine Hürde vor der ersten Abgabe. Das ist die Reibung, die
  Konrad gesehen hat.
- **Es verlässt den Rechner nicht.** `<input type="file">` plus `File.text()` liest die Datei im
  Browser; es wird nichts hochgeladen, um sie zu prüfen. Für den Datenschutztext ist das eine
  Zeile, die man gern schreibt.
- **Es spart Kontingent.** Wer vor dem Abschicken prüft, verbraucht keine seiner zehn Abgaben für
  eine Datei mit falschen Spalten (§4.2).

### §18.1 Ein Kern, zwei Schalen — und ausdrücklich keine zweite Fassung

**Die Gefahr an dieser Stelle ist §13.6:** eine zweite Prüfung im Browser wäre eine **dritte**
Definition von „gültig“, neben `validate.js` und `score_submission()`. Dann hätte das Projekt drei,
und `tests/test_parity.py` hielte nur zwei davon gegeneinander.

Also: **ein Kern, zwei Schalen.** Die Prüflogik (CSV zerlegen, Kopfzeile, Zeilen, IDs, Labels) wird
einmal geschrieben und von beiden Seiten aufgerufen — vom CLI und von der Seite. Kein Bundler, kein
Bauschritt für JavaScript; das Depot hat heute keinen und soll keinen bekommen.

Vorschlag der Sitzung, in der Reihenfolge der Eingriffstiefe:

- **`tools/validate.js` bleibt eine Datei und eine Adresse.** Sie wird so umgebaut, dass ihr Kern
  auch im Browser läuft: Die Prüffunktionen bekommen Text und IDs als Argumente und geben
  `{errors, warnings}` zurück, statt `fs` zu lesen und auf `console` zu schreiben. Am Ende der
  Datei steht eine Weiche — unter Node läuft die Kommandozeile wie heute, im Browser wird der Kern
  als globale Funktion bereitgestellt. Das erhält `node validate.js …` wörtlich, erhält den
  Download-Link, den die Seite schon ausliefert, und erhält `tests/test_parity.py` unverändert,
  weil der Test über das CLI geht.
- **Eine kleine Klebeschicht** als eigene Datei (etwa `web/pruefen.js`): Datei aus dem Eingabefeld
  lesen, Kern aufrufen, Meldungen in die Seite schreiben. Sie gehört in die Positivliste in
  `tools/build.py` **und** in `EXPECTED_FILES` in `tests/test_build.py` (`CLAUDE.md`, Was beißt 2).
- **Die Test-IDs holt die Seite** aus `/<slug>/data/sample_submission.csv`, derselben Datei, die
  `check_public_sample()` bewacht. Sie dort zu holen statt in die Seite zu backen, vermeidet eine
  zweite Kopie der ID-Liste — und das ist genau die Art Kopie, die später auseinanderläuft.

**Zwei Fallstricke, die beim Umbau auffallen werden:**

1. **`errors` und `warnings` sind heute Modulzustand.** Für einen einmaligen CLI-Lauf ist das
   richtig; im Browser prüft dieselbe Seite mehrmals, und die Meldungen des vorigen Durchgangs
   stünden noch da. Der Kern muss je Aufruf frische Listen zurückgeben.
2. **Die Farben und `process.exit` gehören in die Schale**, nicht in den Kern. `useColor` liest
   `process.stdout.isTTY`, das es im Browser nicht gibt.

### §18.2 Was sich an CSP und Test ändern muss

Das ist der Teil, der Geld kostet, und er ist seit heute Mittag teurer als vorher, weil die Seite
schon läuft (§10).

- **Die ausgespielte CSP erlaubte kein Skript.** Dort stand `default-src 'none'; style-src
  'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'` — eine Zeile
  für die ganze Seite. Die Prüfseite braucht `script-src 'self'` und `connect-src 'self'` (für das
  Holen der Beispielabgabe), die Abgabeseite später zusätzlich `form-action`. Also **zwei Matcher
  in der Rolle**, nicht eine aufgeweichte Zeile für alles — das wäre der stille Verlust der Zusage,
  die für die übrige Seite gilt.

  **Am 2026-11-17 im Server-Depot gebaut** (Sitzung „Cloudflare Server Updates", dort `692e13c`,
  **lokal committet, nicht ausgespielt, nicht gepusht**, als B35 in deren `TODO.md`). Die Form ist
  ein **Muster, keine Liste**: `@pruefseite path /*/check/ /*/*/check/` bekommt die weite Zeile,
  `@skriptfrei not path /*/check/ /*/*/check/` die enge; die übrigen Kopfzeilen bleiben global. Ein
  neuer Wettbewerb unter `/<slug>/check/` braucht damit kein `make site`. Der Stern reicht nicht
  über einen Schrägstrich, und `competition_paths()` erzeugt höchstens zwei Ebenen — die zwei
  Muster decken also genau ab, was dieses Depot bauen kann.

  **Die Falle dabei, und sie ist hier zu verteidigen:** `/geomforms1/check/index.html` trifft das
  Muster **nicht**, bekommt die enge Zeile und wäre eine tote Seite. Das ist die sichere Richtung
  (im Zweifel kein Skript), aber es heißt: Eine Prüfseite wird **nur** unter ihrer Adresse mit
  Schrägstrich am Ende verlinkt, nie über den Dateinamen.
  `tests/test_build.py::test_check_pages_are_only_ever_linked_with_a_trailing_slash` hält das fest
  — gegengeprobt, indem ein `href="check/index.html"` den Test scheitern lässt. Enforce, not
  declare (Playbook §3.6).

  **Ausgespielt und gemessen am 2026-11-17** (Konrad 16:59, Messung der Nachbarsitzung 16:59:59,
  25 Adressen, jede Antwort mit genau einer CSP): Die weite Zeile liegt auf `/geomforms1/check/`
  und `/geomforms1/en/check/` — damals noch 404, die Kopfzeile hängt trotzdem —, die enge
  unverändert auf allen übrigen Adressen **einschließlich** `/geomforms1/check/index.html`. Das
  Muster greift also wie gelesen. Caddy läuft seit 16:59:06 ohne Neustart.

  Zwei gemessene Eigenschaften des Musters, beide ohne Folgen und beide festzuhalten, damit sie
  niemand für Zufall hält:

  - **Es unterscheidet keine Groß- und Kleinschreibung**: `/geomforms1/CHECK/` bekommt die weite
    Zeile. Dort liegt keine Datei, also folgenlos.
  - **Es ist nicht an `geomforms1` gebunden**: `/foo/check/` und `/a/b/check/` bekommen die weite
    Zeile, `/a/b/c/check/` und `/check/` die enge. Das ist der Preis dafür, dass ein neuer
    Wettbewerb kein `make site` braucht — und es ist eine Zusage, die **dieses** Depot einhalten
    muss: Eine Prüfseite tiefer als zwei Ebenen bekäme kein Skript und wäre tot.
    `tests/test_build.py::test_every_check_page_lies_where_the_role_grants_script` hält das fest,
    gegengeprobt an einer künstlich dritten Ebene.

  **Nach dem Deploy mit Inhalt gegengeprüft** (Server-Sitzung, 17:14, eigene Zahlen): Unter
  `/geomforms1/check/index.html` blockt der Browser beide Skripte mit zwei CSP-Fehlern und
  `window.CompeteValidator` ist `undefined`. Die enge Zeile wirkt also wirklich — das ist die
  Gegenrichtung zu dem, was der Test aus §18.2 verhindert, und sie ist jetzt gemessen statt
  angenommen.

  **Erledigt: der Deploy von hier** (`site/deploy.sh`, auf Konrads Wort, mit Probelauf davor) ist am
  2026-11-17 gelaufen; `CHANGELOG.md` hält die Messwerte. Die Umleitung von `/geomforms1/check`
  auf `/geomforms1/check/` trägt die enge Zeile, weil der Matcher denselben Pfad ohne
  Schrägstrich sieht — folgenlos, auf einer Umleitung läuft kein Skript.
- **`tests/test_build.py` verbietet Skript in *jeder* gebauten Seite.** Die Zeile prüft auf
  `<script`, `<style`, `style=`, `<img`, `<iframe`, `<form` und `on…=` und ist genau das Gate aus
  Playbook §3.6, das die CSP durchsetzt statt sie zu behaupten. Sie wird **nicht gelockert, sondern
  genauer**: Für jede Seite außer der Prüf- und Abgabeseite gilt sie wie heute; für diese beiden
  gilt eine eigene Liste (Skript nur als `src` auf eigene Dateien, kein Inline-Skript, kein
  `on…=`-Attribut, kein Inline-Style). Ein Test, der „irgendwo darf Skript sein“ sagt, ist kein
  Test mehr.
- **`tests/test_evaluate.py`** prüft, dass der Teamname auf der Wettbewerbsseite escaped ist, indem
  es feststellt, dass dort kein `<script` vorkommt („The page has no script and no image of its
  own“). Für die Wettbewerbsseite bleibt das wahr. Käme je ein Teamname auf die Prüf- oder
  Abgabeseite, bräuchte dieser Test dort eine andere Formulierung.

### §18.3 Was es nicht ändert

- **Die Prüfung im Browser ist weiter nicht vertrauenswürdig** (§2). Sie ist eine Lesehilfe. Der
  Dienst prüft beim Annehmen, `score_submission()` prüft beim Bewerten. Dass der Browser denselben
  Kern benutzt, macht ihn nicht zur Instanz — er läuft auf einem fremden Rechner.
- **Der Validator darf strenger sein, nie lockerer** (§2). Mit einem Kern für beide Schalen ist das
  leichter zu halten als heute, nicht schwerer.
- **Das CLI bleibt.** Es ist das, was `tests/test_parity.py` fährt, und es ist der Weg für die, die
  lieber ein Terminal benutzen. Die Seite nennt künftig die Browser-Prüfung zuerst und das CLI
  daneben.

### §18.4 Die Sprache der Meldungen wird dringender

§1.8 entschied: Die Meldungen des Validators sind englisch, und die deutsche Seite sagt das. In
einem Terminal ist das in Ordnung. **Auf einer deutschen Seite ist es etwas anderes** — dort sind
die Meldungen sichtbarer Text, und sichtbarer Text gehört nach `STRINGS`, je Sprache (`CLAUDE.md`,
Was beißt 7). `TODO.md` führt „Deutsche Meldungen im Validator“ schon als Möglichkeit; mit der
Prüfung im Browser wird daraus eine Frage, die mit der Prüfseite beantwortet sein will. Der
Paritätstest müsste dann beide Sprachen fahren. **Offen (Konrad), §14 Punkt 19.**

### §18.5 Jetzt oder mit der Abgabeseite — entschieden: jetzt, und gebaut

**Konrad, 2026-11-17: jetzt.** Gebaut am selben Tag; was dabei entstanden ist, steht in
`CHANGELOG.md`. Der Umbau aus §18.1 ist gemacht, die Prüfseite gibt es in beiden Sprachen, und die
Tests aus §18.2 sind enger statt lockerer.

**Was dabei noch nicht getan ist, und ohne das die Seite live nicht funktioniert:** Die
ausgespielte CSP der Rolle `compete` ist `default-src 'none'` ohne `script-src`. Ein Browser
blockt dort jedes Skript, die Prüfseite bliebe also stumm. **Erst die zwei Matcher in der Rolle,
dann ausliefern** — beides im Server-Repo, beides mit Konrads Zustimmung. Bis dahin ist die
Prüfseite nur lokal gegen `dist/` zu sehen.

Die zwei Wege, die zur Wahl standen:

- **Jetzt**, als eigene kleine Prüfseite auf der laufenden Vorschau. Kostet den Umbau aus §18.1,
  die zwei CSP-Matcher und den genaueren Test — und nimmt die Node-Hürde weg, bevor die erste
  Abgabe kommt. Die Rollenänderung ist dann schon getan, wenn die Abgabeseite kommt.
- **Mit der Abgabeseite**, als ein Stück. Weniger Deploys, aber die Seite sagt bis dahin
  „Node.js ≥ 16“ — also das, was Konrad gerade als falsch gelesen hat.

Gewählt wurde der erste. Die Vorschau trägt `noindex` und hat keine Nutzer, der Rollen-Eingriff
ist derselbe, der später sowieso kommt, und die Prüfseite ist für sich nützlich, auch ohne Dienst —
sie ist der einzige Teil des ganzen Entwurfs, der ohne Server, ohne Token und ohne Labels auskommt.

### §18.6 Wie sie gebaut wurde (2026-11-17)

Entscheidungen, die beim Bauen fielen; Sitzung, soweit nicht anders vermerkt.

- **Die Prüfseite gehört einem Wettbewerb**, nicht der Seite als Ganzes: Sie prüft gegen *dessen*
  Test-IDs. Adresse ist deshalb eine Ebene unter der Wettbewerbsseite — `/<slug>/check/` und
  `/<slug>/<lang>/check/` (`check_paths()` in `tools/sitelib.py`). Ein Wettbewerb mit nur einer
  Sprache bekommt genau eine Prüfseite; `tests/test_i18n.py` prüft das mit.
- **Der Link aus der Aufgabenbeschreibung ist relativ** (`href="check/"`). Derselbe Literal ergibt
  von `/geomforms1/` aus `/geomforms1/check/` und von `/geomforms1/en/` aus `/geomforms1/en/check/`.
  Das hält `TEXT` in beiden Sprachen wortgleich, und `tests/test_i18n.py` vergleicht die `href`s
  beider Fassungen — mit einer absoluten Adresse wären sie verschieden.
- **`page()` kennt jetzt `scripts=`** und weigert sich, etwas anderes als einen eigenen absoluten
  Pfad einzubauen. Inline-Skript gibt es nicht und kann es nicht geben.
- **Jedes Wort der Prüfseite kommt aus `STRINGS`** und wird dem Skript als `data-*`-Attribut
  übergeben; `web/check.js` enthält keinen sichtbaren Text. Ein Test hält das fest, indem er jeden
  Katalogtext über zwölf Zeichen im Skript verbietet.
- **Keine `innerHTML`.** Dateiname und Prüfmeldungen sind fremde Eingaben; das Skript baut Knoten
  und setzt `textContent` (Playbook, bb `743f986`, hai `80b30ce`/`08cc6bf`).
- **Gefunden und behoben beim Messen bei 375 px:** Ein Dateiname aus 80 Zeichen ohne Trennstelle
  schob die Seite auf 707 px. `overflow-wrap: anywhere` auf den Meldungszeilen — derselbe Fehler,
  den die Bestenliste schon einmal hatte (`CHANGELOG.md`, „Handybreite“).
- **Der Kern ist eine dritte Fläche und bekommt eine Gegenprobe:** `tests/test_parity.py` fährt
  jetzt dieselben 25 Fälle zweimal — einmal über das CLI, einmal über den Kern als Bibliothek — und
  verlangt gleiche Urteile **und** gleichen Wortlaut.


## §19 Der Abgabeweg, erster Bau (2026-11-17)

**Konrad, 2026-11-17:** „man kann ja noch nichts abgeben. bastel das bitte ein, ich will es
testen.“ Dazu: Es soll Integrationstests geben, in denen jemand einreicht und man sieht, dass der
Ablauf funktioniert. Das ist die Freigabe für Schritt 1 aus §11, und nur für ihn.

### §19.1 Was gebaut ist

Variante A aus §15.2 (Teamname, CSV, Code), von der Seite bis zur Bestenliste, **lokal lauffähig
und nicht live**. Die Teile, in der Reihenfolge einer Abgabe:

| Teil | Datei | Wo es läuft |
|---|---|---|
| Formularseite je Sprache, ohne Skript | `sitelib.submit_page()`, gebaut nach `/<slug>/submit/` | `dist/`, also Caddy |
| Annahme: Formular lesen, zählen, prüfen, einreihen | `service/web.py`, `service/app.py` | Web-Prozess auf dem Server |
| Zähler, Hauptbuch, Warteschlange | `service/store.py` (SQLite und ein Verzeichnis) | Zustand des Web-Prozesses |
| Ein Commit je Abgabe, Push | `service/worker.py` | Worker auf dem Server, hält den Schlüssel |
| Bewerten, Verwerfen, Punktetabelle | `tools/moderate.py` | bei Konrad, mit den Labels |
| Bestenliste aus der Tabelle | `evaluate.load_scores()`, `for_the_board()` | Bau, bei Konrad |
| Alles zusammen zum Ausprobieren | `tools/dev.py` | lokal, unter `.dev/` |

Die Zahlen aller Regeln stehen einmal, in `tools/rules.py`; die Seite druckt sie von dort, der
Dienst hält sie von dort ein, und ein Test verbietet Ziffern in den Regelsätzen des Katalogs.

### §19.2 Die Reihenfolge einer Annahme ist die Regel, was zählt

1. Formular lesen. Was kein Formular ist: 400, zählt gegen niemanden.
2. Teamname normalisieren (§4.1). Ungültig: 422, zählt gegen niemanden, weil es niemanden gibt.
3. Einen der zehn Versuche des Teams buchen, oder 429.
4. Deckel und Form der CSV prüfen. Abgelehnt: 422, der Versuch bleibt gebucht (§4.2). Geprüft
   wird mit `check_submission()` aus `evaluate.py`, gegen die öffentlichen IDs der
   Beispielabgabe: derselbe Code wie beim Bewerten, kein eigener Parser (§2, §13.6), und der
   Dienst sieht nie ein Label. Alles, was falsch ist, wird auf einmal gemeldet.
5. Platz im Wettbewerb buchen: die 500 des Tages (429), die 1000 und die Bytes (507, der
   Error-State aus §4.10). Abgelehnt: der Versuch wird zurückgegeben, es liegt nicht an der Datei.
6. In die Warteschlange, mit einem `rename`.

Schritt 3 und Schritt 5 sind je eine Transaktion. Ein Test schickt 25 Anfragen zugleich und zählt;
gegengeprobt mit einem Zähler, der erst prüft und dann zählt, und der Test scheitert.

### §19.3 Was die Sitzung dabei festgelegt hat

Nichts davon hat Konrad entschieden. Jeder Punkt lässt sich kippen; wo es teuer würde, steht es.

- **Eine Abgabe ist ein Verzeichnis:** `<slug>/submissions/<team key>/<id>/`. §3 zeigte ein
  Verzeichnis je Team; damit ein Team fünf Abgaben halten kann (§4.9) und Verwerfen ein Commit
  ist, der Dateien löscht (§15.3), braucht jede ihr eigenes. Die Kennung ist die Annahmezeit plus
  sechs Hex-Zeichen, sortiert also nach Zeit. **Teuer zu ändern, sobald das Depot Abgaben hat.**
- **Die Bestenliste zeigt jedes Team einmal**, mit seiner besten Abgabe. Ist die neuste eines
  Teams abgelehnt, steht sie zusätzlich unter „Abgelehnte Abgaben“, damit der Grund lesbar bleibt.
- **Pflicht sind Teamname und `submission.csv`.** Code, `UMGEBUNG.md` und `margins.csv` werden
  angenommen und gedeckelt, aber nicht verlangt; die Seite sagt, dass die Gewinnerprüfung den Code
  braucht. `margins.csv` wird nur auf Größe und Text geprüft, nicht auf ihr Format.
- **Die Punktetabelle ist `<slug>/data/scores.json` in diesem Depot** und wird committet: Sie ist
  die veröffentlichte Bestenliste samt Commit-Hash, kein Geheimnis, und macht den Bau
  nachvollziehbar. Der Bau liest sie zusätzlich zu flachen Dateien in `submissions/` (der Weg von
  Hand aus §15.5.4 bleibt) und braucht die Labels weiter für die Zahl der Testbilder und die
  Sperren. Die volle Trennung aus §3.1 (Bau ganz ohne Labels) ist das nicht.
- **Offene Punkte aus §14, wie vorgeschlagen genommen:** Berliner Tag (4), Reserve 500/550 MB
  (15), Teamnamen ohne Passwort samt Normalisierung (9), Tageskontingent als einzige Schranke für
  Unbewertetes (17). Zum Tor für `/mod` (5) war nichts zu wählen: Es gibt keine Oberfläche, die
  Moderation ist ein Kommando.
- **Keine neue Abhängigkeit.** `cgi` gibt es seit Python 3.13 nicht mehr; statt eines Pakets liest
  ein eigener, enger Leser das Formular (`service/multipart.py`, 70 Zeilen): ganzer, vorab
  gedeckelter Körper, jeder Teil Byte für Byte, kein Vorspann, keine Transferkodierung. Gegen ihn
  stehen ein Browser (Chromium, von Hand am 2026-11-17) und `curl` als Schreiber, die niemand hier
  geschrieben hat. Der Web-Prozess ist `http.server` aus der Standardbibliothek hinter Caddy.
- **Die Antwort ist eine Seite, keine Weiterleitung.** Ein Neuladen schickt das Formular noch
  einmal; der Browser fragt vorher nach. Dafür braucht die Antwort keinen gespeicherten Zustand.

### §19.4 Was nicht gebaut ist

- **Der Rückweg vom Verwerfen zum Zähler.** Die Moderation verwirft bei Konrad, das Hauptbuch des
  Dienstes liegt auf dem Server und erfährt davon nichts. `Store.forget()` gibt es, einen Kanal
  dorthin nicht. Bis dahin zählt der Dienst alles, was er je angenommen hat: Er läuft also zu früh
  in den Error-State, nie zu spät. Für einen Kurs dauert das Wochen, nicht Tage; es steht in
  `TODO.md`.
- **Die Zählgrenze 1000 und die Platzgrenze als Verwerf-Auslöser** (§4, §4.7). Verworfen wird nur
  nach dem Deckel je Team (§4.9).
- **Die Moderationsoberfläche** (§6), der statische Prüfer (§7), Variante B mit Pyodide (§15.2),
  das Grandfathering (§17).
- **Die neuen Absätze im Datenschutztext** (§13.3). Sie gehören zum selben Tag wie der erste echte
  Lauf, nicht zu diesem Stand.

### §19.5 Was für den Betrieb fehlt, jedes mit Konrads Wort

Nichts davon hat diese Sitzung angefasst.

- Das Depot `compete-submissions` (§15.5.2), ein Deploy-Key mit Schreibrecht, das Ruleset auf
  `main`. Der Worker legt beim ersten Lauf den Zweig `submissions` an, mit einer `.gitignore`
  gegen `ground_truth.csv`.
- In der Rolle `compete`: Dienstnutzer und Zustandsverzeichnis; der Web-Prozess ohne Netz, der
  Worker als oneshot an einer `.path`-Einheit über `queue/`, mit dem Schlüssel (§15.5.3); Caddy
  reicht `POST /api/*` an `127.0.0.1` durch, mit einer Körpergrenze knapp über `rules.BODY_MAX`.
- **Ein dritter CSP-Matcher:** `form-action 'self'` nur für `/*/submit/` und `/*/*/submit/`,
  sonst wie die enge Zeile. `tools/dev.py` spiegelt alle drei Zeilen (`csp_for`), und die zwei
  Tests aus §18.2 gelten jetzt für beide Sonderseiten: nur mit Schrägstrich verlinkt, nie tiefer
  als zwei Ebenen. Die Antwortseiten des Dienstes bringen ihre Kopfzeilen selbst mit.
- Der Dienst braucht auf dem Server Python 3.13 mit pandas und scikit-learn, weil die
  Formatprüfung der Code des Evaluators ist und der beides oben importiert. scikit-learn ließe
  sich dort herausnehmen (später Import), pandas nicht ohne eine zweite Definition von „gültig“.
- Ein Skript, das den Dienst ausliefert (`site/deploy.sh` kennt nur `dist/`).

### §19.6 Wie es geprüft ist

`tests/test_service.py` hält jede Regel einmal in der Richtung, in der sie ablehnen muss.
`tests/test_workflow.py` geht den Weg von außen: Seite über HTTP holen, das Formular lesen, das
auf ihr steht, genau dieses abschicken, der Worker pusht in ein echtes (nacktes) Depot, die
Moderation klont und bewertet, und die neu gebaute Seite zeigt das Team mit seiner Zahl. Dazu der
Fall, in dem zwei schreiben: Die Moderation pusht ihren Verwerf-Commit auf den Zweig, auf den der
Worker pusht, und die nächste Abgabe muss trotzdem ankommen.

### §19.7 Der Schalter: ohne `SUBMIT=1` baut die Seite kein Formular

**Sitzung.** `site/site.env` kennt `SUBMIT`; nur der Wert `1` baut die Abgabeseiten und den Satz,
der auf sie zeigt. Ohne ihn hat der Baum keine Formularseite, keine Seite verlinkt eine, und die
Wettbewerbsseite sagt, die Abgabe sei noch nicht freigeschaltet. Dieselbe Haltung wie bei der
Vorschau (§1.7): Die sichere Fassung ist die Vorgabe.

Der Grund ist `site/deploy.sh`: Es liefert den ganzen Baum. Ohne Schalter hätte der nächste
Deploy aus irgendeinem anderen Anlass ein Formular online gestellt, das an einen Dienst schickt,
den es noch nicht gibt, unter einer CSP, die das Abschicken verbietet. `tools/dev.py` schaltet
für sich ein, unabhängig von `site.env`; ein Test hält fest, dass die Datei im Depot aus ist.

Eingeschaltet wird am selben Tag, an dem der Dienst läuft, die Rolle den dritten Matcher hat und
der Datenschutztext sagt, was gespeichert wird.

### §19.8 Was die Rolle `compete` für den Dienst braucht (2026-11-17)

**Konrad, 2026-11-17:** „Kümmere dich jetzt bitte um: das Depot compete-submissions mit Deploy-Key;
in der Server-Rolle der Web-Prozess, der Worker und ein dritter CSP-Matcher für die Formularseite;
ein Skript, das den Dienst ausliefert; die neuen Absätze im Datenschutztext.“

Die Rolle gehört dem Server-Repo; dieser Abschnitt ist die Vorgabe von dieser Seite, an die sich
`service/` und `site/deploy-app.sh` halten. Was die Server-Sitzung anders gebaut hat, steht in
§19.11; dort gilt die Rolle.

**Benutzer und Verzeichnisse.**

| Was | Wem | Wozu |
|---|---|---|
| `/srv/compete/app` | `admin` | Ziel von `site/deploy-app.sh`: die 17 Dateien aus `tools/app_files.py` |
| `/srv/compete/venv` | `admin` | Python-Umgebung, von `deploy-app.sh` nach `service/requirements.txt` gefüllt |
| `/var/lib/compete` | `compete`, Gruppe `compete`, `2770` | Zustand des Web-Prozesses: `state.sqlite`, `queue/`, `incoming/` |
| `/var/lib/compete-worker` | `compete-worker`, `0700` | Klon des Abgabe-Depots |
| `/etc/compete/deploy_key`, `known_hosts` | `root`, `0600` und `0644` | Schlüssel des Workers, GitHubs Host-Keys |

Der Zustand liegt **nicht in `/run`**: In `queue/` warten angenommene Abgaben auf den Push, sie
müssen einen Neustart überleben. Er sollte **nicht in die Sicherung**; liegt er doch darin, muss
der Datenschutztext es sagen (`texte/datenschutz-abgabe-an.html`).

**`compete-web.service`**, dauerhaft, Benutzer `compete`:
`/srv/compete/venv/bin/python -m service.web --state /var/lib/compete --port <Port>`, Arbeitsverzeichnis
`/srv/compete/app`. Hört nur auf `127.0.0.1`. Kein Geheimnis, kein Weg hinaus (`IPAddressDeny=any`,
`IPAddressAllow=localhost`, wie `hainrich2-web`). `UMask=0007`, damit der Worker über die Gruppe
löschen kann, was der Web-Prozess in `queue/` gelegt hat. `PYTHONDONTWRITEBYTECODE=1`, denn `app/`
gehört `admin`. Er schreibt außer einer Startzeile nichts ins Journal und liest die Adresse des
Absenders nicht (ein Test hält das).

**`compete-worker.service`**, oneshot, Benutzer `compete-worker` in der Gruppe `compete`:
`/srv/compete/venv/bin/python -m service.worker --state /var/lib/compete --clone
/var/lib/compete-worker/clone --remote git@github.com:konradvoelkel/compete-submissions.git`.
Der Schlüssel kommt per `LoadCredential`, Git findet ihn über
`GIT_SSH_COMMAND=ssh -F /dev/null -i %d/deploy_key -o IdentitiesOnly=yes -o
UserKnownHostsFile=/etc/compete/known_hosts -o StrictHostKeyChecking=yes`. Er ist der einzige
Prozess, der nach außen darf.

**Ausgelöst wird er über die Flanke und eine Uhr, nicht über den Pegel.** Bei `hainrich2` startet
`DirectoryNotEmpty=` den Worker, solange etwas in der Schlange liegt; dort endet jeder Auftrag mit
einem Ergebnis. Hier leert ein gescheiterter Push die Schlange nicht (das ist Absicht, sonst ginge
eine Abgabe verloren), der Pegel würde den Worker also im Kreis starten, bis systemd die Einheit
wegen der Startgrenze stilllegt, und danach bliebe alles liegen. Also `PathChanged=` auf `queue/`
für den schnellen Weg und ein Timer alle paar Minuten für den Rest.

**Der Schlüssel entsteht auf der Maschine**, nicht im Vault: `ssh-keygen -t ed25519` in der Rolle,
der private Teil verlässt den Server nie. Den öffentlichen Teil trägt diese Seite bei GitHub als
Deploy-Key mit Schreibrecht ein.

**Caddy.** `POST /api/*` geht an den Web-Prozess, mit einer Körpergrenze von 8 MB: Bis dahin liest
der Dienst eine zu große Anfrage zu Ende und antwortet mit einer Seite (`service/web.py`,
`DRAIN_MAX`), darüber soll Caddy abweisen. Die Antworten des Dienstes bringen CSP,
`Cache-Control: no-store`, `X-Content-Type-Options` und `Referrer-Policy` selbst mit; die Rolle
muss `/api/*` deshalb aus ihren eigenen Matchern für diese Kopfzeilen herausnehmen, sonst trägt
jede Antwort sie doppelt. Der dritte CSP-Matcher: `/*/submit/` und `/*/*/submit/` bekommen die enge
Zeile mit `form-action 'self'` statt `'none'`, sonst nichts. Weiterhin kein `log`-Block.

**Was `site/deploy-app.sh` voraussetzt:** `admin` darf `sudo systemctl restart compete-web`; `uv`
liegt für `admin` im Pfad einer SSH-Sitzung ohne Terminal (sonst `VPS_UV`); `/usr/bin/python3` ist
3.13; der Server erreicht PyPI.

**Reihenfolge bis zum Betrieb**, jeder Schritt mit Konrads Wort an der Stelle, die ihn ausführt:
Rolle ausspielen (Server-Repo), öffentlichen Schlüssel bei GitHub eintragen (hier),
`site/deploy-app.sh` (hier), dann `SUBMIT=1` und `site/deploy.sh` (hier), dann messen.

### §19.9 Was am Depot nicht geht: keine Regel gegen Force-Push

§15.5.1 verlangt, `main` per Ruleset zu schützen. **GitHub lehnt Rulesets und Branch-Schutz auf
einem privaten Depot ohne GitHub Pro ab** (gemessen am 2026-11-17, HTTP 403). Der Deploy-Key kann
also jeden Zweig überschreiben und löschen. Was es trotzdem merkt: `tools/moderate.py` holt mit
`git pull --ff-only`, und das scheitert laut, wenn die Geschichte umgeschrieben wurde; und die
Punktetabelle nennt je Abgabe den Commit, der dann nicht mehr existiert (§15.6). Verhindern lässt
es sich nur mit GitHub Pro oder einem öffentlichen Depot. **Offen (Konrad).**

### §19.10 Der Worker traut der Warteschlange nicht (2026-11-17)

**Befund der Server-Sitzung beim Bau der Rolle, und er wog.** Der Worker hält den Schlüssel, der
Web-Prozess steht nach außen. Was der Web-Prozess in die Warteschlange legt, ist damit der Weg zum
Schlüssel, falls er je übernommen wird, etwa über pandas an einer CSV. Der erste Bau vertraute
`meta.json`: Das Ziel im Klon entstand ungeprüft aus `competition`, `key` und `id`, und
`shutil.copytree` folgte Links. Mit `competition=".git/a"`, `key=".."`, `id=".."` wäre das Ziel
`clone/.git` gewesen, also eine überschriebene `.git/config`, die Git ein Kommando ausführen lässt,
als `compete-worker` und mit dem Schlüssel. Ein Link in der Abgabe auf den Schlüssel wäre als
Datei im Depot gelandet.

**Jetzt** benutzt der Worker nichts aus der Schlange, wie es dasteht (`service/worker.py`,
`read_item` und `place`):

- Jede Angabe wird gegen `service/shape.py` gehalten, dieselben Regeln, nach denen der Web-Prozess
  schreibt: Wettbewerb `[a-z0-9]+`, die Kennung im festen Format und gleich dem Verzeichnisnamen,
  der Team-Schlüssel als seine eigene Normalform, der gezeigte Name muss zu ihm führen, die Zeit
  mit Zone, die Größe als Summe der Dateien.
- Gelesen werden nur die gelisteten Dateien, jede mit `O_NOFOLLOW` und ihrem Deckel; kopiert wird
  nie ein Baum. Was in dem Verzeichnis liegt, muss genau das Gelistete sein. Links, fremde
  Verzeichnisse und fremde Namen sind ein Grund abzulehnen, nicht zu überspringen.
- Das Ziel entsteht Teil für Teil aus den geprüften Angaben, und kein Teil darf ein Link sein,
  auch keiner, der aus dem Depot ausgecheckt wurde.
- `meta.json` im Depot ist der geprüfte Datensatz, neu geschrieben, nicht die Datei aus der Schlange.
- Git läuft ohne Hooks, ohne Dateisystem-Monitor und ohne System- und Benutzerkonfiguration.

Was nicht besteht, wird in der Schlange als `.refused-<id>` beiseitegelegt, die übrigen Abgaben
gehen durch, und der Lauf endet mit einem Fehler, bis jemand nachgesehen hat. 28 Fälle in
`tests/test_service.py`, jeder gegengeprobt gegen einen Worker, der der Schlange traut.

**Der Rest war ein Wettlauf**, gefunden beim Gegenlesen dieser Behebung durch die Server-Sitzung.
Die erste Fassung prüfte über Pfade in einem Verzeichnis, das der Web-Prozess schreibt: erst
durchsehen, dann dieselben Pfade öffnen. `O_NOFOLLOW` schützt nur das letzte Glied eines Pfads; die
Glieder davor löst der Kernel auf. Zwischen Durchsehen und Lesen ließ sich `code` gegen einen Link
auf das Verzeichnis mit dem Schlüssel tauschen, und `code/deploy_key` ist ein erlaubter Name. Die
Größenprüfung hält das nicht auf, ein Schlüssel hat nur eine Handvoll möglicher Längen.

Jetzt geht nichts in der Schlange zweimal über einen Pfad: Die Schlange, das Abgabeverzeichnis und
`code/` werden je einmal als Deskriptor geöffnet, der nur ein echtes Verzeichnis sein kann
(`O_DIRECTORY | O_NOFOLLOW`), und alles darunter wird relativ dazu geöffnet (`dir_fd`). Ein Tausch
danach ändert nur noch, welche eigene Datei des Web-Prozesses gelesen wird. Vier Tests tauschen
im schlechtesten Moment, über einen Haken im Worker; das Geheimnis liegt dabei unter dem
gelisteten Namen und hat dessen Größe. Gegengeprobt: Ein Leser über Pfade bringt es ins Depot.

**Einen beiseitegelegten Eintrag ansehen und entfernen** kann nur root (oder der Benutzer
`compete`). Er ist der Beleg, dass der Web-Prozess etwas geschrieben hat, das er nicht schreiben
dürfte: erst hineinsehen, dann den Web-Prozess verdächtigen, dann löschen. Ohne Schrägstrich am
Ende, denn der Eintrag kann selbst ein Link sein:

    sudo ls -la /var/lib/compete/queue/
    sudo ls -la /var/lib/compete/queue/.refused-<id>
    sudo cat /var/lib/compete/queue/.refused-<id>/meta.json
    sudo rm -r /var/lib/compete/queue/.refused-<id>
    sudo systemctl reset-failed compete-worker

Die Wache des Servers meldet die fehlgeschlagene Einheit, bis `reset-failed` gelaufen ist (§19.11).

**Dazu das Journal.** Was ein Prozess auf den Fehlerkanal schreibt, liegt bis zu drei Monate im
Journal. Ein gescheiterter Git-Aufruf nannte im Traceback den Team-Schlüssel, und eine unbehandelte
Ausnahme im Web-Prozess hätte den Traceback gedruckt, in dem pandas gern den Wert zitiert, an dem
es scheitert. Beide melden jetzt die Art des Fehlers und sonst nichts (`GitFailed`,
`QuietServer`), und Tests halten den Wortlaut fest.

### §19.11 Wie die Rolle von §19.8 abweicht

Gebaut von der Server-Sitzung am 2026-11-17, dort Commit `e19dbb4`, lokal, **nicht ausgespielt und
aus**: Ein Schalter `compete_submit` steht auf `false`. Nicht erprobt ist dort alles außer dem
Rendern (`LoadCredential` mit einem SSH-Schlüssel, `PathChanged=` auf dem Verzeichnis, pandas in
der Sandbox, `pipx` als `admin`). Wo sie von §19.8 abweicht, gilt die Rolle:

- **Nur `POST /api/*` geht an den Dienst.** Ein `GET` dorthin beantwortet Caddy mit 404; die 405
  des Dienstes sieht draußen niemand.
- **Caddy setzt die Kopfzeilen der Antworten selbst** (CSP wortgleich, `Cache-Control: no-store`,
  `X-Content-Type-Options`, `Referrer-Policy`) und streicht die vier des Dienstes. So tragen auch
  die 413 und die 502 sie, die der Dienst nie sieht. Der Dienst sendet sie weiter, für
  `tools/dev.py`.
- **Caddy streicht `X-Forwarded-For`**, auch ein mitgeschicktes; der Dienst könnte die Adresse
  des Absenders dann nicht lesen, statt sie nur nicht zu lesen. Das ist aus Dokumentation und
  Quelle gelesen und **nicht gemessen** (messen lässt es sich erst, wenn hinter Caddy etwas
  lauscht). Der Datenschutztext stützt sich deshalb nicht darauf: Er sagt, der Dienst werte die
  Adresse nicht aus, und das hält ein Test am Code.
- **Eine Fehler-Route mit Textantwort.** Caddy schreibt einen Fehler ab Status 500 auch ohne
  `log`-Block in sein Journal, samt `remote_ip`; das träfe jede Abgabe, während `compete-web` neu
  startet. Mit der Route steht der Eintrag auf einer Stufe, die nicht geschrieben wird.
  **Gemessen am 2026-11-17** (Konrad als root): Die zwei 502 und die 413 hinterließen keine
  Zeile, die Route wirkt. **Was sie nicht fängt:** Das Proxy-Modul selbst schreibt eine Warnung
  mit `remote_ip`, wenn eine Antwort mittendrin abbricht („aborting with incomplete response“,
  gemessen an einer anderen Site der Maschine). Das trifft compete, sobald der Dienst läuft.
  Dagegen hilft nur ein Filter am Standard-Logger für alle Sites (Server-Repo B38, nicht gebaut).
  Bis dahin sagt der Datenschutztext es: Der Dienst wertet die Adresse nicht aus und speichert
  sie nicht, der Webserver vermerkt sie in bestimmten Fällen, zum Beispiel bei einem Abbruch,
  höchstens drei Monate. „Zum Beispiel“, weil der Abbruch nicht der einzige gemessene Weg ist:
  Eine Anfrage an die nackte IP über Port 80 hinterließ ebenfalls eine Zeile, und ob ein Abruf
  von `http://compete.konradvoelkel.com/` vor der Umleitung das auch tut, ist nicht gemessen.
- Port 4323. Der Timer läuft alle zehn Minuten. `known_hosts` kommt wie der Schlüssel per
  `LoadCredential`. Der Worker startet bei leerer Schlange gar nicht
  (`ConditionDirectoryNotEmpty`) und darf nur in seinen Klon und in `queue/` schreiben; `queue/`
  legt die Rolle an.
- **`uv` für `admin`** installiert die Rolle per `pipx`, es liegt unter
  `/home/admin/.local/bin/uv` und damit nicht im Pfad einer SSH-Sitzung ohne Terminal;
  `site/deploy-app.sh` nimmt diesen Pfad als Vorgabe. *Seit dem 2026-11-19 anders (auf
  Konrads „stick to uv where possible“ im Server-Repo): ein festgenageltes Binary von Astral
  unter `/usr/local/bin/uv`, und das ist die Vorgabe von `VPS_UV`.*
- **Sicherung:** `/var/lib/compete` liegt in keiner. Der Schlüssel auch nicht: Nach einem Neubau
  der Maschine gibt es einen neuen, der bei GitHub neu einzutragen ist.

**Eingeschaltet am 2026-11-17, 22:39 (Konrad: „das Formular jetzt einschalten“).** `SUBMIT=1`
steht in `site/site.env`, die Seite ist mit Formular ausgeliefert. Davor lagen: der Filter grün
(22:09), der Dienst geliefert (22:32), und die Messung am eigenen Dienst: Zwölf abgebrochene
Anfragen hinterließen im Journal von Caddy keine Zeile, weil seine Antworten zu klein sind, um
unterwegs abzubrechen. Der Absatz „Ihre IP-Adresse“ steht seitdem in der kurzen, datierten Fassung.

**Entschieden, Konrad, 2026-11-17: Geliefert wird erst nach dem Filter.** Zur Wahl stand, mit
dem ergänzten Satz im Datenschutztext sofort zu liefern (der Text wäre wahr gewesen) oder auf B38
zu warten. Er wartet: erst der Filter und eine neue Messung, dann `site/deploy-app.sh`.

**Wer merkt, wenn die Schlange liegen bleibt** (berichtigt von der Server-Sitzung am 2026-11-17;
ihre erste Auskunft, niemand lese `systemctl --failed`, war falsch): Die Wache des Servers
(`caddy-watchdog`, alle zehn Minuten) prüft gelistete Einheiten und meldet eine fehlgeschlagene
an healthchecks.io, wie seit dem 2026-11-06 für hainrich2. Die vier Einheiten von compete stehen
seit dem 2026-11-17, 22:09 in dieser Liste. Ein Push, der scheitert, und ein
`.refused`-Eintrag melden sich damit bei Konrad. Ob `compete-web` antwortet, prüft die Wache über
`GET /api/health`: Der Dienst antwortet dort mit 204, ohne Zustand zu lesen; Caddy reicht nur
`POST` durch, von außen gibt es die Adresse nicht.

**B38, der Filter am Standard-Logger**, ist im Server-Repo gebaut, in der VM gemessen (Caddy
2.11.9 wie auf der Maschine) und seit dem 2026-11-17, 22:09 ausgespielt. **Auf der Maschine
gemessen** (Konrad als root, Fenster seit 22:09:50): 57 Zeilen, keine mit Adresse, darunter fünf
Warnungen zu absichtlich abgebrochenen Antworten; drei Abrufe über `http://` hinterließen nichts.
Damit ist die Bedingung erfüllt, auf die Konrad mit der Auslieferung gewartet hat. Dort gemessen: Dieselben Anfragen ergaben
vier Journalzeilen mit Adresse ohne Filter und keine mit; die Warnung zur abgebrochenen Antwort
bleibt, ohne Adresse. Und `header_up -X-Forwarded-For` wirkt: Die Gegenstelle hinter Caddy sah die
Adresse nicht, auch wenn der Absender selbst eine mitschickte. Nicht gemessen ist ein Abruf über
`http://` vor der Umleitung; die VM hat keine Domains. Der Absatz „Ihre IP-Adresse“ im
Datenschutztext wird erst gekürzt, wenn auf der Maschine gemessen ist.

### §19.12 Der Worker versucht fetch und push dreimal und sagt, was git sagt (2026-11-26)

Aus der Server-Sitzung (ihr B55): Die Wache meldete Konrad seit dem 24.11., 19:34 fünfmal DOWN,
jedes Mal „compete-worker.service ist failed“. Von 1052 Läufen seit dem 17.11. scheiterten genau
fünf, alle mit `git fetch failed with status 128`, alle zur vollen oder halben Stunde (24.11. 19:30
und 22:00, 25.11. 00:30, 01:30 und 02:00). Der nächste Lauf zehn Minuten später ging jeweils
durch, verloren ging nichts. Am naheliegendsten ist GitHubs SSH zu diesen Zeiten; ohne gits
Fehlerzeile war das nicht zu belegen. Konrad wählte bei der Server-Sitzung „Retry plus logging“ und
hier „Ja, bauen und ausliefern“.

- **Dreimal, mit Pausen von 15 und 45 Sekunden** (`PAUSES`, `tried()` in `service/worker.py`), für
  `fetch` und `push` (`NETWORK`), in `git()` und in `plumbing()`, also auch für den Push einer
  Löschung. Das kostet höchstens rund eine Minute je Schritt, weit unter den fünf Minuten der
  Einheit. Jeder Fehlversuch, nach dem es weitergeht, steht mit „trying again in … s“ im Journal.
  Ein Fehler, der bleibt (Schlüssel weg, Depot weg), endet wie bisher mit Status 1, und die Wache
  sieht ihn. `Restart=` in der Rolle hatte die Server-Sitzung verworfen: Ein Oneshot, der immer
  scheitert, hinge dann in „activating (auto-restart)“, und die Wache sähe ihn nie.
- **Was git sagt** (`said()`), nur bei `fetch` und `push`: die ersten drei nicht leeren Zeilen, nur
  druckbare Zeichen, jede auf 160 Zeichen gekürzt; jeder Pfad im Baum der Abgaben wird zu „[…]“,
  denn er trüge den Schlüssel eines Teams (Nr. 19). Bei jedem anderen Schritt bleibt es bei Schritt
  und Status: Seine Argumente und Worte können ein Team nennen.
- **Gehalten von Tests** in `tests/test_service.py`: ein fetch, der einmal scheitert, geht beim
  zweiten Versuch durch, mit genau einer Zeile im Journal; ein Fehler, der bleibt, gibt drei
  Zeilen und Status 1 ohne den Teamnamen; `said()` schwärzt Pfade, kürzt und schweigt bei anderen
  Schritten. In den Tests wartet niemand (`no_waiting_for_github` in `tests/conftest.py`).

**Im Netz seit dem 2026-11-26, 19:51** (`3764519`; `site/deploy-app.sh`, nur `service/worker.py`).
Ob die nächste Häufung um :00 und :30 als Wiederholung durchgeht, liest die Server-Sitzung im
Journal (`TODO.md`).

## §20 Abgabe: zwei Optionen, Prüfung beim Wählen, Nutzungsbedingungen (2026-11-17, abends)

**Konrad, 2026-11-17**, nach dem ersten Blick auf das Formular im Netz. Vier Entscheidungen, alle
von ihm; was die Sitzung daraus gemacht hat, steht jeweils dabei.

### §20.1 Das Abgabe-Depot wird nie öffentlich

„Das submission-repo wird nie öffentlich gemacht, das können wir ruhig so zusichern.“ Damit ist
§15.5.2 an dieser Stelle überholt („vorerst privat, später eventuell öffentlich“), ebenso der
Satz in §12, der sich die Veröffentlichung vorbehielt. Regeln, Datenschutztext und
Nutzungsbedingungen sagen es jetzt zu. §19.9 verliert damit einen seiner drei Auswege: Gegen
Force-Push bleiben nur GitHub Pro oder Hinnehmen.

### §20.2 Der Code der Gewinnerlösung darf veröffentlicht werden, gemeinfrei

„Wir behalten uns vor, den abgegebenen Code der Gewinnerlösung (z.B. am Ende eines Semesters oder
Jahres) gemeinfrei zu veröffentlichen. Die Nutzer stimmen dem bei der Abgabe zu.“ Alle geben
hochgeladenen Code gemeinfrei, veröffentlicht werden kann der der Gewinnerlösung; einen Anspruch
darauf gibt es nicht. Das widerspricht §20.1 nicht: Das Depot bleibt zu, der Code einer Lösung
kann daraus veröffentlicht werden.

Umgesetzt wie bei hAInrich2 (dort von Konrad freigegeben am 2026-11-06): „gemeinfrei“ heißt CC0
1.0, „soweit das Gesetz es zulässt“. Die Lizenz steht im Text als Adresse ohne Link, weil die
Seiten keine fremde Adresse tragen (ein Test hält das). Gemeinfrei wird der Code samt
`UMGEBUNG.md`, nicht die Vorhersagen.

### §20.3 Nutzungsbedingungen mit Pflicht-Häkchen

„Die Nutzer müssen irgendwo auf jeden Fall ankreuzen, dass sie meine AGB akzeptieren“: keine
personenbezogenen Daten hochladen; hochgeladener Code gemeinfrei, ohne Anspruch auf
Veröffentlichung; ohne Gewähr und ohne Preise; Teamnamen können geändert und Einreichungen
gelöscht werden, etwa bei Anhaltspunkten für Missbrauch.

- **Der Text** ist `texte/nutzungsbedingungen.html`, deutsch wie die anderen Rechtstexte, gebaut
  nach `/nutzungsbedingungen/` und nur zusammen mit dem Formular (Schalter `SUBMIT`). Er ist ein
  **Entwurf einer Sitzung in einfacher Sprache, nicht juristisch geprüft**; „rechtssicher“ kann
  ihn nur Konrad oder jemand vom Fach nennen.
- **Das Häkchen** im Formular ist Pflicht und trägt als Wert die Fassung des Texts
  (`rules.TERMS_VERSION`, ein Datum). **Der Dienst verlangt genau diesen Wert**, auch von
  jemandem, der ohne Formular schickt, und prüft ihn vor allem anderen: Ohne Zustimmung wird
  nichts gelesen und nichts gezählt. Die Fassung steht in `meta.json` und damit im Depot, sodass
  sich später sagen lässt, welchem Wortlaut jemand zugestimmt hat. Wer den Text ändert, ändert
  das Datum; eine Seite, die länger offen war, schickt dann die alte Fassung und wird gebeten,
  neu zu laden.
- **Der Teamname ist jetzt ausdrücklich ein Pseudonym.** Vorher hieß es „ein Pseudonym genügt“;
  ein Klarname wäre ein personenbezogenes Datum, das die Bedingungen verbieten. Damit ist
  `TODO.md` Punkt 3 (Namen auf der Bestenliste) entschieden.

### §20.4 Der Ablauf: zwei Optionen, und die Prüfung kommt von selbst

„Auf der Startseite will ich eigentlich nur 2 Optionen: Trainingsdaten runterladen,
Sample-Abgaben-CSV runterladen; Abgeben.“ Und auf der Abgabeseite zuerst und gesondert die
`submission.csv`, der Rest unter „Optional“, und die lokale Prüfung sofort beim Wählen der Datei,
nicht erst auf Abruf.

- **Wettbewerbsseite:** zwei Kästen vor der Bestenliste, „Daten“ und „Abgeben“
  (`sitelib.options()`); die drei nummerierten Schritte sind weg. Die Startseite der Website
  trägt je Wettbewerb dieselben zwei Wege als Links. Der Text des Wettbewerbs sagt nur noch
  Aufgabe und Format.
- **Trainingsdaten gibt es nicht.** Im Depot liegen weder Bilder noch ein Trainingssatz, und die
  Testbilder, zu denen jemand vorhersagen müsste, auch nicht (§16, `TODO.md`). Die Seite sagt
  deshalb unter „Daten“, dass es sie hier noch nicht gibt, statt auf nichts zu verlinken. Ein
  Wettbewerb nennt seine Trainingsdaten in `COMPETITION["training"]`; ist der Eintrag gesetzt,
  liefert der Bau die Datei aus und die Seite bietet sie als Erstes an.
- **Abgabeseite:** erst die Vorhersagen, dann der Teamname, dann zugeklappt „Optional“ mit Code,
  `UMGEBUNG.md` und `margins.csv`, dann das Häkchen. Die Prüfung ist die der Prüfseite, ohne eine
  Zeile neuen Prüfcode: dieselben zwei Skripte, derselbe Kern (§18.1), ausgelöst vom Wählen der
  Datei. Findet sie Fehler, sagt die Seite dazu, dass man trotzdem abgeben kann und was das
  kostet; gesperrt wird nichts, denn der Validator darf strenger sein als der Evaluator (§2).
  Ohne Skript bleibt es ein Formular, das funktioniert.
- **Folge für die Rolle:** Die Abgabeseiten laden jetzt Skript. Ihre CSP-Zeile braucht zusätzlich
  `script-src 'self'` und `connect-src 'self'`, sonst blockt der Browser die Prüfung; das
  Formular ginge trotzdem. Server-Repo, mit Konrads Wort dort.
- **Seite und Dienst gehen zusammen hinaus.** Die neue Seite schickt das Feld `terms`, das der
  alte Dienst als fremd ablehnt; der neue Dienst verlangt es, die alte Seite schickt es nicht.
  Also `site/deploy-app.sh` und `site/deploy.sh` unmittelbar nacheinander.
- **`margins.csv`** hat Konrad nicht verstanden („nicht ganz kapiert“), also werden es
  Studierende auch nicht. Das Feld heißt jetzt „Modell-Ausgaben“ und sagt, was hineingehört: je
  Testbild die Zahl vor der Entscheidung, etwa die Sigmoid-Ausgabe, damit man bei der
  Gewinnerprüfung sieht, wie knapp eine Entscheidung war (§9). Ob das Feld bleibt, ist offen.

## §21 Eigener Generator für geomforms1: Kreise und verringerter Kontrast (2026-11-18)

**Konrad, 2026-11-18**, nach der Messung in §16.5 (ein kleines CNN trifft mit der Verteilung des
Skripts alle 10 000 Prüfbilder). Drei Entscheidungen:

1. **Die Aufgabe wird schwerer gemacht, bevor es Daten gibt.** Ziel in seinen Worten: Es soll
   „beinahe unmöglich“ werden, alles korrekt zu labeln.
2. **Wodurch:** ein bis fünf Kreise mit verschiedenen Radien und Mittelpunkten, die das Bild
   überlagern oder hinter der Form liegen, und ein künstlich verringerter Kontrast.
3. **Wir pflegen eine eigene Fassung des Generators.** Das hebt die Empfehlung aus §16.4 und
   §14 Punkt 16 auf, außerhalb zu erzeugen und nur das Erzeugnis hereinzulegen.

### §21.1 Was gebaut ist

`geomforms1/generator.py`, abgeleitet von `devnotes/formen.py` im EiDL-Skript (Stand `7ccf9c9`
vom 2026-11-14): dieselben erzeugenden Größen, dieselbe Zeichnung über die vorzeichenbehaftete
Distanz, dazu `Config`-Felder für die Kreise und den Kontrast. **Weiter nur NumPy**: Das Depot
bleibt ohne ML, ein Test hält die Importe des Moduls fest (`tests/test_generator.py`). Der
Generator geht weder in `dist/` noch auf den Server.

Was die Sitzung dabei festgelegt hat, alles in `Config` und von Konrad zu kippen:

- **Die Kreise sehen aus wie die Form.** Dieselben Grautöne relativ zum Grund, gefüllt oder nur
  Umriss mit derselben Wahrscheinlichkeit und denselben Strichstärken. Ein Kreis, der schon am
  Ton als Störung zu erkennen wäre, störte nicht.
- **Davor oder dahinter je Kreis für sich**, Vorgabe halbe-halbe (`p_front`). Mittelpunkt
  gleichverteilt über das Bild, Radius gleichverteilt zwischen `radius_min` und `radius_max`.
- **Nichts verspricht, dass die Form lesbar bleibt** (`min_visible = 0`). Das folgt aus dem Ziel:
  Ein Bild, dessen Form ganz verdeckt ist, kann niemand sicher labeln. Der Schalter ist da, falls
  ein Mindestanteil sichtbar bleiben soll; `sample_batch(..., details=True)` gibt je Bild zurück,
  wie viel von der Form frei liegt.
- **Der Kontrast wird nach dem Zeichnen heruntergedreht**, je Bild um einen eigenen Grauwert und
  mit einem Faktor zwischen `contrast_min` und `contrast_max`. Schwer wird ein blasses Bild erst
  durch die Veröffentlichung als `uint8`: Bei Faktor 0,05 bleiben höchstens 14 der 256 Stufen.
  Wer sein Netz nicht normalisiert, verliert daran zusätzlich.

### §21.2 Was daraus folgt

- **Die Verteilung des Skripts ist nicht mehr die des Wettbewerbs.** Wer mit `formen.py` aus dem
  Skript zieht, bekommt Bilder ohne Kreise und mit vollem Kontrast. Gelabelte Bilder *dieser*
  Verteilung gibt es nur, soweit wir sie veröffentlichen; damit ist die Größe des
  Trainingssatzes wieder eine Stellschraube (§16.5 hatte sie für die alte Verteilung
  ausgeschlossen). **Offen (Konrad):** ob `Config` und Generator veröffentlicht werden.
- **§16.3 gilt unverändert und jetzt für dieses Modul:** Jedes Feld von `Config` und die Größe
  eines Blocks ändern den ganzen Strom. Der Seed ist die Herkunft, die erzeugte Datei die
  Wahrheit. Deshalb hält kein Test die Bytes eines Seeds fest (Gleitkomma kann je Rechner
  abweichen); festgehalten wird später der Hash der erzeugten Datei.
- **Die Klassenzuordnung** `TRIANGLE, SQUARE = 0, 1` hält ein Test gegen `ALIASES` im Evaluator.

### §21.3 Gemessen: wie schwer die Fassungen sind

**Messung der Sitzung, 2026-11-18.** Je Fassung 65 536 Trainingsbilder aus dem Generator, als
`uint8`, geprüft auf 10 000 frischen Bildern aus einem anderen Seed. Das MLP ist das aus Kapitel 10
des Skripts (3000 Schritte Adam), das CNN dasselbe wie in §16.5 (fünf Faltungsschichten,
BatchNorm, 2500 Schritte). Ein Lauf je Zeile; torch kam aus der Umgebung des Skripts, nicht aus
diesem Depot.

Ausgangspunkt jeder Zeile ist „wenige“: 1 bis 5 Kreise, Radius 2 bis 9, die Hälfte davor,
Kontrastfaktor 0,1 bis 1. Das war bei der Messung die Vorgabe von `Config`; seit Konrads Wahl
(§21.4) ist es „viele“.

| Fassung | Abweichung von „wenige“ | MLP | CNN | falsch von 10 000 | Form unter 25 % sichtbar |
|---|---|---|---|---|---|
| ohne | keine Kreise, voller Kontrast | 0,897 | 1,000 | 0 | 0 |
| wenige | keine | 0,500 | 0,981 | 186 | 133 |
| blass | Kontrastfaktor 0,02 bis 0,4 | 0,500 | 0,953 | 472 | 133 |
| schwer | Radius 3 bis 12, `p_front` 0,7 | 0,500 | 0,949 | 507 | 751 |
| **viele** | 3 bis 8 Kreise, `p_front` 0,6 | 0,500 | 0,942 | 578 | 390 |
| klein | wie schwer, Fläche 30 bis 120 | 0,500 | 0,932 | 682 | 1 009 |
| alles | alle Abweichungen zusammen | 0,500 | 0,494 | 5 063 | 2 057 |

Was die Zahlen sagen und was nicht:

- **„ohne“ ist die Verteilung des Skripts und verhält sich so**: CNN fehlerfrei, MLP bei 0,897
  (im Skript 0,879 aus 16 384 Bildern, 0,922 aus dem Strom). Die eigene Fassung hat die Aufgabe
  also nicht nebenbei verändert.
- **Das Ziel ist schon mit „wenige“ erreicht.** Dort verteilt sich der Fehler des
  CNN so: 40 von 133 Bildern, deren Form zu weniger als einem Viertel frei liegt, 51 von 402 bei
  einem Viertel bis zur Hälfte, 46 von 1 269 bei der Hälfte bis drei Vierteln, 49 von 8 196
  darüber. Die fast verdeckten Bilder sind nahe am Münzwurf, und davon gibt es in 4 000
  Testbildern etwa 50: Alles richtig zu labeln ist damit praktisch ausgeschlossen.
- **Mehr und größere Kreise davor verschieben vor allem die Decke nach unten** (mehr Bilder, die
  niemand lesen kann), mehr Kreise insgesamt eher den Teil, den ein besseres Netz noch holen kann
  (Fehler bei „viele“ im mittleren Bereich: 191 von 1 103 und 187 von 2 608).
- **„alles“ hat das CNN nicht gelernt** (auch auf den Trainingsbildern 0,511). Das ist ein
  gescheitertes Training in 2500 Schritten und sagt nichts über die Decke dieser Fassung.
- **Das MLP steht in jeder Fassung mit Kreisen oder verringertem Kontrast beim Raten**, das
  Rezept aus Kapitel 10 lernt auf diesen Daten in 3000 Schritten nichts. Nachgemessen, woran es
  liegt (32 768 Trainingsbilder, „wenige“ und ihre zwei Hälften):

  | | roh, 3000 Schritte | je Bild normalisiert, 3000 | normalisiert, 15 000 |
  |---|---|---|---|
  | nur Kontrast, keine Kreise | 0,661 | 0,974 | 0,995 |
  | nur Kreise, voller Kontrast | 0,541 | 0,628 | 0,625 |
  | beides („wenige“) | 0,500 | 0,629 | 0,625 |

  Den verringerten Kontrast hebt eine Normalisierung je Bild ganz auf (und sie hilft dem MLP
  sogar über die 0,922 des Skripts hinaus). **Es sind die Kreise, die ein MLP aufhalten**: mit
  Normalisierung 0,63, und längeres Training ändert daran nichts. Das ist die Zahl, die jemand
  mit dem Stoff bis Kapitel 10 und einem naheliegenden Handgriff erreicht.
- **Ein kleinerer Trainingssatz kostet das CNN deutlich**, bei gleichem Budget von 2500 Schritten
  und ohne Augmentation:

  | Fassung | 65 536 Bilder | 16 384 | 4 096 |
  |---|---|---|---|
  | wenige | 0,981 | 0,970 | 0,913 |
  | schwer | 0,949 | 0,927 | nicht gemessen |
  | **viele** | 0,942 | 0,916 | nicht gemessen |

  Bei „viele“ und 16 384 Bildern trifft das Netz seine Trainingsbilder zu 0,999 und frische zu
  0,916: Es lernt auswendig. Das ist der Abstand, den Augmentation und Regularisierung holen
  können, und er entsteht nur, weil es gelabelte Bilder dieser Verteilung nicht beliebig gibt
  (§21.2).
- **Nicht gemessen:** die Decke (längeres Training, größere Netze, Augmentation), mehr als ein
  Lauf je Zeile.

### §21.4 Gewählt: viele Kreise

**Konrad, 2026-11-18**, nach der Tabelle und drei Blättern mit Beispielbildern: **„Viele Kreise,
3–8“**. Die Sitzung hatte „wenige“ empfohlen, weil es seine erste Beschreibung war (ein bis fünf
Kreise), und die Schwierigkeit über die Größe des Trainingssatzes einstellen wollen. `Config()`
ist seitdem diese Fassung: 3 bis 8 Kreise, sechs von zehn vor der Form, Radius 2 bis 9,
Kontrastfaktor 0,1 bis 1. Für sie spricht nach §21.3, dass mehr Kreise vor allem Bilder
hinzufügen, die ein besseres Netz noch lesen kann, und weniger solche, die niemand lesen kann,
als größere Kreise es tun.

### §21.5 Das Werkzeug, und was die Sitzung für die Größen vorschlägt

`tools/make_data.py --out DIR` zieht einen Satz in ein eigenes, leeres Verzeichnis: `<slug>.npz`
(`x_train`, `y_train`, `x_test`, alle `uint8`), `sample_submission.csv`, `manifest.json` und,
verborgen, `ground_truth.csv` und `ground_truth.seed.json`. Festlegungen der Sitzung:

- **Es schreibt nie in `geomforms1/data/` und überschreibt nichts.** Die Platzhalter-Labels dort
  sind gitignored und nicht wiederherstellbar (`CLAUDE.md`, Was beißt 1); einen Satz an ihre
  Stelle zu legen ist ein eigener Schritt mit Konrads Wort.
- **Der Seed des Testsatzes sind 128 Zufallsbits** und kommt nie von der Kommandozeile. Im
  Manifest steht weder er noch ein Hash der Labels; ein Hash ließe jemanden eine Vermutung prüfen.
- **Gezogen wird zweimal und verglichen, bevor ein Byte geschrieben wird**, und `--verify DIR`
  zieht einen Satz aus Manifest und Seed neu (§16.3). Das Archiv trägt ein festes Datum statt
  der Schreibzeit, sonst gäbe derselbe Seed nie dieselbe Datei.
- **Ein Testsatz, dessen Abgabe über dem Deckel aus `tools/rules.py` läge, wird abgelehnt.**
  10 000 Bilder gäben mit CRLF 148 900 Bytes gegen 100 000.

**Vorschlag der Sitzung, nicht entschieden: 16 384 Trainingsbilder, 4 000 Testbilder.** Einmal
zur Probe gezogen und wieder gelöscht: 56 Sekunden, das Archiv wiegt 9,3 MB (die Kreise
komprimieren schlechter als die leeren Bilder des Skripts), `--verify` danach grün.

- 16 384 ist die größte Stufe der Abbildung zur Stichprobengröße im Skript, und nach §21.3 der
  Punkt, an dem ein einfaches CNN bei 0,916 steht und auswendig lernt. Darunter liegen das MLP
  mit Normalisierung (um 0,6) und das Raten, darüber, was Augmentation holt.
- 4 000 Testbilder: eine Abgabe wiegt 55 bis 59 kB, ein Bild sind 0,025 Prozentpunkte, und der
  Satz lässt sich später in einen öffentlich bewerteten und einen zurückgehaltenen Teil teilen,
  ohne dass sich die IDs ändern (§16.2).
- Den Generator nicht veröffentlichen, die Verteilung auf der Seite aber in Worten beschreiben.
  Wer ihn hat, hat beliebig viele gelabelte Bilder, und die Größe des Trainingssatzes wäre
  wieder ohne Wirkung.

### §21.6 Gezogen und eingebaut

**Konrad, 2026-11-18: „Ja“** auf die Frage, ob der Satz mit 16 384 Trainings- und 4 000
Testbildern gezogen und eingebaut werden soll; gesagt war ihm dabei, dass die Platzhalter-Labels
zur Seite gelegt und nicht gelöscht werden und dass jede Abgabe davor ungültig wird. Damit ist
auch §14 Punkt 2 entschieden (Größe des Testsatzes: 4 000).

Was geschah:

- `tools/make_data.py --out` zog den Satz (zweimal, verglichen), `--install` prüfte ihn und legte
  ihn nach `geomforms1/data/`; die Platzhalter liegen unter `data/retired/20261118T005747Z/`.
  Danach `--verify geomforms1/data`: dieselben Bytes. Die Kopie außerhalb des Depots ist gelöscht.
- **Die Bilddatei wird ausgeliefert, das Manifest nicht.** Es nennt `Config`, und nach §21.5
  bleibt der Generator unveröffentlicht. Das ist die Vorgabe der Sitzung; Konrad hat dazu nichts
  gesagt und kann sie kippen. Die Seite beschreibt die Bilder in Worten und ohne Zahlen.
- **Der Bau bekam drei Tore für die Bilddatei** (`check_public_data`): nur `x_train`, `y_train`,
  `x_test`; je ID ein Testbild, die ID ist die Zeilennummer; neben einem Manifest genau dessen
  Datei. Der Aufgabentext nennt die Zahl der Trainingsbilder aus der Datei selbst.
- **`geomforms1/generator.py` ist jetzt eingefroren**, ein Test hält es gegen das Manifest. Das
  ist streng (auch ein Kommentar ändert den Hash) und so gemeint: Niemand soll glauben, der Seed
  gebe noch diese Bilder, wenn die Datei sich bewegt hat.
- **Test-Bauten nehmen eine kleine Ersatzdatei**, sonst kopierte jeder neun Megabyte.

### §21.7 Offen

- ~~**Ausliefern**~~ — geschehen am 2026-11-18 um 02:44 auf Konrads Wort, Dienst und Seite drei
  Sekunden nacheinander; alle 21 Dateien bytegleich zurückgelesen, das Manifest und alles
  Verborgene von außen 404.
- **Eine Kopie der verborgenen Labels und des Seeds** an einem Ort, den Konrad wählt. Es gibt sie
  genau einmal.
- **Kein Mensch hat Testbilder gegen ihre Labels gehalten.** Ein Netz schon, einmal: Das CNN aus
  §21.3, nur auf `x_train` dieser Datei trainiert, kommt mit dem Evaluator gegen die echten
  Labels auf 0,9193 (323 von 4 000 falsch); die Messung der Verteilung hatte 0,916 gesagt. Das
  ist zugleich die erste Zahl für die Bestenliste, an der sich eine Abgabe messen lässt.
- **Der Generator bleibt unveröffentlicht, solange Konrad nichts anderes sagt.**

## §22 Moderationsseite: der Server liest, gerechnet wird bei Konrad (2026-11-18)

**Konrad, 2026-11-18:** „ich will aber eine moderationsoberfläche, auf die ich via
https://compete.konradvoelkel.com/geomforms1/mod/ oder so zugreifen kann“. Der Auftrag an die
Sitzung war bis dahin eine Seite nur auf seinem Rechner. Zwei Entscheidungen von ihm, beide
gefragt, weil der Plan sie als seine führt:

1. **Der Server liest, gerechnet wird bei ihm.** Im Netz stehen die Liste der Abgaben und ihr
   Code zum Lesen; Auswerten und Verwerfen bleiben dort, wo die Labels liegen. §5 und §14
   Punkt 12 gelten unverändert, „Der Dienst sieht nie ein Label“ (`CLAUDE.md`, Was beißt 12)
   auch. Zur Wahl stand, die Labels und scikit-learn auf den Server zu legen (§5.1).
2. **Das Tor ist `basic_auth` in Caddy** (§14 Punkt 5, §6). Der Dienst sieht nur Angemeldete,
   hält kein Geheimnis, setzt kein Cookie und hat keinen eigenen Prüfcode vor fremden Anfragen.

### §22.1 Was gebaut ist

Eine Seite, zwei Orte. **Nichts davon ist ausgeliefert**; im Netz gibt es die Adresse erst, wenn
die Rolle `compete` sie durchreicht (§22.3).

| Teil | Datei | Wo es läuft |
|---|---|---|
| Die Seite: Liste, eine Abgabe mit ihren Dateien | `service/mod.py` | auf dem Server (liest nur) und bei Konrad |
| Auswerten und Verwerfen für die Seite | `Desk` in `tools/moderate.py` | nur bei Konrad, mit den Labels |
| Start über einem echten Klon | `tools/moderate.py --repo DIR --serve` | bei Konrad, `127.0.0.1:8773` |
| Start im Probierstand | `tools/dev.py serve`, dort `/geomforms1/mod/` | lokal, unter `.dev/` |
| Start auf dem Server | `python -m service.mod --clone DIR` | Einheit der Rolle, hinter Caddy |

**Auf dem Server** liest die Seite den Klon des Workers. Sie zeigt je Abgabe Team, Eingang,
Zahl der Code-Dateien, Größe, akzeptierte Fassung der Nutzungsbedingungen und die Form (dieselbe
`check_submission()` wie überall, gegen die öffentlichen IDs), dazu jede Datei als Text. Sie hat
keinen Knopf und beantwortet kein `POST`. `python -m service.mod` kann nichts anderes: Die Datei
kann nicht bewerten, und was bewertet (`tools/moderate.py`), steht nicht in `tools/app_files.py`.

**Bei Konrad** bekommt dieselbe Seite einen Schreibtisch (`Desk`) und damit zwei Knöpfe: „Holen
und auswerten“ (`git pull`, bewerten, Punktetabelle schreiben; die Zeilen kommen aus
`moderate()`, eine zweite Bewertungslogik gibt es nicht) und „Verwerfen“. Die Seite öffnet die
Label-Datei nie; sie bekommt vom Schreibtisch Zeilen der Tabelle.

### §22.2 Was die Sitzung dabei festgelegt hat

Nichts davon hat Konrad entschieden; jeder Punkt lässt sich kippen.

- **Eine Adresse je Wettbewerb, `/<slug>/mod/`; die einzelne Abgabe ist `?id=<Kennung>`.** Der
  Caddy-Block der Rolle arbeitet mit Mustern, deren Stern nicht über einen Schrägstrich reicht
  (`/*/check/`, `/*/submit/`). Mit einer Adresse genügt ein Muster derselben Bauart, und die
  Lehre aus Was beißt 5 gilt mit: nur mit Schrägstrich am Ende. Zwei Teams können im selben
  Augenblick dieselbe Kennung ziehen (einmal in Millionen); dann zeigt die Seite beide.
- **Gelesen wird mit dem Leser des Workers** (`worker.read_item`), nicht mit einem eigenen: jede
  Angabe gegen `service/shape.py`, Links abgelehnt, jedes Verzeichnis einmal geöffnet und darunter
  über den Deskriptor gelesen. Der Klon ist der Inhalt eines anderen Depots. Ein Link darin
  (`code/x.py` zeigt auf eine Datei dieser Maschine) brächte sonst deren Inhalt auf die Seite,
  bei Konrad die Labels. Was nicht besteht, steht unter „Nicht lesbar“ mit Ort und Grund;
  gezeigt wird davon nichts. Gegengeprobt mit einem Leser, der Links folgt: Zwei Tests scheitern.
- **Solange so etwas im Klon liegt, wertet der Schreibtisch nicht aus.** `moderate()` liest über
  Pfade; ein Link an der Stelle von `submission.csv` würde die Labels selbst als fehlerfreie
  Abgabe bewerten. Das Kommando `tools/moderate.py` ohne `--serve` prüft das weiterhin nicht
  (`TODO.md`).
- **Kein Skript, kein Inline-Stil, nichts von außen**, wie §6 es verlangt: Jedes Byte einer
  Datei geht durch `esc()` und steht in `<pre>`. Dazu eines, das §6 nicht nennt: **Zeichen, die
  man nicht sieht** oder die die Leserichtung ändern (Bidi-Steuerzeichen, Zeichen ohne Breite,
  Steuercodes), stehen als `⟦U+202E⟧` da. Code, der anders aussieht, als er läuft, ist beim
  Prüfen einer Gewinnerlösung genau der Fall, den man sehen will.
- **Deutsch, und die Wörter stehen in `SAYS` im Modul**, nicht in `STRINGS`. Was beißt 7
  schützt die öffentlichen Seiten, die es je Sprache gibt; diese liest nur Konrad.
- **Die Knöpfe gibt es nur mit Schreibtisch, und dann gelten drei Sperren**, weil eine fremde
  Seite im selben Browser das Formular schicken könnte: Der `Host` muss die eigene lokale
  Adresse sein (ein Name, der nur dorthin auflöst, genügt nicht, auch nicht zum Lesen), ein
  `POST` muss von dieser Seite kommen (`Sec-Fetch-Site`, wo ein Browser es nicht schickt
  `Origin`) und das Token dieses Prozesses tragen.
- **Verwerfen braucht ein Häkchen unter genau der Liste, die gezeigt wurde.** Das Formular
  trägt einen Fingerabdruck der Liste. Vor dem Löschen wird noch einmal geholt und bewertet;
  ergibt das eine andere Liste, wird nichts verworfen und nur die Tabelle neu geschrieben.
  `moderate()` hat dafür den Parameter `confirmed` bekommen. Ein zweites Abschicken desselben
  Formulars verwirft nichts.
- **Die Herkunft prüft `Sec-Fetch-Site`, `Origin` nur als Rückfall.** Die erste Fassung prüfte
  `Origin`, und der eigene Knopf bekam im Browser 403: Unter `Referrer-Policy: no-referrer`
  schickt Chromium ein Formular mit `Origin: null`, auch an die eigene Adresse. Die Tests mit
  `urllib` sahen das nicht. **Die Regel stand schon im Playbook** (§3.10, aus hAInrich2 vom
  2026-11-05); die Sitzung hatte sie nicht gelesen und ist ein zweites Mal hineingelaufen.
  Jetzt schickt ein Test genau die Anfrage des Browsers, `Origin: null` mit
  `Sec-Fetch-Site: same-origin`.
- **Fehler auf der Seite nur mit ihrer Art.** Was der Schreibtisch dazu sagt, steht im
  Terminal, in dem die Seite läuft; eine Meldung kann eine Datei zitieren (Was beißt 19).
- **Die Seite bindet an `127.0.0.1` oder an eine Socket-Datei, an nichts sonst.** Es gibt keinen
  Schalter für eine andere Adresse. Die Socket-Datei ist für den Server gedacht (§22.3) und
  nimmt keinen Schreibtisch an.
- **Drei Zeilen im Stylesheet** (`.files`), sonst die vorhandenen Klassen.

### §22.3 Was die Rolle `compete` dafür braucht

Vorgabe von dieser Seite, wie §19.8; die Rolle gehört dem Server-Repo, und wo sie abweicht, gilt
sie. **Der Sitzung des Server-Repos am 2026-11-18 mitgeteilt (Konrads Wort), gebaut ist dort
nichts**; das Server-Repo hat diese Sitzung nur gelesen.

- **Eine Einheit `compete-mod.service`**, dauerhaft, eigener Benutzer `compete-mod`:
  `/srv/compete/venv/bin/python -s -m service.mod --clone /var/lib/compete-worker/clone --socket
  /run/compete-mod/mod.sock`, Arbeitsverzeichnis `/srv/compete/app`, `PYTHONDONTWRITEBYTECODE=1`.
  Kein Geheimnis, kein Weg hinaus (`IPAddressDeny=any`), nichts zu schreiben außer der
  Socket-Datei (`RuntimeDirectory=compete-mod`). Er lädt pandas wie `compete-web`.
- **Lesen im Klon des Workers.** Heute ist `/var/lib/compete-worker` `0700` und der Worker läuft
  mit `UMask=0077`. `compete-mod` braucht Lesen über eine Gruppe: Verzeichnis `0750`, `UMask=0027`
  beim Worker, und einmal die Rechte dessen nachziehen, was schon dort liegt. Im Klon liegt kein
  Geheimnis; der Schlüssel kommt per `LoadCredential`.
- **Socket statt Port, und das ist der Grund:** `compete-web` darf `localhost` erreichen
  (`IPAddressAllow=localhost`). An einem Port könnte er, wäre er je übernommen, diese Seite ohne
  Passwort fragen und bekäme den Code aller Teams; heute sieht er nur, was durch ihn hindurchgeht.
  Hinter einer Socket-Datei entscheidet deren Gruppe: Caddy ja, `compete-web` nein. Die Datei
  legt der Dienst mit `0660` an. `--port` gibt es auch; dann bleibt diese Lücke offen und gehört
  in die Rolle (Paketfilter nach Benutzer).
- **Caddy:** `GET` auf `/*/mod/` an den Dienst, davor `basic_auth`. Der Hash steht im Vault; es
  ist das erste `basic_auth` im Server-Repo. Die enge CSP-Zeile greift von selbst (`@skriptfrei`
  schließt nur Prüf- und Abgabeseiten aus), `form-action 'none'` ist dort richtig. Die Adresse
  gehört in den Matcher mit `Cache-Control: no-store`. Wie unter `/api/` setzt Caddy die
  Kopfzeilen und streicht die des Dienstes, hier fünf: die vier von dort und `X-Robots-Tag`.
  `header_up -X-Forwarded-For` wie dort. Kein `POST`, an keine Adresse unter `/mod/`.
- **Zu messen, bevor es live ist:** ob eine abgewiesene Anmeldung (401) eine Zeile mit Adresse in
  Caddys Journal hinterlässt. Der Filter B38 sollte sie nehmen; gemessen ist es für diesen Fall
  nicht, und am Satz „Zugriffsprotokolle werden nicht geführt“ hängt es.
- **`admin` darf `sudo systemctl restart compete-mod`**; `site/deploy-app.sh` startet die
  Einheit neu, sobald es sie gibt, und sagt sonst, dass es sie nicht gibt. Die Einheit in die
  Liste der Wache.

### §22.4 Was nicht gebaut ist

- **Die zwei Knöpfe aus §6** („statisch prüfen“, „laufen lassen“) und die Protokollanzeige der
  Läufe (§7, §8).
- **Der Stand auf dem Server hinkt nach dem Verwerfen.** Der Worker holt nur, wenn etwas in der
  Schlange liegt. Was Konrad verworfen hat, steht auf der Seite im Netz deshalb, bis die nächste
  Abgabe eintrifft; die Seite sagt das. Abhilfe wäre ein Lauf des Workers, der nur holt, und in
  der Rolle eine Uhr ohne die Bedingung der vollen Schlange.
- **Der Rückweg vom Verwerfen zum Zähler** (§19.4) fehlt weiter; im Probierstand gibt es ihn.
- **Eine englische Fassung**, und alles, was auf dem Server etwas ändert.

### §22.5 Die Punktetabelle auf dem Server: ein Schalter, und er ist aus

Konrads Wahl schloss ein, dass die Seite im Netz die Kennzahlen der zuletzt gelieferten
Punktetabelle zeigt. Gebaut ist das: `service/mod.py` liest `<slug>/data/scores.json`, und
`tools/app_files.py` liefert die Datei mit, **wenn `MOD_TABLE=1` in `site/site.env` steht**. Dort
steht `0`, und das ist kein Versehen.

Die Tabelle nennt jede bewertete Abgabe mit Teamname, Zeitpunkt und Größe. `/srv/compete/app`
liegt in der Sicherung des Servers (`restic_paths` enthält `/srv`), und der Datenschutztext sagt
von genau diesen Angaben: „In eine Sicherung kommt davon nichts.“ Ohne Schalter hätte der nächste
`site/deploy-app.sh` nach der ersten Auswertung die Datei geliefert und den Satz falsch gemacht,
aus irgendeinem anderen Anlass (dieselbe Überlegung wie §19.7).

Eingeschaltet wird, wenn eines von beiden steht: Die Rolle nimmt die Datei aus der Sicherung
(`restic_excludes`), oder der Datenschutztext sagt es anders. **Offen (Konrad).** Bis dahin zeigt
die Seite im Netz Team, Zeit, Größe, Fassung und Form, und für die Kennzahlen „–“.

### §22.6 Der Datenschutztext

`texte/datenschutz-abgabe-an.html` sagte: „Die Dateien selbst liegen auf diesem Server nur, bis
sie weitergegeben sind.“ **Das stimmt seit dem ersten Tag des Dienstes nicht**, unabhängig von
dieser Seite: Der Klon des Workers hält jede Abgabe im Arbeitsverzeichnis und in seiner
Geschichte, und nichts räumt ihn. Aufgefallen ist es, weil die Seite genau diesen Klon liest.
Eine echte Abgabe gab es noch nicht.

Der Satz ist als Entwurf berichtigt (Was beißt 15): Der Server gibt die Dateien weiter, eine
Arbeitskopie des Depots samt Versionsgeschichte bleibt auf ihm, der Verantwortliche kann die
Abgaben dort lesen, in eine Sicherung kommt davon nichts. Letzteres stützt sich darauf, dass
`/var/lib/compete-worker` nicht in `restic_paths` steht (gelesen am 2026-11-18, nicht gemessen).
**Von Konrad zu lesen**; im Netz steht noch die alte Fassung.

### §22.7 Wie es geprüft ist

`tests/test_mod.py`, 18 Tests, jedes Depot ein temporäres: die Liste vor und nach dem Bewerten;
feindlicher Code (`<script>`, `</pre>`, ein Bild mit `onerror`, U+202E); acht Arten von Inhalt, den
der Dienst nie schreibt, darunter die Labels als Link an zwei Stellen, und dass ihr Inhalt in
keiner Antwort steht; ohne Schreibtisch kein `POST` und keine Bestätigungsseite; Auswerten nur
mit Token, eigener Herkunft und eigenem `Host`; Verwerfen nur mit Häkchen und unveränderter
Liste, gegen ein nacktes Depot im Temp-Verzeichnis; die Bindung an `127.0.0.1`; die Socket-Datei
mit `0660`; der Start aus genau den ausgelieferten Dateien, ohne scikit-learn und ohne
`tools/moderate.py`; jede Kopfzeile einmal.

**Gegengeprobt:** achtzehn Sperren je einmal ausgebaut (Escaping, `Host`, Herkunft, Token,
Häkchen, bestätigte Liste, Prüfung des Klons, `POST` ohne Schreibtisch, der Leser mit Links und
weitere), jedes Mal scheitert mindestens ein Test.

**Im Browser** (Chromium der Desktop-App, lokal am Probierstand, 2026-11-18): acht Abgaben über
das Formular, Liste, „Holen und auswerten“, Einzelansicht mit feindlichem Code, Bestätigungsseite,
Abschicken ohne Häkchen (der Browser hält es auf), Verwerfen. Geladen wurden die Seite und das
Stylesheet, die Konsole blieb leer.

**Nicht geprüft:** alles hinter Caddy (`basic_auth`, die Kopfzeilen der Rolle, der Socket unter
systemd, die Leserechte im Klon des Workers); `tools/moderate.py --serve` gegen das echte Depot
samt `git pull` und Push über SSH; der neue Schritt in `site/deploy-app.sh` (nur seine Form);
Firefox und Safari.

## §23 Löschen einer Abgabe, auch aus der Versionsgeschichte (2026-11-18)

**Konrad, 2026-11-18**, nach dem ersten Blick auf die Moderationsseite im Netz: „Mir fehlt ein
Mülleimer-Icon zum Löschen einer Submission (DSGVO-erforderlich). Das soll in git den commit aus
der history entfernen. Das sollte ja kein Problem sein, weil nichts darauf aufbaut.“ Dazu: „die
scrollbar ist hässlich“.

### §23.1 Was gebaut ist

- **`erase()` in `tools/moderate.py`:** Der Zweig wird ohne `<slug>/submissions/<key>/<id>/` neu
  geschrieben. Der Commit, der nur diese Abgabe brachte, fällt weg; jeder Commit danach wird aus
  seinen eigenen Bytes neu gebaut, nur Baum und Vorgänger sind andere (Autor, Zeiten und Text
  bleiben Byte für Byte, die Kennung ändert sich); was vor der Abgabe lag, bleibt derselbe
  Commit. Gepusht wird mit `--force-with-lease` auf genau den Stand, der umgeschrieben wurde:
  Kam inzwischen eine Abgabe an, scheitert der Push, und der Klon steht wieder, wo er stand.
  Danach wirft der Klon die alten Commits sofort weg (Reflog, `gc --prune=now`) und prüft das an
  sich selbst: kein Commit kennt den Pfad, keine Datei, die nur diese Abgabe hatte, ist noch ein
  Objekt.
- **Der Mülleimer auf der Seite**, nur mit Schreibtisch, also bei Konrad: je Zeile der Liste und
  unter der Einzelansicht ein Link zu einer Seite, die fragt. Sie zeigt, was geht, sagt, was
  Löschen heißt und was es nicht erreicht, und verlangt ein Häkchen. Es gelten die drei Sperren
  der anderen Knöpfe (`Host`, Herkunft, Token). Der Teamschlüssel, der zum Pfad wird, kommt aus
  dem, was der Leser im Klon fand, nie aus dem Formular.
- **Danach wird neu bewertet**, weil die Punktetabelle Commits nennt und die sich geändert haben.
- **Der Worker folgt** (`service/worker.py`), und das war nötig: Er setzte bisher seine ganze
  alte Geschichte per Rebase auf den Stand des Depots. Nach einem Löschen hätte er den Commit
  der gelöschten Abgabe dort vermisst, ihn wieder aufgesetzt und mit der nächsten Abgabe
  zurückgepusht. Jetzt setzt er nur auf, was er selbst seit dem letzten Blick committet und
  nicht gepusht hat, wirft nach jedem Lauf weg, was kein Zweig mehr erreicht, und tut beides
  auch bei leerer Schlange. Gegengeprobt: Mit dem alten Rebase scheitert der Test.
- **Die Scrollleiste:** Die Seite sagte dem Browser nicht, dass sie eine dunkle Seite hat, und
  bekam helle Leisten ins Dunkle. `color-scheme: light dark`, dazu schmale Leisten im weichen
  Ton der Seite für Codeblöcke und Tabellen; die Liste der Moderation ist enger gesetzt und
  braucht bei voller Breite keine Leiste mehr. Dieselbe Zeile macht im dunklen Modus auch
  Dateiwahl, Textfeld und Häkchen des Formulars dunkel.

### §23.2 „Nichts baut darauf auf“ stimmt für Git nicht ganz

Jeder spätere Commit baut auf dem gelöschten auf; deshalb bekommen alle danach neue Kennungen.
Im Depot stört das nicht, weil jede Abgabe ein eigenes Verzeichnis ist. Aber drei Dinge hingen an
den alten Kennungen oder an der alten Geschichte: die Punktetabelle (wird neu geschrieben), der
Klon des Workers (§23.1) und jeder andere Klon, den es gibt.

### §23.3 Was der Knopf nicht erreicht

*Stand des ersten Baus. Hauptbuch, verworfene Abgaben und der Mülleimer im Netz sind seit §23.6
gebaut; was bleibt, steht in §23.8.*

Die Seite, die fragt, sagt es, und nach dem Löschen sagt sie es noch einmal.

- **Die Arbeitskopie auf dem Server**, bis der Worker wieder läuft. In der Rolle startet er nur
  bei nicht leerer Schlange (`ConditionDirectoryNotEmpty`); eine gelöschte Abgabe läge dort
  also, bis irgendwer etwas abgibt, und die Moderationsseite im Netz zeigte sie so lange.
  **Vorgabe an die Rolle `compete`, nicht gebaut und dort nicht angefragt:** ein Lauf des Workers
  nach der Uhr auch bei leerer Schlange. Der Code dafür ist da.
- **Das Hauptbuch des Dienstes** (`accepted` in der SQLite-Datei unter `/var/lib/compete`): eine
  Zeile mit Teamname, Zeit und Größe je Abgabe. Der Rückweg dorthin fehlt seit §19.4 und fehlt
  weiter; im Probierstand gibt es ihn.
- **GitHub.** Nach GitHubs eigener Anleitung zum Entfernen sensibler Daten kann ein Commit, den
  kein Zweig mehr erreicht, über seine Kennung und in zwischengespeicherten Ansichten erreichbar
  bleiben; endgültig entfernt ihn der Support. Für ein privates Depot ohne Forks ist das eine
  Frage an den, der Zugriff hat, also an Konrad selbst.
- **Verworfene Abgaben desselben Teams.** Verwerfen (§4.9) ist ein Commit, der Verzeichnisse
  löscht; die Geschichte behält sie. Der Mülleimer sitzt an einer Abgabe, die noch im Baum liegt.
  Die Seite sagt, wie viele verworfene eines Teams nur noch in der Geschichte liegen; einen
  Knopf „alles von diesem Team“ gibt es nicht. `rewrite_without()` nimmt jeden Pfad, auch das
  Verzeichnis eines Teams.
- **Die Bestenliste im Netz** bis zum nächsten Bau, andere Klone, Sicherungen von Konrads Rechner.

### §23.4 Was die Sitzung festgelegt hat

Von Konrad zu kippen:

- *Aufgehoben von Konrad am selben Tag, §23.6.* **Gelöscht wird bei Konrad, nicht auf dem Server.** Er sah die Seite im Netz an, als er den
  Mülleimer vermisste; dort gibt es ihn nicht. Seine Entscheidung aus §22 gilt weiter (der Server
  liest), und ein Knopf im Netz hieße: ein `POST` durch Caddy, ein Dienst mit Schreibrecht und
  Schlüssel, eine Sperre gegen fremde Formulare hinter `basic_auth`. Die Seite im Netz sagt, wo
  gelöscht wird.
- **Ein Mülleimer je Abgabe, ein Link, kein Knopf**, und die Bestätigung auf einer eigenen Seite.
- **Kein Test hält die Dauer fest.** Je Commit nach der gelöschten Abgabe laufen vier
  git-Aufrufe; bei tausend Abgaben sind das Sekunden, nicht gemessen.

### §23.5 Wie es geprüft ist

Sieben Tests in `tests/test_mod.py`, jeder gegen temporäre Depots: die Geschichte ohne die Abgabe
und sonst Wort für Wort und Sekunde für Sekunde dieselbe, die Dateien der anderen dieselben
Bytes, die Objekte im Klon weg, die Tabelle neu; der Worker folgt bei leerer und bei voller
Schlange; Häkchen, falsche Bestätigung, erfundener Pfad, fremdes Token; kein Mülleimer ohne
Schreibtisch; ein gescheiterter Push lässt den Klon, wie er war; ein Verwerfen-Commit übersteht
das Löschen eines anderen Teams. Im Browser am Probierstand: Liste, Mülleimer, Bestätigung,
Löschen einer Test-Abgabe, hell und dunkel.

**Nicht geprüft:** das echte Depot bei GitHub (Push mit Zwang über SSH, ob GitHub ihn annimmt,
was dort danach noch abrufbar ist), der Worker auf dem Server, mehr als acht Abgaben.

### §23.6 Der Mülleimer auch im Netz, und „alles von diesem Team“

**Konrad, 2026-11-18**, auf die zwei offenen Punkte aus §23.3 und §23.4: ob der Mülleimer auch im
Netz stehen soll („das hieße Schreibrecht und ein POST auf dem Server“): **JA**. Ob es einen Knopf
„alles von diesem Team“ braucht, der auch Verworfenes aus der Geschichte nimmt: **JA**. Das hebt
die Festlegung der Sitzung „gelöscht wird bei Konrad, nicht auf dem Server“ auf und ändert seine
eigene aus §22 an einer Stelle: Der Server liest weiter nur, bis auf dieses eine.

**Auf dem Server kann die Seite nichts löschen, sie kann nur darum bitten.** `compete-mod` hat
keinen Schlüssel und keinen Weg hinaus, und das bleibt so. Die Seite legt einen **Löschauftrag**
ab (`service/erasure.py`): eine kleine Datei mit drei Feldern (Wettbewerb, Teamschlüssel, Kennung
oder `null` für das ganze Team) in einem Verzeichnis, in das sie schreiben darf. Der Worker, der
den Schlüssel hält, führt ihn aus (`carry_out` in `service/worker.py`, mit demselben
`erase_path` aus `service/history.py` wie Konrads Schreibtisch): Zweig neu schreiben, mit
`--force-with-lease` pushen, die alten Commits wegwerfen, den Auftrag entfernen. Bis dahin steht
unter der Abgabe „Löschung angefordert“.

**Der Worker glaubt dem Auftrag so wenig wie der Warteschlange** (§19.10). Die Seite zeigt
fremde Dateien; wer sie je übernähme, könnte in das Verzeichnis schreiben. Ein Auftrag ist
deshalb drei geprüfte Felder und sonst nichts, und der Pfad wird aus ihnen gebaut
(`<slug>/submissions/<key>[/<id>]`, der Schlüssel muss seine eigene Normalform sein). Gelesen
wird über den Deskriptor des Verzeichnisses, Links werden nicht verfolgt, alles andere wird als
`.refused-…` beiseitegelegt und lässt den Lauf scheitern. Was ein übernommener `compete-mod`
damit anrichten kann, ist: Abgaben löschen. Das kann der Worker mit seinem Schlüssel ohnehin.

**Die drei Sperren gelten auf dem Server mit anderem Inhalt.** Hinter `basic_auth` meldet der
Browser ein Formular von fremder Seite gleich mit an, deshalb: Der `Host` eines `POST` muss der
der Website sein, `Sec-Fetch-Site` muss `same-origin` sagen (als Rückfall `Origin`), und das
Formular trägt das Token dieses Prozesses. Dazu das Häkchen und der Fingerabdruck dessen, was
gezeigt wurde. Bewerten und Verwerfen beantwortet die Seite dort weiter nicht.

**„Alles von diesem Team“** ist derselbe Weg mit dem Verzeichnis des Teams als Pfad: Es gehen
alle Abgaben, die noch im Depot liegen, alle verworfenen, die nur noch die Geschichte kennt, und
der Commit, der sie verwarf, wenn er sonst nichts tat. Zur Seite dafür führt ein Link auf der
Löschseite jeder Abgabe des Teams. Bei Konrad zählt sie, was verworfen in der Geschichte liegt,
und die Bestätigung gilt genau diesem Stand; auf dem Server liest die Seite einen Arbeitsbaum
und kann es nicht zählen, sie sagt das.

**Das Hauptbuch folgt jetzt** (damit ist auch der Rückweg aus §19.4 gebaut): Der Worker
vergleicht, welche Abgaben vor und nach einem Lauf in seinem Baum liegen, und nimmt, was fehlt,
aus `accepted`. Das gilt für Gelöschtes von hier, für Gelöschtes von Konrad und für
Verworfenes; die Zeile nennt dann keinen Teamnamen mehr und zählt nicht mehr gegen die Grenzen
(§4.7).

**Konrads Klon folgt ebenfalls.** `tools/moderate.py` zog bisher mit `--ff-only` und wäre nach
einem Löschen vom Server aus gescheitert. Ein Klon ohne eigene Commits wird jetzt dorthin
gesetzt, wo das Depot steht, und wirft die alten Commits weg (`history.follow`).

**Beim Prüfen gefunden, zwei Fehler, die es vorher schon gab oder gegeben hätte:** Ein
Verzeichnis an der Stelle einer Datei ließ `plain_file` des Workers mit einem Fehler scheitern,
der keine Ablehnung war; der ganze Lauf starb daran, statt den Eintrag beiseitezulegen. Das
galt auch für `meta.json` in der Warteschlange (jetzt ein Fall unter `SPOILS`). Und die Liste
der Aufträge auf der Seite wäre an demselben Verzeichnis abgestürzt.

### §23.7 Was die Rolle `compete` dafür braucht

Vorgabe von dieser Seite, wie §19.8 und §22.3; die Rolle gehört dem Server-Repo, und wo sie
abweicht, gilt sie. **Der Sitzung dort mitgeteilt, gebaut ist nichts; es braucht Konrads Wort
dort.** Ohne diese Punkte bleibt die Seite im Netz, wie sie ist: ohne Mülleimer.

- **Ein Verzeichnis für die Aufträge**, das `compete-mod` beschreiben und `compete-worker` lesen
  und leeren darf (er benennt um und löscht darin, braucht also Schreibrecht am Verzeichnis).
  Die Seite legt Dateien mit `0660` an. Nicht in der Sicherung: Ein Auftrag nennt einen
  Teamschlüssel.
- **`compete-mod`** startet mit `--requests <Verzeichnis>` und darf dorthin schreiben
  (`ReadWritePaths`), sonst weiter nirgends.
- **`compete-worker`** startet mit `--requests <Verzeichnis>`, und er startet, wenn dort etwas
  liegt (ein Pfad-Auslöser wie für die Schlange) und nach der Uhr auch dann, wenn beides leer
  ist (B43: sonst folgt der Klon einem Löschen von Konrads Rechner erst mit der nächsten
  Abgabe). Die Bedingung der vollen Schlange muss dafür fallen.
- **Der Worker schreibt ins Hauptbuch**: `state.sqlite` unter `/var/lib/compete` samt den
  Dateien, die SQLite daneben anlegt. Bisher las er dort nur die Schlange und leerte sie.
- **Caddy:** `POST` auf `/*/mod/` an `compete-mod`, hinter demselben `basic_auth`, mit kleinem
  Körper (die Seite nimmt höchstens 4 000 Bytes). Die CSP dieser Adresse braucht
  `form-action 'self'` statt `'none'`. `Host` und `Sec-Fetch-Site` müssen unverändert ankommen;
  an beiden hängt, ob die Seite ein Formular annimmt.
- **Das Passwort für `basic_auth` ist damit der Schlüssel zum Löschen**, nicht mehr nur zum
  Lesen.
- **Zu messen:** ob ein abgewiesener `POST` (403) eine Zeile mit Adresse im Journal lässt.

### §23.8 Was der Knopf jetzt noch nicht erreicht

- **GitHub** (§23.3, unverändert), **die Bestenliste im Netz** bis zum nächsten Bau, **andere
  Klone und Sicherungen**.
- **Vom Server aus:** Konrads Klon und seine Punktetabelle, bis er dort wieder „Holen und
  auswerten“ drückt. **Von Konrad aus:** der Server, bis der Worker läuft.
- **Ein Team, das nur noch in der Geschichte liegt**, hat keine Abgabe, an der ein Mülleimer
  hinge. Das kommt nicht vor, solange die Regel die neuste Abgabe behält.

### §23.9 Wie der zweite Teil geprüft ist

Acht weitere Tests in `tests/test_mod.py`, ein Fall mehr unter `SPOILS`, 375 Tests insgesamt:
der Mülleimer im Netz von der Bitte bis zum Lauf des Workers mit den Sperren (fremder `Host`,
`Sec-Fetch-Site` von woanders, fremder `Origin`, fremdes Token, Bewerten und Verwerfen dort
nicht), das Hauptbuch danach, ein Auftrag für schon Gelöschtes; Konrads Klon folgt; ein ganzes
Team samt Verworfenem, bei Konrad und als Auftrag; vierzehn Dinge im Verzeichnis, die keine
Aufträge sind, löschen nichts; das Hauptbuch nach einem Verwerfen. Im Browser am Probierstand
nur die Seite „alles von diesem Team“ bei Konrad.

**Nicht geprüft:** die Seite im Netz mit Mülleimer in einem Browser (der Probierstand spielt
Konrads Seite); alles hinter Caddy; ob `compete-worker` auf dem Server ins Hauptbuch schreiben
darf; der Pfad-Auslöser; der Push mit Zwang gegen GitHub, von beiden Seiten.

### §23.10 Was die VM der Server-Sitzung gefunden hat: zwei Benutzer, eine Datenbank

**Server-Sitzung, 2026-11-18**, beim Proben der Rolle mit `2e4ec0c` in ihrer VM, bevor irgendetwas
davon ausgespielt war. Der Fehler lag in diesem Depot.

`state.sqlite` war dort `0640`: SQLite legt eine neue Datei unter der UMask an, und `compete-web`
läuft mit `0007`. Der Worker (anderer Benutzer, selbe Gruppe) konnte das Hauptbuch lesen und
nicht schreiben. Ein Löschen über die Seite lief bis zum Push, dann endete der Lauf mit
`OperationalError`. Schlimmer war, was der Versuch hinterließ: Beim Öffnen legte der Worker
`state.sqlite-wal` und `-shm` an, als seine eigenen Dateien und mit den Rechten der Datenbank,
und danach bekam **jede Abgabe** an `compete-web` 500. Auf dem echten Server konnte das nicht
geschehen, solange der Worker `/var/lib/compete` nur lesen durfte; es wäre mit der Rolle gekommen.

Die Rolle setzt die Rechte seitdem selbst. Im Code ist dreierlei geändert, damit er nicht daran
hängt:

- **`Store` setzt `state.sqlite` auf `0660`**, beim Anlegen und bei jedem Start, was auch immer
  die UMask war. SQLite gibt `-wal` und `-shm` die Rechte der Datenbank.
- **Der Worker öffnet das Hauptbuch nur, wenn er Datei und Verzeichnis beschreiben darf**
  (`store.forget()`, `LedgerClosed` sonst). Er legt nichts daneben an, was `compete-web`
  aussperren könnte, und er ruft `Store()` nicht mehr auf (das hätte Verzeichnisse angelegt und
  das Schema geschrieben).
- **Er merkt sich, was er dem Hauptbuch schuldet.** In der VM war nach dem gescheiterten Lauf der
  Auftrag weg und die Geschichte gepusht; der nächste Lauf sah im Baum keinen Unterschied mehr,
  und die Zeile blieb. Jetzt schreibt der Worker die Kennungen vor dem Versuch in seinen Klon
  (`.git/compete-ledger-owed`) und holt es beim nächsten Lauf nach. Der Vorschlag der
  Server-Sitzung war, stattdessen gegen das Hauptbuch selbst zu rechnen; das hieße, es bei jedem
  Lauf zu öffnen, und solange die Rolle dem Worker dort kein Schreibrecht gibt, scheiterte dann
  jeder Lauf statt nur der nach einem Löschen oder Verwerfen.
- Dazu: Ein Löschauftrag bekommt seine `0660` unabhängig von der UMask (`fchmod`).

**Die Lehre** steht im Playbook: Wenn zwei Benutzer eine SQLite-Datei schreiben, entscheidet der
Modus der Datenbank über den aller Nebendateien, und ein Leser ohne Schreibrecht kann einen
Schreiber aussperren.


## §24 Auswerten auf dem Server, die Bestenliste folgt von selbst (2026-11-18)

**Konrad, 2026-11-18**, nach der ersten Auswertung von Hand: „ich beschließe hiermit, dass ich
auch auf dem server das auswerteskript gegen das csv laufen lassen will um accuracy und f1
auszurechnen.“ Auf die zwei Rückfragen der Sitzung: **automatisch** nach jeder angenommenen
Abgabe (in einem eigenen Prozess, der als einziger die Labels liest), und **auch die
Bestenliste** ändert sich damit von selbst. Dazu, am selben Tag: „benutz doch nicht pandas.
polars!“ und „berücksichtige die coding style guidelines von meinem eipy skript“.

Das kippt drei frühere Festlegungen: „bewertet wird bei Konrad“ (§5, §6, §15.6.1, §22), „der
Dienst sieht nie ein Label“ (für den Dienst als Ganzes; für Web-Prozess, Worker und
Moderationsseite gilt es weiter) und „die Labels gibt es nur auf Konrads Rechner“.

**Seit dem 2026-11-18, 11:50 im Betrieb** (§24.11). Geschrieben wurde der Abschnitt davor:
Auf dem Server änderte sich erst etwas, als die Rolle den Auswerter hatte (§24.5) und Konrad
die Labels dorthin gebracht hatte.

### §24.1 Was gebaut ist

- **`service/score.py`, der Auswerter**: ein eigener Prozess, ein Lauf für alle Wettbewerbe. Er
  liest die Abgaben aus dem Klon des Workers (`mod.read_clone`, also über `worker.read_item`:
  jeder Name geprüft, kein Link gefolgt), wertet jede gegen `<labels>/<slug>.csv` aus, schreibt
  die Punktetabelle `<tables>/<slug>.json` und danach die Seiten des Wettbewerbs je Sprache samt
  `leaderboard.json` nach `<board>/<slug>/`. Jede Datei in einem Umbenennen, und nur, wenn sie
  sich geändert hat; ein zweiter Lauf ohne neue Abgabe fasst nichts an.
- **Ein Klon mit etwas darin, das keine Abgabe ist, wird gar nicht ausgewertet.** Ein Link an
  der Stelle einer Abgabe könnte auf die Labels selbst zeigen und sie als fehlerfreie Abgabe
  auf die Bestenliste bringen. Weil der Worker gerade schreiben kann, sieht der Auswerter nach
  zwei Sekunden noch einmal hin, bevor er aufgibt.
- **`service/scoring.py`**: eine Zeile der Punktetabelle und das Schreiben der Tabelle, für
  beide Orte, an denen ausgewertet wird. `tools/moderate.py` baut seine Zeilen jetzt dort; nur
  bei Konrad trägt eine Zeile zusätzlich den Commit.
- **`board_files()` in `geomforms1/evaluate.py`**: die eine Stelle, die aus Ergebnissen die drei
  Dateien der Bestenliste macht. Der Bau benutzt sie, der Auswerter auch; ein Test hält fest,
  dass beide aus derselben Tabelle Byte für Byte dasselbe schreiben.
- **Die Moderationsseite** bekommt mit `--tables DIR` die Tabelle des Auswerters und zeigt
  dessen Kennzahlen. Damit ist die Frage aus §22.5 (Punktetabelle von Konrads Rechner auf den
  Server) für den Betrieb mit Auswerter erledigt; `MOD_TABLE` bleibt aus.
- **`tools/dev.py`** lässt den Auswerter nach jedem Lauf des Workers laufen: Im Probierstand
  steht eine Abgabe sofort auf der Bestenliste, wie später im Netz.
- **`site/deploy-app.sh`** startet `compete-score` einmal, wenn es die Einheit gibt: Nach einer
  Lieferung sind die Seiten des Wettbewerbs mit dem neuen Code neu geschrieben.

### §24.2 Wer was sieht

- **Die Labels liest nur der Auswerter.** Web-Prozess, Worker und Moderationsseite bekommen sie
  nicht zu sehen; `tools/app_files.py` liefert sie nicht, und die Rolle legt sie so ab, dass nur
  der Benutzer des Auswerters sie lesen kann. Der Auswerter hat keinen Schlüssel und braucht
  kein Netz.
- **Er liest fremde Dateien**, und zwar in dem Prozess, der die Labels hält. Was ihn verlässt,
  sind je Abgabe zwei Kennzahlen, gültig oder nicht, und bei einer abgelehnten die Anzahl hinter
  dem Grund. Ein Test hält fest, dass der Inhalt der Labels in keiner geschriebenen Datei steht.
- **In die Website schreibt er nicht.** Die Bestenliste geht in ein eigenes Verzeichnis
  (`--board`), die Website (`--www`) liest er nur, für die veröffentlichten Bilder. Der erste
  Entwurf schrieb nach `/srv/compete/www`; dafür hätte der Auswerter Schreibrecht in den
  Verzeichnissen der Website gebraucht, und `rsync --chmod=D755` aus `site/deploy.sh` hätte es
  ihm bei jedem Ausliefern genommen. So bleibt `site/deploy.sh` die kanonische Zeile, und was
  Konrad baut und ausliefert, ist der Rückfall, solange der Auswerter nichts geschrieben hat.
- **Nichts von einer Abgabe ins Journal** (CLAUDE.md Nr. 19): Der Auswerter meldet je Wettbewerb
  eine Zeile mit zwei Zahlen oder die Art des Fehlers, nie einen Teamnamen; ein Test hält den
  Wortlaut.

### §24.3 Der Schalter `BOARD=server`

`BOARD=server` in `site/site.env` ändert, was die Seite sagt, nicht was sie tut: Der
Datenschutztext nennt den Ort der Auswertung (`texte/datenschutz-auswertung-server.html` statt
`-rechner.html`), samt dem Satz, dass vorher niemand die Abgabe ansieht und auch der Teamname
ungeprüft erscheint. Gesetzt wird er an dem Tag, an dem der Auswerter auf dem Server läuft, und
nicht vorher; er steht noch nicht in der Datei.

### §24.4 Die Reihenfolge beim Einschalten

1. Die Rolle `compete` bekommt den Auswerter (§24.5), Konrads Wort bei der Server-Sitzung.
2. **Konrad bringt die Labels selbst auf den Server**, an den Ort, den die Rolle nennt, als
   `geomforms1.csv`. Kein Skript dieses Depots fasst die Labels an, und der Seed bleibt hier.
3. `site/deploy-app.sh` (liefert 22 statt 20 Dateien, installiert polars und numpy statt
   pandas, startet am Ende den Auswerter), unmittelbar danach `BOARD=server` setzen und
   `site/deploy.sh`.
4. Ansehen: eine Abgabe, dann die Bestenliste im Netz und die Kennzahlen auf der
   Moderationsseite.

Was der Auswerter rendert, kommt aus den Dateien des Dienstes (`tools/sitelib.py`,
`geomforms1/evaluate.py`, `site/site.env` unter `/srv/compete/app`). Wer einen Text oder die
Hülle der Wettbewerbsseite ändert, liefert deshalb Dienst und Seite zusammen aus; `site/deploy.sh`
allein ändert die Wettbewerbsseite im Netz dann nicht mehr.

### §24.5 Was die Rolle `compete` dafür braucht

Vorgabe von dieser Seite, wie §19.8, §22.3 und §23.7; die Rolle gehört dem Server-Repo, und wo
sie abweicht, gilt sie. **Der Sitzung dort mitgeteilt; gebaut ist nichts, es braucht Konrads
Wort dort.**

- **Eine Einheit `compete-score`**, einmal je Lauf (`oneshot`), mit eigenem Benutzer:
  `python -m service.score --clone <Klon des Workers> --labels <Verzeichnis> --tables
  <Verzeichnis> --www /srv/compete/www --board <Verzeichnis>`, Arbeitsverzeichnis
  `/srv/compete/app` wie die anderen Dienste. Kein Netz (`PrivateNetwork=yes` oder
  `IPAddressDeny=any`), kein Schlüssel.
- **Lesen** darf sie: den Klon des Workers (Arbeitsbaum genügt, wie `compete-mod`), die Labels,
  `/srv/compete/app`, `/srv/compete/www` (nur `<slug>/data/geomforms1.npz`). **Schreiben** nur
  in die Verzeichnisse hinter `--tables` und `--board`.
- **Die Labels**: ein Verzeichnis mit `geomforms1.csv`, lesbar nur für den Benutzer des
  Auswerters, nicht für `compete-web`, `compete-worker` oder `compete-mod`. Die Datei legt Konrad
  dort ab. Ob sie in die Sicherung gehört, entscheidet Konrad (sie ist kein Personenbezug, aber
  das Geheimnis des Wettbewerbs).
- **Die Tabellen** (`--tables`): der Auswerter schreibt `<slug>.json` mit `0640`; `compete-mod`
  liest sie über die Gruppe und startet mit `--tables <dasselbe Verzeichnis>`. **Nicht in der
  Sicherung**: Die Tabelle nennt Teamname, Zeitpunkt und Größe jeder Abgabe, und der
  Datenschutztext sagt, davon komme nichts hinein.
- **Die Bestenliste** (`--board`): der Auswerter schreibt `<slug>/index.html`,
  `<slug>/<lang>/index.html` und `<slug>/leaderboard.json` mit `0644`. **Caddy nimmt genau
  diese Pfade aus diesem Verzeichnis, wenn die Datei dort liegt, sonst wie bisher aus
  `/srv/compete/www`.** Die Liste druckt `uv run python tools/build.py --board-files`; heute
  `geomforms1/index.html`, `geomforms1/en/index.html`, `geomforms1/leaderboard.json`. Header und
  CSP dieser Adressen bleiben, wie sie sind.
- **Auslöser**: nach jedem Lauf des Workers, **auch nach einem gescheiterten** (auch nach
  einem, der nur gelöscht oder nur geholt hat: Dann verschwindet die Zeile von der
  Bestenliste), und `site/deploy-app.sh` startet die Einheit über `sudo systemctl start
  compete-score`; das braucht denselben Eintrag in `sudoers` wie die Neustarts.
- **Die zwei Verzeichnisse zum Schreiben legt die Rolle an.** Fehlt eines, wertet der Auswerter
  nicht aus und sagt, welches. Was er darunter anlegt (`<slug>/`, `<slug>/<lang>/`), bekommt
  `0755` unabhängig von der UMask.
- **Pakete**: `service/requirements.txt` nennt jetzt polars (mit `polars-runtime-32`) und numpy
  statt pandas. Dass polars unter `ProcSubset=pid` lädt, hat die Server-Sitzung in ihrer VM
  geprüft (§24.10).
- **Tasks** (§24.10): Der Dienst deckelt seine Threads selbst und beantwortet nur so viele
  Anfragen zugleich, wie er Plätze hat. Höchstens 48 Tasks im Web-Prozess, 24 an der
  Moderationsseite, 16 im Auswerter, eine im Worker (dazu, was `git` startet). `TasksMax` der
  Einheiten muss darüber liegen; heute 64 und 32.
- **Zu messen**: dass ein Lauf des Auswerters keine Zeile mit einem Teamnamen im Journal lässt.

**Antwort der Server-Sitzung, 2026-11-18** (dort als B44 geführt, nicht gebaut):

- **Die CPU reicht** (ihre Messung aus `/proc/cpuinfo` des Servers, AMD EPYC-Genoa): x86-64-v3
  samt AVX-512. Ihre VM hat x86-64-v3 ohne AVX-512 und ist damit die strengere Probe. Polars
  lädt dort unter `ProcSubset=pid`; was sie dabei gefunden hat, steht in §24.10.
- **Orte, ihr Vorschlag**: Labels in `/var/lib/compete-score/labels` (`0700`, nicht gesichert),
  Tabellen in `/var/lib/compete-score/tables` (Gruppe für `compete-mod`), Bestenliste in
  `/srv/compete/board`. Im Code spricht nichts dagegen: Er nimmt jeden Pfad. Unter `/srv` liegt
  die Bestenliste in der Sicherung, und dort bleibt der Teamname einer später gelöschten Abgabe,
  bis die Sicherung sie vergisst. Das gilt für die Bestenliste unter `/srv/compete/www` schon
  heute; neu ist, dass jeder Name ohne Konrads Zutun dorthin kommt. Die Bestenliste lässt sich
  aus Klon und Labels jederzeit neu schreiben, eine Sicherung braucht sie nicht. **Entschieden**
  (Konrad bei der Server-Sitzung, nach ihrer Nachricht vom 2026-11-18): Die Bestenliste kommt
  nicht in die Sicherung (`restic_excludes`); gebaut wird das mit B44.
- **Auslöser, ihr Vorschlag war `OnSuccess=` am Worker.** Dagegen spricht zweierlei. Der Worker
  endet mit Fehler, sobald er etwas beiseitegelegt hat, und zwar bei jedem Lauf, bis jemand
  nachgesehen hat (§19.10); die übrigen Abgaben hat er dann trotzdem gepusht, und die
  Bestenliste stünde für alle still. Und nach einem Löschen, dessen letzter Schritt scheitert
  (das Hauptbuch, §23.10), ist die Abgabe aus dem Depot, stünde aber weiter auf der
  Bestenliste. Ein halber Klon schadet dem Auswerter nicht: Liegt dort etwas, das keine ganze
  Abgabe ist, schreibt er nichts und endet mit 1. Also nach jedem Lauf, gelungen oder nicht.

**Gebaut am 2026-11-18, 11:15** (Nachricht der Server-Sitzung; Konrads Wort dort):

- **Die Einheit** `compete-score`: Oneshot unter eigenem Benutzer, kein Netz, `TasksMax=32`,
  `TimeoutStartSec=2min`, `MemoryMax=512M`, dieselben zwei Deckel für die Threads wie im Dienst.
  Den Klon liest sie über die Gruppe `compete-worker`, die sie nur in ihrer Einheit hat.
- **Die Labels** gehören nach `/var/lib/compete-score/labels/geomforms1.csv`, `0640`
  `compete-score:compete-score`, das Verzeichnis `0700`. Nur der Auswerter liest sie (in ihrer
  VM gemessen: weder der Web-Prozess noch der Worker noch die Moderationsseite), und sie liegen
  in keiner Sicherung.
- **Ohne Labels läuft der Auswerter gar nicht**: `ConditionDirectoryNotEmpty` auf dem
  Verzeichnis der Labels. systemd überspringt den Lauf, nichts gilt als gescheitert, und
  `site/deploy-app.sh` endet mit 0. Der Exit 1 mit „no labels“ aus `service/score.py` kommt auf
  dem Server also nur vor, wenn dort eine andere Datei liegt.
- **Schreiben** nur nach `/var/lib/compete-score/tables` (`0750`) und `/srv/compete/board`
  (`0755`, aus der Sicherung genommen). `compete-mod` startet mit `--tables` auf dasselbe
  Verzeichnis und liest es über die Gruppe.
- **Caddy** nimmt `/geomforms1/`, `/geomforms1/en/` und `/geomforms1/leaderboard.json` aus
  `/srv/compete/board`, wenn die Datei dort liegt, sonst aus der Website. Ein weiterer
  Wettbewerb braucht in der Rolle einen Eintrag (`compete_score_wettbewerbe`).
- **Auslöser:** nach jedem Lauf des Workers; der läuft spätestens alle zehn Minuten.
- **In ihrer VM durchgespielt** mit `901c3bb` und Platzhalter-Labels: ohne Labels übersprungen;
  mit Labels 25 Abgaben ausgewertet, vier Dateien geschrieben, 88 MB in der Spitze, keine
  Zeile mit einem Teamnamen im Journal; die Bestenliste des Auswerters mit denselben Kopfzeilen
  wie die der Website; die Moderationsseite mit Kennzahlen. Auf der Maschine steht der erste
  echte Lauf aus.

**Der Schalter `BOARD=server` steht seit dem 2026-11-18, 11:27** (Konrads Wort, Probelauf
davor): bauen, `site/deploy.sh`, eine Datei geändert, die Datenschutzseite; alle 21 Dateien
bytegleich zurückgelesen. Die Labels lagen da noch nicht dort. Die Reihenfolge ist Absicht:
Zuerst sagt der Text, dass der Server auswertet, dann tut er es; umgekehrt hätte die Seite noch
Konrads Rechner genannt, während der Server schon auswertet. Die Kopie von `site/site.env` beim
Dienst auf dem Server trägt die Zeile erst nach dem nächsten `site/deploy-app.sh`; gelesen wird
der Schalter nur beim Bau der Datenschutzseite, der Auswerter schreibt dieselben Bytes mit und
ohne.

### §24.6 polars statt pandas

`evaluate.py` liest CSV jetzt mit polars (dieselbe Hauptversion, die das EiPy-Skript lehrt) und
zählt Accuracy und Macro-F1 selbst; scikit-learn ist nur noch das Orakel der Tests. Damit
braucht der Dienst auf dem Server polars und numpy, und die Regel „scikit-learn erst beim
Bewerten laden“ ist gegenstandslos: Ein Test verbietet dem Evaluator den Import ganz.

Polars liest eine kaputte Datei anders als pandas, und der Paritätstest gegen den Validator
(`tests/test_parity.py`) hält weiter beide an denselben Fällen: Leerzeilen sind Zeilen ohne
Inhalt und werden übergangen, zu viele Felder in einer Zeile sind ein Lesefehler, zwei Spalten
gleichen Namens werden abgelehnt. Die Angabe hinter `err.parse` ist jetzt der Name einer
polars-Ausnahme.

**Gemessen, nicht bewiesen:** 40 000 zufällig verstümmelte CSV-Dateien gegen
`check_submission()`, jede endete als gewöhnliche Antwort, keine als Absturz. Polars ist
nativer Code; bricht er doch einmal mit einer eigenen Meldung ab, schreibt er sie selbst auf den
Fehlerkanal, und in ihr kann ein Stück der Datei stehen. Das betrifft seit diesem Stand auch den
Web-Prozess, der dieselbe Prüfung fährt.

### §24.7 Stil nach dem EiPy-Skript

Übernommen aus `part-tools/code-quality` und `part-appdev/skill-python-tdd`:

- **`pyproject.toml`** trägt den Block des Skripts für ruff (`ignore = ["E501"]`,
  `tests/*` ohne `B011`, `quote-style = "double"`) und mypy (`python_version = "3.13"`,
  `ignore_missing_imports`, `warn_redundant_casts`, `warn_unused_ignores`, nicht `strict`).
- **mypy läuft in CI und im Hook**, zwischen Lint und Tests. Der Stand war 118 Meldungen in 15
  Dateien; alle sind behoben, keine ist unterdrückt außer drei mit Grund in derselben Zeile
  (eine Basisklasse, die der Aufrufer wählt, zweimal; ein Socket-Pfad, wo typeshed Host und
  Port erwartet). Die meisten waren von einer Art: ein Feld, das auch `None` sein darf, wird
  nach einem Filter benutzt. Dafür gibt es jetzt je einen Zugriff, der den Fall prüft
  (`Entry.submission`, `Result.scores`).
- **`COMPETITION` hat erklärte Schlüssel** (`Competition` in `tools/sitelib.py`, ein
  `TypedDict`). Das Skript rät zur Dataclass statt zum Wörterbuch mit vereinbarten Schlüsseln;
  das hieße 45 Stellen in ausgeliefertem Code ändern. Das `TypedDict` gibt dem Prüfer dasselbe
  Wissen, ohne dass sich eine Zeile anders verhält. Festlegung der Sitzung.
- **Neuer Code** (`service/score.py`, `service/scoring.py`, `tests/test_score.py`) ist
  durchgehend annotiert, jede öffentliche Funktion sagt, was sie tut, verlangt und zurückgibt,
  und die Tests heißen nach dem Verhalten.

**Nicht übernommen, offen (`TODO.md`):** die Zeilenlänge 80 (das Depot ist mit 120 geschrieben;
umstellen formatiert jede Datei neu und ist nach dem Skript ein eigener Commit, und
`geomforms1/generator.py` ist eingefroren und müsste ausgenommen werden), und die 367 Funktionen
ohne Annotationen, davon 316 in den Tests, deren Rümpfe mypy deshalb nicht prüft.

**Nachtrag 2026-11-18, auf Konrads „mach das mal schnell“ (§29):**

- **Jede Funktion trägt Annotationen** (738 Parameter und 309 Rückgaben nachgetragen), und mypy
  verlangt sie jetzt (`disallow_untyped_defs`), außer im eingefrorenen Generator. Die Fixtures
  mit einer Bedeutung im ganzen Depot haben ihren Typ (`tmp_path: Path`, `labels: dict[int,
  int]`, `staging_site: Site`, `store: Store` und so weiter); **rund 200 seltene Parameter
  tragen `Any`**, weil ihr Typ je Test ein anderer ist und einzeln nachzusehen wäre. Das ist
  ehrlich annotiert, aber nicht genau.
- Mit den Annotationen sah mypy zum ersten Mal in die Rümpfe der Tests: 34 Stellen, alle
  behoben, keine unterdrückt. Die meisten waren `None`, das nicht geprüft wurde.
- **`COMPETITION` ist eine Dataclass** (`Competition` in `tools/sitelib.py`, eingefroren): 77
  Stellen lesen jetzt ein Feld statt eines Schlüssels.
- **Die Zeilenlänge ist 80**, als eigener Commit ohne inhaltliche Änderung (`e32a802`);
  der eingefrorene Generator ist vom Formatieren ausgenommen.

### §24.8 Was damit schlechter wird

- **Label-Probing wird schneller** (§14 Punkt 8, §16.2). Bisher kam eine Kennzahl erst, wenn
  Konrad auswertete und auslieferte; jetzt steht sie Sekunden nach der Abgabe im Netz. Der
  geteilte Testsatz ist nicht gebaut.
- **Teamnamen erscheinen ungeprüft.** Bisher sah Konrad jeden Namen, bevor er öffentlich wurde.
  Die Nutzungsbedingungen verbieten Personenbezug im Namen; entfernen kann ihn der Mülleimer.
- **Eine Abgabe, an der der Auswerter scheitert, hält die Bestenliste für alle an**, bis sie
  entfernt ist: Er schreibt nichts, wenn ein Lauf mit einer Ausnahme endet, und meldet deren
  Art. Lieber eine stehengebliebene Bestenliste als eine, in der eine Zeile fehlt.
- **Die Labels liegen auf einem Server im Netz**, neben einem Dienst, der fremde Dateien
  annimmt. Dagegen stehen der eigene Benutzer, kein Netz und die Leserechte der Rolle.

### §24.9 Wie es geprüft ist

`tests/test_score.py`, 14 Tests gegen den ganzen Weg im Temp-Verzeichnis (Formular, Worker,
Auswerter): Tabelle und Bestenliste nach einer Abgabe; die beste Abgabe eines Teams; ein zweiter
Lauf ändert nichts; dieselben Bytes wie der Bau; eine gelöschte Abgabe verschwindet; kein Label
in einer geschriebenen Datei; die Rechte von Dateien und Verzeichnissen unabhängig von der
UMask; ein Klon mit einem Link wird nicht ausgewertet; ohne Labels, mit Labels eines anderen
Testsatzes und ohne eines der zwei Verzeichnisse wird nichts geschrieben; das Kommando meldet
Art und Zahl und keinen Teamnamen; der Lauf aus den
ausgelieferten Dateien mit gesperrtem scikit-learn und pandas, der die Website unberührt lässt.

Nicht geprüft: nichts davon auf dem Server. Die Einheit, die Rechte, Caddys Vorrang für das
Verzeichnis der Bestenliste.

### §24.10 Was die VM der Server-Sitzung gefunden hat: Threads je CPU und das Limit an Tasks

**Server-Sitzung, 2026-11-18**, beim Proben von `7fec451` in ihrer VM (8 CPUs), bevor irgendetwas
davon ausgeliefert war. Polars lädt dort unter `ProcSubset=pid` ohne `/proc/cpuinfo`, eine
gültige Abgabe ging bis zum Push, zwei kaputte CSV bekamen 422. Aber `compete-mod` startete in
einer Schleife neu: Panik in `polars-async/src/executor/mod.rs:435` (`unwrap` auf `WouldBlock`),
weil die Einheit höchstens 32 Tasks haben darf. Der Fehler lag in diesem Depot.

**Hier nachgemessen**, auf 16 CPUs, weniger über die Affinität, das Limit mit
`systemd-run --user --scope -p TasksMax=N`; polars 2.1.0 und numpy 2:

- **Beide Bibliotheken legen Threads nach der Zahl der CPUs an.** Ein Prozess, der gestartet ist
  und eine Datei geprüft hat, hatte 12 Tasks auf einer CPU, 15 auf 2, 23 auf 4, 39 auf 8 und 71
  auf 16. numpys OpenBLAS: einer je weiterer CPU, beim Import. Polars: drei beim Import, beim
  ersten Lesen etwa drei je CPU und vier dazu. `POLARS_MAX_THREADS` deckelt nur polars; mit `=2`
  blieben auf 16 CPUs 29.
- **Mit beiden Deckeln sind es 11, gleich auf welcher Maschine.** Eine Abgabe mit 4 000 Zeilen
  prüft ein Thread so schnell wie sechzehn (1,9 ms).
- **Reicht das Limit nicht für den Start, endet er nicht sauber.** Der Web-Prozess von `7fec451`
  starb auf 16 CPUs unter `TasksMax=64` mit derselben Panik wie in der VM; knapp unter dem
  Bedarf (10 von 11) blieb der Start hängen, statt zu enden.
- **Nach dem Start übersteht polars ein volles Limit nur, solange es seine Threads noch hat.**
  Nach etwa zehn Sekunden Ruhe gibt es zwei ab (11 → 9). Liest dann jemand bei vollem Limit,
  wartet der Aufruf auf einen Thread, den er nicht bekommt, und er wartet weiter, wenn längst
  wieder Platz ist: bis der nächste Aufrufer liest.
- **Wer gleichzeitig liest, bekommt je einen Thread dazu**: 32 Aufrufer, bis zu 31 weitere
  Threads, die nach der Ruhe wieder gehen.
- **Der echte Web-Prozess von `7fec451`**, 4 CPUs wie der Server, `TasksMax=64`, nach 25 s Ruhe:
  Fünf Abgaben, deren letzte Bytes ankamen, während 59 weitere Uploads offen waren (64 Tasks),
  bekamen 75 s lang keine Antwort, auch nicht, als die Uploads längst beendet waren, und 32
  Verbindungen wurden fallen gelassen (`RuntimeError in a request`). Beantwortet wurden die fünf,
  als eine weitere Abgabe kam. Nicht nachgestellt, aber aus dem Gemessenen zu folgern: Hängen
  alle offenen Anfragen so, kommt keine weitere mehr durch, und es hilft nur ein Neustart.

**Geändert, damit der Prozess das Limit von selbst nie erreicht:**

- **Deckel im Dienst** (`service/__init__.py`): `POLARS_MAX_THREADS=1` und
  `OPENBLAS_NUM_THREADS=1`, gesetzt, bevor ein Modul des Dienstes die Bibliotheken lädt, und nur,
  wo die Einheit nichts gesetzt hat. Der Worker lädt keine der beiden und hat eine Task.
- **Ein Leser zur selben Zeit** (`READING` in `evaluate.py`, um `pl.read_csv`): unter 16
  gleichzeitigen Aufrufern 0 bis 3 Threads mehr statt 5 bis 19.
- **Der Server beantwortet nur so viele Anfragen zugleich, wie er Plätze hat** (`QuietServer` in
  `service/web.py`): 32 im Web-Prozess, 8 an der Moderationsseite. Wer dann kommt, wartet in der
  Schlange des Sockets und wird nicht abgewiesen. Die Schlange fasst 64 statt der 5 der
  Bibliothek: An einer Socket-Datei ist eine volle Schlange sofort ein Fehler, und Caddy macht
  daraus 502. Das war der zweite Fund der Server-Sitzung, mit zwölf gleichzeitigen Aufrufen der
  Moderationsseite direkt nach einem Neustart.

**Die Rechnung, gegen die die Rolle ihr Limit hält:** höchstens 16 eigene Tasks (gemessen 10 bis
14; `OWN_TASKS` in `tests/test_deploy.py`) und eine je Platz. Web-Prozess 48 von 64,
Moderationsseite 24 von 32, Auswerter 16. Setzt die Einheit `POLARS_MAX_THREADS=2`, sind es drei
mehr. Das hat die Server-Sitzung am 2026-11-18, 08:36 in `compete-web`, `compete-mod` und
`compete-worker` getan (ihre Nachricht); es behebt den Start, nicht das Hängen bei vollem Limit.

**Derselbe Versuch mit der Korrektur**, auf 4 und auf 16 CPUs: 90 offene Uploads und fünf
Abgaben, höchstens 43 Tasks, die fünf nach 0,1 s beantwortet, keine Verbindung fallen gelassen.

**Was damit schlechter wird:** 32 Verbindungen, die langsam senden, belegen alle Plätze des
Formulars, und auch `/api/health` wartet dann. Vorher brauchte es dafür etwa 40 (bis zum Limit),
und danach hing der Prozess. Eine Verbindung, die 30 s nichts schickt, wird beendet; eine, die
tröpfelt, nicht. Eine Frist für die ganze Anfrage ist nicht gebaut (`TODO.md`).

**Sieben Tests dazu**, vier davon aus den ausgelieferten Dateien: Die Zahl der Tasks hängt nicht
an den CPUs; was die Einheit setzt, gilt; eine Menge gleichzeitiger Aufrufer bringt höchstens
vier Threads mehr; der Worker lädt keine der Bibliotheken; ein volles Haus lässt den Nächsten
warten und beantwortet ihn dann; ein Thread, der nicht starten kann, gibt seinen Platz zurück;
zwanzig warten an der Socket-Datei. Die drei am Server scheitern ohne den Teil, den sie halten
(probiert), der zu den Deckeln ebenso.

**Nicht geprüft:** nichts davon auf dem Server oder in der VM der Server-Sitzung, auch nicht
`compete-mod` mit der Korrektur unter seiner Einheit. Die Zahlen gelten für polars 2.1.0 und
numpy 2 unter Linux; eine neue Fassung kann sie ändern, und dann melden sich die Tests.

**Die Lehre** steht im Playbook: Eine Bibliothek mit nativem Code bringt ihre eigenen Threads
mit, nach der Zahl der CPUs, und ein Limit an Tasks, das auf der einen Maschine reicht, tötet
denselben Dienst auf der nächsten. Gemessen wird es unter dem Limit, nicht im Test daneben.

### §24.11 Der erste echte Lauf (2026-11-18, 11:50)

Die Reihenfolge des Tages: der Dienst mit dem Auswerter um 10:12 (§25.8), die Einheit
`compete-score` um 11:15 (§24.5), der Schalter `BOARD=server` um 11:27, die Labels gegen 11:49,
von Konrad selbst mit `scp` und `sudo install` an ihren Platz gebracht. Dazwischen ist um
10:44 über das Formular im Netz eine Abgabe des Teams „Beispiel“ eingegangen, Byte für Byte die
öffentliche Beispielabgabe im neuen Format, und die frühere Abgabe „Sample“ (altes Format) ist
aus der Geschichte des Zweigs `submissions` gelöscht; dort steht nur noch die eine. Wer beides
getan hat und wann gelöscht wurde, habe ich nicht gesehen; es kann nur Konrad gewesen sein.

**Der Lauf** (Messung der Server-Sitzung, als `admin`): Der Worker lief um 11:50:21 nach der
Uhr, `compete-score` startete danach und endete um 11:50:24 mit Erfolg, 80 MB in der Spitze.
Geschrieben sind `geomforms1/index.html`, `geomforms1/en/index.html` und
`geomforms1/leaderboard.json` unter `/srv/compete/board`, `0644`, und Caddy liefert sie seitdem
von dort, mit denselben Kopfzeilen wie zuvor.

**Von hier nachgeprüft:**

- Die Bestenliste im Netz nennt „Beispiel“ mit 0,5000 und 0,3333. Das ist der Wert der
  Beispielabgabe (alle Klasse 0) gegen ausgeglichene Labels, und die Datei im Depot ist Byte
  für Byte die öffentliche Beispielabgabe.
- **Bau und Auswerter schreiben dieselben Bytes, auch über zwei Maschinen:** Die drei Dateien im
  Netz sind bytegleich mit dem Bau von hier aus der lokal ausgewerteten Tabelle. Damit sind
  auch die Labels dort dieselben wie hier.
- Der ganze Weg lief damit einmal auf dem Server: Formular, Dienst, Worker, Push, Auswerter,
  Bestenliste.

**Das Journal** hat Konrad als root gelesen (Nachricht der Server-Sitzung): Vom Auswerter steht
dort genau eine Zeile, „service.score: geomforms1: 1 submission(s) scored, 4 file(s) changed“,
ohne Teamnamen. **Nicht gesehen:** die Kennzahlen auf der Moderationsseite im Netz (nur mit
Konrads Anmeldung).

**Ein Fehler der Sitzung dabei, und was er zeigt.** Um nachzusehen, was im Depot liegt, habe
ich in Konrads Klon `git fetch` aufgerufen. `history.follow()` hält einen Klon für „ohne
Eigenes“, wenn `HEAD` dort steht, wo der Zweig der Gegenseite **vor seinem eigenen Holen** stand;
nach meinem Holen stand er woanders, die gelöschte Abgabe „Sample“ galt als eigener Commit, und
`tools/moderate.py` wertete nicht mehr aus. Behoben: den Zeiger mit `git update-ref` auf den
Stand davor gesetzt und das Werkzeug laufen lassen; es folgte, warf den gelöschten Commit weg
und schrieb die Tabelle neu. Die Regel steht in `CLAUDE.md` (Nr. 24), die Schwäche in `TODO.md`.

**Was bleibt:** Die Bestenliste in der Website (`/srv/compete/www`) ist nur noch der Rückfall,
trägt aber, was der letzte Bau wusste, und liegt in der Sicherung. Nach einem Löschen bleibt
dort ein Name, bis wieder gebaut und ausgeliefert ist (`TODO.md`). Für „Sample“ ist das am
2026-11-18 um 12:14 geschehen, auf Konrads Wort: drei Dateien ersetzt, ein Probelauf danach
zeigte keinen Unterschied mehr zwischen Bau und Server.

## §25 Der Vertrag einer Abgabedatei: `index,class`, nur Zahlen (2026-11-18)

**Konrad, 2026-11-18:** „Remove the possibility to submit data with string content ("triangle").
Force binary, i.e. file format is each line "index,class" with index a nonnegative integer and
class either 0 or 1. Also force utf-8 and column headers "index, class". Also force correct
number of lines in the submission (depends on Challenge). For future challenges, class may also
be a nonnegative integer between 0 and k-1 in a k-class situation, or th field may be called
target and is an arbitrary float32 for regression tasks. We want to be very clear about these
contracts throughout.“

Das löst ab, was §1, §3, §13 und §16 über `id,label` mit `triangle`/`square` oder `0`/`1` sagen.

### §25.1 Der Vertrag

Eine Textdatei in UTF-8 mit genau `rows + 1` Zeilen:

```
index,class
0,1
1,0
…
```

- Die erste Zeile ist genau `index,class`.
- Jede weitere Zeile ist ein Index, ein Komma und die Vorhersage, sonst nichts.
- `index` ist eine ganze Zahl von 0 bis `rows − 1`, jede genau einmal. Die Zeile `i` von
  `x_test` ist der Index `i`.
- `class` ist eine ganze Zahl von 0 bis k − 1; bei geomforms1 also 0 (Dreieck) oder 1 (Quadrat).
- Für eine Regression heißt die Spalte `target` und trägt eine Dezimalzahl.

Ein Wettbewerb erklärt seinen Vertrag als `COMPETITION["contract"]` in seiner `evaluate.py`
(`Contract.classification(rows=4000, classes=2)`), und alles andere liest ihn von dort: die
Seiten (`sitelib.format_section()` setzt jede Zahl und jeden Namen ein), der Dienst und der
Auswerter (`check_submission()`), `tools/make_data.py` und die Prüfseite, der der Bau den
Vertrag als `data-*` mitgibt.

### §25.2 Was die Sitzung dazu festgelegt hat

Konrads Text lässt offen, was an den Rändern gilt. Gewählt ist überall die strenge Lesart, und
jede steht so auf der Seite. **Jede dieser Festlegungen kann Konrad kippen:**

- **Die Kopfzeile ist `index,class` ohne Leerzeichen.** Sein Text schreibt „index, class“; als
  Zeile einer CSV-Datei ist das ohne Leerzeichen gemeint gelesen.
- **Keine Byte-Order-Mark.** UTF-8 mit BOM ist auch UTF-8, aber die Kopfzeile wäre dann nicht
  mehr „genau“ `index,class`. Excel („CSV UTF-8“) und die alte PowerShell schreiben eine; wer so
  speichert, bekommt die Meldung mit dem Hinweis.
- **Zeilenenden LF oder CRLF**, auch gemischt, und die letzte Zeile darf ohne enden. pandas
  schreibt unter Windows CRLF; das abzulehnen träfe Leute, die nichts falsch gemacht haben.
- **Die Reihenfolge der Zeilen ist frei.** Jeder Index genau einmal genügt.
- **Eine ganze Zahl hat eine Schreibweise:** nur Ziffern, kein Vorzeichen, keine führende Null,
  kein Dezimalpunkt. `07`, `+7` und `7.0` sind keine.
- **Keine Leerzeichen, keine Anführungszeichen, keine weitere Spalte, keine Leerzeile**, auch
  nicht am Ende der Datei.
- **`target` ist eine endliche Dezimalzahl**, die als float32 endlich bleibt: `-1.5`, `3`,
  `2.5e-3`. `NaN`, `inf` und `1e39` sind keine Vorhersage. Konrad schrieb „arbitrary float32“;
  mit `NaN` ließe sich nicht werten.
- **Die verborgenen Labels sind eine Datei unter demselben Vertrag**, die Abgabe, die überall
  recht hat. Ein Leser, ein Format, auch für spätere Wettbewerbe.
- **Nichts wird berichtigt**, auch nicht beim Schreiben: `Contract.write()` rundet 0.5 nicht zur
  Klasse 0, es lehnt ab. (Der erste Entwurf rundete; ein Test fand es.)

Gebaut sind alle drei Arten des Vertrags, in beiden Prüfern. **Gewertet wird nur die
Klassifikation**: Für eine Regression fehlen Metrik und Richtung der Rangfolge, und die kommen
mit dem ersten Wettbewerb dieser Art.

### §25.3 Zwei Prüfer, eine Antwort

Die alte Prüfung las die Datei mit polars als CSV und räumte dann auf (Leerzeichen, Groß- und
Kleinschreibung, Aliase, Spaltenreihenfolge); der Validator im Browser hatte seinen eigenen
CSV-Leser, und der Paritätstest hielt nur das Urteil gleich, mit einer benannten Ausnahme.

Der Vertrag ist jetzt eine Regel je Zeile, und beide Seiten prüfen genau so: Bytes als UTF-8
lesen, an `\n` teilen, ein `\r` am Ende abnehmen, je Zeile am Komma teilen und zwei Muster
anlegen (`0|[1-9][0-9]*` für ganze Zahlen). `tools/contract.py` und `tools/validate.js` nennen
dieselben Probleme unter denselben Schlüsseln, mit Anzahl und erster Zeile:
`err.empty`, `err.bom`, `err.encoding`, `err.header`, `err.rows`, `err.line`, `err.class`
(oder `err.target`), `err.index`, `err.duplicate`, `err.missing`. Der Validator fügt englische
Sätze und Hinweise an („Written as a float … `astype(int)`“).

**polars liest erst danach** (`Contract.table()`): eine Datei, die bestanden hat, mit festem
Schema. Der native Leser bekommt damit nie Bytes, die jemand Fremdes gewählt hat, nur Ziffern,
Kommas und Zeilenenden. Web-Prozess und Moderationsseite prüfen nur und lesen gar nicht; gelesen
wird beim Auswerten.

Die Prüfseite liest die Bytes der Datei statt `File.text()`: Das ersetzt, was kein UTF-8 ist,
statt es zu sagen. Die Beispielabgabe holt sie nicht mehr, und der Dienst bekommt sie nicht mehr
mit: Welche Indizes es gibt, sagt der Vertrag.

### §25.4 Die verborgenen Labels

Die eingebaute `ground_truth.csv` war in der alten Form (`id,label` mit Wörtern), und der neue
Leser nimmt eine solche nicht: Der Bau bricht ab und nennt den Weg. Überschrieben hat die
Sitzung sie nicht (Nr. 1, Nr. 21).

- **`tools/make_data.py --redraw DIR`** zieht den eingebauten Satz aus seinem eigenen Rezept noch
  einmal (Manifest und verborgener Seed, nie von der Kommandozeile) und lehnt ab, wenn die Bilder
  nicht Byte für Byte die eingebauten sind.
- **Ausgeführt nach `.dev/redrawn`** (gitignored) und nachgemessen: Bilddatei bytegleich,
  Manifest bytegleich, Seed gleich, und alle 4 000 Labels gleich, die alten Wörter gegen die
  neuen Zahlen gehalten. `--verify` bestätigt den Satz.
- **Eingesetzt am 2026-11-18, 10:01, auf Konrads Wort** (`--install .dev/redrawn`). Die alten
  verborgenen Dateien liegen unter `data/retired/20261118T090126Z/`, mit denselben Hashes wie
  vorher, und die eingesetzten Labels sind danach noch einmal gegen sie gehalten: alle 4 000
  gleich.

Die öffentliche `sample_submission.csv` ist schon die neue (alle Klasse 0), bytegleich mit der
aus dem neuen Zug. Sie wertet sich zu 0,5000 und 0,3333, wie die alte mit „triangle“.

### §25.5 Was damit ungültig wird

- **Jede frühere Abgabe.** Im Depot liegt eine, die des Testteams „Sample“; beim nächsten
  Auswerten steht sie unter den abgelehnten.
- **Jede Punktetabelle.** Eine Zeile, die gültig war, als Klassen Wörter sein durften, ist es
  nicht mehr. Die Tabelle nennt deshalb den Vertrag, unter dem sie entstand (`"contract"`), und
  `load_scores()` liest keine andere: „Score again“. Das traf die lokale
  `geomforms1/data/scores.json`; sie ist nach dem Einsetzen neu geschrieben, mit „Sample“ als
  abgelehnt.
- **Was im Netz steht.** Bis Dienst und Seite zusammen ausgeliefert sind, beschreibt die Seite
  das alte Format, und der Dienst nimmt es an.

### §25.6 Wie es geprüft ist

- **`tests/test_contract.py`**: der Vertrag als Objekt, Schreiben und Zurücklesen, dass polars
  keine Datei sieht, die nicht bestanden hat, dass beide Leser dieselben Werte liefern, dass die
  Zeile mit `write_csv` von der Seite eine gültige Datei schreibt (Liste, NumPy-Ganzzahlen) und
  mit Gleitkomma- oder Wahrheitswerten eine abgelehnte, und dass jedes Problem in jeder Sprache
  einen Satz hat.
- **`tests/test_parity.py`**: 108 Fälle unter drei Verträgen (binär, fünf Klassen, Regression),
  je mit dem erwarteten Urteil; beide Prüfer müssen dieselben Probleme mit denselben Zahlen
  nennen. Dazu tausend zufällig verdorbene Dateien mit derselben Forderung. Darunter, was zwei
  Sprachen gern verschieden sehen: Ziffern anderer Schriften, `\x0b` und U+2028 als falsche
  Zeilenumbrüche, überlange UTF-8-Folgen, Zahlen jenseits von 2^53, die Rundungskante von
  float32.
- **Im Browser** (Chromium, Dateien per Skript ins Feld gelegt): gültig, CRLF, altes Format,
  Klassenwörter, BOM, kein UTF-8, zu kurz, Gleitkomma. Keine Anfrage außer den eigenen Skripten.
- **Über das Formular** eines Probierstands mit `curl`: die Beispielabgabe und eine zweite
  angenommen, ausgewertet und auf der Bestenliste; das alte Format mit 422 abgelehnt.
- **Der Bau mit den eingesetzten Labels:** 21 Dateien, „Sample“ unter den abgelehnten.
- 502 Tests, ruff und mypy sauber.

**Nicht geprüft:** nichts davon auf dem Server. Die Prüfseite über den echten Dateidialog und
in Firefox oder Safari (`TextDecoder` mit `fatal`).

### §25.7 Nebenbei: der Web-Prozess liest nicht mehr mit polars

Seit die Form einer Datei ohne polars geprüft wird, hat `python -m service.web` vier Tasks, nach
dem Start wie nach Abgaben, auf 4 wie auf 16 CPUs (§24.10: vorher 11 mit den Deckeln). Die
Deckel, das Schloss (jetzt `READING` in `tools/contract.py`) und die Plätze des Servers bleiben:
Der Auswerter liest, und was heute nicht liest, kann es morgen wieder tun.

### §25.8 Ausgeliefert, und was die VM der Server-Sitzung dazu gemessen hat

**Ausgeliefert am 2026-11-18 auf Konrads Wort („Jetzt ausliefern“), der Stand `901c3bb`,** je
mit Probelauf davor: `site/deploy-app.sh` um 10:12 (22 Dateien; `service/score.py`,
`service/scoring.py` und `tools/contract.py` neu, die Beispielabgabe aus dem Dienst heraus;
polars und numpy statt pandas installiert; `compete-web` und `compete-mod` nach dem Neustart
aktiv und ohne automatischen Neustart), `site/deploy.sh` um 10:13 (21 Dateien). `compete-score`
gibt es auf dem Server nicht; ausgewertet wird dort weiter nicht.

Im Netz nachgeprüft:

- Alle 21 Dateien zurückgelesen, bytegleich mit `dist/`.
- Der Dienst lehnt eine Datei im alten Format mit 422 ab, mit dem neuen Satz („die erste Zeile
  ist nicht genau index,class“). Eine gültige Abgabe habe ich dort nicht geschickt.
- Die Prüfseite im Netz, in Chromium unter den Kopfzeilen der Rolle: gültig, altes Format,
  Klassenwörter, kein UTF-8; keine Meldung in der Konsole.
- Die Bestenliste zeigt die eine Abgabe im Depot („Sample“, altes Format) unter den abgelehnten.

**Die Server-Sitzung hat `901c3bb` vorher in ihrer VM geprobt** (8 CPUs, Einheiten wie auf der
Maschine; ihre Nachricht) und am Code nichts gefunden:

- `compete-web` und `compete-mod` haben nach dem Start je 4 Tasks; mit `7fec451` waren es 38
  und ein Absturz.
- Altes Format 422; eine gültige Abgabe 200, Worker mit Erfolg, Push im Depot der VM.
- `compete-mod` unter `TasksMax=32`, zwölf gleichzeitige Aufrufe, kalt und warm: 72 von 72 mit
  200, kein Neustart.
- 40 tröpfelnde Uploads und fünf echte Abgaben: Der Web-Prozess hielt 36 Tasks, blieb stehen
  und ließ nichts fallen, aber keine der fünf kam in 60 s an: Die Plätze waren belegt. Mit
  `request_buffers 600KB` in Caddy (dort von Hand gesetzt und zurückgenommen) kamen alle in
  0,04 bis 0,14 s an. Das ist die Antwort auf „was damit schlechter wird“ aus §24.10; gebaut
  wird es in der Rolle, mit Konrads Wort dort.

**Nachtrag, 2026-11-18, 10:48 (Nachricht der Server-Sitzung):** Caddy puffert die Abgaben jetzt
(`request_buffers 600KB` vor dem Dienst, knapp über `BODY_MAX` aus `tools/rules.py`; Konrads
Wort dort). Die Einheiten von `compete-web` und `compete-mod` setzen dieselben zwei Deckel wie
der Dienst selbst. Ihre Messung auf der Maschine: Fünf halbe Uploads öffneten keine Verbindung
zum Dienst, `compete-web` und `compete-mod` haben je 4 Tasks, kein Neustart. In der VM
erreichten 40 tröpfelnde Uploads den Web-Prozess nie, und fünf echte Abgaben kamen in 0,06 bis
0,14 s an. Wer einen Deckel in `tools/rules.py` ändert, sagt ihr die neue Größe.

**Der Auswerter unter einem Limit**, hier gemessen für ihre Frage nach `TasksMax` seiner
Einheit: Ein Lauf hat 10 Tasks, auf 4 wie auf 16 CPUs, und endet unter `TasksMax` 10 bis 32 mit
Erfolg. Unter 8 endet er nicht von selbst. Vorgesehen sind dort 32.

## §26 Variante B: die Vorhersagen entstehen im Browser, aus dem Code (2026-11-18)

**Konrad, 2026-11-18:** „ich möchte dann jetzt als integration test eine submission vorbereiten,
wo programmatisch ein zufallssample (gleichverteilt) der label gezogen wird (so groß, wie genau
für die submission) und das dann eingereicht, mit wechselndem seed. da müsste man erwarten,
etwas besser als 50% richtig zu raten manchmal. wir testen daran den codepfad mit pyodide, wo
das csv im browser aus dem python-quelltext entsteht.“

Den Codepfad gab es nicht: Variante B stand in §10 und §15.2 und unter „nicht gebaut“ (§19.4).
Die Sitzung hat das Programm geschrieben und den Pfad gebaut, **lokal und hinter einem
Schalter, der aus ist**. Ausgeliefert ist nichts, und an der Seite im Netz ändert sich kein
Byte, solange `PYODIDE` in `site/site.env` nicht `1` ist.

### §26.1 Das Programm

`geomforms1/examples/guess.py` liest `geomforms1.npz`, zieht für jedes Testbild eine der zwei
Klassen und schreibt `submission.csv`. Es lernt nichts. Bei 4 000 Testbildern hat die
Trefferquote eines Zugs die Standardabweichung 0,0079: Sie liegt in 997 von 1 000 Fällen
zwischen 0,476 und 0,524 und in fast jedem zweiten über 0,5.

- **Der Seed steht im Quelltext** (`SEED = 1`), und „wechselnd“ heißt: die eine Zeile ändern.
  Zur Wahl stand, ihn bei jedem Lauf frisch zu ziehen. Dann könnte niemand die Datei aus dem
  eingereichten Code noch einmal erzeugen, und genau das ist der Wert einer Abgabe mit Code
  (Gewinnerprüfung, §9).
- **Gezogen wird mit Pythons eigenem Generator** (`random.Random`), nicht mit dem von NumPy:
  Sein Strom ist in jedem Python derselbe, NumPy sagt das für seinen über Fassungen hinweg nicht
  zu. Deshalb schreiben CPython 3.13 hier und Pyodide (Python 3.12.1) im Browser für denselben
  Seed dieselbe Datei, Byte für Byte. NumPy liest nur die Größe des Testsatzes.
- **Eine Falle für Tests:** `tests/conftest.py` zieht seine eigenen Labels mit
  `random.Random(7)`. Das Programm mit `SEED = 7` zieht dieselben Zahlen und träfe dort jedes
  Label. Die Tests lassen die 7 aus, und einer hält fest, warum.

### §26.2 Was gebaut ist

- **`web/runner.js`** führt ein Programm in Pyodide aus und gibt zurück, was es geschrieben hat.
  Ein Kern mit zwei Schalen, wie beim Validator: im Browser ein Web Worker, unter Node die
  Kommandozeile der Tests. Code und Bilder kommen in ein Verzeichnis, die Einstiegsdatei läuft
  dort als Programm (`runpy`), gelesen werden die Dateien, nach denen gefragt ist. Ein
  Traceback nennt nur die Dateien des Programms, nicht die von `runpy` und Pyodide.
- **`web/run.js`** ist der Knopf auf der Abgabeseite: nimmt die im Formular gewählten
  Code-Dateien, startet den Worker und legt `submission.csv` in das Feld der Vorhersagen, als
  wäre die Datei gewählt worden. Geprüft wird sie danach von `web/check.js` mit demselben Kern
  wie jede andere, abgeschickt mit dem Knopf des Formulars.
- **`tools/pyodide_files.py`** nennt die Distribution beim Namen: Pyodide 0.26.4, fünf Dateien
  des Kerns mit ihrem SHA-256, dazu das Rad von numpy 1.26.4, dessen Hash die Lock-Datei nennt
  (die selbst eine der fünf ist). Sechs Dateien, 25,7 MB, in `vendor/pyodide/` (gitignored).
  Das Werkzeug holt nichts aus dem Netz; `--install DIR` kopiert aus einem Verzeichnis, in dem
  jede Datei stimmt. Hier kamen sie aus `futurecoder/frontend/node_modules/pyodide` (npm-Paket
  `pyodide` 0.26.4, dessen Integrität das dortige `package-lock.json` hält).
- **Der Schalter `PYODIDE=1`** in `site/site.env` (`Site.pyodide`). An, baut `tools/build.py`
  den Block in die Abgabeseiten, liefert `assets/run.js`, `assets/runner.js` und die sechs
  Dateien unter `/pyodide/` beim Namen aus und bricht ab, wenn eine davon etwas anderes ist.
- **Der Probierstand** (`tools/dev.py serve`) schaltet ihn ein, wo die Dateien liegen.
- **`RUN_SECONDS_MAX = 300`** in `tools/rules.py`.
- Am Dienst ändert sich nichts. Er bekommt Code, CSV und `UMGEBUNG.md` wie bisher und kann
  eine Abgabe der Variante B von einer anderen nicht unterscheiden.

### §26.3 Was die Sitzung dazu festgelegt hat (von Konrad zu lesen)

1. **Der Knopf steht auf der Abgabeseite**, zwischen den Vorhersagen und dem Teamnamen, und ist
   ohne Skript nicht da.
2. **Gestartet wird `main.py`**, oder die einzige Python-Datei, wenn nur eine gewählt ist.
3. **Alle Code-Dateien liegen flach in einem Verzeichnis, die Bilder daneben**, unter dem Namen
   der Datei, die die Seite zum Herunterladen anbietet. Ein gleichnamiger Upload wird
   überschrieben.
4. **Importieren lässt sich neben der Standardbibliothek nur numpy.** Jedes weitere Paket sind
   Megabytes für jeden Besucher. `torch` und `tensorflow` gibt es für Pyodide nicht (§10); der
   Shim über tinygrad aus `futurecoder` ist nicht übernommen.
5. **Zurück kommen `submission.csv` und, wenn geschrieben, `margins.csv`**, je bis zu ihrer
   Grenze aus `tools/rules.py`. `UMGEBUNG.md` schreibt die Seite selbst, wenn das Feld leer
   ist: ein Satz, die Fassungen, die Einstiegsdatei, der SHA-256 der Vorhersagen.
6. **300 Sekunden für das Programm**, gezählt ab seiner ersten Zeile, nicht ab dem Laden.
   Danach wird der Worker beendet. **Aufgehoben am 2026-11-23 auf Konrads Wort (§46):** Ein
   Lauf hat keine Grenze mehr und endet mit dem Modell oder mit „Abbrechen“.
7. **Ein neuer Lauf nimmt zurück, was der letzte ins Formular gelegt hat.** Sonst stünden nach
   einem gescheiterten Lauf die Vorhersagen des alten Codes neben dem neuen.
8. **Kein COOP und kein COEP.** §10 und §15.2 nennen beide als Voraussetzung; das kam vom
   Container aus `futurecoder`, der `SharedArrayBuffer` für Eingabe und Abbruch braucht. Hier
   läuft ein Programm bis zum Ende und wird von außen beendet. Gemessen: Es läuft ohne beide.

### §26.4 Die CSP, gemessen

In Chromium (Browser der App), am lokalen Stand, in beiden Richtungen:

| Seite `/geomforms1/submit/` | `/assets/runner.js` | Ergebnis |
|---|---|---|
| die Zeile wie bisher | `script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'` | läuft |
| mit `'wasm-unsafe-eval'` und `worker-src 'self'` | die enge Zeile | scheitert: `importScripts` und das Holen der Bilder werden geblockt |

**Ein Worker wird an der Policy gemessen, mit der sein eigenes Skript kam, nicht an der der
Seite.** Daraus:

- Die Abgabeseite behält ihre Zeile. WebAssembly ist an genau einer Stelle erlaubt, in der
  Antwort auf `/assets/runner.js`:
  `default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'`.
- `'unsafe-eval'` braucht es nicht, anders als §10 annahm; `worker-src` auch nicht (es fällt
  auf `script-src 'self'` zurück).
- Der Seite ist damit weiterhin alles Fremde verboten, dem Worker ebenso: Pyodide kennt für
  seine Pakete eine Adresse bei jsDelivr, und `connect-src 'self'` lässt sie nicht zu. Unter
  Node gibt es keine CSP; dort lädt der Läufer nur die Pakete, die im Auftrag stehen und neben
  Pyodide liegen. `import scipy` scheitert an beiden Orten mit `ModuleNotFoundError`.
- **Nicht gemessen:** Firefox und Safari. Hält einer von ihnen den Worker an die Policy der
  Seite, scheitert der Lauf dort sichtbar („Pyodide konnte nicht gestartet werden“).

Das Programm ist der eigene Code des Besuchers und läuft in seinem Browser. Es kann von dort
alles, was die Seite kann: die eigene Adresse ansprechen. Cookies oder eine Anmeldung, die es
dabei mitnähme, hat die Seite nicht.

### §26.5 Was bis zum Ausliefern fehlt

Nichts davon hat die Sitzung angefasst; jedes braucht Konrads Wort.

**Nachtrag vom selben Tag:** Seit 16:20 ist der Weg zum Ausprobieren im Netz (§26.7). Die
ersten zwei Punkte sind damit entschieden; die übrigen fehlen weiter, die Lizenztexte bis zur
öffentlichen Fassung.

- **Die Rolle `compete`:** ein Matcher für `/assets/runner.js` mit der Zeile aus §26.4, und
  für `/pyodide/*` kein `immutable` (§10: Die Namen tragen keine Fassung). Seit dem
  2026-11-18 im Netz (§26.7).
- **25,7 MB mehr unter `/srv/compete/www`**, also auch in der Sicherung und in jedem
  `site/deploy.sh`. Seit dem 2026-11-18 liegen sie dort.
- **Lizenztexte** für Pyodide (MPL 2.0), CPython (PSF) und numpy, auf der Seite. Für die ersten
  zwei liegen sie in `futurecoder/deploy/lizenztexte/`.
- **Der Datenschutztext:** ob er sagt, dass Code im Browser läuft und dabei nichts hochgeladen
  wird. Der Lauf selbst überträgt nichts; die Dateien von Pyodide kommen von derselben Adresse.
- **polars gibt es in Pyodide 0.26.4 nicht** (310 Pakete in der Lock-Datei, polars nicht
  darunter). Die Zeile auf der Wettbewerbsseite, die die Datei mit polars schreibt, läuft dort
  also nicht. Entweder sagt die Seite für diesen Weg eine andere, oder eine neuere Fassung von
  Pyodide bringt polars mit; das ist nicht nachgesehen.
- **Ein echtes Modell.** Ohne torch bleibt für Variante B, was sich mit numpy rechnen lässt:
  ein Programm mit den gelernten Gewichten im Quelltext, oder der Shim über tinygrad (§10).
  Gewichte als Datei nimmt das Formular nicht an (`REFUSED_SUFFIXES`).
- **Die CI hat die Distribution nicht.** Zwölf Tests laufen nur, wo `vendor/pyodide/` liegt,
  und ein Skip liest sich wie ein Erfolg. Dafür bräuchte der Workflow einen Schritt, der die
  sechs Dateien nach Hash holt, und der Hook denselben (Was beißt 11).

### §26.6 Wie es geprüft ist

**Tests** (`tests/test_run.py`, dazu je ein Block in `tests/test_build.py`,
`tests/test_workflow.py`, `tests/test_i18n.py`), 24 neue, 526 im Ganzen:

- Das Programm schreibt mit CPython und in Pyodide eine gültige Datei; drei Seeds, drei
  verschiedene Dateien, jede zwischen 0,46 und 0,54 (fünf Standardabweichungen).
- Pyodide schreibt für zwei Seeds dieselbe Datei wie CPython, Byte für Byte.
- Fünf Arten, wie ein Programm nicht bis zum Ende läuft; ein Traceback ohne fremde Zeilen.
- Die Pins: eine einzige geänderte Datei, und weder wird installiert noch gebaut.
- Der Bau mit Schalter: welche Seiten das dritte Skript laden, was der Block trägt, welche
  Dateien ausgeliefert werden; ohne Schalter nichts davon.
- Der ganze Weg: Programm, Datei und Code durch das Formular, Worker, Auswerter, und die
  Bestenliste zeigt drei Teams nahe 0,5 in der Reihenfolge ihrer Trefferquote, im Depot liegt
  der Code mit seinem Seed neben der Datei.

**Von Hand, im Browser, am lokalen Stand mit den echten Labels** (2026-11-18): Die Seite hat
das Programm für fünf Seeds ausgeführt, und jede Datei ging über das Formular bis auf die
Bestenliste.

| Seed | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|
| Trefferquote | 0,5138 | 0,5042 | 0,4998 | 0,5048 | 0,5142 |

Die Datei des Seeds 7 aus dem Browser hat denselben SHA-256 wie die aus CPython
(`c9cc5366…`). Der erste Lauf dauerte rund zwei Sekunden einschließlich Laden vom eigenen
Rechner, das Programm selbst 0,8 bis 0,9. Auch gesehen: Traceback (als Text, ein
`<img onerror>` darin bleibt Text), zwei Dateien ohne `main.py`, `main.py` mit Hilfsmodul,
keine CSV, Status 3, Abbruch nach der Zeitgrenze (von Hand auf zwei Sekunden gestellt), eine
zu große Datei, und dass ein gescheiterter Lauf die Datei des vorigen zurücknimmt.

**Nicht geprüft:** Firefox und Safari; der Dateidialog (die Dateien legte ein Skript ins Feld);
das erste Laden über eine echte Leitung; ein Programm, das länger rechnet als eine Sekunde;
`web/run.js` hat keinen automatischen Test, weil das Depot keinen Browser in seinen Tests hat.

### §26.7 Im Netz, zum Ausprobieren (2026-11-18)

**Konrads Wort**, am Nachmittag desselben Tages: „Schalter PYODIDE in site/site.env umlegen: wir
wollen es live ausprobieren. Die ganze Domain compete.konradvoelkel.com ist noch in staging,
kein student hat den link, sehr geringes risiko insgesamt.“

**Was die Sitzung dazu festgelegt hat:**

- **Der Schalter hängt an der Vorschau.** `tests/test_build.py` verlangt, dass `PYODIDE` in
  `site/site.env` nur an ist, solange `STAGING` an ist. Konrads Grund war die Vorschau, und vor
  der öffentlichen Fassung fehlen die Lizenztexte (§26.5); der Test sagt es an dem Tag, an dem
  jemand `STAGING=0` setzt.
- **Nur die Website ging hinaus, der Dienst nicht.** Am Dienst ändert Variante B nichts, und
  die Seiten, die der Auswerter auf dem Server rendert, sind Byte für Byte die des Baus.
- **Die Website ging vor der Zeile der Rolle hinaus.** Die Rolle ändert nur die Server-Sitzung,
  auf Konrads Wort bei ihr; angefragt ist die Zeile aus §26.4 für genau `/assets/runner.js`,
  heraus aus dem Matcher der skriptfreien Adressen (zwei CSP-Zeilen gälten beide). Bis dahin
  zeigte die Abgabeseite den Knopf, und er meldete einen Fehler; das waren sechs Minuten.
- **Jeder Bau braucht jetzt `vendor/pyodide/`.** Ohne die Dateien bricht `tools/build.py` ab.
  Die Tests bauen mit ihren eigenen Schaltern und laufen ohne sie (in einer sauberen Kopie
  ohne `vendor/` geprüft: 514 bestanden, 12 übersprungen).

**Ausgeliefert um 16:20** mit `site/deploy.sh`, nach dem Probelauf. Geändert: `assets/check.js`
und die zwei Abgabeseiten. Neu: `assets/run.js`, `assets/runner.js` und `pyodide/` mit sechs
Dateien. Jede andere Datei des Baus war vorher Byte für Byte, was im Netz stand.

**Gemessen im Netz, mit `curl`:**

- Jede ausgelieferte Datei kommt Byte für Byte zurück, `pyodide.asm.wasm` als
  `application/wasm`, die Skripte als `text/javascript` (die Rolle schickt `nosniff`).
- **Über die Leitung gehen beim ersten Lauf rund 18 MB für Pyodide und numpy**, dazu 9,3 MB
  für die Bilder. Caddy packt das WebAssembly von 10,1 auf 3,3 MB (zstd) und
  `pyodide.asm.js` von 1,2 auf 0,24 MB; das numpy-Wheel (12,0 MB), die Standardbibliothek
  (2,3 MB) und die Bilddatei sind ZIP-Dateien und gehen, wie sie sind.
- Danach fragt der Browser nur nach: `Cache-Control: no-cache`, und auf `If-None-Match`
  antwortet der Server mit 304 ohne Inhalt.

**Gesehen im Netz, in Chromium, vor der Zeile der Rolle:** Die Seite zeigt den Knopf, der
Worker startet (die Zeile der Abgabeseite erlaubt ihn), und unter der engen Zeile, mit der
sein Skript kam, sperrt der Browser `importScripts` und `fetch` (`default-src 'none'`). Die
Seite meldet „Pyodide konnte nicht gestartet werden.“ und zeigt die Meldung des Browsers als
Text. Das ist §26.4 noch einmal, diesmal am echten Server, und zugleich das, was ein Besucher
sieht, wenn die Zeile je fehlt.

**Mit der Zeile der Rolle** (Server-Repo `ae6bef1`, auf Konrads Wort in der Server-Sitzung;
seit 16:26 im Netz). Die Antwort auf `/assets/runner.js` trägt die enge Zeile und dazu
`script-src 'self' 'wasm-unsafe-eval'; connect-src 'self'`; für den Worker zählen nur diese
zwei und `default-src`. `tools/dev.py` schickt seitdem dieselbe Zeile, Zeichen für Zeichen, und
ein Test hält sie fest.

**Der Lauf im Netz, in Chromium, von Konrads Rechner:** Das Rateprogramm mit Seed 1, per Skript
ins Feld „Code“ gelegt, dann der Knopf.

| | Laden | Programm |
|---|---|---|
| erster Lauf | 3,1 s | 2,3 s |
| zweiter Lauf (Seed 2) | 1,1 s | 0,8 s |

- `submission.csv` (26 902 Bytes) liegt im Formular, die Prüfung der Seite sagt „Sieht gültig
  aus.“, und ihr SHA-256 ist der der Datei aus CPython (`fdcd0959…`).
- `UMGEBUNG.md` nennt Pyodide 0.26.4, numpy 1.26.4, Python 3.12.1, den Einstieg und den Hash.
- „Programm“ schließt beim ersten Lauf das Laden von numpy ein. Die Leitung war schnell; über
  eine langsame ist nichts gemessen.

**Eingereicht ist im Netz nichts.** Der Lauf lädt nichts hoch, und das Formular hat die
Sitzung nicht abgeschickt.

**Beobachtung der Server-Sitzung:** Caddy packt `pyodide.asm.wasm` und `pyodide.asm.js` bei
jedem frischen Abruf neu, auf dem Server gerechnet. Das trifft den ersten Besuch und jeden
nach einem Deploy; für die Vorschau unkritisch. Bei vielen Abrufen wären vorgepackte Dateien
der Weg (`file_server precompressed` in der Rolle, die Dateien dazu aus dem Bau).

## §27 „Entwickeln“: ein Editor, `train` und `predict` (2026-11-18)

**Seit dem 2026-11-18, 23:21 im Netz** (§29.1). Der Abschnitt löst den Stand aus §26.7 ab:
ein Knopf auf der Abgabeseite, der ein Programm ausführt.

### §27.1 Konrads Vorstellung

Am Abend des 2026-11-18, nach dem ersten Lauf im Netz: „Hm, ich hatte mir so ein bisschen
vorgestellt, dass es neben den zwei Panels ‚Daten‘ und ‚Abgeben‘ noch in der Mitte
‚Entwickeln‘ gibt, wo man dann code hochladen kann (wahlweise) oder direkt in einen leeren
web-editor springen (analog zu code.konradvoelkel.com) in dem man programmieren kann. ein
aufklappbarer erklärtext beschreibt, welche pakete verfügbar sind (torch und numpy) und wie die
eingabedaten eingelesen werden und die ausgabedaten geschrieben werden müssen (konventionen). Es
soll auch ein Beispielskript geben, was einfach alles ‚0‘ labelt. Die Idee ist, das der
hochgeladenen Code Methoden train(x,y) und predict(x) bereitstellen muss, wobei x,y torch
tensoren sind.“

### §27.2 Was gebaut ist

- **Drei Panels** auf der Wettbewerbsseite (`options()` in `tools/sitelib.py`): Daten,
  Entwickeln, Abgeben. Das mittlere führt in den leeren Editor, zu „Eigene Datei laden“
  (`#file`) und zu „Mit dem Beispiel anfangen“ (`#example`). Die Startseite verlinkt die Seite
  ebenfalls. Ohne `PYODIDE=1` gibt es weder Panel noch Seite.
- **Die Seite `/<slug>/develop/`** (je Sprache, `develop_page`): der aufklappbare Text „Was
  dein Code können muss“ mit dem Beispiel darunter, der Editor, „Beispiel einsetzen“, „Code als
  Datei speichern“, „Eigene Datei laden“, der Knopf „Trainieren und vorhersagen“, die Ausgabe
  des Modells, das Urteil über die erzeugte Datei und „Weiter zur Abgabe“.
- **`web/harness.py`** ruft `train` und `predict` auf und schreibt die Datei (§27.3).
  `web/runner.js` führt ihn in Pyodide aus, im Browser als Worker, unter Node für die Tests.
- **`web/develop.js`** ist Editor und Knopf. Die erzeugte `submission.csv` legt es in das
  Prüffeld der Seite, wo `web/check.js` sie mit `tools/validate.js` prüft wie auf der Prüfseite.
- **`web/handover.js`** auf der Abgabeseite: Wer nach einem gültigen Lauf weitergeht, findet
  `submission.csv`, `model.py` und `UMGEBUNG.md` im Formular, mit dem Knopf „Nicht übernehmen“.
  Die Abgabeseite führt selbst nichts mehr aus.
- **Die Beispiele** unter `geomforms1/examples/`: `nullen.py` und `zeros.py` (dasselbe Modell,
  das alles mit 0 labelt, deutsch und englisch; `COMPETITION["example"]`), und `guess.py`, das
  Ratemodell aus §26, jetzt mit `train` und `predict`.
- **`tools/pyodide_files.py`** nagelt jetzt auch `sqlite3` fest (Pyodide liefert es getrennt,
  tinygrad importiert es) und packt `torch-shim.tar`: tinygrad 0.14.0 ohne das, was auch
  `futurecoder` weglässt (120 Dateien), den Shim `eidl/shim/torch` (11 Dateien) und
  `tinygrad_pyodide_patch.py`, 1,9 MB, ein Pin. Erstladung jetzt 29 MB statt 26.

### §27.3 Die Schnittstelle

Eine Datei, `model.py`, mit zwei Funktionen. Sie werden je einmal aufgerufen, erst `train`,
dann `predict`.

| | bekommt | gibt zurück |
|---|---|---|
| `train(x, y)` | `x`: torch-Tensor, float32, Form (n, Höhe, Breite), die Bytes der Bilddatei geteilt durch 255; `y`: Tensor, int64, Form (n) | nichts |
| `predict(x)` | die Testbilder in derselben Form | Tensor ganzer Zahlen, Form (n): je Testbild eine Klasse, in der Reihenfolge der Bilder |

- **Nichts wird zurechtgebogen** (Konrads Vorgabe aus §25, hier angewandt): Eine Liste, ein
  NumPy-Array, Kommazahlen, Wahrheitswerte oder eine andere Form werden abgelehnt und mit dem
  gesagt, was gefunden wurde. Kein `argmax` über Logits, kein Runden.
- **Die Datei schreibt der Harness**, mit der Kopfzeile des Vertrags. Ob die Zahlen Klassen des
  Wettbewerbs sind, entscheidet er nicht: Das sagt die eine Prüfung jeder Datei, auf der Seite
  und im Dienst.
- Ein Fehler im Modell erscheint mit den Zeilen aus `model.py`, ohne die des Harness.
- Das polars-Problem aus §26.5 ist damit erledigt: Teilnehmende schreiben keine Datei mehr.

### §27.4 Gemessen: torch ist im Browser um Größenordnungen zu langsam

Der Shim rechnet in Pyodide mit `DEV=PYTHON`, tinygrads Emulator in reinem Python: jede
Rechenoperation je Element einmal. Gemessen am 2026-11-18 in Pyodide 0.26.4 unter Node, auf
dem echten Datensatz (16 384 Trainingsbilder mit 1 024 Pixeln, 4 000 Testbilder):

| | torch-Shim | numpy |
|---|---|---|
| Laden und `import torch` | 1,5 s und 0,4 s | – |
| ein SGD-Schritt, `Linear(1024, 1)`, 16 Bilder | 4,4 s | – |
| ein SGD-Schritt, `Linear(1024, 2)`, 32 Bilder | 13,6 s | – |
| ein Durchgang über alle Trainingsbilder | rund 75 Minuten (hochgerechnet) | 4,1 s (Netz 1024-64-2, Batch 128) |
| 4 000 Testbilder vorhersagen, lineares Modell | 73 s | 0,18 s |
| `x_test.numpy()` | 39 s | – |

- **Was heute in 300 Sekunden läuft:** das Beispiel (1,5 s im Browser) und ein lineares Modell,
  das auf rund 32 Bildern fünf Schritte lernt und dann vorhersagt (rund 145 s). Das ist ein
  Modell, das rät.
- **Kein Ausweg über numpy im Modell:** Schon `x.numpy()` kopiert im Emulator Element für
  Element.
- In `futurecoder/eidl/BERICHT.md` steht dieselbe Grenze als Faustregel (bis 150 Schritte,
  1 000 Parameter, 100 Datenpunkte) und der Vorschlag eines Rechenwerks auf numpy unter
  tinygrad, geschätzt 10- bis 100-fach schneller, nicht gebaut.

Die Seite sagt das im Erklärtext (`develop.how.speed`). Die Entscheidung steht in §27.6.

### §27.5 Festlegungen der Sitzung, zum Lesen für Konrad

1. **Eine eigene Seite und nicht die Abgabeseite.** Entwickeln ist viele Läufe, Abgeben ein
   Formular mit Zustimmung. Die Abgabeseite hat ihren Knopf aus §26 verloren.
2. **Der Editor ist ein `<textarea>`, keine Bibliothek.** Kein Syntax-Highlighting, keine
   Zeilennummern. Ace wie auf `code.konradvoelkel.com` wiegt 0,9 MB und braucht dort
   `style-src 'unsafe-inline'`; das wäre die erste Lockerung der CSP dieser Seite. Die
   Tabulatortaste rückt ein, Esc und Tab verlässt das Feld.
3. **Eine Datei, immer `model.py`.** Eine geladene Datei wird in den Editor gelesen und heißt
   in der Abgabe so. Mehrere Dateien gibt es auf diesem Weg nicht.
4. **`x` ist float32 in (n, Höhe, Breite) zwischen 0 und 1**, wie `sample_batch` in
   `geomforms1/generator.py` und der Sampler des EiDL-Skripts es geben; kein Kanal.
5. **`predict` gibt Klassen zurück, keine Scores**, und nur als Tensor ganzer Zahlen.
6. **Der Browser merkt sich zwei Dinge im `sessionStorage`**, nur in diesem Tab: den Code im
   Editor (ein neu geladener Tab verliert sonst die Arbeit) und nach einem gültigen Lauf Code,
   Datei und Umgebungsnotiz für das Formular. Eine Änderung am Code nimmt die Übergabe zurück.
7. **Das Beispiel gibt es je Sprache** (Was beißt 7); ein Test hält den Code beider gleich.
8. **Die Konvention aus §26 ist abgelöst:** kein Programm mehr, das selbst `submission.csv`
   schreibt, kein `main.py`.
9. **Der Shim kommt, wie er ist, aus `futurecoder`** und wird hier nur gepackt und
   festgenagelt, nicht verändert.
10. **Weder Beispiel noch Datei überschreiben Code im Editor.** Die Seite sagt, dass der Editor
    erst leer sein muss.

### §27.6 Was offen ist

- **Die Geschwindigkeit** (§27.4) ist entschieden und gebaut: ein Rechenwerk auf numpy, hier
  im Depot (§28, Konrads „Hier“ vom selben Abend). Die übrigen Wege standen so da:
  oder die Schnittstelle gibt vorerst NumPy-Arrays statt Tensoren (eine kleine Änderung am
  Harness und an den Sätzen); oder die Seite bleibt, was sie heute ist, ein Ort für das
  Beispiel und für Spielzeug.
- **Die Rolle `compete`** hat für `/*/develop/` und `/*/*/develop/` keine Zeile. Die Seite
  braucht die der Prüfseiten (`script-src 'self'; connect-src 'self'`, `form-action 'none'`).
- **Ausliefern heißt Dienst und Website zusammen** (Was beißt 27): Die Wettbewerbsseite hat ein
  Panel mehr, und auf dem Server rendert sie der Code des Dienstes.
- **Der Datenschutztext** nennt weder den Lauf im Browser noch den `sessionStorage`.
- **Lizenztexte**, jetzt auch für tinygrad (MIT) und den Shim.
- **Nicht geprüft:** Firefox und Safari; der Dateidialog und „Code als Datei speichern“ (nicht
  geklickt, weil es eine Datei herunterlädt); ein Lauf bis an die Zeitgrenze im Browser.
  `web/develop.js` und `web/handover.js` haben keinen automatischen Test.

### §27.7 Wie es geprüft ist

**Automatisch** (`tests/test_run.py`, `tests/test_build.py`, `tests/test_workflow.py`; was
Pyodide braucht, überspringt die CI):

- Beide Beispiele sagen für jedes Bild 0; ihr Code ist bis auf die Sätze derselbe.
- Das Ratemodell: gültige Datei, nahe 0,5, dieselben Bytes, die dieses Python zieht.
- Ein Modell bekommt, was die Seite sagt: Typen, Formen, Werte, die Reihenfolge der Aufrufe.
- Zehn Arten, die Schnittstelle zu verfehlen, jede mit dem, was gefunden wurde, und ohne Datei.
- Eine Klasse, die es nicht gibt, wird geschrieben und fällt in der Prüfung der Datei auf.
- Ein Fehler im Modell nennt die Zeilen in `model.py` und keine des Harness.
- Der Shim: aus drei Orten gepackt, immer dieselben Bytes; ein anderer Hash schreibt nichts.
- Der Bau mit Schalter: welche Seiten welche Skripte laden, was die Seite ihrem Skript mitgibt,
  die drei Panels, die Übernahme auf der Abgabeseite; ohne Schalter nichts davon.
- Der ganze Weg: Ratemodell und Datei durch das Formular bis auf die Bestenliste.

**Von Hand, in Chromium, am lokalen Stand mit den echten Labels:**

- Vom Panel über `#example` in den Editor, Lauf in 1,5 s, „Sieht gültig aus.“, weiter zur
  Abgabe: Im Formular liegen `submission.csv` (26 902 Bytes), `model.py` und `UMGEBUNG.md`.
  Abgeschickt als Team „Nullen“: auf der Bestenliste mit 0,5000.
- Kein `predict`, ein Fehler im Modell (ein `<img onerror>` in der Ausgabe bleibt Text),
  Kommazahlen, eine Klasse 2 (Datei entsteht, Prüfung lehnt ab, kein „Weiter“).
- „Beispiel einsetzen“ über eigenem Code: abgelehnt, der Code bleibt.
- Neu geladen: Der Code ist noch da, „Weiter zur Abgabe“ auch. Nach einer Änderung am Code
  sind Urteil, „Weiter“ und die Übergabe weg.
- Dasselbe auf der englischen Seite.

### §27.8 Warum der Shim so langsam ist, und was ein Versuch zeigt

Konrads Frage am selben Abend: „wenn unser derzeitiges torch-shim zu langsam ist, dann kriegen
wir doch sicher raus, warum das so ist...“

**Der Shim ist es nicht, und tinygrads Planung auch nicht.** Ein SGD-Schritt einer linearen
Schicht wird zu fünf Kernels, das ist vernünftig. Langsam ist allein das Gerät, das sie
ausführt. Im Browser gibt es keinen Compiler, also bleibt `DEV=PYTHON`, und das ist nach dem
Kopfkommentar seiner Datei „a python uops emulator“ zum Testen: die Referenz dafür, was eine
Anweisung bedeutet (`tinygrad/runtime/ops_python.py`, 249 Zeilen), kein Rechenwerk.

- Der Emulator geht die Anweisungsliste eines Kernels für jeden Ausgabewert von vorn durch und
  hält jeden Zwischenwert als Python-Liste.
- **Gezählt** (CPython, `Linear(1024, 1)`, 16 Bilder): ein Schritt sind 206 960 einzeln
  interpretierte Anweisungen für 32 768 Multiplikationen mit Addition, je Anweisung 5,6 µs.
  Das sind rund 35 µs je Multiplikation; numpy braucht dafür um eine Nanosekunde.
- Pyodide ist noch einmal 3,5-mal langsamer als CPython (4,3 s gegen 1,2 s für den Schritt).
- **`loss.item()` rechnet den Vorwärtslauf ein zweites Mal**, als einen Kernel mit einem
  einzigen Ausgabewert. Bei 1 000 Bildern kostet der Schritt im Emulator 9,2 s und mit dem
  Lesen des Verlusts 27,7 s. Wer in jeder Runde den Verlust druckt, verdreifacht die Zeit.

**Der Versuch:** dieselben Anweisungslisten, aber mit numpy ausgeführt. Der Durchlauf geschieht
einmal je Kernel, und jeder Wert ist ein Array über alle Ausgabewerte. Rund 230 Zeilen, die
`PythonProgram.__call__` ersetzen; was sie nicht kennen, bleibt beim Emulator. Jeder Kernel des
Schritts wurde zur Kontrolle auch vom Emulator gerechnet: **dieselben Bytes**.

Ein SGD-Schritt, `Linear(1024, 1)`, ohne den Verlust zu lesen, in Pyodide 0.26.4 unter Node:

| Bilder | Emulator | mit numpy | Faktor |
|---|---|---|---|
| 16 | 4,27 s | 0,067 s | 64 |
| 128 | 10,5 s | 0,054 s | 194 |
| 1 000 | rund 33 s (aus CPython hochgerechnet) | 0,38 s | rund 90 |

- Ein Durchgang über alle 16 384 Bilder wären damit 17 Schritte zu 1 000 Bildern, rund 6 s.
- **Was der Versuch nicht kann:** Kernels mit einem einzigen Ausgabewert, etwa der Verlust.
  Dort steckt alles in verschachtelten Schleifen, und es gibt keine Ausgabewerte, über die
  numpy zugleich rechnen könnte. Mit `loss.item()` bleibt der Schritt bei 128 Bildern bei
  1,5 s (statt 12,9 s). Ein richtiges Rechenwerk müsste auch die Schleifen der Summen als
  numpy-Summen ausführen; dann stimmt die letzte Stelle nicht mehr mit dem Emulator überein,
  weil die Reihenfolge der Additionen eine andere ist.
- **Nicht geprüft:** nur dieser eine Schritt (lineare Schicht, BCE, SGD). Kein Faltungsnetz,
  kein Adam, nicht die 115 Aufgaben aus `futurecoder/eidl`, die den Shim prüfen. Zwei Kernels
  der Initialisierung (`BITCAST`) blieben beim Emulator.
- Aus dem Versuch ist `web/npkernels.py` geworden (§28); seine Dateien sind gelöscht.

## §28 Das Rechenwerk: tinygrads Kernels mit numpy (2026-11-18)

**Konrads Entscheidung** auf die Frage, wo aus dem Versuch (§27.8) ein Rechenwerk werden soll:
„Hier“. **Seit dem 2026-11-18, 23:21 im Netz** (§29.1).

### §28.1 Was es ist

`web/npkernels.py` (rund 600 Zeilen) ersetzt `PythonProgram.__call__` des `PYTHON`-Geräts. Es
führt dieselben Anweisungslisten aus wie der Emulator, aber mit Arrays:

- **Jeder Zähler eines Kernels bekommt eine eigene Achse:** die drei globalen Indizes und jede
  Schleife. Ein Wert ist ein Array, das nur entlang der Achsen ausgedehnt ist, von denen er
  abhängt; den Rest macht numpys Broadcasting. Eine Schleife wird einmal durchlaufen, mit
  ihrem Zähler als Array.
- **Summen werden nicht Runde für Runde gerechnet.** Was eine Schleife von Runde zu Runde
  trägt, ist ein Register, in das sie addiert (oder das Maximum oder das Produkt bildet).
  Die Beiträge aller Runden werden gesammelt und entlang der Achse der Schleife auf einmal
  zusammengefasst.
- **Eine Summe von Produkten zweier geladener Werte**, also Matrixprodukt und Faltung, geht an
  `numpy.einsum` und existiert nie als Array aller Summanden.
- **Was nicht passt, bleibt beim Alten**, in drei Stufen: Eine Schleife, deren Register anders
  benutzt werden, wird Runde für Runde durchlaufen (alles andere bleibt Array). Ein Kernel,
  dessen Zwischenwerte mehr als `LIMIT` Zahlen hätten (2²³), läuft in Scheiben seiner globalen
  Indizes. Ein Kernel mit einer unbekannten Anweisung läuft im Emulator.
- `web/harness.py` setzt es ein, bevor ein Modell geladen wird, und setzt `NOOPT=1`: Ohne
  tinygrads handgeschriebene Optimierungen hat jeder Kernel genau die schlichte Form, die
  hier beschrieben ist. Der Worker lädt die Datei wie den Harness (`/assets/npkernels.py`).

### §28.2 Wie treu es ist

Der Emulator ist die Definition dessen, was ein Kernel rechnet, also ist er der Prüfstein.

- **Ganze Zahlen und jeder Kernel ohne Summe von Kommazahlen: Bit für Bit das Ergebnis des
  Emulators.** Summe, Differenz und Produkt zweier float32 sind dieselbe Zahl, ob in float32
  gerechnet oder wie im Emulator in Doppeln und dann gerundet; Wurzel, Logarithmus und
  Ähnliches werden wie dort in Doppeln gerechnet.
- **Eine Summe von Kommazahlen wird in anderer Reihenfolge addiert** als eine nach der
  anderen. Ihre letzten Stellen können abweichen. Das ist bei jedem echten Gerät von tinygrad
  so und kein Fehler; ein Modell lernt damit dasselbe, aber nicht dieselben Bits.
- Ein Lauf ist für sich wiederholbar: gleicher Code, gleiche Datei (im Browser und unter Node
  dieselben Verluste auf vier Stellen).

### §28.3 Wie es geprüft ist

`tests/test_npkernels.py` lässt `tests/kernel_cases.py` in einem eigenen Python laufen, das
tinygrad und den Shim aus dem festgenagelten Archiv hat. Jeder einzelne Kernel wird zweimal
gerechnet, hier und im Emulator, auf denselben Bytes; das Ergebnis des Emulators bleibt stehen,
damit sich keine Abweichung aufbaut.

- **22 Fälle, 550 Kernels:** Arithmetik mit Broadcasting, Vergleiche, ganze Zahlen (Division,
  Rest, Schieben, Überlauf), Typwechsel, Funktionen, Summen und Maxima über Achsen, Argmax,
  Matrixprodukte, Faltungen (Rand, Schrittweite, Gruppen), Pooling, Umformen und Indizieren,
  Verluste, Zufallszahlen, und durch den Shim SGD mit Momentum, Adam, ein Faltungsnetz, ein
  DataLoader, Dropout.
- **Kein falsches Ergebnis, kein Kernel beim Emulator.** Rund 1 500 Puffer bitgleich, 85 nur in
  den letzten Stellen anders, alle in Kernels mit einer Summe von Kommazahlen.
- **Mit Platz für hundert Zahlen je Array** (statt 2²³) rechnen dieselben Fälle in Scheiben und
  Runde für Runde, mit denselben Ergebnissen.
- **In Pyodide:** Ein Modell lernt über den Läufer mit einem DataLoader, sagt richtig vorher,
  und kein Kernel geht an den Emulator.

Die Tests brauchen `vendor/pyodide/` und laufen deshalb nicht in der CI.

### §28.4 Gemessen

Pyodide 0.26.4, der echte Datensatz, alle 16 384 Trainingsbilder:

| Modell | vorher (Emulator) | jetzt |
|---|---|---|
| Netz 1024-64-2, Adam, Batch 256, ein Durchgang | über eine Stunde (hochgerechnet) | 13 s unter Node, 12 s in Chromium |
| dasselbe, drei Durchgänge und 4 000 Vorhersagen | – | 43 s unter Node, 37 s in Chromium |
| Faltungsnetz (8 und 16 Kanäle), ein Schritt mit 128 Bildern | nicht messbar | 1,8 s |
| Faltungsnetz, 4 000 Vorhersagen | – | 4,7 s |

- **Beim kleinen Netz kostet jetzt tinygrads eigene Planung die Zeit**, nicht mehr das Rechnen:
  In CPython brauchen die Kernels eines Schritts 0,02 s, alles um sie herum 0,06 s. Darum
  sind wenige große Batches schneller als viele kleine; die Seite sagt das.
- **Beim Faltungsnetz kosten die Kernels selbst**, vor allem das Laden über Indexfelder von
  Millionen Zahlen. Ein Durchgang über alle Bilder sind rund 230 s, also einer in der
  Zeitgrenze.
- Ein Schritt, dessen Kernel sich von Runde zu Runde ändert (ein Ausschnitt `x[a:b]` mit
  wanderndem `a`), wird jedes Mal neu übersetzt; mit einem DataLoader nicht.

### §28.5 Was offen ist

- **Das Faltungsnetz ist langsam.** Der nächste Hebel wäre, ein Laden mit einem Index, der
  linear in den Zählern ist, als Ausschnitt des Puffers zu lesen statt über ein Indexfeld.
  Nicht gebaut.
- **Es hängt an tinygrad 0.14.0** und an der Form seiner Kernels unter `NOOPT=1`. Ein anderer
  Pin des Archivs heißt: Die Gegenprobe muss neu bestehen.
- **Nur was die 22 Fälle abdecken, ist geprüft.** Was ein Modell darüber hinaus tut, rechnet
  entweder richtig oder fällt an den Emulator zurück und ist dann langsam; ein stiller Fehler
  wäre ein Fall, den die Gegenprobe noch nicht hat.
- **Der Shim liest den Verlust doppelt** (§27.8): `loss.item()` rechnet den Vorwärtslauf noch
  einmal. Das ist Sache des Shims in `futurecoder`, hier kostet es nur noch Millisekunden.

## §29 Konrads Antworten vom späten 2026-11-18

Konrad ist die Liste des Offenen durchgegangen, während die Sitzung „Entwickeln“ auslieferte.
Jede Antwort steht hier in seinen Worten, mit dem, was daraus folgt.

### §29.1 Ausgeliefert: „Entwickeln“ und das Rechenwerk

Auf sein „Ausliefern“: `site/deploy-app.sh` um 23:20, `site/deploy.sh` um 23:21, nach beiden
Probeläufen. Danach war im Netz jede Datei des Baus Byte für Byte da, `/assets/run.js` weg, und
die Wettbewerbsseite (vom Auswerter auf dem Server neu geschrieben) zeigte die drei Panels. Die
CSP-Zeile der Prüfseiten für `/*/develop/` kam kurz darauf von der Server-Sitzung (Konrads Wort
dort); in den Minuten davor zeigte die Seite „Entwickeln“ nur ihren Erklärtext.

**Der Lauf im Netz, in Chromium, von Konrads Rechner:** Das Beispiel aus `#example` läuft in
3,1 s einschließlich Laden und ergibt eine gültige Datei. Das Netz 1024-64-2 mit Adam lernt
drei Durchgänge über alle Bilder in 38,4 s (13,0, 11,7 und 11,8 s), mit denselben Verlusten
wie am lokalen Stand, die Datei ist gültig, „Weiter zur Abgabe“ erscheint, die Konsole bleibt
leer. Eingereicht hat die Sitzung im Netz nichts.

### §29.2 Die Antworten

| Frage | Konrads Antwort | Folge |
|---|---|---|
| Ob bei dir noch ausgewertet wird | „Nein.“ | Der lokale Auswerteweg entfällt (`tools/moderate.py` schreibt `geomforms1/data/scores.json`, der Bau macht daraus den Rückfall der Bestenliste). **Noch zu bauen** (`TODO.md`). |
| Ob der Generator veröffentlicht wird | „Nein“ | Bleibt, wie es ist: `geomforms1/generator.py` wird nirgendwohin ausgeliefert, die Seite beschreibt die Bilder in Worten (§21.5). |
| Ob `margins.csv` bleibt | „Nein“ | Das Feld ist aus Formular, Dienst, Moderationsseite, Regeln und Datenschutztext heraus (§29.3). |
| Der Satz aus `assess`, die Nutzung habe keinen Einfluss auf Prüfungen | „Doch, ich entscheide das so. Natürlich hat das keinen Einfluss auf Prüfungen und wird auch nicht erwartet, es ist ein Zusatzangebot um die Programmierung noch mehr zu üben.“ | Steht im Impressum, in den Nutzungsbedingungen und als erste Regel auf der Abgabeseite (§29.3). |
| Das Abgabeformular hat noch niemand über den Dateidialog bedient | „doch, ich“ | Aus der Liste des Ungeprüften genommen; offen bleibt dort nur, was kein Mensch gemessen hat. |
| Die Moderationsseite lief nie hinter Caddy | „doch“ | Ebenso. |
| Die Prüfseite hat noch niemand über den Dateidialog bedient | „doch“ | Ebenso. |
| Versionsschema | „wir sind bei 0.1.0 und werden wahrscheinlich bei 0.9.0 irgendwann den cut zur veröffentlichten 1.0.0 machen.“ | `pyproject.toml` trägt 0.1.0. Bis 1.0.0 ist die Seite Vorschau. Tags gibt es noch keine. |
| Stil nach dem EiPy-Skript, was noch fehlt (§24.7) | „mach das mal schnell“ | Zeilenlänge 80, Annotationen an allen Funktionen, `COMPETITION` als Dataclass. **In Arbeit** (`TODO.md`). |
| Label-Probing | „was wir dagegen machen ist, die angezeigte Accuracy auf ein Testset zu beziehen, das Ranking aber auf die Accuracy auf Testset vereinigt Holdout Testset (einfach Halbe-Halbe). […] So kann man höchstens die Hälfte der Labels leicht erraten.“ | Die Bestenliste zeigt die Trefferquote auf der einen Hälfte der Testbilder und ordnet nach der auf allen (§16.2). **Noch zu bauen** (`TODO.md`). |

### §29.3 Was davon gebaut ist

- **`margins.csv` ist heraus.** Kein Feld im Formular, kein Name in `service/shape.py`, keine
  Grenze in `tools/rules.py` (`BODY_MAX` sinkt von 536 000 auf 436 000 Bytes), kein Wort im
  Datenschutztext. Eine Anfrage, die das Feld noch bringt, ist eine mit einem unbekannten Feld
  und wird abgelehnt; im Depot der Abgaben lag nie eine solche Datei (nachgesehen).
- **Der Satz zu den Prüfungen:** im Impressum wörtlich wie bei `assess` („Die Nutzung ist
  freiwillig und hat keinen Einfluss auf Prüfungen oder Bewertungen.“), in den
  Nutzungsbedingungen mit Konrads Begründung (ein freiwilliges Zusatzangebot zum Üben, nicht
  erwartet), und als erste Regel der Abgabeseite (`rule.voluntary`).
- **Die Nutzungsbedingungen tragen damit die Fassung 2026-11-18** (`TERMS_VERSION`, Was beißt
  20). Formular und Dienst müssen zusammen hinaus.

**Ausgeliefert um 23:45** (Dienst, dann Website, nach beiden Probeläufen; Konrads Wort im
Dialog der Sitzung). Danach im Netz gemessen: jede Datei die des Baus, das Formular ohne das
Feld, das Häkchen mit der Fassung 2026-11-18. Eine Abgabe unter der neuen Fassung hat im Netz
noch niemand eingereicht.

## §30 Die Bestenliste gegen Label-Probing: gezeigt wird die Hälfte (2026-11-19)

**Konrads Vorgabe** (§29): „die angezeigte Accuracy auf ein Testset zu beziehen, das Ranking aber
auf die Accuracy auf Testset vereinigt Holdout Testset (einfach Halbe-Halbe). Anders formuliert:
der Nutzer bekommt ja ein Testset ohne Label, und wir zeigen ihm die Accuracy aber nur auf der
Hälfte der Daten an, während wir ihn ranken nach der Accuracy auf dem ganzen Testset. So kann man
höchstens die Hälfte der Labels leicht erraten.“

**Seit dem 2026-11-19, 00:50 im Netz** (§31.6).

### §30.1 Was gebaut ist

- **Zwei Zahlenpaare je Abgabe** (`Result` in `evaluate.py`): `accuracy` und `macro_f1` auf
  allen Testfällen, danach wird gereiht; `shown_accuracy` und `shown_macro_f1` auf der
  gezeigten Hälfte, das steht auf der Seite und in `leaderboard.json`.
- **Welche Hälfte, steht nirgends** (`shown_half()`): Sie folgt aus den Labels selbst, über
  einen Hash je Index, genau die Hälfte. Dieselben Labels geben überall dieselbe Hälfte, in
  welcher Schreibweise ihre Datei auch vorliegt; wer die Labels nicht hat, kann sie nicht
  nennen. Es gibt keine zweite geheime Datei, die auf den Server müsste.
- **Die Seite sagt es** unter der Bestenliste (`board.note`) und in der Aufgabe: Die Zahlen
  sind auf 2 000 der 4 000 Testbilder gezählt, die Reihenfolge richtet sich nach allen.
- **Die Punktetabelle des Auswerters** trägt beide Paare und nennt, auf wie vielen Fällen
  gezeigt wird; eine Tabelle ohne das wird nicht gelesen. Die Moderationsseite zeigt weiter
  die Zahlen auf allen Fällen: Sie ist die des Betreibers.

### §30.2 Festlegungen der Sitzung

- **Bei Gleichstand** entscheidet weiter Macro-F1 auf allen Fällen, dann die frühere Abgabe.
- **`leaderboard.json` behält seine Schlüssel** `accuracy` und `macro_f1`, jetzt mit den
  gezeigten Zahlen, und nennt `n_shown`.
- **Ein neuer Datensatz gibt eine neue Hälfte**, weil sie aus den Labels folgt.

### §30.3 Was die Vorgabe nicht schließt

**Über den Rang bleibt jedes Label erratbar, auch in der verborgenen Hälfte.** Wer unter zwei
Teamnamen dieselbe Abgabe einreicht und in der zweiten ein Label ändert, sieht am Platz der
beiden zueinander, ob die Änderung die Accuracy auf allen Fällen gehoben oder gesenkt hat. Das
ist ein Label je Abgabe, so schnell wie vorher über die Zahl; es braucht nur einen zweiten
Namen, und Namen sind frei. Innerhalb eines Teams verrät es zudem die Uhrzeit der gezeigten
Abgabe, denn gezeigt wird die beste nach allen Fällen.

Die Vorgabe schließt also den bequemen Weg (die Zahl ablesen) für die halbe Menge und lässt
den über die Reihenfolge offen. **Dicht wäre erst die Fassung, die Wettbewerbe sonst haben:**
bis zum Ende auch nach der gezeigten Hälfte reihen und die Reihenfolge nach allen Fällen
einmal, am Schluss, zeigen. Im Code ist das eine Zeile (`Result.order`) und ein Schalter für
den Schluss. Konrads Entscheidung (`TODO.md`).

### §30.4 Dazu: Bei Konrad wird nicht mehr ausgewertet

Seine Antwort aus §29. **Der Bau liest `geomforms1/data/scores.json` nicht mehr**; eine
Punktetabelle nimmt er nur, wo der Aufrufer eine nennt (der Probierstand, die Tests). Der
Rückfall der Bestenliste in der Website trägt damit keinen Teamnamen mehr, und der Vorschlag
aus §24.11, dort eine leere Liste zu schreiben, ist erledigt. `tools/moderate.py` gibt es noch
(`TODO.md`); die alte Tabelle auf Konrads Rechner ist ohne Wirkung.

### §30.5 Wie es geprüft ist

- Die Hälfte ist genau die Hälfte, folgt allein aus den Labels, und ist weder die erste Hälfte
  noch jeder zweite Fall.
- Eine Abgabe ohne Fehler in der gezeigten Hälfte steht mit 1,0 da und hinter einer, die ihre
  Fehler zeigt und auf allen Fällen besser ist. scikit-learn zählt beide Paare gleich.
- **Ein geändertes Label der verborgenen Hälfte bewegt keine Zahl:** Seite und
  `leaderboard.json` sind Byte für Byte dieselben.
- Auf dem Server wie im Bau: öffentlich stehen die gezeigten Zahlen, die auf allen Fällen
  bleiben in der Tabelle des Auswerters.

## §31 Konrads Wünsche vom 2026-11-19: Editor, Teamname, 404, Tests, Pyodide

**Seit dem 2026-11-19, 00:50 im Netz** (§31.6), bis auf die Fragen, die nur eine Antwort wollten.

### §31.1 Die Seite „Entwickeln“

Konrad: „‚Das kleinste gültige Modell‘ auf der Entwickeln-Seite hat einen Scrollbalken, weil die
docstrings zu lang sind […] besser innerhalb des Beispielcodes einen Button zum kopieren, der
dann direkt das Beispiel einsetzt, wenn das Textfeld noch leer ist (und ansonsten ins clipboard
legt). […] Auch möchte ich ‚pass‘ benutzen wenn ich def train als stub anlege.“ Und: „Im
Entwickeln-Modus muss es sich etwas mehr nach REPL IDE anfühlen. Ctrl+Enter muss ‚Trainieren und
vorhersagen‘ auslösen, und der Button gehört auch direkt dadrunter.“

- **Das Beispiel** hat kurze Docstrings (keine Zeile über 60 Zeichen, kein Scrollbalken bei
  üblicher Breite) und `pass` im Rumpf von `train`.
- **„Kopieren“ sitzt im Beispiel**, oben rechts: Ist der Editor leer, steht das Beispiel danach
  darin; steht dort schon Code, geht es in die Zwischenablage. Die Seite sagt, was geschah.
  Der alte Knopf „Beispiel einsetzen“ ist weg.
- **Strg+Enter** (auf dem Mac Cmd+Enter) im Editor startet den Lauf. Der Knopf steht direkt
  unter dem Editor, darunter Stand, Ausgabe und Urteil; „Datei laden“ und „speichern“ folgen.

### §31.2 Der Teamname

Konrad: „My Teamname should be remembered somehow, I don't want to type it again and again“.
`web/remember.js` auf den Abgabeseiten: Der zuletzt abgeschickte Name liegt im `localStorage`
des Browsers und steht beim nächsten Mal im leeren Feld. Der Hinweis unter dem Feld sagt es.
Ein Datenschutztext sagt es noch nicht (`TODO.md`).

### §31.3 Die Tests zu Konrads Liste

| | Fall | Wo es geprüft ist |
|---|---|---|
| A | kaputte CSV zur Prüfung | `tests/test_parity.py`: jeder Fehler einzeln und tausend zufällig verdorbene Dateien, Validator gegen Auswerter; dazu die Kommandozeile |
| B | kaputte CSV zur Bewertung | `tests/test_service.py` (abgelehnt mit 422, nichts bleibt), `tests/test_workflow.py` und `tests/test_score.py` (bis auf die Seite) |
| C | gültige CSV zur Prüfung | `tests/test_parity.py`, die Beispielabgabe und jede erzeugte Datei |
| D | gültige CSV zur Bewertung | `tests/test_workflow.py` (Formular, Worker, Auswerter, Bestenliste, auch mit `curl`), `tests/test_deploy.py` aus den ausgelieferten Dateien |
| E | kaputter Code | `tests/test_run.py`: Syntaxfehler, fehlende Funktion, falscher Typ, falsche Form, Ausnahme mit Zeile |
| F | gültiger Code | `tests/test_run.py` (Beispiel, Ratemodell), `tests/test_npkernels.py` (ein Modell lernt in Pyodide) |
| G | Endlosschleife | **nur von Hand**: Zeitgrenze auf 4 s gestellt, „Nach 4 Sekunden abgebrochen“, die Seite blieb bedienbar |
| H | Zugriff aufs Internet | `tests/test_run.py` für Pythons eigenen Weg (kein Socket in Pyodide); **von Hand** für `fetch`: die CSP des Workers sperrt, keine Anfrage verlässt den Rechner |
| I | Notebook-Zeilen wie `!pip` | `tests/test_run.py`: Die Datei lädt nicht, `SyntaxError` |

**Was fehlt:** ein Test mit einem echten Browser. A, C und F sind an Kern und Läufer geprüft,
nicht an den Skripten der Seiten; G und H hängen ganz am Browser. Das Depot hat keinen Browser
in seinen Tests (`TODO.md`).

### §31.4 Ein neueres Pyodide?

Konrads Frage, ob eine aktuelle Fassung „große Speedups“ brächte. Nachgesehen am 2026-11-19:
Aktuell ist Pyodide 314.0.8 (Python 3.14.2, Emscripten 5.0.3, numpy 2.4.6; sqlite3 steckt dort
in der Standardbibliothek). Wir haben 0.26.4 (Python 3.12.1, numpy 1.26.4).

- **Gemessen, als Näherung auf diesem Rechner ohne WebAssembly:** dasselbe Netz, derselbe Code,
  0,103 s je Schritt mit Python 3.12 und numpy 1.26, 0,093 s mit Python 3.13 und numpy 2.5.
  Das ist ein Zehntel.
- **Warum nicht mehr:** Beim kleinen Netz kostet tinygrads Planung in reinem Python drei
  Viertel der Zeit, und ein neuerer Interpreter ist darin ein wenig schneller, nicht vielfach.
  Beim Faltungsnetz kostet numpys Indizieren, das sich zwischen den Fassungen kaum bewegt.
- **Wo es mehr sein könnte:** bei großen Matrixprodukten, falls numpy dort gegen ein BLAS mit
  SIMD gebaut ist. Ob das in 314 so ist, hat die Suche nicht geklärt.
- **Was es kostet:** tinygrad 0.14.0 und der Shim sind unter Python 3.14 nicht erprobt, die
  Gegenprobe (§28.3) müsste neu bestehen, und `code.konradvoelkel.com` bliebe bei 0.26.4.

Messen im Browser heißt die Distribution herunterladen; das wartet auf Konrads Wort.

### §31.5 Die 404-Seite

Konrad: „Mach: Eigene 404-Seite in beiden Sprachen.“ Der Bau schreibt `/404.html` und
`/en/404.html`: was geschehen ist, in der Sprache der Seite, und ein Weg zur Startseite; alles
mit absoluten Pfaden, weil der Server sie unter der gefragten Adresse ausgibt. Die Rolle
gibt sie über `handle_errors` aus (Server-Repo `51f0d1d`): unter `/en/…` und
`/<wettbewerb>/en/…` die englische, sonst die deutsche, und nur, wenn die Datei liegt.
`/api/*`, die Moderationsseite und Punktdateien behalten die nackte Antwort.

### §31.6 Ausgeliefert am 2026-11-19, 00:50

Auf Konrads „Ja, alles drei“ (committen, pushen, ausliefern): Commit `1c5bbf8`, CI grün,
beide Probeläufe, dann `site/deploy-app.sh` (00:50:04 bis 00:50:17; `compete-web` und
`compete-mod` neu gestartet, `compete-score` einmal gelaufen) und `site/deploy.sh`
(00:50:51). Hinaus gingen damit auch die Bestenliste aus §30 und die zwei Stil-Commits.

Gemessen danach, von außen:

- **36 von 39 Dateien** aus `dist/` kommen Byte für Byte (die acht von Pyodide nach
  Länge). Die drei anderen rendert der Auswerter: beide Wettbewerbsseiten und
  `leaderboard.json`; sie weichen vom Bau nur in den Zeilen der Bestenliste und im Satz
  zur letzten Abgabe ab.
- **Die Bestenliste** trägt `n_shown: 2000` neben `n_test: 4000`, also hat der neue
  Auswerter sie geschrieben. Im Depot der Abgaben liegen vier Abgaben zweier Teams,
  alle mit `code/model.py` und `UMGEBUNG.md`, eingereicht zwischen dem 2026-11-18, 23:54
  und dem 2026-11-19, 00:34 (Ortszeit), also vor diesem Ausliefern: Den Weg von
  „Entwickeln“ bis zur Abgabe hat im Netz jemand benutzt, nicht die Sitzung. Die Dateien
  hat sie nicht geöffnet.
- **Die 404-Seiten:** `/gibt-es-nicht` und `/geomforms1/gibt-es-nicht` geben die
  deutsche Seite mit Status 404, `/en/…` und `/geomforms1/en/…` die englische. Die
  Route der Rolle war zu diesem Zeitpunkt also schon im Netz.
- **„Entwickeln“ im Netz, in Chromium:** „Kopieren“ setzt das Beispiel in den leeren
  Editor (479 Zeichen, kein Scrollbalken bei 1 000 Pixeln Breite), Strg+Enter startet
  den Lauf, fertig nach 3,5 s, die Datei ist gültig, die Übergabe liegt bereit. Die
  Abgabeseite lädt `remember.js`; abgeschickt hat die Sitzung nichts.
- `/api/health` gibt von außen 404, wie es soll (§19: Caddy reicht nur `POST` durch).

## §32 Daten ansehen, Platz 1 auf der Startseite, „Einreichen“ (2026-11-19)

**Seit dem 2026-11-19, 01:36 im Netz** (§32.7), mit den zwei Zeilen der Rolle `compete`,
die dazu gehören (§32.5).

### §32.1 Die Bilder ansehen

Konrad: „Bei ‚Daten‘ will ich eigentlich auch die Bilder angucken können, am liebsten erstmal
eine schnell geladene Vorschau aber dann auch einen Browser durch alle Daten (mit Label) und es
fehlt mir eine Erklärung zum Format der Daten (npz?) oder hab ich die überlesen?“

**Überlesen, und das lag an der Seite:** Die Erklärung stand weit unten auf der Wettbewerbsseite
unter „Die Bilder“, und das Panel „Daten“ hatte nur zwei Links zum Herunterladen.

- **Die Vorschau** sind zwei kleine PNG-Dateien, eine je Klasse, mit den ersten zwölf
  Trainingsbildern dieser Klasse in der Reihenfolge der Datei (`preview_sheet()` in
  `tools/sitelib.py`, `preview_files()` in `evaluate.py`; je rund 7 kB). Sie stehen im Panel
  „Daten“ der Wettbewerbsseite in ihrer eigenen Größe und auf der Datenseite doppelt so groß.
  Zwischen den Bildern ist das Blatt durchsichtig; die Größe hängt nicht von den Daten ab,
  weil auch der Auswerter die Seite rendert und dafür keine Bilder liest. Gezeigt werden nur
  Trainingsbilder: Ein Testbild neben einer Klasse wäre eine Antwort.
- **Die Datenseite** (`/<slug>/data/`, `data_page()`): Vorschau, die zwei Dateien (die
  Bilddatei mit ihrer Größe), was ein Bild zeigt, das Format der Datei und der Browser. Das
  Format sagt jetzt, was eine `.npz` ist (ein ZIP mit einer `.npy` je Feld), und nennt je Feld
  Form und Typ. Die Wettbewerbsseite behält den Absatz, was ein Bild zeigt, und verweist für
  alles andere hierher (`PICTURES`, `DATA_TEXT` in `evaluate.py`).
- **Der Browser durch alle Bilder** ist `web/browse.js`. Er lädt auf einen Knopf hin dieselbe
  Datei, die man herunterlädt (9,3 MB), liest sie im Browser (das ZIP-Verzeichnis, jedes Feld
  mit `DecompressionStream`, den Kopf der `.npy`) und zeichnet je Seite 120 Bilder, jedes mit
  seinem Index und, im Trainingssatz, seiner Klasse. Wählbar sind der Satz (Training, Test),
  die Klasse und ein Index, zu dem die Seite springt; ein Klick vergrößert ein Bild auf das
  Dreifache. Bei den Testbildern steht nur der Index: der `index` der Abgabe.
- **Verworfen: alle Bilder vorab als Bildtafeln bauen.** Das ginge ohne Skript und ohne Zeile
  in der Rolle, wären aber rund 10 MB mehr im Baum (und in der Sicherung), 160 Seiten und eine
  zweite Fassung der Daten neben der Datei. Das Skript liest die eine Datei, die es ohnehin
  gibt.

**Festlegungen der Sitzung:** die Adresse `/<slug>/data/` neben den Dateien; zwölf Bilder je
Klasse in der Vorschau; der Browser lädt erst auf den Knopf (die Datei ist groß, und wer nur das
Format lesen will, soll sie nicht laden); 120 Bilder je Seite; auf der Startseite bleibt
„Daten“ ein Link und führt jetzt auf die Datenseite. `COMPETITION` nennt dafür die Größe eines
Bildes (`picture`) und die Klassen in Worten (`class_names`); der Bau hält die Datei an die
Größe (`check_public_data()`).

### §32.2 Die Startseite nennt den ersten Platz

Konrad: „Auf https://compete.konradvoelkel.com/ könnte gut die bestplatzierte Abgabe namentlich
erwähnt werden und ein Link auf ‚Bestenliste‘ dabei stehen. Rechts neben ‚Abgeben‘ was wir
‚Einreichen‘ nennen sollten. Auch sollte ‚Entwickeln‘ so Button-mäßig aussehen wie
‚Einreichen‘.“

- Die Karte des Wettbewerbs hat jetzt in einer Reihe: „Daten“ (Link), „Entwickeln“ und
  „Einreichen“ (beide als Knopf) und am Ende „Platz 1: *Team* · Bestenliste“. Der Link führt
  auf `/<slug>/#board`. Ohne gültige Abgabe steht dort nur der Link.
- **Den Namen kennt nur der Auswerter.** Die Startseite hat kein Skript, und der Bau bei
  Konrad kennt die Bestenliste nicht mehr (§30.4). Also schreibt `service/score.py` nach jedem
  Lauf auch die Startseiten in seinen Baum (`home_files()` in `tools/build.py`, eine Definition
  für Bau und Auswerter, ein Test hält beide Byte für Byte gegeneinander). Nur nach einem Lauf,
  in dem jeder Wettbewerb ausgewertet wurde: Die Startseite sagt nie weniger als die
  Bestenliste. Was der Bau ausliefert, ist der Rückfall darunter und nennt keinen Namen.
- Der Teamname ist fremder Text: Er geht durch `esc()`, und geschweifte Klammern in ihm sind
  keine Platzhalter (Test).

### §32.3 „Einreichen“ statt „Abgeben“

Das Verb heißt auf den deutschen Seiten überall „einreichen“: Panel, Seitentitel, Knopf des
Formulars, Krümelpfad, die Regelsätze, die Spalte „Eingereicht“. **Das Hauptwort bleibt
„Abgabe“** (Konrad nennt sie selbst so), also auch „Zur Abgabe“ und „Format der Abgabe“.
Englisch ändert sich nichts. Die Nutzungsbedingungen benutzen das Verb nicht und bleiben in
ihrer Fassung.

### §32.4 Datenschutz

Der Teamname des ersten Platzes steht jetzt auch auf der Startseite; der Datenschutztext sagt
es mit einem Satz (`texte/datenschutz-abgabe-an.html`). Die Nutzungsbedingungen sagen
„Öffentlich sind der Teamname, die Kennzahlen und der Zeitpunkt auf der Bestenliste“: Das
deckt den Namen, nennt die Startseite aber nicht. Geändert ist dort nichts, weil jede Änderung
eine neue Fassung ist (`CLAUDE.md` Nr. 20); ob der Satz so reicht, ist Konrads Lesart.

### §32.5 Was die Rolle `compete` dafür braucht

1. **Die Zeile der Prüfseiten auf `/*/data/` und `/*/*/data/`.** Die Datenseite lädt ein
   Skript (`/assets/browse.js`), und das holt die Bilddatei mit `fetch` von derselben Herkunft:
   `script-src 'self'; connect-src 'self'`, kein Formular. Die Dateien daneben
   (`/<slug>/data/*.npz`, `*.png`, `*.csv`) trifft das Muster nicht. Ohne die Zeile läuft das
   Skript nicht, und der Block mit dem Browser bleibt verborgen: Die Seite ist dann ganz, nur
   ohne das Durchblättern.
2. **`/` und `/en/` aus dem Baum des Auswerters**, wenn die Datei dort liegt, wie heute die
   Seiten des Wettbewerbs (`tools/build.py --board-files` nennt sie jetzt mit). Ohne das
   liefert Caddy die Startseite aus dem Bau, ohne Namen.

`tools/dev.py` spiegelt die erste Zeile. Die Server-Sitzung hat beides gebaut (Server-Repo
`8f08b37`); im Netz war es beim Nachmessen nach dem Ausliefern schon (§32.7).

### §32.6 Was geprüft ist

- **Tests:** der Leser von `web/browse.js` unter Node gegen NumPy (die ausgelieferte Datei
  Feld für Feld und Byte für Byte, ein ungepacktes Archiv, breitere Zahlen, kaputte Dateien);
  die Vorschau Pixel für Pixel; die Datenseite mit allem, was ihr Skript braucht; die
  Startseite mit und ohne Namen; der Auswerter schreibt die Startseiten und lässt sie stehen,
  wenn ein Lauf nichts auswertet; ein Tor für Bilder anderer Größe.
- **Im Browser, lokal, in Chromium:** Startseite, Panel und Datenseite bei 1000 und 375 Pixeln
  Breite ohne Querbalken; „Alle Bilder laden“, Blättern, der Filter nach Klasse, der Sprung zu
  einem Index, das Vergrößern, der Wechsel zu den Testbildern. Ein Trainings- und ein Testbild
  im Browser haben dieselbe Pixelsumme wie in NumPy, die ersten Labels stimmen.
- **Nicht gesehen:** Firefox und Safari; ein echtes Handy; der Fall, dass die Rolle das
  Skript sperrt (der Block mit dem Browser ist verborgen, bis das Skript ihn zeigt; gesehen
  ist das nicht, und im Netz kommt er nicht mehr vor).
- **Was ein Browser dafür können muss:** `DecompressionStream` mit dem Format `deflate-raw`.
  Die Schnittstelle gibt es nach web.dev in Chrome seit 80, in Firefox seit 113 und in Safari
  seit 16.4, das Format in Chromium seit 103 (caniuse). Ob Firefox und Safari das Format von
  ihrer ersten Fassung an können, ist nicht bis zur Tabelle nachgeschlagen. Ein Browser, der es
  nicht kann, bekommt den Satz, dass er die Datei nicht entpacken kann, und den Hinweis auf das
  Herunterladen.

### §32.7 Ausgeliefert am 2026-11-19, 01:36

Auf Konrads „Ja, alles drei“: Commit `07659e2`, CI grün, beide Probeläufe, dann
`site/deploy-app.sh` (01:35:56 bis 01:36:09; `compete-web` und `compete-mod` neu gestartet,
`compete-score` einmal gelaufen) und `site/deploy.sh` (01:36:39).

Gemessen danach, von außen:

- **39 von 44 Dateien** aus `dist/` kommen Byte für Byte (Pyodide nach Länge). Die fünf
  anderen schreibt der Auswerter: die zwei Startseiten, die zwei Wettbewerbsseiten und
  `leaderboard.json`. Die Startseiten weichen vom Bau nur in „Platz 1: Chaos“ ab („First
  place: Chaos“), die Wettbewerbsseiten nur in den Zeilen der Bestenliste und im Satz zur
  letzten Abgabe. Also kommen `/` und `/en/` schon aus dem Baum des Auswerters.
- **Die CSP:** `/geomforms1/data/` und `/geomforms1/en/data/` tragen die Zeile der
  Prüfseiten; die Bilddatei, die Vorschaubilder und `/assets/browse.js` die enge.
- **Im Browser, in Chromium, auf der Seite im Netz:** beide Vorschaubilder geladen; „Alle
  Bilder laden“ zeigt 120 Bilder, „Seite 1 von 137 (16384 Bilder)“; die ersten vier Labels und
  die Pixelsumme eines Bildes stimmen mit NumPy; keine Meldung in der Konsole.
- Im Depot der Abgaben liegen dieselben vier Abgaben wie um 00:50: Seit dem Ausliefern hat
  niemand eingereicht, das Formular unter dem neuen Wort „Einreichen“ ist im Netz also nicht
  abgeschickt worden.

### §32.8 Die Knöpfe stehen unter den Überschriften

Konrad, am selben Morgen: „Mach die Buttons in den drei Spalten noch jeweils direkt unter die
Überschrift, sodass das einheitlicher arrangiert wirkt.“ Jedes Panel der Wettbewerbsseite hat
jetzt dieselbe Reihenfolge: Überschrift, Knopf, dann der Satz und die weiteren Links
(`options()` in `tools/sitelib.py`). Nebeneinander stehen die drei Knöpfe damit in einer Zeile;
gemessen lokal in Chromium bei 1 000 Pixeln Breite, alle drei auf derselben Höhe. Ein Test hält
die Reihenfolge.

**Seit dem 2026-11-19, 02:31 im Netz**, auf Konrads „Ja, alles drei“: Commit `b7ef4c9`, CI grün,
beide Probeläufe, `site/deploy-app.sh` (02:30:18 bis 02:30:31, der Auswerter ist einmal
gelaufen) und `site/deploy.sh` (02:31:01). Von außen gelesen: Beide Wettbewerbsseiten, die der
Auswerter rendert, tragen die neue Reihenfolge und weiter beide Zeilen der Bestenliste; 38 von
43 Dateien kommen Byte für Byte, die fünf anderen schreibt der Auswerter. Im Browser ist die
Seite im Netz danach nicht angesehen.

## §33 Pyodide 314.0.8: Python 3.14 und numpy 2.4 (2026-11-19)

Konrad, auf die Frage aus §31.4: „Aktuell ist Pyodide 314.0.8 mit Python 3.14.2 und numpy 2.4.6;
Heisst das, die wären miteinander kompatibel in die Anwendung auszuspielen? Wenn ja, dann nichts
wie los!“

**Ja, und umgestellt; seit dem 2026-11-19, 02:08 im Netz** (§33.5). Die drei gehören zu einer Distribution. Offen war, ob tinygrad 0.14.0,
der Shim und das Rechenwerk darunter laufen; das ist geprüft (§33.3). Der Shim ist dasselbe
Archiv mit demselben Pin.

### §33.1 Was sich an den Dateien ändert

| | 0.26.4 | 314.0.8 |
|---|---|---|
| Python | 3.12.1 | 3.14.2 |
| numpy | 1.26.4, Rad 12,0 MB | 2.4.6, Rad 3,0 MB |
| sqlite3 | eigenes Paket, 1,5 MB | Teil der Standardbibliothek |
| Lader | `pyodide.js` (klassisch) | `pyodide.mjs` (Modul) |
| Interpreter | `pyodide.asm.js` | `pyodide.asm.mjs` |
| erstes Laden | 29 MB | 18 MB |

**Woher:** das npm-Paket `pyodide` 314.0.8 (`npm pack`, die Prüfsumme der Registry
nachgerechnet), das Rad von numpy vom CDN des Projekts, sein Hash steht in der Lock-Datei aus dem
Paket. Die fünf Dateien des Kerns sind auf npm und auf dem CDN dieselben Bytes. Die Fassung
ist vom 2026-11-13 und die, auf die `latest` zeigt. Die alte Distribution liegt lokal unter
`vendor/pyodide-0.26.4/`.

### §33.2 Pyodide 314 läuft nur in einem Modul-Worker

Der Lader prüft, ob `importScripts()` geht, und bricht dann mit „Classic web workers are not
supported“ ab. **Bei uns fiel das zuerst nicht auf:** Die Probe lädt ein `data:`-Skript, und das
sperrt die CSP des Workers. Pyodide hielt den klassischen Worker deshalb für einen Modul-Worker
und lief an, mit einer CSP-Meldung in der Konsole bei jedem Lauf. Darauf steht nichts.

- `web/develop.js` startet den Worker mit `{ type: 'module' }`; `web/runner.js` erkennt seine
  Schale an `WorkerGlobalScope` und lädt `pyodide.mjs` mit `import()`, im Browser wie unter
  Node. `pyodide.js` wird nicht mehr ausgeliefert.
- **`packageBaseUrl` wird gesagt, und als ganze Adresse.** Pyodide hängt den Dateinamen eines
  Pakets mit `new URL()` daran; mit dem Pfad `/pyodide/` scheiterte das, und numpy fehlte. Ohne
  die Angabe nimmt Pyodide unter Node für ein fehlendes Paket ein CDN. Im Browser prüft es das
  Rad gegen den Hash der Lock-Datei.
- An der CSP ändert sich nichts: Auch ein Modul-Worker wird an der Zeile gemessen, mit der sein
  Skript kam, und `import()` von der eigenen Herkunft deckt `script-src 'self'`. Die Rolle muss
  `.mjs` als JavaScript ausliefern, sonst lädt der Browser das Modul nicht (§33.4).

### §33.3 Geprüft

- **Die Gegenprobe des Rechenwerks** (§28.3), dreimal: nativ unter Python 3.14 mit numpy 2.4.6,
  in Pyodide 314.0.8 unter Node, und in der Testsuite. Jedes Mal 22 Fälle, 550 Kernels mit
  numpy, keiner falsch, keiner beim Emulator; die sechs Fälle ohne Summe von Kommazahlen Bit
  für Bit.
- **Dasselbe Modell, dieselben Vorhersagen:** Das Netz 1024-64-2 (Adam, Batch 256, drei
  Durchgänge) gibt unter beiden Distributionen dieselbe `submission.csv`, Byte für Byte.
- **Die Tests mit echten Läufen** (Beispiel, Ratemodell, Absagen der Schnittstelle,
  Notebook-Zeilen, Netz) bestehen unverändert; 564 Tests insgesamt.
- **Im Browser, lokal, in Chromium:** der Modul-Worker startet, keine Meldung in der Konsole,
  das Vergleichsmodell ist nach 41,6 s fertig, die Datei gültig. Ein Modell, das mit
  `pyodide.http.open_url` ins Netz greift, scheitert an `connect-src 'self'`; keine Anfrage
  verlässt den Rechner.

### §33.4 Gemessen: ein Zehntel, nicht mehr

Unter Node, derselbe Rechner, dasselbe Modell, nacheinander:

| | 0.26.4 | 314.0.8 |
|---|---|---|
| drei Durchgänge | 14,3 + 12,9 + 13,7 = 40,9 s | 13,2 + 11,5 + 12,0 = 36,7 s |
| 4 000 Vorhersagen | 0,3 s | 0,3 s |

Das ist die Größenordnung aus §31.4, kein „großer Speedup“: Die Zeit kostet tinygrads Planung
in reinem Python, und die ist unter 3.14 ein wenig schneller. Im Browser sind es 14,5 + 12,7 +
12,7 s; die Zahl ist mit verdecktem Fenster gemessen und mit den 12 s aus §28.4 nicht zu
vergleichen. Die Sätze der Seite zur Geschwindigkeit bleiben, wie sie sind. **Der spürbare
Gewinn ist das Laden:** 18 statt 29 MB beim ersten Mal.

**Nicht geprüft:** Firefox und Safari. Modul-Worker gibt es in Chrome seit 80 (web.dev); für
Safari (wohl 15) und Firefox (wohl 114) ist die Fassung nicht bis zur Tabelle nachgeschlagen,
und gesehen ist es in keinem von beiden. Das Faltungsnetz ist nicht neu gemessen.
`code.konradvoelkel.com` bleibt bei 0.26.4 und ist davon nicht berührt.

### §33.5 Ausgeliefert am 2026-11-19, 02:08

Auf Konrads „Wenn ja, dann nichts wie los!“: Commit `3ec5bff`, CI grün, beide Probeläufe, dann
`site/deploy-app.sh` (02:07:38 bis 02:07:51; `compete-web` und `compete-mod` neu gestartet,
`compete-score` einmal gelaufen) und `site/deploy.sh` (02:08:21 bis 02:08:25). Der Probelauf
zeigte den Tausch: vier Dateien gelöscht (`pyodide.js`, `pyodide.asm.js`, das Rad von numpy
1.26.4, `sqlite3-1.0.0.zip`), drei neue, drei geänderte.

Gemessen danach, von außen:

- **38 von 43 Dateien** aus `dist/` kommen Byte für Byte (`pyodide.mjs` und `pyodide.asm.mjs`
  mit ihrem Hash, die übrigen von Pyodide nach Länge); die fünf anderen schreibt der Auswerter.
- **Der Server liefert `.mjs` als `text/javascript; charset=utf-8`**, mit `nosniff`. Daran
  hängt der Lauf: Ein Modul unter einem anderen Typ lädt der Browser nicht. `/assets/runner.js`
  trägt weiter die Zeile mit `'wasm-unsafe-eval'`; `/pyodide/pyodide.js` gibt 404.
- **Im Browser, in Chromium, auf der Seite im Netz:** Die Seite nennt Pyodide 314.0.8 und
  18 MB. Ein Netz 1024-64-2 mit einem Durchgang meldet `python 3.14.2 numpy 2.4.6`, braucht
  14,0 s für den Durchgang und 16,3 s insgesamt, 1 428 Kernels mit numpy, keiner beim
  Emulator; die Datei ist gültig, die Übergabe liegt bereit, die Konsole ist leer.

## §34 „Wie dein Code evaluiert wird“ auf der Seite „Entwickeln“ (2026-11-19)

Konrad: „Im Editor sollte es zusätzlich zum ausklappbaren ‚Was dein Code können muss‘ auch noch
‚Wie dein Code evaluiert wird‘ geben, wo genau die Zeilen stehen, mit denen der eingereichte
Code ausgeführt wird, sowie die Zeile uv run --with Code, das lokal zu reproduzieren, sowie das
Evaluationsskript (vereinfacht) um die zwei Arrays zu vergleichen und Accuracy zu berechnen.“

**Seit dem 2026-11-19, 08:26 im Netz** (§34.4).

### §34.1 Was der Aufklapper zeigt

Er steht zwischen „Was dein Code können muss“ und dem Editor (`evaluated()` in
`tools/sitelib.py`):

1. **Die Zeilen, mit denen ein Modell läuft** (`run_script()`): Bilder laden, die drei
   Tensoren, `model.train(...)`, `model.predict(...)`, die Datei schreiben. Es sind die Zeilen
   aus `web/harness.py`, mit den Werten des Wettbewerbs an der Stelle seiner Konstanten und ohne
   seine Prüfungen der Rückgabe; der Satz darüber sagt, was davor und danach geprüft wird, und
   verlinkt das ganze Skript (`/assets/harness.py`, das ohnehin ausgeliefert wird).
2. **Der Befehl für den eigenen Rechner:** `uv run --with numpy --with torch run.py`, mit dem
   echten PyTorch. Die Pakete liest `uv_line()` aus den Importen des Skripts. Dazu ein Satz,
   dass im Browser nur eine Teilmenge von PyTorch rechnet und Zufallszahlen anders ausfallen.
3. **Wie die Datei bewertet wird** (`score_script()`): Auf dem Server läuft der Code nicht;
   verglichen wird `submission.csv` mit den verborgenen Klassen. Vereinfacht zu fünf Zeilen
   mit polars: beide Dateien nach `index` ordnen, vergleichen, Mittelwert. `labels.csv` steht
   für die verborgene Datei; ihr wirklicher Ort wird nicht genannt.
4. **Was man ohne die Labels tun kann:** einen Teil der Trainingsbilder zurückhalten, und der
   Befehl `uv run --with polars score.py`.

**Festlegungen der Sitzung:** Das lokale Skript schreibt die Datei wie der Harness von Hand und
braucht deshalb nur numpy und torch; die Namen `run.py`, `score.py` und `labels.csv`; die
Skripte tragen keine Kommentare, damit sie in beiden Sprachen dieselben sind; der Aufklapper
sagt die Bestenliste (Hälfte gezeigt, nach allen gereiht) mit einem eigenen Satz.

### §34.2 Woran die zwei Skripte hängen

Eine zweite Niederschrift dessen, was der Harness tut, wäre nach `CLAUDE.md` Nr. 32 genau das,
was es nicht geben soll. Deshalb vier Tests:

- Jede Zeile des gezeigten Skripts, die dem Modell etwas übergibt, **steht in
  `web/harness.py`**, mit dessen Konstanten an der Stelle der Werte; ebenso die Zeilen, die die
  Datei schreiben.
- Das Skript läuft auf dieser Maschine neben einem Modell und **schreibt dieselbe Datei wie der
  Harness in Pyodide** (hier mit dem Shim als `torch`, weil das echte PyTorch keine
  Abhängigkeit des Depots ist). Das Modell prüft dabei selbst, was es bekommt: Typen, Form,
  Wertebereich.
- Das Vergleichsskript **gibt die Accuracy des Auswerters aus**, für eine Abgabe mit
  durcheinandergewürfelten Zeilen.
- Die zwei Befehle nennen genau die Pakete, die die Skripte importieren.

### §34.3 Mit dem echten PyTorch

Von Hand, ohne etwas herunterzuladen: `run.py` mit dem Ratemodell und der echten Bilddatei
unter PyTorch 2.13.0 (Python 3.12, numpy 1.26.4, aus einer auf dieser Maschine vorhandenen
Installation) schreibt dieselbe `submission.csv`, Byte für Byte, wie der Harness in Pyodide
314. **Nicht ausgeführt** ist die Zeile `uv run --with numpy --with torch run.py` selbst: Sie
lädt PyTorch herunter. Im Browser (Chromium, lokal) steht der Aufklapper an seinem Platz, bei
1 000 Pixeln Breite ohne Rollbalken in den Skripten; bei 375 Pixeln rollen die Skripte in
ihrem Kasten, die Seite nicht.

### §34.4 Ausgeliefert am 2026-11-19, 08:26

Auf Konrads „Commit, push, deploy“: Commit `6f459da`, CI grün, beide Probeläufe, dann
`site/deploy-app.sh` (08:25:58 bis 08:26:11) und `site/deploy.sh` (08:26:41). Von außen: 38 von
43 Dateien Byte für Byte, die fünf anderen schreibt der Auswerter; die Seite im Netz trägt den
Aufklapper mit beiden Skripten und beiden Befehlen (aus ihrem HTML gelesen, nicht im Browser
angesehen).

## §35 Die Dokumente aufgeräumt (2026-11-19)

Konrad: „konsolidiere die Dokumentation, insb. Todo Liste, denn manches ist doch schon durch.“

`TODO.md` ist neu geschrieben, nicht ergänzt. Vorher nachgemessen: die Seite im Netz, das
Depot der Abgaben, und das Server-Repo (nur gelesen). **Heraus, weil erledigt:**

- `/api/health` in der Wache des Servers (dort seit dem 2026-11-17, 22:39).
- Der Mülleimer der Moderationsseite im Netz und der Worker nach der Uhr (Server-Repo B43,
  seit dem 2026-11-18, 04:13 und 03:46); damit auch „der Stand im Netz hinkt nach dem
  Verwerfen“.
- „Die Moderationsseite im Netz ansehen“ (Konrads Angabe vom 2026-11-18, er hat sie benutzt)
  und die Frage, ob die Labels auf dem Server in die Sicherung kommen (entschieden: nein).
- Aus §14 die Punkte 2, 8 und 16, die dort schon als entschieden stehen.
- Das Ausliefern und die Zeilen der Rolle zu §32 und §34.

**Zusammengelegt:** die über sieben Punkte verstreuten Bitten, Festlegungen zu lesen; alles
zu den Rechtstexten; die vier Sätze „nur in Chromium gesehen“; was vor `STAGING=0` fehlt, steht
jetzt in einem eigenen Abschnitt. **Berichtigt:** 23 statt 19 Tests laufen nur mit
`vendor/pyodide/`; die Labels gibt es nicht mehr genau einmal (auch auf dem Server), den Seed
schon. **Neu aufgeschrieben**, weil es beim Durchgehen auffiel: „Höchstens fünf Abgaben je
Team“ setzt nur `tools/dev.py moderate --prune` bei Konrad durch; mit dem Abbau von
`tools/moderate.py` braucht das Verwerfen einen neuen Ort.

Dazu in `CLAUDE.md` und `README.md` berichtigt, was nicht mehr stimmte (die Moderationsseite
sei nicht im Netz; polars habe auf dem Server noch keine Datei gelesen; der Auswerter sei
gebaut, aber nicht im Betrieb; die Bestenliste entstehe aus der Tabelle von
`tools/moderate.py`), und in §14 den Stand nachgezogen.

## §36 Die Seite „Über“ (2026-11-19)

Konrad: „Es gibt ja auch noch gar keine ‚Über‘ Seite, wo z.B. erklärt wird, was da technisch
passiert, und z.B. welche Version von numpy im Browser läuft .. und was halt auch nicht läuft.“

**Seit dem 2026-11-19, 10:16 im Netz** (mit §38). `/ueber/` und `/en/about/` (`about_page()` in
`tools/sitelib.py`), im Fuß jeder Seite verlinkt. Vier Teile: der Weg einer Abgabe, was im
Browser läuft, was nicht läuft, was auf dem Server läuft.

- **Jede Fassung kommt aus `tools/pyodide_files.py`** und aus der Lock-Datei der ausgelieferten
  Distribution (Pyodide, Python, numpy, tinygrad, die Megabytes), die Zeitgrenze aus
  `tools/rules.py`. Kein Satz trägt eine Zahl von Hand; ein Test hält das.
- **Die Seite sagt nichts über das, was es nicht gibt:** ohne `PYODIDE` kein Wort zu Pyodide
  und torch, ohne `SUBMIT` kein Server, der ein Formular annimmt.
- **Zwei Sätze hängen an der Rolle des Servers:** „ein privates Depot bei GitHub“ und „ein
  eigener Prozess ohne Netzzugang“ (nachgelesen in der Rolle: `PrivateNetwork=yes`,
  `IPAddressDeny=any` an `compete-score`). Wer eines davon ändert, ändert den Satz.
- **Festlegungen der Sitzung:** die Adressen `/ueber/` und `/en/about/`; die Seite gilt für
  die ganze Website und nennt keinen einzelnen Wettbewerb; „Was nicht läuft“ als Liste von
  sechs Punkten. Im Browser angesehen ist sie nicht, nur ihr Text gelesen.

## §37 PyTorch im Browser: was es außer dem Shim gibt (2026-11-19)

Konrads Frage, mit vier Links: ob wir besseres PyTorch anbieten können als den Shim über
tinygrad. Zuerst nur gelesen; gemessen dann auf Konrads Wort (§37.4). **Die Wahl ist Konrads.**

### §37.1 Was die Links sagen

- **pyodide/pyodide-recipes#193** (offen seit 2021): Pyodide selbst liefert kein PyTorch und
  will es nicht pflegen („Maintaining torch here would be a huge burden“, 2026-07-19). Zwei
  Hinweise aus dem Sommer 2026: der Bau von mmtftr (unten), und ein PyTorch in JupyterLite
  über emscripten-forge (anutosh491, 2026-09-03, mit Autograd und `torch.compile`), das ein
  anderes Laufzeitsystem ist als Pyodide.
- **mmtftr/pyodide-pytorch**: das echte PyTorch 2.13.0 als WebAssembly-Rad, 27,3 MB, gebaut
  für Pyodide 314.0.2, CPython 3.14.2, `pyemscripten_2026_0_wasm32` (unsere Plattform; wir
  haben 314.0.8). Letzte Fassung r7 vom 2026-08-10, drei Sterne, MIT, ausdrücklich
  experimentell und inoffiziell. Ein Kern, keine Threads, kein `torch.compile`, kein
  functorch; ein enges WebGPU-Backend nur für Inferenz. Geprüft sind dort 654 ausgewählte
  Tests von PyTorch selbst (Formen, Typen, numpy, `linalg`); Training steht in den Beispielen,
  nicht in dieser Liste. Das Rad ist gegen `libopenblas` 0.3.28 gebaut, 314.0.8 bringt 0.3.31:
  außerhalb dessen, was dort geprüft ist.
- **torch-pyodide** (PyPI, celsowm): eine Nachbildung der PyTorch-Schnittstelle in Python über
  eine eigene JavaScript-Laufzeit mit WebGPU. 82 kB, 84 Fassungen zwischen dem 2026-05-17 und
  dem 2026-06-07, kein Stern, „MVP“. **Ohne WebGPU läuft nichts**, auch nicht
  `torch.tensor(...)`.
- **source-academy/py-slang#313**: eine Brücke von Python auf eine Tensor-Bibliothek in
  JavaScript (`@sourceacademy/torch` 0.1.0), aus dem Hauptzweig herausgenommen und „up for
  grabs“; `torch.cat` kann dort nur `dim=0`.

### §37.2 Die Optionen

| | Was | Dafür | Dagegen |
|---|---|---|---|
| A | **Beim Shim bleiben** (tinygrad 0.14.0 und das eigene Rechenwerk) | 18 MB; gegen den Emulator geprüft; keine neue Lieferkette; läuft heute | eine Teilmenge, Zufallszahlen anders als lokal; Faltungsnetze langsam (1,8 s je Schritt), der nächste Hebel wäre zu bauen (§28.5); jede fehlende Funktion ist unsere |
| B | **Das echte PyTorch als WebAssembly-Rad** (mmtftr, 2.13.0) an die Stelle des Shims | dieselbe Bibliothek wie auf dem eigenen Rechner: `run.py` und die Seite rechnen mit demselben Code; Faltungen in übersetztem C++; Shim und Rechenwerk entfallen | rund 34 MB mehr (Rad 27,3, sympy 4,6, `libopenblas` 2,2 und Kleines), also etwa 50 statt 18 MB beim ersten Laden; ein inoffizieller Bau einer Person, drei Monate alt; 27 MB fremder Binärcode auf unserer Seite und in unseren Tests unter Node; für 314.0.8 nicht geprüft |
| C | **Beides**: der Shim als Vorgabe, das echte PyTorch auf Wunsch | wer nur ein kleines Netz will, lädt 18 MB; wer mehr braucht, bekommt es | zwei Rechenwege mit zwei Sätzen von Eigenheiten zu erklären, zu testen und zu pflegen |
| D | **torch-pyodide** (WebGPU) | winzig; auf Geräten mit WebGPU vermutlich schnell | läuft nur mit WebGPU; ein sehr junges Einzelprojekt; wieder eine Nachbildung, nur eine andere |
| E | **Abwarten**: emscripten-forge, oder dass der Bau zu PyTorch selbst wandert | nichts zu pflegen | heute nichts, und emscripten-forge hieße, Pyodide zu ersetzen |

Die Brücke von Source Academy ist keine Option: Sie ist weniger als der Shim, den es schon gibt.

### §37.3 Was vor einer Entscheidung für B zu messen war

Gemessen in §37.4:

1. Lädt es in Pyodide 314.0.8, oder muss Pyodide auf 314.0.2 zurück (das hieße, §33 zu
   wiederholen)?
2. Wie lange dauert `import torch`, und welche der Abhängigkeiten braucht es dafür wirklich
   (sympy, networkx, jinja2, fsspec, filelock)? Pyodides Paket `networkx` zöge matplotlib nach.
3. Die zwei Vergleichsmodelle aus §28.4: das Netz 1024-64-2 (heute 12 s je Durchgang) und das
   Faltungsnetz (heute 1,8 s je Schritt). Geschätzt, nicht gemessen: deutlich schneller, das
   Faltungsnetz um eine Größenordnung.
4. Speicher im Browser, und Firefox und Safari.

**Empfehlung der Sitzung:** B messen, im Browser am lokalen Stand (dort ist fremder Code in
der Sandbox des Browsers, unter Node nicht). Wechseln, wenn es in 314.0.8 lädt und das
Faltungsnetz klar schneller ist; sonst bei A bleiben und den Hebel aus §28.5 bauen. C nur,
wenn die 50 MB zu viel sind.

### §37.4 Gemessen: das echte PyTorch im Browser (2026-11-19)

Auf Konrads „Ja, messen“. Geladen: das Rad `torch-2.13.0+pyodide314.0.2.r7` aus den Releases
von mmtftr/pyodide-pytorch (27,3 MB; sein SHA-256 `074e9991…` ist der veröffentlichte), dazu
die Pakete, die es verlangt, aus Pyodides CDN mit dem Hash unserer Lock-Datei und `filelock`
3.32.0 von PyPI mit dem dortigen Hash. Gemessen auf einer Versuchsseite am lokalen Stand in
Chromium: ein Modul-Worker wie auf „Entwickeln“, dieselben CSP-Zeilen wie die Rolle, unser
Pyodide 314.0.8. Nichts davon liegt im Depot oder ist ausgeliefert.

**Es läuft in unserem Pyodide 314.0.8**, obwohl für 314.0.2 gebaut. Das Rad bringt sein eigenes
`libopenblas` mit (`torch.libs/`), das in §37.2 befürchtete Problem mit Pyodides 0.3.31 gibt es
also nicht. `import torch` dauert 4,0 s, ein Thread, Autograd stimmt.

**Es braucht `'unsafe-eval'` am Skript des Workers.** Ohne bricht das Laden von `torch/_C.so`
ab („Evaluating a string as JavaScript violates the following Content Security Policy
directive“). Das ist die eine Zeile der Rolle, die sich ändern müsste. Was sie öffnet: Der Code
im Worker darf JavaScript aus Zeichenketten ausführen. Fremder Python-Code kann im Worker schon
heute jede JavaScript-Funktion aufrufen, die dort steht, und `connect-src 'self'` bliebe; der
Gewinn für einen Angreifer ist klein, aber es ist eine Lockerung, und die Seite selbst behielte
ihre Zeile.

**Von den acht verlangten Paketen braucht es zwei:** `typing-extensions` beim Import und `sympy`
(mit `mpmath`) beim ersten Optimierer, weil `torch.optim` `torch._dynamo` lädt. networkx, jinja2,
fsspec, filelock und setuptools hat keiner der Läufe geladen. Pyodides `networkx` zöge sonst
matplotlib nach.

| | Shim (heute) | echtes PyTorch im Browser | PyTorch nativ, ein Thread |
|---|---|---|---|
| erstes Laden | 18,4 MB | 48,5 MB | – |
| bis zum ersten Schritt | etwa 3 s | etwa 8 s (Pyodide 1,3, Pakete 0,5, Rad 1,8, Import 4,1) | – |
| Netz 1024-64-2, ein Durchgang (Batch 256) | 12,7 s | 2,1 s | 0,11 s |
| Faltungsnetz 8/16, ein Schritt (Batch 128) | 2,0 s | 0,13 s | 0,013 s |
| Faltungsnetz, ein Durchgang | rund 260 s | 16 s | 1,7 s |
| WebAssembly-Speicher nach beiden Netzen | nicht gemessen | 811 MB | – |

Der Shim beim Faltungsnetz ist unter Node mit Pyodide 314 gemessen, beim kleinen Netz in
Chromium (§33.4); die zwei anderen Spalten in derselben Stunde auf diesem Rechner.

**Es rechnet, was PyTorch rechnet.** Mit demselben Seed gibt das echte PyTorch auf diesem
Rechner (2.13.0, ein Thread) dieselben Verluste auf vier Stellen (0,6917, 0,693, 0,6906) und
dieselbe Trefferquote; beim Faltungsnetz weicht der zweite Durchgang in der dritten Stelle ab.
Damit ginge auch, was §34 nur verspricht: `run.py` auf dem eigenen Rechner und die Seite rechnen
mit derselben Bibliothek.

**Nicht gemessen:** das Laden über eine Leitung (gemessen ist vom eigenen Rechner); Firefox und
Safari; ein Handy, wo 811 MB zu viel sein können; ob der Speicher mit kleineren Batches sinkt.

**Empfehlung der Sitzung, nach der Messung:** Option B. Sechsmal schneller beim kleinen Netz,
vierzehnmal beim Faltungsnetz, und die Bibliothek, die die Vorlesung lehrt. Der Preis: 30 MB
mehr beim ersten Laden, `'unsafe-eval'` am Worker, der Bau einer Einzelperson als festgenagelte
Abhängigkeit (mit Hash, wie Pyodide), und ein Wechsel bricht Code, der auf Eigenheiten des Shims
baut. Das Rechenwerk (§28) und seine Gegenprobe würden überflüssig.

## §38 Das echte PyTorch auf „Entwickeln“ (2026-11-19)

Konrad, auf „Soll ich auf das echte PyTorch umstellen?“: „Ja, umstellen“. **Seit dem
2026-11-19, 10:16 im Netz** (§38.4), nach der Zeile der Rolle aus §38.2.

### §38.1 Was sich ändert

- **`tools/pyodide_files.py`** nagelt statt des Shim-Archivs das Rad
  `torch-2.13.0+pyodide314.0.2.r7-…whl` fest (`TORCH`, `TORCH_PIN` = der veröffentlichte Hash)
  und lädt als Pakete `numpy`, `typing-extensions`, `sympy` und `mpmath` (§37.4: mehr braucht
  ein Training nicht). `DOWNLOAD_MB` ist 48 statt 18. `--shim` ist weg.
- **`web/harness.py`** importiert nur noch numpy und torch; kein Rechenwerk, keine
  tinygrad-Schalter. `predict` darf einen Tensor zurückgeben, der noch am Gradienten hängt:
  Er wird mit `detach()` gelesen und, wenn er Kommazahlen trägt, wie bisher abgelehnt.
- **`web/runner.js`** lädt das Rad über Pyodide (`loadPackage` mit der Adresse, unter Node mit
  dem Pfad) und bricht ab, wenn ein Paket nicht lädt, statt das einem Modell anzulasten.
  `--kernels` und `--shim` sind `--torch`.
- **Weg:** `web/npkernels.py`, `tests/kernel_cases.py`, `tests/test_npkernels.py` (§28 bleibt
  als Geschichte). Die Probe, dass ein Modell lernt, steht jetzt in `tests/test_run.py`.
- **Das Skript für zu Hause** (§34) läuft im Test jetzt in Pyodide mit demselben PyTorch statt
  mit dem Shim auf dem Rechner, und der Befehl nagelt torch fest:
  `uv run --with numpy --with torch==2.13.0 run.py`.
- **Die Sätze** auf „Entwickeln“ und „Über“: das echte PyTorch mit Fassung und Herkunft, was
  nicht geht (`torch.cuda`, `torch.compile`, `torch.func`, torchvision), und die
  Geschwindigkeit.

### §38.2 Was die Rolle braucht

`'unsafe-eval'` in der Zeile von `/assets/runner.js`, sonst lädt `torch/_C.so` nicht (§37.4).
Angefragt bei der Server-Sitzung am 2026-11-19 mit Konrads Wortlaut; dort entscheidet er.
`tools/dev.py` spiegelt die neue Zeile, ein Test hält sie Zeichen für Zeichen. Die Seite selbst
behält ihre Zeile ohne eval, und `connect-src 'self'` bleibt: Ein Modell, das mit
`pyodide.http.open_url` ins Netz greift, scheitert weiter (am lokalen Stand in Chromium
gesehen, keine Anfrage verlässt den Rechner).

### §38.3 Geprüft

- Alle Tests, die ein Modell in Pyodide laufen lassen, mit dem echten PyTorch: Beispiel und
  Ratemodell, die Absagen der Schnittstelle (neu: ein Tensor mit Gradient), Notebook-Zeilen,
  das Netz, ein Modell lernt mit Adam und DataLoader, das Skript für zu Hause schreibt
  dieselbe Datei wie die Seite.
- **Am lokalen Stand in Chromium**, auf der echten Seite: ein Faltungsnetz mit einem
  Durchgang, Datei gültig, Übergabe mit `torch: 2.13.0+pyodide314.0.2.r7`, Konsole leer; die
  Netzsperre; die Seite „Über“.
- **Die Geschwindigkeit schwankt mit dem Zustand des Browsers.** Derselbe Durchgang des
  Faltungsnetzes brauchte am Vormittag 16 s, eine Stunde später 29 bis 31 s, auf der echten
  Seite wie auf der Versuchsseite, bei verdecktem Fenster. Die Sätze sagen deshalb „in unter
  einer Minute“ und „um ein Vielfaches langsamer als auf deinem Rechner“.

**Nicht geprüft:** Firefox, Safari, ein Handy.

### §38.4 Ausgeliefert am 2026-11-19, 10:16

Auf Konrads „Ja“, nachdem die Rolle die Zeile mit `'unsafe-eval'` seit 09:27:50 schickt
(Server-Repo `b423c6a`, auf sein Wort dort). Commit `9da0512`, CI grün, beide Probeläufe, dann
`site/deploy-app.sh` (10:15:49 bis 10:16:02, der erste Lauf mit uv 0.13.9 auf dem Server, das
die Server-Sitzung am selben Morgen installiert hatte) und `site/deploy.sh` (10:16:32). Der
Probelauf zeigte den Tausch: `assets/npkernels.py` und `pyodide/torch-shim.tar` gelöscht, das
PyTorch-Rad, sympy, mpmath, typing-extensions und die zwei Seiten „Über“ neu.

**Der erste Push scheiterte**, nachdem der Hook grün war: Git öffnet die Verbindung zu GitHub
vor dem Hook, der dauert mit dem echten PyTorch knapp sieben statt dreieinhalb Minuten, und in
der Zeit schloss GitHub die stille Verbindung (Exit 141, SIGPIPE). Der zweite Push mit
`GIT_SSH_COMMAND="ssh -o ServerAliveInterval=30"` ging durch, mit demselben vollen Hook.

Gemessen danach, von außen:

- **42 von 47 Dateien** Byte für Byte, die fünf anderen schreibt der Auswerter; das Rad kommt
  mit dem festgenagelten Hash, trotz Pluszeichen im Namen. `/assets/npkernels.py` und
  `/pyodide/torch-shim.tar` geben 404, `/ueber/` und `/en/about/` 200.
- **In Chromium auf der Seite im Netz:** ein Netz 1024-64-2, zwei Durchgänge, meldet
  `torch 2.13.0+pyodide314.0.2.r7`; die Durchgänge 2,8 und 3,0 s mit den Verlusten 0,6917 und
  0,693 (dieselben wie im Versuch und nativ); fertig nach 28,6 s, das erste Laden der neuen
  Dateien über die Leitung eingeschlossen; die Datei ist gültig, die Konsole leer.

## §39 Vorschaukarte, security.txt, SECURITY.md (2026-11-19)

Konrad: „Bastel auch die OG Vorschaukarten und security.txt und/oder SECURITY.md jetzt.“
**Seit dem 2026-11-19, 14:38 im Netz** (Commit `beb4d7d`; `site/deploy-app.sh` 14:37:38 bis
14:37:51, `site/deploy.sh` 14:38:21). Von außen gemessen: 44 von 49 Dateien Byte für Byte, die
fünf anderen schreibt der Auswerter; `/assets/og-card.png` 200 als `image/png`,
`/.well-known/security.txt` 200 als `text/plain` (die Ausnahme der Rolle war schon im Netz),
`/.env` weiter 404; `/`, `/geomforms1/` und `/en/about/` tragen je 13 Open-Graph-Tags, auch die
zwei, die der Auswerter auf dem Server rendert. In einem Messenger ist die Karte nicht angesehen.

- **Die Vorschaukarte** (`brand.card()`, `/assets/og-card.png`, 1200 × 630): links das Zeichen
  auf seiner Kachel, rechts zwölf Trainingsbilder des ersten Wettbewerbs, die Klassen im
  Wechsel (`card_pictures()` in `evaluate.py`). Erzeugt bei jedem Bau, nicht gezeichnet und
  nicht committet; gepackt mit zlib, 21 kB. **Keine Schrift auf der Karte:** Schrift setzen
  hieße inkscape oder Pillow; den Titel zeigt jede Plattform ohnehin neben der Karte. Damit
  gibt es eine Karte für beide Sprachen, und die Adresse steht nicht darin (übersteht eine
  Umbenennung, Playbook §3.10).
- **Die Tags auf jeder Seite** (`open_graph()` in `tools/sitelib.py`): `og:type`, `og:site_name`,
  `og:locale` (mit `og:locale:alternate`, wo es die Seite zweisprachig gibt), `og:url`,
  `og:title`, `og:description`, `og:image` samt Typ, Breite, Höhe und `og:image:alt` aus dem
  Katalog, `twitter:card`. Auch die Seiten, die der Auswerter auf dem Server rendert, tragen
  sie, mit demselben Code.
- **Zwei neue absolute Adressen je Seite** (`og:url`, `og:image`). `CLAUDE.md` Nr. 8 erlaubte
  bisher nur Canonical und hreflang; die Regel ist erweitert, und der Bau liest die Tags zurück
  (`check_cards()`): `og:url` ist das Canonical, die Karte liegt auf der eigenen Herkunft und
  im Bau, ihre wirkliche Größe (aus dem IHDR) ist die erklärte. Der Test, der jede Seite nach
  `https://` absucht, schneidet die Tags aus, zählt sie (mindestens zwölf) und liest ihre
  Adressen nach.
- **`/.well-known/security.txt`** (RFC 9116): `Contact` ist das Impressum, nicht die Adresse im
  Klartext (dort ist sie bewusst verfremdet); `Expires` am 2027-11-01 (`SECURITY_EXPIRES`), ein
  Test schlägt zwei Monate vorher an. Im Netz braucht sie eine Ausnahme in der Rolle, weil
  `@private path /.*` jede Adresse mit Punkt mit 404 beantwortet: `not path /.well-known/*` im
  selben Matcher (Playbook §3.10), von der Server-Sitzung am selben Tag gebaut und ausgerollt.
- **`SECURITY.md`** nach dem Muster von assess, deutsch: melden per E-Mail an die Adresse im
  Impressum, nie als Issue oder Abgabe; was zählt (Labels, fremde Abgaben, die IP-Adresse,
  fremdes Skript, Code, der aus dem Worker kommt), was nicht (der eigene Code im eigenen
  Browser, der Weg über den Rang aus §30.3, Fehler bei Pyodide und PyTorch selbst, Last).
- **Lokal aufgeräumt**, auf Konrads Wort: `vendor/pyodide-0.26.4/`, `vendor/pyodide/torch-shim.tar`
  und `geomforms1/data/scores.json` liegen im Papierkorb (`gio trash`), nicht gelöscht.

## §40 Seed und Durchläufe: Konrads Beschluss und was dazu zu klären ist (2026-11-19)

Konrad: „das war so nie geplant; der Seed soll in Moderationsinterface zur Challenge konfiguriert
werden können; wird er geändert, kann man das abspeichern nur bestätigen indem man das
Neu-Ausrechnen der Trainings- und Testdaten zustimmt, und ab da sind alle älteren einreichungen
markiert, dass sie auf alten daten liefen (aber sonst weiter nichts). Am besten speichert man die
Historie der Seeds (zeigt natürlich diese nicht dem User, da steht nur eine fortlaufende Nummer
‚Durchlauf‘, den wir selbst so grob auf Semester oder Jahr legen können).“

**Als dieser Abschnitt entstand, war nichts davon gebaut** (gebaut ist es seit §40.2). Die
Einschätzung der Sitzung und ihr Vorschlag:

**Dafür spricht viel.** Die Seed-Historie macht aus dem einen Geheimnis, das heute genau einmal
auf Konrads Rechner liegt, eine verwaltete Sache: Aus Generator, `Config` und Seed lässt sich jeder
Durchlauf neu ziehen, die Labels inklusive. Ein neuer Durchlauf je Semester schließt nebenbei den
Weg über den Rang aus §30.3, denn was dort erraten wurde, gilt im nächsten Durchlauf nicht mehr.
Die Markierung statt Löschung passt zum Grandfathering (§17). Die Nummer „Durchlauf“ ist ein
gutes öffentliches Wort.

**Was es verschiebt, und was die Sitzung vorschlägt:**

1. **Wo neu gerechnet wird.** Die Moderationsseite auf dem Server darf nie ein Label sehen
   (`CLAUDE.md` Nr. 12, 23, 27); wer neue Daten zieht, erzeugt aber Labels. Vorschlag: Die Seite
   legt nur einen Auftrag ab (wie beim Löschen, §23), und ein eigener Lauf unter dem Benutzer des
   Auswerters zieht den Durchlauf, schreibt Bilddatei, Labels und Seed und wertet neu aus. Das
   Bestätigen geschieht auf der Seite, mit denselben drei Sperren wie der Mülleimer.
2. **Der Seed wird gezogen, nicht getippt.** Ein getippter Seed liefe durch den Browser, durch
   `compete-mod` und vielleicht durch ein Journal. Vorschlag: „Neuer Durchlauf“ zieht ihn auf dem
   Server (`secrets`), und er verlässt den ziehenden Lauf nur in die Historie. Ein alter
   Durchlauf ließe sich aus der Historie wiederherstellen, ohne dass jemand ihn sieht.
3. **Die Bilddatei gehört dann dem Server, nicht dem Depot.** Heute liefert der Bau
   `geomforms1.npz` aus dem Depot, mit Manifest und Hash. Zieht der Server neu, muss Caddy die
   Datei (samt Vorschaubildern und Karte) aus einem Verzeichnis des Servers nehmen, wie heute
   die Bestenliste, und der Bau darf sie nicht mehr überschreiben. Der Generator selbst bleibt im
   Depot und eingefroren (§16.3): Ein neuer Generator ist weiter eine Änderung zwischen zwei
   Wettbewerben, ein neuer Seed nicht.
4. **Jede Abgabe nennt ihren Durchlauf**: der Web-Prozess stempelt die laufende Nummer in
   `meta.json`, und der Auswerter wertet jede Abgabe gegen die Labels ihres eigenen Durchlaufs
   (die Labels aller Durchläufe bleiben; sie sind klein). Gegen neue Labels gewertet, ergäben
   alte Abgaben nur Zufall: Die Testbilder sind andere.
5. **Die Bestenliste**: „markiert, sonst nichts“ heißt, die alten Zeilen bleiben stehen. Gereiht
   über Durchläufe hinweg verglichen sie aber Ergebnisse auf verschiedenen Testbildern.
   Vorschlag: oben der laufende Durchlauf, darunter die früheren, je für sich gereiht und mit
   ihrer Nummer. Konrads Entscheidung.
6. **Wer mit alten Daten einreicht** (heruntergeladen vor dem Wechsel), bekommt Zufall: gültige
   Datei, falsche Bilder. Vorschlag: Daten-, Entwickeln- und Abgabeseite nennen den laufenden
   Durchlauf, und für eine Lehrveranstaltung reicht das. Alternative: die Datei trägt die Nummer
   im Namen (`geomforms1-2.npz`).
7. **Die Sicherung.** Mit der Historie auf dem Server ist sie das eine, was gesichert werden muss:
   Wer sie hat, zieht alle Labels neu. Heute liegen die Labels dort bewusst nicht in der
   Sicherung (Server-Repo). Entweder die Historie geht verschlüsselt in restic, oder sie wird
   nach jedem neuen Durchlauf zu Konrad kopiert. Damit erledigt sich der alte Punkt „Labels
   sichern“.

**Aufwand:** groß, in zwei Repos. Die Rolle (Auftragsverzeichnis, ein Lauf zum Ziehen, ein
Verzeichnis für die Daten, eine Route in Caddy), der Dienst (Nummer stempeln), der Auswerter (je
Abgabe die Labels ihres Durchlaufs, Vorschaubilder und Karte auf dem Server), die
Moderationsseite (Knopf mit Bestätigung), der Bau (die Bilddatei nicht mehr aus dem Depot), Tests.
Vorschlag für die Reihenfolge: zuerst Nummer und Labels je Durchlauf (alles bleibt Durchlauf 1),
dann das Ziehen auf dem Server, zuletzt die Bestenliste je Durchlauf.

### §40.1 Konrads Antwort und der Entwurf (2026-11-19)

Konrad: „alle Vorschläge gut, mach es so.“ Bei Punkt 7 standen zwei Wege; gewählt ist der erste,
weil er keinen Schritt von Hand braucht: Die Seed-Historie liegt auf dem Server in einem eigenen
Verzeichnis und geht verschlüsselt in die Sicherung (restic, bei der Rolle angefragt).

**Wo was liegt** (auf dem Server; der Probierstand bildet es unter `.dev/` nach):

| Was | Wo | Wer liest, wer schreibt | Sicherung |
|---|---|---|---|
| Seed-Historie, je Durchlauf eine Datei | `<seeds>/<slug>/<n>.json` | nur der Benutzer des Auswerters | **ja** |
| Labels von Durchlauf 1 | `<labels>/<slug>.csv` (wie bisher) | nur der Auswerter | nein |
| Labels von Durchlauf n ≥ 2 | `<labels>/<slug>.<n>.csv` | nur der Auswerter | nein (aus dem Seed neu zu ziehen) |
| Bilddatei von Durchlauf n ≥ 2 | `<board>/<slug>/data/<slug>.npz` | öffentlich | nein |
| Aufträge für einen neuen Durchlauf | ein eigenes Verzeichnis | die Moderationsseite schreibt, der Ziehende liest | nein |

**Durchlauf 1 ist der heutige Satz**, mit den Labels am heutigen Ort; nichts Geheimes wird
verschoben. Seine Seeds liegen auf Konrads Rechner (`ground_truth.seed.json`, der Trainings-Seed
im Manifest). Damit die Historie vollständig ist, legt Konrad die Datei als `1.json` in die
Historie, so wie er die Labels auf den Server gebracht hat; kein Skript dieses Depots tut das.

**Welcher Durchlauf eine Abgabe ist, sagt ihre Zeit.** Jeder Durchlauf n ≥ 2 hat in seiner
Seed-Datei den Zeitpunkt, seit dem er gilt; eine Abgabe gehört zu dem letzten Durchlauf, der vor
ihrem Eingang (`received`, vom Web-Prozess gesetzt) begann. Der Web-Prozess und `meta.json`
ändern sich dafür nicht.

**Der Ablauf eines neuen Durchlaufs:**

1. Auf der Moderationsseite steht, welcher Durchlauf läuft und welche es gab (Nummer und Beginn,
   nie ein Seed), dazu ein Formular „Neuen Durchlauf ziehen“ mit dem Häkchen der Zustimmung. Es
   legt einen Auftrag ab, der die Nummer nennt, die die Seite als laufend sah: Ein doppelter
   Klick oder eine alte Seite zieht nicht zweimal.
2. Ein eigener Lauf (`service/draw.py`) unter dem Benutzer des Auswerters zieht zwei Seeds mit
   `secrets`, schreibt sie zuerst in eine verdeckte Datei der Historie, rechnet den Satz zweimal
   und vergleicht, schreibt die Labels, dann die Datei des Durchlaufs (ab ihr gilt er), dann die
   Bilddatei, und wertet danach alles neu aus. Bricht er dazwischen ab, holt der nächste Lauf aus
   den Seeds nach, was fehlt: Ein Seed ist ein Rezept. (So gebaut, §40.2; der Entwurf hatte die
   Seed-Datei als ersten Schritt.)
3. Der Auswerter wertet jede Abgabe gegen die Labels ihres Durchlaufs und schreibt neben der
   Bestenliste jetzt auch die Seiten, die den Durchlauf nennen oder seine Bilder zeigen:
   Daten-, Entwickeln- und Abgabeseiten und die Vorschaubilder. Der Bau schreibt dieselben
   Dateien für Durchlauf 1, mit demselben Code, als Rückfall darunter. (Die Vorschaukarte nicht,
   §40.2.)

**Die Bestenliste:** oben der laufende Durchlauf, darunter jeder frühere für sich gereiht, mit
Nummer und Zeitraum. Platz 1 auf der Startseite ist der des laufenden Durchlaufs.

### §40.2 Was gebaut ist (2026-11-19)

Alle drei Schritte, in einem Zug; nicht committet und nicht im Netz.

| Datei | Was sie dazu tut |
|---|---|
| `service/runs.py` | Welche Durchläufe es gibt (aus der Seed-Historie, geprüft: lückenlose Nummern, jeder Beginn in UTC und nach dem vorigen, gelesen über den Deskriptor des Verzeichnisses, nie über einen Link), wo ihre Labels liegen, zu welchem eine Abgabe gehört. |
| `service/draws.py` | Der Auftrag der Moderationsseite: `{"competition", "after"}` und nichts sonst. |
| `service/draw.py` | Das Ziehen auf dem Server, das Nachholen halber Durchläufe, danach ein Lauf des Auswerters. |
| `service/score.py` | `--seeds`: jede Abgabe gegen die Labels ihres Durchlaufs; die Bilder eines späteren Durchlaufs aus dem eigenen Baum; eine Sperre, unter der auch das Ziehen schreibt. |
| `service/scoring.py` | Jede Zeile nennt ihren Durchlauf, die Tabelle die Durchläufe (Nummer und Beginn). |
| `geomforms1/evaluate.py` | `Result.run`, `rank_runs()`, die Bestenliste je Durchlauf; `board_files()` umfasst jetzt alles, was den Durchlauf nennt oder seine Bilder zeigt; `runs_of()` liest die Durchläufe aus der Tabelle. |
| `tools/sitelib.py` | `Run`, die Sätze `draw.*` in beiden Sprachen, die Zeile „Durchlauf n“ auf Daten-, Entwickeln- und Abgabeseiten, der Satz `about.server.draw` auf „Über“. |
| `service/mod.py` | Der Abschnitt „Durchläufe“ und mit `--draws` das Formular mit Häkchen; die Nummer, unter der es gezeigt wurde, geht mit, und ein überholtes Formular legt nichts ab. |
| `tools/dev.py` | Ein eigener Baum des Auswerters (`.dev/board/`), den die Dateien bevorzugen wie Caddy; die Seeds in `.dev/seeds/`; der Knopf zieht sofort. |
| `tools/app_files.py` | 30 statt 23 Dateien; ein Seed ist wie die Labels eine Nadel, die in keiner Datei stehen darf. |
| `site/deploy-app.sh` | Ein Lauf von `compete-draw` nach neuem Code, wo es die Unit gibt. |
| `tests/test_runs.py` | 33 Tests: Historie, Zuordnung, Bestenliste je Durchlauf, Geheimhaltung der Seeds, Ziehen und Nachholen, feindliche Aufträge, das Formular. |

**Was die Sitzung dabei festgelegt hat**, wo der Entwurf es offen ließ:

1. **Ab wann ein Durchlauf gilt:** ab der Datei des Durchlaufs, geschrieben nach den Labels und
   vor der Bilddatei. Bricht das Ziehen zwischen beiden ab, hat ein begonnener Durchlauf noch
   keine Bilder im Baum; der Auswerter wertet dann nicht aus (die Bilddatei fehlt), bis der
   nächste Lauf sie nachholt. Andersherum gäbe es öffentliche Bilder eines Durchlaufs, der nicht
   begonnen hat, und Abgaben darauf würden gegen die alten Labels gewertet.
2. **Die Seeds zuerst in eine verdeckte Datei** (`.<n>.json`), die `runs.py` überliest: Sie sind
   gesichert, bevor etwas aus ihnen entsteht, und beginnen den Durchlauf noch nicht.
3. **Ein Wettbewerb, dessen letzter Durchlauf nicht ganz ist, bekommt keinen nächsten.** Der
   Auftrag bleibt liegen, bis das Nachholen gelingt.
4. **Größe eines Durchlaufs** wie Durchlauf 1 (16 384 Trainings-, 4 000 Testbilder), derselbe
   Generator, dieselbe Blockgröße. Ein Seed hat 128 Bit wie der Test-Seed von Durchlauf 1.
5. **Die Vorschaukarte bleibt aus dem Bau**, mit Bildern aus Durchlauf 1: Sie zeigt Bilder
   derselben Verteilung, ist keine Datenquelle, und Caddy braucht dafür keinen weiteren Pfad.
6. **„Durchlauf 1“ steht schon da, solange es nur ihn gibt**, auf der Bestenliste und auf
   Daten-, Entwickeln- und Abgabeseiten: Die Nummer ist das öffentliche Wort, und so ändert
   der zweite Durchlauf nur eine Ziffer.
7. **Die Moderationsseite liest die Durchläufe aus der Tabelle des Auswerters**, nie aus der
   Historie; die Tabelle nennt nur Nummer und Beginn.
8. **`tools/moderate.py` kennt nur Durchlauf 1.** Bei Konrad wird nicht mehr ausgewertet
   (§30.4); im Probierstand verweigert der Tisch das Auswerten, sobald es einen zweiten
   Durchlauf gibt.
9. **Abgelehnte Abgaben früherer Durchläufe stehen nicht mehr auf der Seite**; die Tabelle des
   Auswerters hat sie weiter.

**Gemessen:** Im Probierstand dauerte ein Durchlauf mit dem echten Generator vom Klick bis zur
fertigen Seite knapp eine Minute (zweimal 20 384 Bilder und ein Lauf des Auswerters). Auf dem
Server ist nichts gemessen.

### §40.3 Was die Rolle `compete` dafür braucht (2026-11-19)

Bis sie es hat, ändert die Auslieferung nichts an den Daten: Ohne `--seeds` wertet der Auswerter
wie bisher alles als Durchlauf 1, ohne `--draws` hat die Moderationsseite kein Formular.
**`--seeds` und das Ziehen kommen zusammen:** Ein Auswerter ohne `--seeds` neben einer Historie
mit einem zweiten Durchlauf würde alle Abgaben gegen die Labels von Durchlauf 1 werten.

1. **Seed-Historie:** ein Verzeichnis (etwa `/var/lib/compete/seeds`), `0700`, Eigentümer
   `compete-score`, **in der Sicherung** (restic verschlüsselt sein Depot selbst). Darunter legt
   das Ziehen `<slug>/` mit `0700` an.
2. **Labels:** `compete-score` muss in ihr Verzeichnis schreiben dürfen (`<slug>.<n>.csv`,
   `0600`). Sie bleiben außerhalb der Sicherung; aus der Historie lassen sie sich neu ziehen.
3. **Aufträge:** ein Verzeichnis (etwa `/var/lib/compete/draw-requests`), in das `compete-mod`
   schreibt und aus dem `compete-score` liest und löscht, wie bei den Löschaufträgen zwischen
   Moderationsseite und Worker (gemeinsame Gruppe, `2770`).
4. **`compete-draw.service`** (oneshot, `User=compete-score`, ohne Netz, dieselbe Härtung wie
   `compete-score`):
   `python -m service.draw --draws … --seeds … --clone <Klon des Workers> --labels … --tables … --www … --board …`.
   Zeitgrenze großzügig (im Probierstand knapp eine Minute, der Server ist langsamer; zehn
   Minuten), Speicher unter einem halben Gigabyte (nicht gemessen). Dazu **`compete-draw.path`**
   mit `DirectoryNotEmpty=` auf das Auftragsverzeichnis, und für admin
   `sudo systemctl start compete-draw` wie bei `compete-score` (`site/deploy-app.sh` startet es
   einmal nach neuem Code).
5. **`compete-score`** bekommt `--seeds <Historie>`.
6. **`compete-mod`** bekommt `--draws <Auftragsverzeichnis>`.
7. **Caddy** nimmt alles, was `uv run python tools/build.py --board-files` druckt, zuerst aus dem
   Baum des Auswerters: neu sind die Abgabe-, Entwickeln- und Datenseiten beider Sprachen, die
   zwei Vorschaublätter und die Bilddatei `geomforms1/data/geomforms1.npz`. Die Kopfzeilen
   (CSP je Pfad) bleiben, wie sie sind.
8. **Konrad** legt `geomforms1/data/ground_truth.seed.json` als `<Historie>/geomforms1/1.json`
   auf den Server (`0600`, `compete-score`). Für das Ziehen ist sie nicht nötig, für eine
   vollständige Sicherung schon.

**Antwort der Server-Sitzung (2026-11-19, am Abend):** Alle acht Punkte sind in der Rolle gebaut
und in ihrer VM mit `f4cb689` durchgespielt (Debian 13, Platzhalter-Labels, nicht die echten):
Ein Auftrag als `compete-mod` startete `compete-draw` sofort. Der Lauf dauerte 49 s, mit einer
Spitze von 497 MB, und gab „run 2 begins“ aus. Danach lag der Seed mit `0600` in einem
`0700`-Verzeichnis, ohne verdeckte Datei; die Labels hatten `0600`, und der Auftrag war gelöscht.
Caddy lieferte Bilddatei und Vorschaublatt aus dem Baum des Auswerters, und die vier Seiten
nannten den Durchlauf 2. Zwei Abweichungen von der Bitte:

- **`PathChanged=` statt `DirectoryNotEmpty=`** am `compete-draw.path`. Ein Auftrag, den das
  Ziehen mit Absicht liegen lässt (ein halber Durchlauf davor, §40.2 Nr. 3), hätte den Dienst
  sonst im Kreis gestartet, bis systemd den Auslöser stilllegt; dieselbe Lehre wie bei
  `compete-worker.path` (§19.8). Ein liegengebliebener Auftrag wird beim nächsten Auftrag oder
  beim nächsten `site/deploy-app.sh` wieder versucht.
- **Keine eigene sudo-Regel:** admin darf `systemctl start` schon ohne Passwort.

**Reihenfolge:** zuerst liefert dieses Depot `f4cb689` aus, dann schaltet die Rolle ein. Der Code
im Netz kannte `--draws` und `--seeds` nicht; eingeschaltet vor ihm, endete `compete-mod` am
Fehler von argparse, und `compete-score` scheiterte nach jedem Lauf des Workers.

**Ausgeliefert** am 2026-11-19 um 19:35, auf Konrads „Ja, ausliefern“: zuerst der Dienst, dann die
Website. Danach liefen `compete-web` und `compete-mod` stabil, und `compete-score` lief einmal.
Von außen waren 33 Dateien Byte für Byte die gebauten; die 5 abweichenden waren genau die des
Auswerters. Alle Seiten nennen „Durchlauf 1“, und `leaderboard.json` trägt den Durchlauf je
Zeile. Pyodide und die Bilddatei sind nicht verglichen; sie haben sich nicht geändert. Die
Server-Sitzung weiß Bescheid. Eingeschaltet ist die Rolle damit noch nicht.

**Eingeschaltet** am 2026-11-19 um 20:08, auf Konrads Wort in der Server-Sitzung. Laut ihr läuft
`compete-mod` mit `--draws` ohne Neustart, `compete-draw.path` wartet, und die Seed-Historie
geht ab dem nächsten restic-Lauf in die Sicherung. `compete-score` hat `--seeds`, ist damit im
Netz aber noch nicht gelaufen. Von außen, gleich danach: Die neun Adressen aus dem Baum des
Auswerters (Abgabe-, Entwickeln- und Datenseiten, Vorschaublätter, Bilddatei) sind Byte für Byte
die gebauten, mit den bisherigen CSP-Zeilen; die Moderationsseite antwortet mit 401. Gezogen ist
nichts. Offen bleibt Nr. 8, der Seed von Durchlauf 1.

### §40.4 Seeds auf der Moderationsseite eingeben (2026-11-19)

Konrad, am Abend nach dem Einschalten: „Ich will neue seeds direkt im Moderationsinterface
eingeben.“ Das nimmt Punkt 2 aus §40 zurück („gezogen, nicht getippt“). Gefragt war nur noch, wie
kurz ein getippter Seed sein darf; Konrads Wahl: **mindestens 20 Ziffern**, für beide Felder.

**Wie es gebaut ist:**

1. Das Formular „Neuen Durchlauf ziehen“ hat zwei Felder, „Seed der Trainingsdaten“ und „Seed
   der Testdaten“. **Ein leeres Feld würfelt der Server** wie bisher (`secrets`, 128 Bit); man
   kann also einen, beide oder keinen eingeben.
2. **Ein getippter Seed** ist eine ganze Zahl aus 20 bis 39 Ziffern, ohne führende Null, kleiner
   als 2^128 (`draws.typed()`, `DIGITS`). Nichts wird zurechtgebogen: ein Leerzeichen, ein
   Vorzeichen, eine führende Null, und der Auftrag wird nicht abgelegt. Die Zahl der Ziffern
   hält Daten und kleine Zahlen fern: Wer den Generator hat, probiert sie in Minuten durch.
3. **Kein Seed, den schon ein Durchlauf hatte**, weder als Trainings- noch als Test-Seed, und die
   beiden nicht gleich. Gleiche Seeds geben denselben Strom: Ein Test-Seed, der einmal ein
   Trainings-Seed war, veröffentlicht die Testbilder samt Klassen. Die Seite prüft, dass die
   beiden verschieden sind; ob ein früherer Durchlauf einen davon hatte, weiß nur das Ziehen,
   denn nur es liest die Historie (`draw.used()`). Es verwirft einen solchen Auftrag
   (`draws.Repeated`) und zieht nichts; das Journal von `compete-draw` sagt es, ohne den Seed.
   Im Probierstand sagt es die Seite sofort.
4. **Der Trainings-Seed von Durchlauf 1** steht nur im Manifest. Damit das Ziehen ihn kennt, geht
   `geomforms1/data/manifest.json` jetzt mit auf den Server (`tools/app_files.py`, 31 Dateien).
   Es nennt `Config` und den Trainings-Seed, beides nicht geheim; der Test-Seed steht nicht
   darin, und ein Test hält die Liste weiter gegen ihn. Nach `dist/` geht das Manifest nicht.
   Den Test-Seed von Durchlauf 1 kennt das Ziehen, sobald Konrad `1.json` in die Historie
   gelegt hat (§40.3 Nr. 8); bis dahin könnte ein getippter Seed ihn wiederholen.
5. **Die Datei des Durchlaufs sagt, was getippt war**: `"typed"` nennt die Felder (leer, wenn
   der Server beide gewürfelt hat). Wer später einen Verdacht prüft, sieht es dort.
6. **Kein Seed wird zurückgesagt.** Die Felder sind immer leer (`autocomplete="off"`), auch nach
   einem Fehler; keine Antwort der Seite nennt den Seed, keine Meldung im Journal.

**Was es kostet:** Ein getippter Seed läuft durch den Browser, über Caddy (ohne `log`-Block) in
`compete-mod` und liegt dann im Auftrag, bis das Ziehen ihn nimmt, gewöhnlich Sekunden. Das
Auftragsverzeichnis (`2770`, die gemeinsame Gruppe von `compete-mod` und `compete-score`, §40.3
Nr. 3) ist nicht in der Sicherung. Bleibt ein Auftrag liegen, weil der letzte Durchlauf nicht ganz ist (§40.2 Nr. 3),
liegt sein Seed so lange dort. Wer `compete-mod` übernimmt, sieht in diesem Fenster den
Test-Seed, und den Generator hat er auf dem Server ohnehin: Das war der Grund für Punkt 2, und
er gilt jetzt nur noch für gewürfelte Seeds. Und Konrad kennt den Test-Seed, so geheim zu halten
wie die Labels.

**Für die Rolle** ändert sich nichts: Der Auftrag hat bis zu vier Felder statt zwei, das
Verzeichnis bleibt dasselbe, und das Manifest liegt mit den übrigen Dateien in `/srv/compete/app`.

**Ausgeliefert** am 2026-11-19 um 23:35, auf Konrads „Ja, ausliefern“ (`cbb46c4`): zuerst
`site/deploy-app.sh` (Moderationsseite, Auftrag, Ziehen, `tools/sitelib.py` und das neue
Manifest; die übrigen 26 Dateien unverändert), gleich danach `site/deploy.sh` (nur die zwei
Seiten „Über“: aus „Zufallszahlen, die niemand eingibt“ wurde „zwei Seeds, die keine Seite
zeigt“). `compete-web` und `compete-mod` liefen danach stabil, `compete-draw` lief einmal ohne
Auftrag, und **`compete-score` lief zum ersten Mal im Netz mit `--seeds`, ohne Fehler**. Von
außen: Die zwei Seiten „Über“ und die neun Adressen aus dem Baum des Auswerters sind Byte für
Byte die gebauten; anders sind wie zuvor nur Bestenliste, `leaderboard.json` und die
Startseiten, alle mit Durchlauf 1. Die Moderationsseite antwortet mit 401; ihr Formular mit
den Feldern ist im Netz nicht gesehen, nur im Probierstand (Durchlauf 3 aus zwei getippten
Seeds, danach ein wiederholter Seed mit „Nichts gezogen“).

**Durchlauf 2** hat Konrad im Netz angefordert; er begann am 2026-11-20 um 00:41 (23:41 UTC).
Ob getippt oder gewürfelt, sagt die Datei des Durchlaufs auf dem Server (`"typed"`), nicht diese
Sitzung. Von außen, gleich danach: `leaderboard.json` nennt Durchlauf 2; die Bestenliste zeigt
oben Durchlauf 2 ohne Abgabe und darunter Durchlauf 1 „bis 19.11.2026, 23:41 UTC“ mit seinen
zwei gültigen Abgaben; die Startseiten nennen keinen ersten Platz. Daten-, Entwickeln- und
Abgabeseiten beider Sprachen nennen Durchlauf 2. Vorschaublätter und Bilddatei sind neu. Die
Bilddatei hat genau `x_train` (16 384 × 32 × 32), `y_train` (8 192 je Klasse) und `x_test`
(4 000), alle `uint8`; **kein Bild kommt zweimal vor**, weder innerhalb des Durchlaufs noch
zwischen Durchlauf 1 und 2, in keiner Richtung zwischen Training und Test. Ein wiederholter
Seed hätte sich dort gezeigt. Die CSP der vier Seiten ist unverändert, die Moderationsseite antwortet
mit 401.

### §40.5 Die Nummer des Durchlaufs im Namen der Bilddatei (2026-11-20)

Konrad, nach dem Beginn von Durchlauf 2: „wollen wir die durchlauf-nr vielleicht noch in die
dateinamen kodieren von trainingsdaten?“ Vorschlag der Sitzung, und Konrads „Ja, so bauen“: **die
Nummer nur in den Namen, unter dem die Datei gespeichert wird, nicht in ihre Adresse.**

- **Gespeichert wird sie als `geomforms1-run<n>.npz`** (`data_name()` in `tools/sitelib.py`): Der
  Link auf Wettbewerbs- und Datenseite trägt `download="geomforms1-run2.npz"` und nennt diesen
  Namen. Dasselbe sagen die Zeilen, die die Datei laden: `np.load(…)` auf der Datenseite, das
  Skript `run.py` unter „Wie dein Code evaluiert wird“, der Satz zur Eingabe auf „Entwickeln“
  und der Verweis auf der Wettbewerbsseite. Wer noch die Datei eines früheren Durchlaufs unter
  ihrem alten Namen hat, bekommt beim Laden einen `FileNotFoundError` statt stiller
  Zufallsergebnisse.
- **Die Adresse bleibt `/geomforms1/data/geomforms1.npz`.** Caddy holt genau die Pfade, die
  `--board-files` nennt, aus dem Baum des Auswerters, jeder mit seiner CSP; ein neuer Name je
  Durchlauf hieße eine neue Route in der Rolle oder ein Muster. Skripte, die die Datei über die
  Adresse holen, bekommen weiter die laufende, die Seite „Entwickeln“ und das Durchblättern
  lesen sie weiter von dort, und innerhalb von Pyodide heißt sie wie bisher (`data-name`).
- **Auch Durchlauf 1 heißt so** (`geomforms1-run1.npz`), in der Fassung des Baus: eine Regel für
  alle Durchläufe.

Die Rolle braucht dafür nichts. **Ausgeliefert** am 2026-11-20 um 01:17, auf Konrads „Ja, pushen
und ausliefern“ (`e2555e1`): zuerst `site/deploy-app.sh` (`evaluate.py` und `sitelib.py`; der
Auswerter lief dabei einmal und schrieb Wettbewerbs-, Daten- und Entwickeln-Seiten neu), gleich
danach `site/deploy.sh` (die sechs Seiten des Rückfalls). Von außen: Alle sechs Seiten beider
Sprachen nennen `geomforms1-run2.npz`, im Link (`download="…"`), in `np.load(…)` und im Text; die
Datei antwortet unter ihrer alten Adresse.

## §41 Die Bilder als Dataset für Google Dataset Search (2026-11-20)

Aus der SEO-Analyse von `/geomforms1/` am selben Abend: Für eine Bestenliste lohnt kaum
Strukturierung, für die Daten schon. Google Dataset Search findet Datensätze über die
schema.org-Auszeichnung `Dataset`. Konrad: „Der eigentliche Gewinn wäre Dataset auf der
Datenseite (Google Dataset Search); Lizenz ist CC-BY 4.0 oder schlag was besseres vor.“

**Die Lizenz bleibt CC BY 4.0.** Seit 4.0 deckt sie ausdrücklich auch das Datenbankrecht ab, das
bei erzeugten Bildern eher greift als das Urheberrecht, und wer die Bilder in einer Arbeit
verwendet, nennt Konrad. CC0 wäre nur besser, wenn die Nennung egal wäre.

**Wie es gebaut ist** (`dataset_markup()` in `tools/sitelib.py`, `COMPETITION.data_license` mit
`DataLicense(name, url, holder)`):

1. **Microdata, nicht JSON-LD.** Google liest beides; Microdata sind Attribute und `<meta>`-,
   `<link>`-Elemente, kein `<script>`. Damit gilt `CLAUDE.md` Nr. 5 unverändert, und die CSP ist
   gar nicht gefragt.
2. **Auf der Datenseite jeder Sprache**, um die Liste der Dateien: `name` (Titel und Kürzel),
   `description` aus dem Katalog (`data.dataset`, 50 Zeichen und mehr, wie Google verlangt),
   `url` (die Seite selbst, relativ), `version` (die Nummer des Durchlaufs) und `dateModified`
   (sein Beginn, ab Durchlauf 2), `isAccessibleForFree`, die Bilddatei als `distribution`
   (`DataDownload` mit `contentUrl` und `encodingFormat` `application/zip`: Eine `.npz` ist ein
   ZIP-Archiv), `license` und `creator`.
3. **Die Lizenz steht auch sichtbar da** (`data.license`): „Die Bilder stehen unter der Lizenz CC
   BY 4.0. Wer sie weitergibt oder in einer Arbeit verwendet, nennt Konrad Völkel und die
   Lizenz.“ Der Link auf den Text der Lizenz ist die erste Adresse nach außen auf einer Seite
   (`CLAUDE.md` Nr. 8 ergänzt).
4. Weil der Auswerter die Datenseite je Durchlauf schreibt, trägt die Auszeichnung im Netz immer
   den laufenden Durchlauf.

**Wirksam wird es erst mit der öffentlichen Fassung:** Solange `robots.txt` alles sperrt, liest
Google die Seite nicht (§4, `TODO.md`). Prüfen lässt sich die Auszeichnung vorher im Rich Results
Test als Code-Ausschnitt, nicht über die Adresse.

**Ausgeliefert am 2026-11-20** (Konrads „Ja, alles drei“, Stand `4994b6d`): `site/deploy-app.sh`
um 09:09, `site/deploy.sh` um 09:10. Danach von außen gelesen: Beide Datenseiten tragen das
Dataset mit `version` 2 und dem Beginn von Durchlauf 2 als `dateModified`, der Leser aus dem Test
liest jedes Feld zurück, auch Download, Lizenz und Urheber, die Datenseite hat weiter die Zeile der
Prüfseiten, und die Wettbewerbsseite hat keine Microdata. `X-Robots-Tag: noindex` steht weiter
im Kopf (`TODO.md`).

## §42 Geprüft gegen Googles „Modern Web Guidance“ (2026-11-21)

Konrads Auftrag, über die Server-Sitzung: „We have to make sure that all our web applications
respect the latest web standards.“ Jedes Projekt soll nachweislich gegen
`GoogleChrome/modern-web-guidance` geprüft sein. **Quelle fest am Commit
`64a6d708f5a43f2cd3fde5d4d7db3905ba1bdf65`** (16.11.2026, Apache-2.0), die Leitfäden als
Markdown über `gh api` gelesen. Das Werkzeug des Repos (`npx modern-web-guidance`) lief nicht:
In der Server-Sitzung ist es nicht freigegeben, und ob es das wird, entscheidet Konrad (dann nur
exakt `@1.0.1`, Playbook §3.2).

Geprüft am Stand `0153576`: der eigene Code, die gebauten Seiten in `dist/` als Beleg dessen,
was ausgeliefert wird, und die Kopfzeilen im Netz. Vier Prüfer je Bereich, ihre Befunde
stichprobenhaft nachgesehen. **Gelesen, nicht gemessen:** kein Browser, kein Screenreader,
kein Kontrastmodus.

### §42.1 Welche Leitfäden (52)

- **HTML, CSS, Gestaltung:** `html/html`, `css/css`, `css/css-layout`, `css/responsive-design`,
  `css/fluid-scaling`, `css/overflow-clipping-control`, `visual-design/dark-mode`,
  `visual-design/color`, `visual-design/contrast-color`, `visual-design/typography`,
  `visual-design/improve-text-layout-and-legibility`, `visual-design/browser-ui-theming`,
  `visual-design/equal-width-text-lines`, `visual-design/visually-stable-font-fallbacks`,
  `ui-atoms/responsive-table`, `ui-behaviors/sortable-table`, `ui-behaviors/motion`,
  `ui-components/breadcrumbs`, `user-experience/content-first-noise-reduction`.
- **Barrierefreiheit, Formulare:** `accessibility/accessibility`,
  `accessibility/accessible-error-announcement`, `accessibility/accessible-generated-content`,
  `accessibility/respect-os-text-scale`, `forms/forms`, `forms/validate-input-after-interaction`,
  `forms/required-field-feedback`, `forms/form-fields-automatically-fit-contents`,
  `forms/ime-safe-enter-submit`, `ui-components/checkbox`, `ui-components/progress`,
  `ui-components/accordion`, `ui-behaviors/scroll-target-on-load`.
- **Performance, JavaScript:** `performance/performance`, `js/js`,
  `performance/optimize-image-priority`, `performance/deliver-optimized-decorative-images`,
  `performance/optimize-script-priority`, `performance/optimize-preload-priority`,
  `performance/break-up-long-tasks`, `performance/efficient-background-processing`,
  `performance/identify-heavy-scripts`, `performance/improve-next-page-load-performance`,
  `performance/conditional-async-dependencies`, `performance/deprioritize-background-fetches`,
  `ui-behaviors/cross-document-transitions`.
- **Sicherheit, Datenschutz:** `security/security`, `privacy/privacy`,
  `security/sanitize-untrusted-html`, `security/validate-origins`; dazu `security/trusted-types`,
  `security/restrict-outbound-connections` und `security/secure-external-subresources` nur für
  die Frage, ob unser Code unter ihnen liefe. Die Kopfzeilen selbst prüft die Server-Sitzung.

Nicht gelesen, weil die Seite das Muster nicht hat: `built-in-ai`, `pwa`, `webmcp`, `wasm`
(Pyodide kommt fertig), Passkeys und Anmeldung (kein Konto; `basic_auth` ist Caddys), Karussell,
Ziehen, Menüs, Dialoge, Tabs und die übrigen Bausteine.

### §42.2 Zählung

Je Leitfaden gezählt, bei den zwei großen (`accessibility`, `forms`) ungefähr: **264 erfüllt,
87 Abweichungen, 24 bewusst anders.** Dieselbe Abweichung zählt dabei in mehreren Leitfäden
(Landmarken, `lang`, Schriftgröße, Fokus). Zusammengelegt sind es die 33 Befunde in §42.3 und
die 18 in §42.5.

| Bereich | erfüllt | Abweichung | bewusst anders |
|---|---|---|---|
| HTML, CSS, Gestaltung | 69 | 26 | 6 |
| Barrierefreiheit, Formulare | ≈125 | ≈46 | 5 |
| Performance, JavaScript | 34 | 6 | 7 |
| Sicherheit, Datenschutz | 36 | 9 | 6 |

### §42.3 Abweichungen, alle ohne den Server

Ein neuer sichtbarer Text braucht seinen Eintrag in `STRINGS` in jeder Sprache (Nr. 7). Abgabe-,
Daten- und Entwickeln-Seite, Antwortseite und Bestenliste rendert auch der Auswerter: Wer dort
etwas ändert, liefert beide Skripte aus (Nr. 27), und die Bestenliste hält ein Test Byte für Byte
zwischen Bau und Auswerter.

**Barrierefreiheit, das meiste Gewicht:**

1. **Landmarken:** `<header>` und `<footer>` stehen in `<main>` und sind dort weder Banner noch
   contentinfo; das Banner der Vorschau steht außerhalb jedes Bereichs; die `nav` im Fuß hat
   keinen Namen, und Fuß und Sprachumschalter trennen Links mit „·“ statt einer Liste
   (`tools/sitelib.py` `page()`).
2. **Keine Rückmeldung am Feld:** nirgends `aria-invalid`, kein `:user-invalid`, und sagt der
   Validator „ungültig“, hängt das Ergebnis nicht per `aria-describedby` am Dateifeld
   (`web/check.js`, Abgabeformular in `tools/sitelib.py`).
3. **Pflichtfelder sind nicht markiert**; nur das Aufklappfeld sagt „Optional:“.
4. **Hinweise hängen nicht am Feld** (`aria-describedby`). Am schwersten: Der Ausweg aus dem
   Editor („Esc, dann Tab“) steht weit unter dem `<textarea>` und wird beim Hineintabben nicht
   vorgelesen.
5. **Der Fokus geht verloren**, wenn der fokussierte Knopf gesperrt oder versteckt wird
   (`web/browse.js` Vor/Zurück und Laden, `web/handover.js` „Nicht übernehmen“; `web/develop.js`
   „Ausführen“ unsicher, das hängt am Browser).
6. **Live-Regionen:** Der Stand des Ladens wird bei jedem Stück aus dem Netz neu angesagt
   (`web/browse.js`), Zwischenstände wie „Wird gelesen …“ ebenso, die Entwickeln-Seite hat vier
   Regionen. Besser ein `<progress>` und in der Region nur Beginn und Ende.
7. **Englisch ohne `lang="en"`** auf deutschen Seiten: die Meldungen des Validators
   (`web/check.js`) und die Ausgabe des Modells (`web/develop.js`).
8. **Tabellen:** Der scrollende Behälter `.card` ist per Tastatur nicht erreichbar und hat keinen
   Namen; kein `<caption>`, kein `scope`, kein Zeilenkopf (`geomforms1/evaluate.py`,
   `service/mod.py`).
9. **`<pre>` scrollt, ist per Tastatur nicht erreichbar**, und Code steht ohne `<code>`; die
   Ausgabe des Modells wäre `<samp>`.
10. **Der Pfad oben** („compete.konradvoelkel.com / geomforms1“) steht in einem `<p>` mit „/“ im
    Text statt in `<nav aria-label><ol>` mit `aria-current="page"`.
11. **Feste Schriftgröße:** `font: 16px/1.55` (`web/style.css`) übergeht die Grundschrift, die
    jemand im Browser eingestellt hat; der Editor hat `.9rem`, und iOS zoomt beim Fokus hinein.
12. **`<meta name="color-scheme" content="light dark">` fehlt.** Das Stylesheet setzt
    `color-scheme` auf `html`, der Browser erfährt es aber erst mit dem Stylesheet.
13. **Kontrastmodus von Windows:** Die gefüllten Knöpfe haben `border: 0` und verlieren dort
    ihre Kante; `1px solid transparent` hielte sie.
14. **Doppeltes Absenden:** Der Knopf der Abgabe bleibt nach dem Absenden aktiv, und jeder POST
    zählt gegen das Tageskontingent (`web/remember.js` hat den Handler schon).
15. **Seitentitel:** Die Antwortseite heißt bei Annahme und Ablehnung gleich; die Titel beginnen
    mit dem Wettbewerb statt mit dem, was die Seite ist.
16. **Moderationsseite:** Der Löschlink sagt sichtbar „Diese Abgabe löschen“, sein Name ist ein
    anderer (`aria-label` überschreibt ihn); ein Häkchen ohne `for`/`id`; zwei Formulare ohne
    Namen.
17. **Zielgrößen auf Touch:** das Häkchen der Bedingungen und das Textfeld; die 24 px von WCAG
    sind über das Label erfüllt, die 44 px der Leitfäden nicht.

**Kleiner:**

18. Der Enter-Handler an „Springe zu Bild“ prüft keine IME-Eingabe (`isComposing`, `keyCode 229`).
19. Teamname ohne `autocorrect="off" autocapitalize="none" spellcheck="false"`; sein
    `autocomplete="off"` hat keinen Grund, der irgendwo steht (unsicher, ob gewollt).
20. `#example` lädt das Beispiel in den Editor, setzt aber weder Fokus noch Blick dorthin.
21. Die Karten der Startseite sind `<div>` mit `<strong>` statt `<article>` mit `<h2>`.
22. `title` als Tooltip neben `aria-label` (Bild-Browser, Moderationsseite).
23. Satz und Stylesheet: Zeilen bis rund 110 Zeichen (besser `70ch` für Fließtext), kein
    `text-wrap: balance`/`pretty`, physische statt logischer Eigenschaften, das `h1` springt per
    `@media` statt `clamp()`, ein globaler `box-sizing`-Reset, die Filter der Datenseite nicht in
    `<search>`, kein `overscroll-behavior` am Ausgabefeld.

**JavaScript und Performance:**

24. `replaceChildren()` statt der Schleifen mit `removeChild` (`web/check.js`, `web/browse.js`,
    `web/develop.js`).
25. `web/browse.js` verliert beim Entpacken die Ursache des Fehlers (`Error` mit `cause`).
26. `web/develop.js` schreibt bei jedem Tastendruck den ganzen Editor in den `sessionStorage`;
    entprellen und bei `pagehide` schreiben. Wirkung bei üblicher Größe vermutlich nicht messbar.
27. Unsicher: `web/check.js` liest jede gewählte Datei ganz und prüft sie auf dem Hauptthread,
    ohne Grenze; eine versehentlich gewählte große Datei hält den Tab fest. Eine Grenze aus
    `tools/rules.py` vor dem Lesen, mit einem Satz „hier nicht geprüft“ (nie „gültig“, Nr. 3).
28. Unsicher: `web/runner.js` holt die Bilddatei zugleich mit Pyodides Kern; mit
    `priority: 'low'` stünde sie hinten an. Im Browser zu messen (Nr. 33).
29. Wahlweise: Übergänge zwischen Seiten mit `@view-transition`, reines CSS, nur ohne
    `prefers-reduced-motion`. Eine Geschmacksfrage.

**Sicherheit und Datenschutz:**

30. **Das Abgabeformular prüft `Sec-Fetch-Site` nicht** (`service/web.py`). Ablehnen, wenn der
    Kopf da ist und nicht `same-origin` sagt; fehlt er (curl), weiter annehmen. Gewicht gering:
    Ohne Konto und Cookie könnte eine fremde Seite nur die Browser ihrer Besucher als Absender
    nutzen, etwa für das Kontingent eines bekannten Teamnamens, und das geht mit curl auch.
31. **Der Rückfall auf `Origin` der Moderationsseite nimmt auch `http://` an**
    (`service/mod.py`); auf dem Server nur `https://`, `http` nur mit `Desk`.
32. **Trusted Types:** Die einzige Senke in unserem Code ist `new Worker(...)` in
    `web/develop.js` (eine TrustedScriptURL). Sonst kein `innerHTML`, kein `eval`, kein
    `document.write` in `web/*.js` und `tools/validate.js`. Nötig wird eine benannte Policy erst,
    wenn der Server Trusted Types verlangt; dann zuerst sie, danach die Kopfzeile.
33. Der Datenschutztext schweigt zum Speicher im Browser (steht schon in `TODO.md`).

### §42.4 Was der Server dazu wissen muss

Wünsche an die Rolle `compete`, aus dem, was im Netz zu sehen war:

1. **`Permissions-Policy`** fehlt auf allen Antworten. Alles aus, bis auf `clipboard-write=(self)`:
   „Kopieren“ auf der Entwickeln-Seite schreibt in die Zwischenablage.
2. **`Cross-Origin-Resource-Policy: same-origin`** fehlt (gesetzt ist nur COOP).
3. **`Content-Type` fehlt** für `/geomforms1/data/geomforms1.npz` und das PyTorch-Rad unter
   `/pyodide/`, bei `nosniff`. Vorschlag `application/zip` für `.npz` und `.whl`, wie die
   Microdata der Datenseite schon sagen (§41).
4. **Trusted Types:** auf `/assets/runner.js` nicht möglich, weil Pyodide beim Laden von
   `torch/_C.so` JavaScript aus Zeichenketten ausführt (§37.4, Nr. 31); dort ginge es nur mit
   einer Policy, die alles durchreicht. Auf den Seiten erst, wenn `web/develop.js` seine Policy hat
   (§42.3 Nr. 32).
5. **Was unser Code ansteuert**, alles die eigene Herkunft: `fetch` auf die Bilddatei und
   `/assets/harness.py`, der Worker `/assets/runner.js`, `import()` von `/pyodide/pyodide.mjs`
   und danach alles unter `/pyodide/`, der POST an `/api/<slug>/submit`, `blob:` beim Speichern
   des Codes. Der einzige Link nach außen ist die Lizenz auf den Datenseiten (§41); falls eine
   Connection-Allowlist auch Navigationen erfasst, braucht er dort einen Eintrag.
6. **Kein Meldeziel** für CSP oder Reporting API: Es bekäme Adresse, Seite und Browser jedes
   Besuchs, und „Zugriffsprotokolle werden nicht geführt“ wäre nicht mehr wahr (Nr. 6).

**Nachtrag 2026-11-22:** Nr. 1 und Nr. 3 sind seit 13:04 im Netz (Server-Repo B51, auf Konrads
„Yes, roll out“ in der Server-Sitzung): `Permissions-Policy: camera=(), microphone=(),
geolocation=(), payment=(), usb=()`, `clipboard-write` bleibt bei der Vorgabe `self`; `.npz` und
`.whl` kommen als `application/zip`. Von hier aus nachgesehen, an der echten Seite in Chromium:
die Kopfzeilen mit `curl -I`, ein Lauf auf „Entwickeln“ mit Pyodide und torch (18,4 s, die
Datei gültig), `allowsFeature('clipboard-write')` wahr (geschrieben wurde nicht), der
Bild-Browser der Datenseite mit allen 16 384 Bildern, die Konsole ohne Meldung. Nr. 2
(`Cross-Origin-Resource-Policy`) fehlt noch; Nr. 4 bis 6 gelten weiter als Grenze, für alle
Sites der Server-Sitzung.

### §42.5 Bewusst anders

1. Kein Inline-CSS, kein Inline-Skript, kein `style`-Attribut, also auch keine Speculation Rules
   im Dokument: Nr. 5, §1.11.
2. `script-src 'self'` statt Nonce und `'strict-dynamic'`: Nr. 5; auf der eigenen Herkunft liegt
   nur, was die Allowlist baut (Nr. 2), und keine Abgabe wird ausgeliefert.
3. Kein Bundler, kein Minifizieren: §18.1. `tools/validate.js` trägt seine Node-Schale mit (Nr. 3).
4. PNG statt AVIF oder WebP für die Vorschaublätter: Sie schreibt auch der Auswerter, der nur
   polars und numpy hat (Nr. 17, Nr. 27); ein Blatt hat rund 7 kB.
5. `no-cache` mit ETag statt langer Cache-Zeit: Die Pfade tragen keine Fassung (§26.7).
6. Keine Felddaten zur Geschwindigkeit, kein Meldeziel für die CSP: Die Seite schickt nichts und
   führt keine Protokolle (Nr. 6, Nr. 19). Abgeleitet, nicht eigens entschieden.
7. Kein Trusted Types im Worker: §42.4 Nr. 4.
8. Der Teamname im `localStorage`: §31.2.
9. Löschen per Mail statt Knopf: §4.1, ohne Konto wüsste ein Knopf nicht, wer fragt.
10. Eine ungültige Datei sperrt das Absenden nicht: Im Browser wird nur gelesen, entschieden wird
    im Dienst (§18.3, Nr. 3).
11. Die Moderationsseite hat kein Skript: Nr. 23.
12. Kein CAPTCHA und kein Honeypot, stattdessen Kontingente: Nr. 5, Nr. 13, Nr. 14.
13. `autocomplete="off"` an den Seed-Feldern: Nr. 35.
14. Die Meldungen des Validators sind englisch: §1.8, §18.4; ob übersetzt wird, ist offen (§14
    Nr. 19). Nur das fehlende `lang` ist eine Abweichung (§42.3 Nr. 7).
15. Fachwörter wie Accuracy und Macro-F1 ohne `lang`: §1.8; WCAG 3.1.2 nimmt sie aus.
16. Auf schmalen Bildschirmen weicht die Spalte mit der Zeit, statt die Tabelle zu stapeln: §1.12.
17. Die Bestenliste lässt sich nicht umsortieren: Sie hat eine Ordnung, den Rang, und die Seite
    hat kein Skript (Nr. 5).
18. Die schmale Scrollleiste im weichen Ton: §23.1, Konrads „die scrollbar ist hässlich“. Ihr
    Griff hat auf `--card` nur 2,31 : 1 (hell) und 2,94 : 1 (dunkel); die Leitfäden verlangen
    3 : 1. Zur neuen Entscheidung in `TODO.md`.

### §42.6 Browser-Unterstützung: ein Vorschlag, nicht entschieden

Das Repo hat keine Politik, die Leitfäden setzen „Baseline Widely available“ voraus. Vorschlag:

- **Untergrenze ist Widely available.** Was die Seite tragen muss (Lesen, Prüfen, Abgeben, die
  Bilder ansehen, ein Modell laufen lassen), nutzt nur das.
- **Newly available und Limited nur als Zugabe**, ohne die die Seite dasselbe kann: heute schon
  `scrollbar-color`; aus §42.3 `text-wrap`, `fetch(…, { priority })`, Übergänge zwischen Seiten.
  `isComposing` nur mit dem Rückfall auf `keyCode 229`.
- **Gesehen in Chromium, Firefox und Safari**, je einmal vor der öffentlichen Fassung. Bisher nur
  Chromium (`TODO.md`).

### §42.7 Gebaut: das Bündel Barrierefreiheit, Nr. 1 bis 17 (2026-11-22)

Konrads „jetzt kannst du dich an die arbeit machen“ auf den Vorschlag, zuerst Nr. 1 bis 17 als
ein Bündel zu bauen. Commit `3e3d66f`.

1. **Landmarken:** Hinweis auf die Vorschau und Sprachumschalter stehen in einem
   `<header class="top">` vor `<main>`, der Fuß steht dahinter; Fuß und Umschalter sind
   benannte `<nav>` mit einer Liste (`listed_links()`), der Punkt dazwischen kommt aus dem
   Stylesheet und wird nicht vorgelesen (`content: "·" / ""`, davor die Zeile ohne Alternativtext
   als Rückfall).
2. **Fehler am Feld:** jedes Pflichtfeld des Formulars beginnt mit `aria-invalid="false"`, hat
   einen Satz `submit.*.missing`, den das Stylesheet über `:user-invalid` zeigt, und das neue
   `web/form.js` hält `aria-invalid` und `aria-describedby` dazu im Gleichtakt, nach dem Skript
   des Leitfadens `forms/validate-input-after-interaction`: der Fehler wird beim Verlassen des
   Feldes einmal angesagt, über eine Region, die man nicht sieht. Eine Datei, die die Prüfung
   ablehnt, markiert `web/check.js` als ungültig und nennt das Urteil als Beschreibung;
   `web/form.js` lässt diese Markierung stehen.
3. **Pflichtfelder:** ein `*` hinter dem Label, für Screenreader verborgen, und der Satz
   `submit.required` vor dem Formular.
4. **Hinweise:** jedes Feld nennt seinen Hinweis per `aria-describedby`, auch der Editor seinen
   Ausweg (Esc, dann Tab), der Knopf „Ausführen“ und das Laden einer Datei ihren.
5. **Fokus:** Vor/Zurück im Bild-Browser, der Knopf, der die Bilder lädt, und „Ausführen“ werden
   nicht mehr `disabled`, sondern `aria-disabled` und tun dann nichts; so behalten sie den
   Fokus. Sind die Bilder da, geht der Fokus auf die erste Auswahl; „Nicht übernehmen“ gibt ihn an
   das Dateifeld.
6. **Live-Regionen:** Der Bild-Browser sagt einmal, dass und wie viel er lädt, und zählt die
   Bytes in einem `<progress>`, nicht mehr im Satz. `aria-live` neben `role="status"` ist
   gestrichen. Die vier Regionen auf „Entwickeln“ bleiben: Jede antwortet auf eine eigene
   Handlung (Beispiel, Lauf, Prüfung, Datei) und spricht nur dann.
7. **Sprache:** Die Liste der Validator-Meldungen trägt `lang="en"` (`VALIDATOR_LANG`, als
   `data-messages` an die Seite). **Bewusst anders:** Die Ausgabe eines Modells bekommt keine
   Sprache, denn sie ist die, in der das Modell druckt.
8. **Tabellen:** Spaltenköpfe mit `scope="col"`, der Teamname als Zeilenkopf, und jeder Kasten
   mit Tabelle ist ein Bereich, den die Tastatur erreicht und den die Überschrift darüber benennt
   (Bestenliste, jeder frühere Durchlauf, die abgelehnten, auf der Moderationsseite Liste und
   Verwerfen). Die Schlüssel der kleinen Tabellen dort sind Zeilenköpfe.
9. **Codeblöcke:** `code_block()` schreibt `<pre tabindex="0"><code>`, die Ausgabe des Modells
   steht in `<samp>`; die Blöcke im Text des Wettbewerbs und die Dateien der Moderationsseite
   ebenso.
10. **Pfad:** `crumbs()` schreibt `<nav class="crumbs">` mit `<ol>`, die Seite selbst als Link mit
    `aria-current="page"`; eine Antwort und die Unterseiten der Moderation haben keinen eigenen
    Schritt.
11. **Schriftgröße:** `font: 100%/1.55`, der Editor `1rem`.
12. **`<meta name="color-scheme" content="light dark">`** in jeder Seite.
13. **Kontrastmodus:** die gefüllten Knöpfe haben `border: 1px solid transparent`; der aktuelle
    Schritt des Pfads ist dort unterstrichen.
14. **Einmal absenden:** `web/form.js` sperrt den Knopf, nachdem der Browser das Formular
    genommen hat, und gibt ihn frei, wenn die Seite wieder gezeigt wird (`pageshow`).
15. **Seitentitel:** die Unterseiten zuerst mit dem, was sie sind („Daten · Dreiecke gegen
    Quadrate“), die Antwort mit ihrer Überschrift („Angekommen · …“, „Nicht angenommen · …“).
16. **Moderationsseite:** der Löschlink mit Worten hat kein `aria-label` mehr, das Häkchen beim
    neuen Durchlauf `id` und `for`, die zwei Formulare einen Namen.
17. **Zielgrößen:** unter `pointer: coarse` sind Häkchen und Felder größer, Knöpfe mindestens
    2,75 rem hoch.

**Gehalten von Tests:** `test_every_page_is_landmarks_lists_and_named_boxes` (jede gebaute
Seite), `test_a_required_field_says_so_and_says_what_is_missing`,
`test_the_text_takes_the_size_the_visitor_chose`; `web/form.js` steht in der Allowlist und im
Test, der Skripte ohne eigene Wörter verlangt.

**Gesehen im Probierstand, in Chromium:** Leer abgeschickt zeigt das Formular alle drei Sätze,
`aria-invalid` ist `true`, der Fokus steht im ersten Feld; ein verlassenes leeres Feld wird mit
„Teamname: Der Teamname fehlt.“ angesagt, Tippen nimmt alles zurück; eine abgelehnte Datei
markiert das Dateifeld, eine gültige nicht mehr; Bilder laden mit Balken, der Fokus geht danach
auf die Auswahl; ein Lauf auf „Entwickeln“ lässt den Fokus auf dem Knopf; bei 375 px scrollt
keine Seite seitlich. **Nicht gesehen:** ein Screenreader, der Kontrastmodus von Windows,
Firefox und Safari.

**Ausgeliefert am 2026-11-22** (Konrads „Ja, alles drei“): `site/deploy-app.sh` um 13:46,
`site/deploy.sh` um 13:47, weil der Auswerter die Bestenliste und die Unterseiten rendert (CLAUDE.md
Nr. 27). Danach von außen gelesen, elf Seiten in beiden Sprachen: drei Landmarken, benannte
Listen, der Pfad mit der Seite selbst, `color-scheme`, Codeblöcke mit `tabindex`; die Bestenliste
mit Durchlauf 2 und Durchlauf 1 je ein benannter Bereich mit Zeilenköpfen; `assets/form.js` als
JavaScript, und auf der echten Abgabeseite wurde ein verlassenes leeres Teamfeld markiert und
angesagt (abgeschickt wurde nichts), die Konsole blieb leer.

### §42.8 Gebaut: Nr. 18 bis 33 (2026-11-22)

Konrads „Bau Nr. 18 bis 33 auch noch“, am selben Tag. Damit ist jede Abweichung aus §42.3
gebaut; offen bleiben die Browser-Politik (§42.6) und die Scrollleiste (§42.5 Nr. 18).

18. **Enter in „Springe zu Bild“** prüft `isComposing` und `keyCode 229`: das Enter, das ein Wort
    einer Eingabemethode beendet, springt nicht.
19. **Teamname:** `autocorrect="off" autocapitalize="none" spellcheck="false"`. **Bewusst
    behalten:** `autocomplete="off"`, und jetzt mit Grund im Code: Der Browser böte sonst Namen
    aus anderen Formularen an, den eigenen darunter, und der Hinweis verlangt ein Pseudonym.
20. **`#example`** setzt den Fokus in den Editor. Dafür heißt der Beispielblock jetzt
    `example-code`: Unter dem alten Namen war er seit Nr. 9 fokussierbar und nahm sich als Ziel
    der Adresse den Fokus selbst (im Probierstand gesehen und behoben).
21. **Die Karten der Startseite** sind `<article>` mit `<h2>`; die Startseite hat eine Gliederung.
22. **Keine Tooltips** neben `aria-label`: im Bild-Browser und am Mülleimer der Moderationsseite.
23. **Satz und Stylesheet:** Fließtext höchstens `70ch` breit (nicht die Zeilen mit Knöpfen),
    `text-wrap: balance` für Überschriften und `pretty` für Absätze, logische statt physischer
    Seiten (`margin-inline-start`, `text-align: start`, `inset-inline-end` …), das `h1` wächst mit
    `clamp()` statt bei einer Breite zu springen, `box-sizing` nur noch dort, wo eine Breite
    gesetzt ist (Spalte, Felder, Zellen), die Filter der Datenseite in `<search>`,
    `overscroll-behavior: contain` am Ausgabefeld.
24. **`replaceChildren()`** statt der Schleifen mit `removeChild`.
25. **`web/browse.js`** gibt die Ursache eines Fehlers beim Entpacken mit (`Error` mit `cause`);
    die Seite zeigt weiter nur die Art.
26. **Der Editor** wird 300 ms nach der letzten Taste gespeichert und beim Verlassen der Seite
    sofort, nicht mehr bei jeder Taste.
27. **Eine Datei, größer als jede Abgabe** (`CSV_MAX` aus `tools/rules.py`), liest die Prüfung
    im Browser nicht: Sie sagt `check.toolarge` („hier nicht geprüft“, nie „gültig“, Nr. 3) und
    markiert das Feld.
28. **Die Bilddatei** holt der Läufer mit `priority: 'low'`, hinter dem Interpreter. **Nicht
    gemessen**, ob ein Lauf dadurch früher beginnt (Nr. 33); ein Browser ohne Priorität
    übergeht sie.
29. **Übergänge zwischen Seiten:** `@view-transition { navigation: auto; }`, nur ohne
    `prefers-reduced-motion`. Das war die offene Geschmacksfrage; Konrads „auch noch“ hat sie
    beantwortet.
30. **Der Dienst lehnt ein Formular von einer anderen Seite ab:** Sagt der Browser mit
    `Sec-Fetch-Site` etwas anderes als `same-origin`, antwortet er mit 403 und `sub.foreign`,
    bevor er etwas liest, einreiht oder zählt. Ohne die Kopfzeile (curl) geht es weiter.
31. **Der Rückfall auf `Origin`** der Moderationsseite nimmt auf dem Server nur `https://` an,
    `http://` nur mit `Desk`; ein Test schickt `Origin: http://<host>` und bekommt 403.
32. **Trusted Types:** `web/develop.js` legt die Policy `compete-worker` an, die einen Worker nur
    von der eigenen Herkunft unter `/assets/` zulässt, und startet den Läufer über sie. Ohne
    Trusted Types in der CSP ändert das nichts; mit `require-trusted-types-for 'script'` und
    `trusted-types compete-worker` liefe „Entwickeln“ weiter, und keine andere Seite hat eine
    Senke. Lehnt eine CSP die Policy ab, sagt die Seite, dass der Lauf nicht starten konnte, und
    der Knopf ist wieder frei. Auf `/assets/runner.js` bleibt es bei §42.4 Nr. 4.
33. **Der Datenschutztext sagt, was der Browser speichert:** ein Abschnitt „Was Ihr Browser
    speichert“ (`texte/datenschutz-browser.html`) mit dem Teamnamen im `localStorage`, nur mit
    dem Formular (`-team.html`), und dem Code im `sessionStorage`, nur mit „Entwickeln“
    (`-code.html`); ohne beides kein Abschnitt. Ein Test hält Schalter, Text und die Schlüssel
    der Skripte zusammen. **Entwurf**, wie die anderen Rechtstexte; ob der Teamname im
    `localStorage` nach § 25 TDDDG eine Einwilligung braucht, ist eine Rechtsfrage für Konrad
    (der Eintrag entsteht erst mit dem Absenden).

**Gehalten von Tests:** `test_a_form_from_another_page_is_refused_before_anything_counts`,
`test_the_privacy_text_says_what_the_browser_keeps_exactly_when_something_keeps_it`, der Fall mit
`Origin: http://` in `tests/test_mod.py`, die Grenze und ihr Satz im Test des Formulars.

**Gesehen im Probierstand, in Chromium:** die Startseite mit der Karte als Artikel; eine Datei
von 200 kB auf der Prüfseite nicht gelesen und als zu groß gemeldet; `#example` mit dem Fokus im
Editor; ein Lauf auf „Entwickeln“ über die Policy (7,8 s); Enter in „Springe zu Bild“ führt auf
die Seite mit Bild 500; kein Absatz breiter als `70ch` außer den Zeilen mit Knöpfen.
**Nicht gesehen:** ein Formular von einer fremden Seite im echten Browser (nur der Test), die
Übergänge zwischen Seiten, Firefox und Safari.

**Ausgeliefert am 2026-11-22** (Konrads „Ja, alles drei“, Commit `66d6260`): `site/deploy-app.sh`
um 15:23, `site/deploy.sh` um 15:24. Danach von außen gelesen: die Startseite mit dem Artikel
(vom Auswerter geschrieben), der Abschnitt „Was Ihr Browser speichert“ mit beiden Absätzen, der
Block `example-code`, die Policy in `assets/develop.js`, die Übergänge im Stylesheet, `<search>`
und die Grenze der Prüfung auf ihren Seiten. Eine Anfrage mit `Sec-Fetch-Site: cross-site` an
`/api/geomforms1/submit` bekam 403: Caddy reicht die Kopfzeile durch, und der Dienst weist ab,
bevor er liest. Auf „Entwickeln“ im Netz: `#example` gibt den Fokus in den Editor, ein Lauf über
die Policy war nach 12,3 s fertig, die Datei gültig, die Konsole leer. **Noch nicht gesehen:**
eine echte Abgabe aus dem Browser seit der Sperre (`TODO.md`).

## §43 Konrads Antworten vom 2026-11-23

Zu den Punkten, die in `TODO.md` auf ihn warteten:

1. **Nutzungsbedingungen und Startseite (§32.4):** „Das ist schon OK so“: Ein Teil der
   Bestenliste steht eben an mehreren Stellen. Keine neue Fassung dafür.
2. **Die offenen Punkte aus §14** (3, 4, 9, 11, 15, 17, 19): „erstmal OK so“. Was gebaut ist,
   bleibt; später kommt ein Review der ganzen Spielregeln.
3. **Farbton 295 und das Logo sind freigegeben.**
4. **Browser-Unterstützung (§42.6): Widely available.** Der Vorschlag gilt damit, wie er dort
   steht: Was die Seite tragen muss, nutzt nur Baseline Widely available; Newly available und
   Limited nur als Zugabe, ohne die die Seite dasselbe kann.
5. **Die schmale Scrollleiste (§42.5 Nr. 18): so lassen.**
6. **Der Teamname im `localStorage` (§42.8 Nr. 33):** Wer abschickt, bestätigt die
   Nutzungsbedingungen, und dort soll stehen, dass der Teamname im `localStorage` gespeichert
   wird. Gebaut in §43.1.
7. **Die deutschen Texte der Oberfläche:** vorerst in Ordnung; Konrad sieht sie später
   systematisch durch.
8. **Englische Fassungen von Impressum und Datenschutz**, mit `hreflang` ausgeliefert: §43.2.
9. **Löschen im Netz:** Der Mülleimer der Moderationsseite hat für Konrad wie geplant
   funktioniert.
10. **Integrationstests im Browser**, zunächst einfache Abläufe: §43.3.
11. **`npx modern-web-guidance`:** „mach doch gerne.“ §43.4.
12. **Der Hook vor dem Push ist zu langsam:** „FIX IT“. §43.5.
13. **Kein Seed von Durchlauf 1 in die Seed-Historie** (§40.3 Nr. 8 fällt weg). Stattdessen ein
    **Reset**: Der erste echte Durchlauf 1 beginnt mit Seeds aus der Moderationsseite. §43.6.
14. **Zwei weitere Wettbewerbe:** Dreiecke, Quadrate und Kreise ohne Störungen (die
    Einsteiger-Challenge) und eine Regression: den Flächeninhalt des Dreiecks schätzen, trotz
    störender Kreise. **Neue Wettbewerbe entstehen auf der Moderationsseite** und sind nicht
    öffentlich, bis man einen Schalter umlegt; die beiden neuen nur auf diesem Weg. §43.7.

### §43.1 Die Einwilligung für den Teamnamen in den Nutzungsbedingungen

Neue Fassung der Nutzungsbedingungen, **`TERMS_VERSION = "2026-11-23"`** (`CLAUDE.md` Nr. 20):

- Ein Abschnitt „Was Ihr Browser sich merkt“: Mit dem Absenden legt die Abgabeseite den
  Teamnamen im `localStorage` ab (`compete.team`); **mit dem Häkchen willigen Sie darin ein**;
  der Eintrag bleibt auf dem Gerät; Löschen mit den Website-Daten widerruft die Einwilligung,
  bis zur nächsten Abgabe.
- Der Satz am Häkchen sagt es selbst, in beiden Sprachen: „… und mein Browser merkt sich den
  Teamnamen.“ So steht die Einwilligung dort, wo sie gegeben wird, nicht nur im verlinkten Text.
- Der Absatz zum Teamnamen im Datenschutztext (`texte/datenschutz-browser-team.html`) nennt die
  Grundlage: Einwilligung nach § 25 Abs. 1 TDDDG, mit dem Häkchen beim Absenden.

`web/remember.js` ändert sich nicht: Es schreibt erst im `submit`-Ereignis, und das gibt es nur,
wenn der Browser das Formular abschickt, also mit gesetztem Pflicht-Häkchen. Ob eine Einwilligung,
die mit den Bedingungen gekoppelt ist, als freiwillig gilt, bleibt eine Rechtsfrage; gebaut ist,
was Konrad vorgegeben hat.

**Ausliefern:** Das Formular schickt die neue Fassung, der Dienst verlangt genau sie, also
`site/deploy-app.sh` und `site/deploy.sh` unmittelbar nacheinander.

### §43.2 Impressum und Datenschutz auf Englisch

`/en/imprint/` und `/en/privacy/`, gebaut aus `texte/en/` mit denselben Dateinamen und
Platzhaltern wie die deutschen Teile, auf denselben Schaltern (Abgabe, Auswertung, Browser).
Beide Fassungen nennen sich gegenseitig als `hreflang`-Alternative, `x-default` ist die englische
wie überall (§1.8). Die englische sagt oben, dass sie eine Übersetzung ist und bei Abweichung
der deutsche Text gilt, mit Link. Die Fußzeile verlinkt die Rechtstexte in der Sprache der Seite;
die Nutzungsbedingungen bleiben deutsch („Terms (in German)“). Titel und Beschreibung stehen
in `STRINGS` (`legal.*.description`, `nav.imprint`, `nav.privacy`).
`test_the_english_legal_texts_are_the_german_ones_part_for_part` hält jeden Teil gegen seinen
deutschen. **Entwurf** wie die deutschen; freigegeben wird mit ihnen.

### §43.3 Integrationstests im Browser

`tests/test_browser.py`: die Seiten in Chromium, mit ihren eigenen Skripten und unter der CSP, die
`tools/dev.py` je Pfad schickt wie Caddy, gegen den ganzen Probierstand (Dienst, Worker,
Auswerter, Moderation). **Playwright für Python, `1.65.2`** in der Dev-Gruppe, mit seinem eigenen
Chromium (Chrome for Testing, Revision 1255), festgenagelt über die Fassung von Playwright im
Lockfile. `uv run playwright install chromium-headless-shell` legt ihn hin; Hook und CI tun das
vor den Tests (`tests/test_hook.py` hält beide gleich). Fehlt der Browser, scheitern die Tests,
statt zu überspringen. `1.65.1` wäre die Fassung gewesen, die hAInrich2 für Node nimmt, aber das
Python-Paket gleicher Nummer will Revision 1254, die hier nicht liegt (Playbook §3.7).

Die ersten Abläufe, sieben Tests in 13 s:

1. **Jede Seite** (Startseiten, Wettbewerb, Daten, Prüfen, Abgabe in beiden Sprachen, Über,
   Rechtstexte): Antwort 200, keine Anfrage an eine fremde Herkunft, kein Fehler eines Skripts,
   nichts auf der Konsole (eine CSP, die etwas sperrt, schriebe dorthin).
2. **Prüfseite:** eine gültige Datei heißt gültig, eine kaputte bekommt ihre Probleme
   (`lang="en"`), das Feld `aria-invalid`, und keine Anfrage geht an den Dienst.
3. **Abgabe durch das Formular der Seite:** ausfüllen, absenden, Antwort lesen; danach steht das
   Team auf der Bestenliste, und der nächste Besuch des Formulars hat den Teamnamen wieder.
4. **Leeres Formular:** geht nicht ab, jedes Pflichtfeld ist markiert und nennt seinen Fehler,
   nichts erreicht den Dienst, und der Browser merkt sich nichts.
5. **Datenseite:** Bilder laden, eine Seite blättern, auf den Testsatz wechseln.
6. **Sprache:** ein Klick auf „English“, dann auf „Privacy“ in der Fußzeile.
7. **„Entwickeln“** (nur mit `vendor/pyodide/`, wie die anderen Pyodide-Tests): das
   Rate-Modell läuft im Worker der Seite unter dessen CSP, und der Weg zur Abgabe legt
   `submission.csv`, `model.py` und `UMGEBUNG.md` ins Formular; die Datei ist gültig.

**Nicht darin:** Firefox und Safari (Playwright hätte beide, hier liegen Firefox 1572 und
WebKit 2388; ein zweiter Lauf wäre ein Parameter), die Zwischenablage, der Dateidialog auf
„Entwickeln“, die Moderationsseite im Browser, und die Seite im Netz (der Smoke-Test, `TODO.md`).

### §43.4 `npx modern-web-guidance`, gelaufen

Das Paket `modern-web-guidance@1.0.1` (npm, veröffentlicht vom Chrome-Team unter
`GoogleChrome/modern-web-guidance-src`, Apache-2.0) wurde vorher angesehen: Prüfsumme wie im
Register (`sha512-5ztUh5F1…`), keine Abhängigkeiten, und **es schickt ohne Gegenwehr Telemetrie an
Google** (`play.googleapis.com/log`, abschaltbar mit `DISABLE_TELEMETRY=1`). Gelaufen ist es
deshalb aus dem entpackten Paket mit abgeschalteter Telemetrie, nicht über `npx`, und nur sein
Scan:

    DISABLE_TELEMETRY=1 node …/modern-web.mjs legacy-scan <Kopie von web/, tools/validate.js und dist/ ohne Pyodide> --json

**Ergebnis: 0 Funde**, „No legacy patterns found across 38 guides (52 rules; ~20% of the
guidance corpus)“. Warum es im November nicht lief: Die Server-Sitzung hatte es nicht
ausgeführt, weil es ungeprüften Code aus dem Netz holt; ob es darf, war Konrads Entscheidung (§42).

**Was der Scan nicht ist:** Er prüft nur die Muster, für die es feste Regeln gibt. Das Paket
bringt **210 Leitfäden** mit (Stand `2026_11_10-47b4c80e`); die Prüfung in §42 hat die 52
gelesen, die am 2026-11-21 im öffentlichen Depot lagen. Die übrigen sind nicht gelesen
(`TODO.md`).

### §43.5 Der Hook in anderthalb Minuten

Gemessen am 2026-11-23: `uv run pytest` brauchte 7:51 min, davon rund fünf in den Tests, die ein
Modell in Pyodide laufen lassen (je 8 bis 25 s, einer 85 s, weil er neun Fälle nacheinander
startete). Jetzt:

- **`pytest-xdist`** (Dev-Gruppe, im Lockfile), und `pyproject.toml` setzt
  `addopts = "-n auto --dist worksteal"`: alle Kerne, und ein freier Worker übernimmt, was ein
  beschäftigter noch nicht begonnen hat. Das gilt für Hook, CI (vier Kerne) und jeden Aufruf;
  einen einzelnen Test zum Debuggen mit `-n0`.
- Der Test mit den neun Absagen der Schnittstelle ist parametrisiert, ein Fall je Test.

**Gemessen:** 634 Tests in 87 s auf 16 Kernen (vorher 471 s), alle grün; mit Lint und Typen
gut anderthalb Minuten. Nebenher nötig war nichts: Kein Test teilte sich einen Port, eine Datei
im Depot oder einen Klon. Der Keepalive für `git push` (`GIT_SSH_COMMAND`) schadet nicht, ist
aber nicht mehr nötig.

### §43.6 Der Reset: Durchlauf 1 aus der Moderationsseite

Konrad: „Den Seed von Durchlauf 1 in die Seed-Historie legen brauch ich nicht. Ich will
stattdessen einen Reset, sodass wir mit einem aus der Oberfläche generierten Seed den ersten
echten Durchlauf 1 starten.“

**Wie es gebaut wird:**

1. **Ein Knopf „Zurücksetzen“ auf der Moderationsseite**, mit Häkchen der Zustimmung und den
   drei Sperren wie der Mülleimer. Er legt einen Auftrag ab (`service/draws.py`), wie ein neuer
   Durchlauf; ausgeführt wird er vom Ziehen unter dem Benutzer des Auswerters.
2. **Das Ziehen legt beiseite, statt zu löschen:** die Seed-Historie des Wettbewerbs nach
   `<seeds>/.retired/<slug>-<Zeitpunkt>/` (bleibt geheim und in der Sicherung), die Labels
   nach `<labels>/retired/<slug>-<Zeitpunkt>/`, und legt im neuen Verzeichnis der Historie eine
   Datei `reset.json` an (Wettbewerb und Zeitpunkt, kein Seed).
3. **Nach dem Reset hat der Wettbewerb keinen Durchlauf.** Die Seiten sagen das: keine Bilder,
   kein Formular, keine Seite „Entwickeln“, die Bestenliste leer; die Prüfseite und die
   Beispielabgabe bleiben (sie hängen nur am Vertrag). Der Auswerter nimmt die Seiten, die es
   ohne Durchlauf nicht gibt, aus seinem Baum.
4. **Durchlauf 1 entsteht wie jeder andere** auf der Moderationsseite, mit getippten oder
   gewürfelten Seeds (§40.4), und beginnt mit seinem Zeitpunkt. Seine Labels heißen
   `<slug>.1.csv`, seine Bilder liegen im Baum des Auswerters.
5. **Abgaben vor dem Beginn von Durchlauf 1** gehören zu keinem Durchlauf: Sie bleiben im
   Depot (der Mülleimer kann sie entfernen), stehen aber auf keiner Bestenliste.
6. **Der eingebaute Satz vom 2026-11-18 ist danach kein Durchlauf mehr.** Er bleibt im Depot
   für die Vorschaukarte, die Tests und den Probierstand. Der Bau liefert für die Seite keine
   Bilddatei mehr aus und schreibt die Wettbewerbsseiten als Rückfall ohne Durchlauf; was im Netz
   gilt, schreibt der Auswerter.
7. **Bis zum Reset gilt das Alte:** Ohne `reset.json` ist Durchlauf 1 der mitgebrachte Satz
   (Labels `<slug>.csv`), wie bisher. So ändert die Auslieferung allein nichts an den Daten im
   Netz; der Reset ist Konrads Klick. Wettbewerbe aus der Moderation (§43.7) haben nie einen
   mitgebrachten Durchlauf.

### §43.7 Wettbewerbe aus der Moderationsseite

Konrad: „Ich möchte das so machen, dass man neue Challenges im Moderationsinterface anlegen
kann, und die sind dann noch nicht öffentlich sichtbar, bis man einen Schalter umlegt. […] Du
sollst die neuen 2 Challenges dann auch nur über diesen Moderationsweg einstellen.“ Die zwei:
Dreiecke, Quadrate und Kreise ohne Störungen (Einsteiger), und eine Regression, den
Flächeninhalt des Dreiecks schätzen, trotz störender Kreise.

**Was ein Wettbewerb ist:**

- **Eine Art** ist Code im Depot (`tools/kinds.py`): Generator, Vertrag, Klassen, Texte beider
  Sprachen, Beispielmodell. Eine neue Art ist eine Änderung am Code wie bisher ein neuer
  Wettbewerb; ein neuer Wettbewerb einer bekannten Art nicht. Zwei Arten kommen dazu, beide mit
  dem neuen Generator `tools/shapes.py` (eigene Fassung, nur NumPy, eingefroren, sobald ein
  Durchlauf aus ihm gezogen ist, wie der von geomforms1):
  - **`formen`**: Klassifikation; welche Formen (mindestens zwei aus Dreieck, Quadrat, Kreis),
    Störkreise ja oder nein, verringerter Kontrast ja oder nein.
  - **`flaeche`**: Regression; je Bild ein Dreieck, vorherzusagen ist sein Flächeninhalt in
    Pixeln² (die Fläche des gezeichneten Dreiecks, nicht der sichtbare Teil); Störkreise und
    Kontrast wie oben.
- **Ein Wettbewerb aus der Moderation** ist ein Eintrag `<wettbewerbe>/<slug>.json` auf dem
  Server: Kürzel, Art, Parameter, Titel und Kurztext je Sprache, öffentlich ja oder nein,
  angelegt wann. Kein Seed, kein Label. Geschrieben nur vom Ziehen (Benutzer des Auswerters) auf
  einen Auftrag der Moderationsseite; gelesen von Dienst, Moderationsseite, Auswerter und
  Ziehen. geomforms1 bleibt im Code (`geomforms1/evaluate.py`) und ist immer öffentlich.
- **Nicht öffentlich** heißt: Der Auswerter schreibt für ihn keine Seite und nennt ihn nicht auf
  der Startseite, der Dienst nimmt keine Abgabe an, und die Moderationsseite zeigt ihn mit dem
  Schalter. Durchläufe kann er schon haben, damit man vor dem Umlegen sieht, was er zeigt (die
  Moderationsseite zeigt dafür die Vorschaublätter des laufenden Durchlaufs). Umlegen ist ein
  Auftrag wie ein Durchlauf; zurück auf nicht öffentlich nimmt seine Seiten wieder aus dem Baum.

**Metriken der Regression:** gereiht nach **RMSE** (kleiner ist besser), bei Gleichstand nach
**MAE**, dann die frühere Abgabe; gezeigt wie bei der Klassifikation auf der Hälfte der
Testfälle (§30). Festlegung der Sitzung, zu kippen.

**Was die Rolle braucht** (Anfrage an die Server-Sitzung, erst nach Konrads Wort dort):

1. Ein Verzeichnis für die Einträge (etwa `/var/lib/compete/competitions`), Eigentümer
   `compete-score`, lesbar für `compete-web` und `compete-mod`; `--competitions` für Dienst,
   Moderationsseite, Auswerter und Ziehen, und das Ziehen darf dort schreiben.
2. **Caddy nimmt den Baum des Auswerters zuerst, für jeden Pfad**, statt der Liste je Wettbewerb
   (`compete_score_wettbewerbe`): Ein Wettbewerb aus der Moderation hat sonst keine Route. Der
   Baum enthält nur, was der Auswerter beim Namen schreibt (`board_files()`, die Startseiten,
   die Bilddatei); ausgenommen bleiben `/api/`, die Moderation und jeder Pfad mit einem Glied,
   das mit einem Punkt beginnt (dort legt `publish()` seine halben Dateien ab).
3. Die CSP-Muster gelten schon für jedes Kürzel; dafür ändert sich nichts.

### §43.8 Gebaut: Reset und Wettbewerbe aus der Moderation (2026-11-23)

**Ausgeliefert am 2026-11-23** (Konrads „Ja, alles drei“, Commit `e3ac41b`, zusammen mit §43.1 bis
§43.5 und §44): `site/deploy-app.sh` von 16:15 bis 16:16 (40 Dateien; `compete-web` und
`compete-mod` danach stabil, `compete-draw` und `compete-score` je einmal gelaufen),
`site/deploy.sh` um 16:17. Die Rolle ist unverändert, also gibt es im Netz noch keinen Wettbewerb
aus der Moderation; der Reset ist auf der Moderationsseite da.

**Von außen gemessen, gleich danach:** 20 Adressen antworten mit 200 (Startseiten, alle Seiten
von geomforms1, Bilddatei, Vorschaublatt, drei Karten, die englischen und deutschen Rechtstexte,
`leaderboard.json`). Neun Dateien aus dem Bau sind Byte für Byte die gebauten (die drei Karten,
die englischen Rechtstexte, Datenschutz, Nutzungsbedingungen, Prüfseite, Validator). Die Seiten
des Auswerters sind die neuen: Die Wettbewerbsseite nennt `og-card-de.png`, oben Durchlauf 2 seit
19.11.2026, 23:41 UTC, darunter Durchlauf 1; das Formular trägt `value="2026-11-23"` und „mein
Browser merkt sich den Teamnamen“. Dass der Auswerter schrieb, heißt auch, dass das Ziehen die
Bilddatei von Durchlauf 2 aus den Seeds neben die Tabellen gelegt hat: Ohne sie hätte er nicht
bewertet. `leaderboard.json` trägt weiter `accuracy` und `macro_f1`. Im Browser: die englische
Wettbewerbsseite ohne Meldung auf der Konsole, `/en/imprint/` mit dem Hinweis auf die deutsche
Fassung. **Nicht gesehen:** die Moderationsseite im Netz (401 ohne Anmeldung), eine Abgabe seit
der neuen Fassung der Nutzungsbedingungen.

| Datei | Was sie tut |
|---|---|
| `tools/contest.py` | **Neu.** `Contest`: alles, was `geomforms1/evaluate.py` an Bewerten, Reihen und Seiten hatte, für jeden Wettbewerb. `METRICS`: Accuracy und Macro-F1 für eine Klassifikation, RMSE und MAE für eine Regression (kleiner ist besser). `board_files()` umfasst jetzt auch Prüfseiten und Beispielabgabe, und ohne Durchlauf (`runs=[]`) nur Wettbewerbsseite, Prüfseiten, Beispielabgabe und `leaderboard.json`. |
| `geomforms1/evaluate.py` | Nur noch Definition, Texte, Generator und `CONTEST`; jeder Name des Objekts ist als Modulname erreichbar. |
| `tools/kinds.py`, `tools/shapes.py`, `kinds/examples/` | **Neu.** Die zwei Arten mit ihren Texten in beiden Sprachen, der Generator (Dreieck, Quadrat, Kreis; Störkreise und Kontrast wie bei geomforms1, aber schaltbar), vier Beispielmodelle (Klasse 0; Mittelwert der Trainingswerte). `Definition` und `checked()`: was ein Eintrag sein darf. |
| `service/competitions.py` | **Neu.** Die Einträge lesen (über den Deskriptor, nie über einen Link, jedes Feld geprüft; was keiner ist, wird genannt und übergangen), schreiben, umschalten; `every()` und `find()` für alle Dienste. |
| `service/runs.py` | Ein Durchlauf 1 ist mitgebracht oder gezogen; `reset.json`; Labels `<slug>.<n>.csv` für jeden gezogenen; `run_of()` sagt 0 vor dem ersten; `retired_files()` für die Seeds beiseitegelegter Historien. |
| `service/draws.py` | Aufträge `reset`, `public`, `create`; `after` darf 0 sein; `leave()` für jeden Auftrag. |
| `service/draw.py` | Zieht mit dem Generator des Wettbewerbs, auch Durchlauf 1; führt Anlegen, Umschalten und Reset aus; legt die Bilder neben die Tabellen; der Durchlauf nennt Art und Parameter. |
| `service/score.py` | Jeder Wettbewerb; ohne Durchlauf ohne Labels; Bilder eines gezogenen Durchlaufs aus den Tabellen, in den Baum nur für einen öffentlichen; `prune()`; Vorschaublätter neben die Tabellen; die Startseite nennt nur öffentliche und weiß, welche einen Durchlauf haben. |
| `service/mod.py` | Abschnitt „Wettbewerbe“: Liste, Vorschaublätter (`?bild=`), Schalter, Reset, je Art ein Formular zum Anlegen; Durchläufe auch ohne einen; Spalten nach den Metriken des Wettbewerbs. `--competitions`. |
| `service/app.py`, `service/web.py` | Der Dienst liest bei jeder Abgabe, welche Wettbewerbe öffentlich sind (`--competitions`). |
| `tools/build.py`, `tools/sitelib.py` | Der Bau schreibt die Wettbewerbe ohne Durchlauf, ohne Bilddatei (nur mit `training=` einen Durchlauf 1); die Startseite sagt „Noch kein Durchlauf“. „Entwickeln“ und die zwei Skripte kennen die Regression (`phrase()`, `TARGET_DTYPE`, RMSE im Skript zur Bewertung); `cli_line()`. |
| `web/harness.py` | Bei einer Regression `y` als `float32`, und `predict` gibt Kommazahlen zurück; ganze Zahlen werden abgelehnt, wie umgekehrt bei Klassen. |
| `tools/validate.js` | `--rows N --classes K` oder `--regression`. |
| `tools/dev.py` | Verzeichnisse für Einträge und Aufträge; der Schreibtisch führt die Aufträge sofort aus; `serve` nimmt den Satz aus dem Depot als Durchlauf 1, wo die Labels bei Konrad liegen. |
| Tests | `tests/test_kinds.py` (40, darunter die Beispielmodelle in Pyodide), `tests/test_competitions.py` (8 Abläufe über den Probierstand), Feindfälle der neuen Aufträge, der Validator mit ganzem Vertrag, die Skripte der Seite für die Regression. 706 Tests in knapp zwei Minuten. |

**Festlegungen der Sitzung**, zum Kippen:

1. **Metrik der Regression:** RMSE, bei Gleichstand MAE, dann die frühere Abgabe.
2. **Fläche:** die des ganzen gezeichneten Dreiecks in Pixeln², gleichverteilt zwischen 60 und 220
   wie bei geomforms1; ein Dreieck, das nicht ins Bild passt, wird mit derselben Fläche neu
   geformt, damit die Fläche gleichverteilt bleibt.
3. **Größe:** wie geomforms1, 16 384 Trainings- und 4 000 Testbilder, 32 × 32.
4. **Einsteiger:** alle drei Formen, ohne Störkreise, voller Kontrast; die Klassen kommen gleich
   oft vor (bis auf eins). Ohne Störungen sind Umriss oder Füllung, Graustufen und hell auf
   dunkel oder umgekehrt weiter zufällig.
5. **Ein Wettbewerb aus dem Depot ist immer öffentlich** und hat keinen Schalter.
6. **Die Bilder eines gezogenen Durchlaufs liegen neben den Tabellen des Auswerters**, nicht im
   ausgelieferten Baum: Sonst wären die eines verdeckten Wettbewerbs unter ihrer Adresse
   abrufbar. Der Auswerter kopiert sie in seinen Baum, solange der Wettbewerb öffentlich ist.
7. **Solange ein Durchlauf angefordert ist, gibt es keinen Reset**: Beide nennen den Durchlauf,
   nach dem sie kommen.
8. **Reihenfolge auf der Startseite:** die aus dem Depot, dann die aus der Moderation nach ihrem
   Anlegen.
9. **Kürzel im Probierstand:** `geomforms0` (Einsteiger) und `geomarea1` (Fläche). Im Netz wählst
   du sie im Formular; sie stehen danach in der Adresse und lassen sich nicht ändern.

**Gesehen im Probierstand, in Chromium:** beide Wettbewerbe über die Formulare der
Moderationsseite angelegt, Durchlauf 1 mit dem echten Generator gezogen (gewürfelte Seeds), die
Vorschaublätter auf der Moderationsseite, umgelegt; auf der Startseite stehen dann drei
Wettbewerbe. Auf „Entwickeln“ von `geomarea1` lief das Mittelwert-Modell im Browser in 7,2 s,
die Datei war gültig, ging über das Formular ein und steht auf der Bestenliste mit RMSE 46,84
und MAE 40,91 (die Standardabweichung der Gleichverteilung ist 46,2). Ein Fund dabei, behoben:
Der Auswerter räumte den Ordner eines verdeckten Wettbewerbs leer, auch die Bilddatei, und das
nächste Ziehen holte sie aus den Seeds nach (daher Nr. 6). **Nicht gesehen:** der Reset im
Browser (nur im Test), ein Wettbewerb aus der Moderation in der englischen Fassung (nur im Test),
das Ziehen auf dem Server.

**Was die Rolle `compete` braucht** (Bitte an die Server-Sitzung, auf Konrads Wort dort):

1. **Ein Verzeichnis für die Einträge**, etwa `/var/lib/compete/competitions`: Eigentümer
   `compete-score`, `0755` (die Dateien schreibt das Ziehen mit `0644`; sie nennen Kürzel, Art,
   Parameter, Titel, nie einen Seed). `--competitions <dir>` für `compete-web`, `compete-mod`,
   `compete-score` und `compete-draw`; `compete-draw` braucht es in `ReadWritePaths`.
2. **Caddy nimmt den Baum des Auswerters zuerst, für jeden Pfad**, statt der Liste
   `compete_score_wettbewerbe`: Ein Wettbewerb aus der Moderation hat sonst keine Route. Im Baum
   liegt nur, was der Auswerter beim Namen schreibt (`board_files()`, die Startseiten, die
   Bilddatei eines öffentlichen Wettbewerbs). Ausgenommen bleiben `/api/*`, `/*/mod*` und jeder
   Pfad mit einem Glied, das mit einem Punkt beginnt (`publish()` schreibt halbe Dateien unter
   `.<name>.new`). Der `file`-Matcher wie heute, `try_files {path}index.html` für Verzeichnisse
   und `{path}` für Dateien.
3. **Sonst nichts Neues:** Das Ziehen schreibt Bilder und Vorschaublätter in `tables/`, wo es
   schon schreiben darf; `compete-mod` liest sie über die Gruppe wie die Tabellen; `.retired/`
   legt es in der Seed-Historie an, `retired/` im Verzeichnis der Labels, beides seins. Die
   CSP-Muster gelten schon für jedes Kürzel.

**Die Rolle steht seit dem 2026-11-23, 16:35** (Server-Sitzung, auf Konrads Wort dort, Server-Commit
`2553fd2`): `/var/lib/compete-competitions` (compete-score, 0755) statt eines Unterverzeichnisses von
`/var/lib/compete`, das compete-web gehört; `--competitions` an allen vier Diensten; Caddy nimmt
den Baum des Auswerters für jeden Pfad zuerst, ausgenommen `/api/*`, `/*/mod*` und jeder Pfad mit
einem Glied, das mit einem Punkt beginnt (auch `%2E`); ein Verzeichnis, das nur im Baum liegt,
bekommt 308 auf den Schrägstrich. Von ihr gemessen: Punktpfade 404, `/geomforms1/mod/` 401.
Das Verzeichnis ist seit 16:44 in der Sicherung (restic, auf Konrads Wort dort).

**Reihenfolge im Netz:** zuerst `site/deploy-app.sh` (der neue Code liest ohne `--competitions`
nur geomforms1 und tut für ihn, was er bisher tat: Durchlauf 1 bleibt der mitgebrachte, bis zum
Reset; die Bilder von Durchlauf 2 legt das Ziehen beim ersten Lauf aus den Seeds neben die
Tabellen), unmittelbar danach `site/deploy.sh` (neue Fassung der Nutzungsbedingungen, §43.1;
englische Rechtstexte; der Bau liefert keine Bilddatei mehr aus). Dann die Rolle (Nr. 1 und 2).
**Danach Konrad auf der Moderationsseite:** geomforms1 zurücksetzen, Durchlauf 1 ziehen, die zwei
neuen Wettbewerbe anlegen, ihren Durchlauf 1 ziehen, ansehen, umlegen.

## §44 Die Vorschaukarten mit eigener Schrift (2026-11-23)

Konrad: „Erledige dies hier: Open-Graph-Karte, eigene Schrift“, der offene Punkt aus `TODO.md`:
Die Karte hatte keine Schrift (§39: „Schrift setzen hieße inkscape oder Pillow“) und zeigte auf
jeder Seite die Bilder des ersten Wettbewerbs; mit mehreren Wettbewerben sollte jeder seine eigene
bekommen. **Im Netz seit dem 2026-11-23, 16:17** (mit §43, `e3ac41b`): die Karte der Website und
die zwei von geomforms1, Byte für Byte die gebauten.

**Die Schrift** (`tools/lettering.py`): eine eigene, runde Grotesk aus gleich breiten Strichen,
jede Glyphe ein paar Linien und Ellipsenbögen auf einem Raster (Grundlinie 0, Mittellinien der
Kleinbuchstaben bis 45, der Versalien und Ziffern bis 65, Strich 10 breit), gezeichnet als Kapseln
mit runden Enden und gefüllt wie das Zeichen: 8 × 8 Abtastpunkte je Pixel, nur die
Standardbibliothek. A–Z, a–z, ä ö ü ß Ä Ö Ü, Ziffern, die üblichen Satzzeichen samt
deutscher Anführungszeichen, ², ³, …; was keine Glyphe hat, wird ein leeres Kästchen, damit ein
Titel nie stillschweigend Zeichen verliert. Umbrochen wird ausgewogen („Einführung in / Deep
Learning“), und die Karte nimmt lieber eine Zeile mehr als eine Schrift unter 56 Pixeln. Eine
Karte braucht rund 0,2 s.

**Warum nicht Pillow oder eine fremde Schrift:** Die Karten eines Wettbewerbs aus der Moderation
zeichnet der Auswerter auf dem Server, der nur polars und numpy hat (`CLAUDE.md` Nr. 17), und
eine Schriftdatei wäre eine Abhängigkeit mehr mit Lizenz und Pin.

**Die Karten:**

- **Die Website** (`/assets/og-card.png`, Startseiten, „Über“, Rechtstexte, 404): Zeichen und
  „compete“, groß „Einführung in Deep Learning“, klein „HHU Düsseldorf“, rechts neun Bilder des
  ersten Wettbewerbs. Eine Karte für beide Sprachen, weil der Name der Vorlesung deutsch bleibt.
- **Jeder Wettbewerb, je Sprache** (`/<slug>/og-card-<sprache>.png`): sein Titel und sein
  Kurztext in der Sprache, rechts neun Bilder, die Klassen im Wechsel. Jede Seite des Wettbewerbs
  nennt die Karte ihrer Sprache, mit einem Alt-Text, der den Titel nennt (`og.alt.competition`).
- **Die Bilder einer Karte** zieht der Generator des Wettbewerbs aus den Seeds 0 und 1
  (`contest.ILLUSTRATION`), die kein Durchlauf haben kann (getippt mindestens 20 Ziffern,
  gewürfelt 128 Bit). So zeigt die Karte Bilder derselben Verteilung, ist in jedem Durchlauf
  dieselbe, braucht keine Datei eines Durchlaufs (die Bilddatei aus dem Depot liegt nicht auf
  dem Server) und gibt nichts von einem Durchlauf preis. Das löst §40.2 Nr. 5 ab.
- **Wer sie schreibt:** `board_files()` umfasst die Karten, der Bau schreibt sie für die
  Wettbewerbe aus dem Depot, der Auswerter für jeden öffentlichen, mit demselben Code; für
  geomforms1 sind beide Byte für Byte gleich. Für einen Wettbewerb aus der Moderation liefert
  Caddy sie erst mit der Bitte aus §43.8 Nr. 2 aus.
- **Der Bau prüft** (`check_cards()`): Jede Seite nennt eine gebaute Karte in der erklärten Größe,
  eine Seite eines Wettbewerbs dessen Karte in ihrer Sprache, jede andere die der Website.

**Gehalten von Tests** (`tests/test_lettering.py`, 107): jede Glyphe hat Tinte innerhalb ihres
Kastens und ihrer Linien, Versalien und Kleinbuchstaben stehen auf ihren Höhen, ein unbekanntes
Zeichen wird ein Kästchen, derselbe Text gibt dieselben Bytes, der Umbruch ist ausgewogen und nie
breiter als verlangt, ein zu langer Titel endet mit „…“, jeder Wettbewerb hat je Sprache eine Karte,
die mit und ohne Durchlauf dieselbe ist. `brand.py` und `lettering.py` importieren nur die
Standardbibliothek und einander.

**Gesehen:** die Karten der Website, von geomforms1 in beiden Sprachen, und der zwei Wettbewerbe
aus dem Probierstand. **Nicht gesehen:** eine Karte in einem Messenger.

## §45 Die Moderation in zwei Adressen: `/mod/` und `/<slug>/mod/` (2026-11-23)

Konrad: „als pfade später möchte ich https://compete.konradvoelkel.com/mod/ für das
Moderationsinterface für alle Wettbewerbe, wo man zurücksetzen, neue hinzufügen, löschen, etc.
kann. auf https://compete.konradvoelkel.com/geomforms1/mod/ dann nur die moderation für diesen
einen wettbewerb.“ Gebaut, nicht committet, nicht im Netz.

- **`/mod/`, die Übersicht:** alle Wettbewerbe in einer Tabelle (Kürzel mit Link auf ihre Seite,
  Titel, Art, laufender Durchlauf, Abgaben im Klon, öffentlich), darunter je Wettbewerb seine
  Formulare (Umlegen, Zurücksetzen, Löschen, jedes mit Häkchen) und je Art ein Formular zum
  Anlegen. Die Formulare schicken an `/mod/` und nennen den Wettbewerb im Feld `competition`.
  `/mod` leitet auf `/mod/`.
- **`/<slug>/mod/`:** Abgaben, die einzelne Abgabe, Mülleimer, Durchläufe ziehen, die
  Vorschaublätter des laufenden Durchlaufs, ob er auf der Website steht, und ein Link auf die
  Übersicht. Die Formulare, die zur Übersicht gezogen sind, nimmt diese Adresse nicht mehr an.
- **Löschen ist neu** und baut auf dem Reset auf: nur ein Wettbewerb aus der Moderation, und nur,
  wenn er nicht öffentlich ist (die Übersicht bietet es sonst nicht an, und das Ziehen verweigert
  einen Auftrag, der trotzdem kommt). Das Ziehen legt Eintrag, Seed-Historie und Labels beiseite
  (`<competitions>/.retired/<slug>-<Zeitpunkt>.json`, die anderen wie beim Reset), nimmt, was der
  Auswerter neben die Tabellen gelegt hat (Tabelle, Bilddatei, Vorschaublätter; das entsteht aus
  dem Rest neu), und räumt seinen Ordner im Baum. **Das Kürzel bleibt vergeben**: Abgaben im
  Depot und beiseitegelegte Seeds tragen es, und ein neuer Wettbewerb gleichen Namens erbte sie.
  Ein Wettbewerb aus dem Depot wird nicht gelöscht, nur zurückgesetzt.
- **Ein Fund dabei:** Die Regel „höchstens fünf je Team“ des Schreibtischs im Probierstand
  (`tools/moderate.py`) kannte nur Accuracy und brach bei einer Regression mit Abgaben (500 auf
  `/geomarea1/mod/` im Probierstand). Sie reiht jetzt nach den Metriken der Zeile. Der Server hat
  keinen Schreibtisch und war nicht betroffen.
- **Nebenbei, aus der Server-Sitzung:** `site/deploy-app.sh` und `site/deploy.sh` lasen
  `site/deploy.local.env` nach der Umgebung, ein `VPS_HOST` für eine Test-VM landete so auf dem
  Server. Jetzt gewinnt die Umgebung.

**Was die Rolle braucht** (Nachtrag an die Server-Sitzung, 2026-11-23): Anmeldung, Weiterleitung an
die Socket-Datei von compete-mod (GET und POST, 4 KB), `no-store`, die CSP der Moderationsseite
und die Ausnahmen von „Baum zuerst“ und den 404-Seiten auch für `/mod`, `/mod/`, `/mod/*`.
**Reihenfolge:** erst die Rolle, dann `site/deploy-app.sh`; mit dem alten Code antwortet
compete-mod auf `/mod/` mit 404, andersherum wären Anlegen und Zurücksetzen bis zur Rolle nicht
erreichbar. **Die Rolle steht seit dem 2026-11-23, 16:52** (Server-Commit `82e4917`, auf Konrads
Wort dort): `/mod`, `/mod/`, `/mod/*` überall, wo `/*/mod` steht. Von außen: alle drei 401 mit
`no-store`. In ihrer VM mit `13121bc`: `/mod/` mit Anmeldung 200, `/mod` 308, `/mod/x` 404, ein
POST ohne Token 403, 5 000 Bytes 413 von Caddy.

**Gehalten von Tests:** die Übersicht mit ihren Formularen und Routen, Löschen nur außerhalb der
Website und mit Häkchen, das Kürzel bleibt vergeben, die Seite eines Wettbewerbs hat keines der
Formulare der Übersicht, Feindfälle des neuen Auftrags, die Regel der fünf für eine Regression.
**Gesehen im Probierstand:** die Übersicht, `geomarea1` über sie heruntergenommen (das Löschen
erscheint) und wieder umgelegt, `/geomarea1/mod/` mit dem Link auf die Übersicht.

**Im Netz seit dem 2026-11-23, 16:59** (`13121bc`, auf Konrads Wort): `site/deploy-app.sh`
startete compete-web und compete-mod neu, Ziehen und Auswerter liefen je einmal. `site/deploy.sh`
um 17:00 änderte nur Zeitstempel: Am Bau hat §45 nichts geändert. Von außen gemessen: `/mod/`,
`/mod`, `/mod/x`, `/geomforms1/mod/` und `/geomforms1/mod` 401 mit `no-store`; die öffentlichen
Seiten 200, die statischen Byte für Byte der Bau, die des Auswerters mit Durchlauf 2 oben. Die
Übersicht selbst ist nicht gesehen, sie steht hinter der Anmeldung.

### §45.1 Knöpfe in der Tabelle, Formulare in Dialogen (2026-11-24)

Konrad: die Aktionen je Challenge „als Buttons in der Tabelle (wie schon das Löschen der
Einreichungen), einmal ein Mülleimer und einmal ein Logo was irgendwie das Öffentlich/Privat
anzeigt“; ein Klick öffnet einen modalen Dialog mit Häkchen und Knopf wie bisher, die Erklärungen
wandern mit hinein, damit die Seite nicht mit jeder Challenge wächst. Im Netz seit dem
2026-11-24, 14:45 (am Ende von §45.3).

- **In der Zeile eines Wettbewerbs** steht in der Spalte „Öffentlich“ ein **Schloss**: offen und in
  der Akzentfarbe, solange die Website ihn zeigt, geschlossen und grau, solange nicht. In einer
  letzten Spalte (ihre Überschrift hört man nur, wie die der Mülleimer auf der Seite eines
  Wettbewerbs) stehen **Zurücksetzen** (ein Pfeil zurück) und **Löschen** (der Mülleimer der
  Abgaben). Jeder Knopf hat einen Namen für Screenreader („geomforms1: öffentlich. Umstellen“,
  „formen1 löschen“), keinen Tooltip (§42.3 Nr. 22).
- **Jeder Knopf öffnet einen `<dialog>`**: Überschrift, die Erklärung, die bisher unter der
  Tabelle stand, und das Formular wie bisher, mit Häkchen, Knopf und „Abbrechen“. Geschickt wird
  nur aus dem Dialog; Felder, Ziel und Sperren sind dieselben, der Dienst und die Rolle merken
  nichts. Den Fokus nimmt der Dialog beim Öffnen aufs Häkchen, Esc und ein Klick daneben schließen
  ihn.
- **Ohne Skript:** Die Knöpfe öffnen ihren Dialog mit `commandfor` und `command="show-modal"`,
  „Abbrechen“ schließt mit `command="close"`. Die Seite behält ihre CSP ohne `script-src` (Nr. 5,
  Nr. 23). Das können Chromium seit 135, Firefox seit 144 und Safari seit 26.2; ein älterer Browser
  öffnet nichts und schickt nichts.
- **Was nichts zu tun hat, erklärt sich trotzdem:** Das Schloss eines Wettbewerbs aus dem Depot
  und der Mülleimer eines öffentlichen öffnen einen Dialog mit dem Satz, warum (nur
  „Schließen“). geomforms1 hat keinen Mülleimer (§47.6), ein Wettbewerb ohne Durchlauf oder mit
  einem angeforderten keinen Pfeil zurück. Kann die Seite keine Aufträge ablegen, ist das Schloss
  ein Bild mit seinem Zustand, und es gibt weder Knopf noch Dialog.
- **Gehalten von Tests:** `tests/test_competitions.py` (jedes Formular der Übersicht steht in
  genau einem Dialog, jeder Knopf öffnet einen, den es gibt, und jeder Dialog lässt sich
  schließen; das Schloss sagt den Zustand; die Seite, die nur liest) und
  `tests/test_browser.py` (in Chromium unter der CSP der Moderationsseite: der Dialog ist modal
  und hat den Fokus, „Abbrechen“ schließt und gibt den Fokus dem Schloss zurück, ohne Häkchen
  geht nichts hinaus, mit ihm ist umgestellt und das Schloss zu). **Gesehen im Probierstand:**
  hell, dunkel und in Handybreite. Auf dem Handy liegen Schloss und Knöpfe, wie die ganze
  Tabelle vorher, hinter dem seitlichen Scrollen der Tabelle.
- **Ausliefern:** `service/mod.py` mit `site/deploy-app.sh`, das Stylesheet mit `site/deploy.sh`;
  die Seite zuerst (die neuen Regeln stören die alte Übersicht nicht). Die Rolle bleibt, wie sie
  ist.

### §45.2 Ein Wettbewerb, den die Website nicht zeigt, sagt es oben (2026-11-24)

Konrad legte auf dem Server `geomforms0` an; auf der Moderationsseite sah alles gut aus, aber
`/geomforms0/` ging nicht. Das lag daran, dass er ihn noch nicht öffentlich geschaltet hatte:
„das sollte irgendwie als Hinweis nicht so leicht zu übersehen sein“. Der Weg dahin war eine Falle
der Seite: Der Pfad oben auf `/<slug>/mod/` verlinkte `/<slug>/`, und das ist ohne den Schalter
eine 404. Gesagt wurde es nur ganz unten („Auf der Website: nein.“). Im Netz seit dem
2026-11-24, 14:45 (am Ende von §45.3).

- **Oben auf `/<slug>/mod/`**, gleich unter der Überschrift, steht für einen Wettbewerb, den die
  Website nicht zeigt, ein Kasten mit dem geschlossenen Schloss und goldenem Rand: dass es seine
  Seiten noch nicht gibt, die Startseite ihn nicht nennt und der Dienst keine Abgabe annimmt, und
  ein Link zur Übersicht, wo das Schloss in seiner Zeile ihn umstellt.
- **Der Pfad oben** führt bei so einem Wettbewerb über die Übersicht (Website / Moderation /
  Kürzel) und verlinkt `/<slug>/` nicht. Bei einem öffentlichen bleibt er, wie er war
  (Website / Kürzel / Moderation).
- **Die Antwort auf das Anlegen** sagt dazu, wo er auf die Website kommt.
- **Gehalten von** `tests/test_competitions.py`: vor dem Schalter der Kasten und kein Link auf
  `/formen1/`, danach keiner und der Link. **Gesehen im Probierstand:** formen3 heruntergenommen,
  seine Seite angesehen, wieder umgestellt.

### §45.3 Die Seite wartet selbst, solange der Server arbeitet (2026-11-24)

Konrad: „mich nervt auch etwas, dass ich im Moderationsinterface immer wieder nur die Nachricht
bekomme ‚angefordert‘ und dann selbst den refresh ausführen muss“; und `/area51/mod/` in der
Antwort auf das Anlegen soll ein Link sein. Im Netz seit dem 2026-11-24, 14:45 (unten).

- **Solange ein Auftrag offen ist**, steht oben auf der Übersicht (jeder Auftrag ans Ziehen) und
  auf der Seite eines Wettbewerbs (seine Aufträge ans Ziehen und seine Löschungen) ein
  gestrichelter Kasten: was der Server noch tut, ein Auftrag je Zeile. Dazu kommt ein
  `<meta http-equiv="refresh" content="5; url=…">` auf die eigene Adresse. Das ist kein Skript,
  die CSP der Seite regelt es nicht, und der Browser lädt mit GET. **Gemessen in Chromium:** Auch
  nach der Antwort auf ein Formular geht das Formular genau einmal hinaus. Ist nichts mehr offen,
  hat die nächste Fassung weder Kasten noch Tag, und die Seite bleibt stehen; was der Auftrag
  ergab, steht wie bisher unter „Letzter Auftrag“.
- **Gelesen wird wie bisher** über `draws.asked()` und `erasure.asked()`, also nur Aufträge, die
  gültig sind; keine Seite liest die Historie. Eine Obergrenze hat das Neuladen nicht: Ein Auftrag,
  der hängen bleibt, lässt die Seite neu laden, solange sie offen ist, und der Kasten sagt, wo man
  dann nachsieht. Ein Aufruf alle 5 s hinter der Anmeldung kostet nichts, und scheitert das Ziehen
  selbst, endet es mit 1, und die Wache meldet es.
- **Die Seite zum Bearbeiten lädt sich nicht neu:** Scheitert der Generator, wäre dort der
  getippte Code weg. Ihre Antwort sagt das und verlinkt die Seite des Wettbewerbs, die wartet.
  Wer auf einer wartenden Seite gerade einen Dialog offen hat, verliert ihn beim nächsten Laden;
  das sagt der Kasten nicht, es ist aber nur, solange der Server arbeitet.
- **Pfade in Antworten sind Links:** „In einigen Sekunden steht er unter /area51/mod/“, ebenso im
  Kasten („area51 anlegen, danach unter /area51/mod/“) und in der Antwort auf das Speichern.
- **Gehalten von Tests:** `tests/test_competitions.py` (ohne Schreibtisch wie auf dem Server: der
  Link in der Antwort, Kasten und Tag auf der Übersicht, nicht auf der Seite eines anderen
  Wettbewerbs, keine mehr, sobald der Auftrag erledigt ist), `tests/test_mod.py` (eine Löschung
  im Depot, bis der Worker sie ausgeführt hat) und `tests/test_browser.py` (in Chromium die
  Seite ohne Schreibtisch: Umstellen, die Seite lädt sich mit GET neu, ein einziges POST, nach
  dem Auftrag kein Laden mehr, keine Meldung der CSP).

**§45.1 bis §45.3 im Netz seit dem 2026-11-24, 14:45** (`482fce0`, auf Konrads „alles
committen, pushen und ausliefern“). Erst `site/deploy.sh` um 14:44, inhaltlich nur
`assets/style.css`; dann `site/deploy-app.sh` um 14:45 mit `service/mod.py`, `tools/sitelib.py`
und `tools/palette.py`. compete-web und compete-mod wurden neu gestartet, Ziehen und Auswerter
liefen je einmal. Von außen gemessen: das Stylesheet Byte für Byte der Bau; `/`, `/en/`,
`/geomforms1/`, `/geomforms0/` und seine Datenseite 200; `/area51/` 404 (nicht öffentlich); `/mod/`,
`/mod`, `/geomforms0/mod/` und `/area51/mod/` 401 mit `no-store`. Die Seiten selbst stehen hinter
der Anmeldung und sind im Netz nicht gesehen.

## §46 Ein Lauf ohne Zeitgrenze, mit „Abbrechen“ (2026-11-23)

Konrad am 2026-11-23, zum Satz der Seite „Über“, nach 300 Sekunden breche die Seite ab: „wieso
das? es läuft doch eh alles auf dem client in der browser sandbox, da darf es ruhig ewig lange
trainieren“. Auf die Rückfrage, die Grenze durch einen Knopf zu ersetzen: „Ja, umbauen“.

**Woher die Grenze kam:** eine Festlegung der Sitzung in §26.3 Nr. 6, zum Lesen für Konrad, nicht
seine. Der Dienst prüft sie nicht und könnte es nicht (eine Datei aus dem Browser beweist nichts,
§15.2). Sie tat nur eines: Sie war der einzige Weg, einen Lauf zu beenden, der nicht endet; die
Seite hatte keinen Knopf dafür.

**Was jetzt gilt:**

- **Keine Grenze.** `RUN_SECONDS_MAX` ist aus `tools/rules.py` gestrichen, `data-seconds` und der
  Zustand `timeout` aus der Seite.
- **„Abbrechen“** (`#run-stop`) steht neben dem Knopf, der einen Lauf startet, und ist nur
  während eines Laufs da. Er beendet den Worker. Vor dem Start des Modells heißt es danach
  „Abgebrochen, bevor dein Code lief.“ (`run.cancelled`), sonst „Abgebrochen nach 1:23.“
  (`run.stopped`). Der Fokus geht danach auf den Startknopf, weil der gedrückte verschwindet.
  Gestaltet wie die kleinen Knöpfe (umrandet): Der Weg weiter bleibt der laute.
- **Eine Uhr** (`#run-clock`, „Läuft seit 1:23.“, ab einer Stunde h:mm:ss) zählt ab dem Start
  des Modells, wie vorher die Grenze, nicht ab dem Laden von Pyodide. Sie steht unter dem
  Zustand und ist **keine Live-Region**: Ein Screenreader läse sonst jede Sekunde vor. Was sie
  zeigt, rechnet sie bei jedem Schlag aus der Uhrzeit neu, denn in einem Tab im Hintergrund
  schlägt ein Timer selten.
- **Vor dem Verlassen fragt der Browser**, solange ein Lauf geht (`beforeunload`, nur dann
  angemeldet): Wer die Seite verlässt, beendet den Lauf, und ein langer wäre verloren. Ohne
  Lauf gibt es den Wächter nicht, er kostet also sonst nichts.
- **Die Sätze:** `develop.how.limits` sagt, dass ein Lauf so lange dauert, wie er braucht, mit
  „Abbrechen“ früher endet, die Seite dafür offen bleiben muss und der Browser im Hintergrund
  oft langsamer rechnet (gemessen in §38: derselbe Durchgang 16 oder 30 s, je nachdem, ob das
  Fenster vorn lag). `about.not.time` sagt, was nicht geht: ein Lauf ohne die offene Seite.
- **Nebenbei, aus derselben Frage Konrads:** `about.not.hardware` sagt jetzt, dass Browser über
  WebGPU auf der Grafikkarte rechnen können, dieses PyTorch dort aber nur vorhersagt. Das Rad
  bringt ein experimentelles `torch.webgpu` mit; in `torch/_C.so` steht „WebGPU autograd is not
  supported; use `torch.no_grad()` for inference“, das README nennt es eine „float32 eager
  inference subset“ ohne Faltungen, und r7 vom 2026-08-10 ist am 2026-11-23 der neueste Bau.

**Gehalten von Tests:** Die Seite hat Knopf und Uhr verborgen und kein `data-seconds`;
`test_a_run_has_no_limit_and_stops_with_its_button` bricht in Chromium einmal ab, bevor das
Modell läuft, und einmal ein Modell, das nie endet, nachdem die Uhr gelaufen ist, und prüft
Sätze, Fokus und den Wächter vor und nach dem Lauf. **Gesehen im Probierstand:** ein Modell mit
Endlosschleife, „Läuft seit 0:10.“, nach „Abbrechen“ „Abgebrochen nach 0:14.“, keine Meldung
auf der Konsole.

**Reihenfolge im Netz, diesmal andersherum:** zuerst `site/deploy.sh`, dann
`site/deploy-app.sh`. „Entwickeln“ rendert der Auswerter (Nr. 27), `assets/develop.js` kommt mit
der Seite. Das neue Skript auf einer alten Seite läuft ohne Grenze und ohne Knopf; das alte
Skript auf einer neuen Seite fände kein `data-seconds` und bräche jeden Lauf sofort ab.

**Im Netz seit dem 2026-11-23, 17:27** (`f08fbc8`, auf Konrads Wort), in dieser Reihenfolge:
`site/deploy.sh` um 17:26 (`assets/develop.js`, `assets/style.css`, die zwei Seiten „Über“),
`site/deploy-app.sh` um 17:27 (`tools/rules.py`, `tools/sitelib.py`; Auswerter und Ziehen je
einmal gelaufen). Von außen: die vier Dateien Byte für Byte der Bau, `/geomforms1/develop/` und
`/geomforms1/en/develop/` mit „Abbrechen“ und „Stop“, der Uhr und ohne `data-seconds`. Im
Browser der App auf der echten Seite: ein Modell mit Endlosschleife, „Läuft seit 0:07.“, nach
„Abbrechen“ „Abgebrochen nach 0:15.“, der Fokus auf dem Startknopf, keine Meldung auf der
Konsole.

## §47 Challenges aus Generator, Typ und Beispiel (2026-11-23)

Konrad am 2026-11-23, zu den Arten aus §43.7: „Eine Challenge besteht im Ursprung aus einem
Generatorcode, der, gegeben ein Seed, ein Trainings- und Testset erstellen kann (python+numpy
code) und ein Beispielcode zum ‚Lösen‘ sowie einem Auswertungscode, der sich im Wesentlichen aus
einer der drei Metriken/Fälle ergibt: k-class mutually exclusive classes cross entropy, k-class
inclusive classes cross entropy, regression with MSE; dabei gibt der Generatorcode durch seine
Datentypen in der Ausgabe vor, was das Ausgabe- und Abgabeformat ist […]. Ich möchte so viel wie
möglich aus diesen Grunddaten ‚generieren‘.“ Generator und Auswerter sollen sich auf der
Moderationsseite einer Challenge ändern lassen, eine Editierseite zum Ändern und zum Anlegen;
der Typ (Klassifikation, wie viele Klassen, oder Regression) nach dem Anlegen nicht mehr, und
eine Änderung beendet den laufenden Durchlauf.

**Seine Antworten auf vier Rückfragen** (alle vier die vorgeschlagene Wahl):

1. **Harte Vorhersagen:** Eingereicht wird je Testfall dasselbe wie die Labels, im dtype des
   Generators. Cross-Entropy ist der Name des Falls (der Trainingsverlust), nicht die Metrik.
2. **Nur der Generator beendet den Lauf.** Titel, Texte, Klassennamen und Beispiel ändern sich,
   ohne dass er endet.
3. **geomforms1 zieht um:** ein Modell für alle Wettbewerbe; die Arten von §43.7 werden
   Vorlagen, mit denen „Neu anlegen“ den Editor füllt.
4. **Der Auswerter wird nur abgeleitet:** Typ und Klassenzahl legen die Bewertung fest. Kein
   selbst geschriebener Code sieht je die verborgenen Labels.

### §47.1 Was eine Challenge ist

- **Fest ab dem Anlegen:** das Kürzel und der Typ, mit seiner Zahl: `exklusiv` mit k Klassen
  (genau eine je Testfall, k ≥ 2), `inklusiv` mit k Klassen (jede Klasse für sich ja oder nein,
  k ≥ 2), `regression` mit d Zielwerten (d ≥ 1).
- **Der Generator:** eine Python-Datei, nur Standardbibliothek und numpy, mit
  `generate(seed: int) -> dict`, die genau `x_train`, `y_train`, `x_test`, `y_test` als
  numpy-Arrays zurückgibt. Ändern beendet den laufenden Durchlauf.
- **Das Beispiel:** eine Python-Datei mit `train(x, y)` und `predict(x)` wie bisher (§27).
- **Texte je Sprache** (de, en): Titel, Kurztext, Klassennamen (bei einer Klassifikation) und
  eine Beschreibung der Daten in Absätzen.
- **Öffentlich** ja oder nein, wie bisher (§43.7).

### §47.2 Was daraus entsteht

| Typ | `y` vom Generator | Kopfzeile der Abgabe | ein Wert | Rang, dann Gleichstand | `train` bekommt `y` | `predict` gibt zurück |
|---|---|---|---|---|---|---|
| exklusiv | (n,), ganzzahliger dtype, 0 … k−1 | `index,class` | ganze Zahl 0 … k−1 | Accuracy, Macro-F1 | int64 (n,) | ganze Zahlen (n,) |
| inklusiv | (n, k), bool oder ganzzahlig mit 0 und 1 | `index,class_0,…,class_{k−1}` | 0 oder 1 je Spalte | Hamming-Accuracy, Macro-F1 über die Klassen | float32 (n, k) | ganze Zahlen 0/1 (n, k) |
| regression | (n,) oder (n, d), float16, float32 oder float64 | `index,target` oder `index,target_0,…` | Dezimalzahl, endlich im dtype der Labels | MSE (kleiner ist besser), MAE | float32 (n,) oder (n, d) | Kommazahlen derselben Form |

Danach entscheidet, wie bisher, die frühere Abgabe; öffentlich sind die Zahlen der gezeigten
Hälfte (§30), gereiht wird nach allen Testfällen.

- **`x`:** `x_train` und `x_test` haben denselben dtype und dieselbe Form hinter der ersten
  Achse, und alles ist endlich. Das Modell bekommt float32: `uint8` geteilt durch 255 wie bisher
  (Nr. 32), jeder andere Zahlentyp unverändert als float32.
- **Abgeleitet** werden: der Vertrag (`tools/contract.py`, `tools/validate.js`, gleiche Regeln
  wie bisher, Nr. 3, Nr. 30), Aufgabe und Wertung auf der Wettbewerbsseite, das Format der
  Datei auf der Datenseite (aus Namen, Formen und dtypes), die Beispielabgabe (überall Klasse 0,
  Nullen, 0), Prüfseite und Kommandozeile des Validators, die Schnittstelle auf „Entwickeln“, die
  Skripte `run.py` und `score.py` (§34), die Vorschaublätter, die Vorschaukarte und die
  Microdata der Datenseite.
- **Bilder** sind Arrays der Form (n, H, W) oder (n, H, W, C) mit C 1 oder 3 und dtype `uint8`:
  Dann gibt es Vorschaublätter (bei `exklusiv` je Klasse, bei `inklusiv` je Klasse die Bilder,
  die sie haben, bei einer Regression die ersten zwölf mit ihrem Wert), das Durchblättern und
  Bilder auf der Vorschaukarte. Sonst nennt die Datenseite Form und dtype, und die Karte hat nur
  Text.

### §47.3 Seeds und Durchläufe

- **Ein Seed je Durchlauf** statt zwei (§40.4; Konrad: „gegeben ein Seed“). Getippt wie
  bisher (mindestens `DIGITS` Ziffern) oder gewürfelt (128 Bit), nie ein zweites Mal, auch nicht
  aus einer beiseitegelegten Historie (Nr. 35, Nr. 37). **Seed 0** ist der der Vorschaukarte
  und der Probe beim Speichern; kein Durchlauf kann ihn haben.
- **Die Historie eines Durchlaufs hält den Generator, aus dem er gezogen ist**, im Wortlaut und
  mit Hash. `complete()` zieht einen Durchlauf aus seinem eigenen Code nach, nicht aus dem
  aktuellen. Gezogen wird zweimal und verglichen, wie bisher.
- **Ein geänderter Generator beendet den laufenden Durchlauf:** Seine Datei in der Historie
  bekommt ein Ende. Danach läuft keiner: keine Abgabeseite, keine Bilder, die Seiten sagen es,
  die Bestenliste des beendeten bleibt unter den früheren. Was trotzdem ankommt (ein Formular,
  das noch offen war), gehört zu keinem Durchlauf und wird nicht gewertet, wie vor dem ersten
  nach einem Reset (§43.6). Der nächste wird auf der Moderationsseite gezogen.
- Was sonst geändert wird (Texte, Klassennamen, Beispiel, öffentlich), steht nach dem nächsten
  Lauf des Auswerters auf den Seiten; kein Durchlauf endet.

### §47.4 Wo der Generator läuft

Code aus einem Formular der Moderationsseite läuft auf dem Server. Bisher zieht
`service/draw.py` als Benutzer des Auswerters, und der liest alle Labels und Seed-Historien.
**Dort darf ein Generator nie laufen.** Vorschlag:

- **`service/generate.py`** liest Code und Seed von der Standardeingabe, ruft `generate(seed)`
  in einem frischen Namensraum, prüft Namen und Typen der Arrays und schreibt die `.npz` auf die
  Standardausgabe. Fehler gehen als Art und Text zurück: Text aus dem Code des Moderators,
  gezeigt nur auf der Moderationsseite, nie im Journal (Nr. 19).
- **Auf dem Server eine eigene Einheit**, je Verbindung über ein Socket gestartet, mit
  `DynamicUser`, ohne Netz, mit schreibgeschütztem System, ohne Weg nach `/var/lib/compete*`,
  in den Docroot oder den Klon, mit Grenzen für Speicher, Zeit, Tasks und Größe der Ausgabe.
  `service/draw.py` verbindet sich mit dem Socket. Das baut die Server-Sitzung, auf Konrads Wort
  dort, sobald der Code steht.
- **Im Probierstand und in den Tests** dasselbe Modul als Unterprozess, ohne Abschottung.
- **Was bleibt:** Wer den Generator schreibt, bestimmt die Daten und könnte die Testlabels in
  die öffentlichen Daten legen. Der Moderator ist vertrauenswürdig; geschützt wird gegen ein
  gestohlenes Passwort oder ein fremdes Formular, die sonst alle Labels läsen.

### §47.5 Die Editierseite

- **`/<slug>/mod/`** bekommt einen Abschnitt „Bearbeiten“ mit allen Feldern; Kürzel, Typ und
  k oder d stehen dort nur zum Lesen. Speichern legt einen Auftrag `edit` ab (Felder und Code,
  bis 256 kB), `service/draw.py` führt ihn aus: prüfen, bei neuem Generator `generate(0)` im
  abgeschotteten Prozess laufen lassen und das Ergebnis am Typ messen, den Eintrag schreiben
  (den alten beiseite), bei neuem Generator den Durchlauf beenden, dann der Auswerter.
- **Ein neuer Generator bei laufendem Durchlauf** braucht ein Häkchen „Laufenden Durchlauf
  beenden“.
- **Was aus einem Auftrag wurde**, sagt die Seite: Das Ziehen legt je Auftrag ein Ergebnis ab
  (ohne Seed und ohne Label), die Moderationsseite zeigt das letzte.
- **`/mod/`:** „Neu anlegen“ mit der Wahl einer Vorlage öffnet dasselbe Formular, leer oder aus
  der Vorlage, mit Kürzel, Typ und Zahl zum Ausfüllen; Speichern ist der Auftrag `create`.
- **Vorlagen** im Repo: `formen` (zwei oder drei Formen; was §43.7 Parameter nannte, sind
  Konstanten oben im Code), `flaeche` (Regression), `geomforms1` (sein Generator in einer
  Datei), `leer` (der kleinste gültige Generator). Jede mit Beispielmodell.
- Kein Skript auf der Moderationsseite (Nr. 23): Der Code steht in einer `<textarea>`, jedes Byte
  geht durch `esc()`.

### §47.6 geomforms1 zieht um

- **Sein Eintrag:** `exklusiv`, k = 2, der Generator aus der Vorlage `geomforms1`, das Beispiel
  `guess.py`, die Texte, soweit Klartext sie trägt.
- **Seine Historie bleibt:** Durchlauf 1 (mitgebracht) und 2 (mit zwei Seeds gezogen) bleiben,
  wie sie sind; der nächste wird aus dem Eintrag gezogen. Der Reset aus `TODO.md` bleibt
  möglich. (Zuerst stand hier, der Umzug beende Durchlauf 2; gebaut ist es ohne, §47.11.)
- **Danach ist im Repo kein Wettbewerb mehr:** `tools/build.py` baut nur die Website (Startseite,
  Rechtstexte, Über, Karte), jede Seite eines Wettbewerbs schreibt der Auswerter, wie seit §43.7
  für die aus der Moderation. Die Tests bauen mit Einträgen in einem eigenen Verzeichnis.

### §47.7 Reihenfolge

1. **Vertrag, Metriken, Harness** für die drei Typen mit dtype (`tools/contract.py`,
   `tools/validate.js`, Parität, Sätze in beiden Sprachen, Hamming-Accuracy, MSE).
2. **Das Modell einer Challenge:** Eintrag, abgeleiteter `Contest`, Vorlagen, Generator als
   Unterprozess, ein Seed, Code in der Historie, Ende eines Durchlaufs, Aufträge mit Ergebnis.
3. **Die Editierseite:** anlegen aus Vorlagen, bearbeiten, Ende bei neuem Generator.
4. **geomforms1 in die Einträge**, der Bau ohne Wettbewerbe aus dem Repo, der Probierstand.
5. **Der Server:** die abgeschottete Einheit für den Generator (Server-Sitzung), dann
   ausliefern; Konrad legt die Challenges an.

Jede Stufe endet mit grünen Tests und einem Commit auf Konrads Wort; ausgeliefert wird nach
Stufe 5.

### §47.8 Festlegungen der Sitzung (von Konrad zu lesen)

1. Ein Seed je Durchlauf (§47.3).
2. Spaltennamen `class_0` … bei `inklusiv`, `target_0` … bei einer Regression mit d > 1.
3. `inklusiv` reiht nach Hamming-Accuracy (Anteil richtiger Einträge), bei Gleichstand nach
   Macro-F1 über die Klassen.
4. Die Regression wertet nach **MSE** statt RMSE (Konrad: „regression with MSE“; die Reihenfolge
   ist dieselbe), bei Gleichstand MAE.
5. `predict` gibt bei einer Klassifikation ganze Zahlen zurück; Wahrheitswerte werden abgelehnt
   wie bisher (Nr. 32), auch bei `inklusiv`.
6. Die Beschreibung der Daten ist Klartext in Absätzen, kein HTML aus dem Formular.
7. Ein Generator: nur numpy und die Standardbibliothek, höchstens 50 MB je `.npz`, höchstens
   zehn Minuten je Aufruf.
8. Ein Beispiel je Challenge, nicht je Sprache.

### §47.9 Stufe 1 gebaut: Vertrag, Metriken, Harness (2026-11-23)

Auf Konrads „Ja, anfangen“. Nicht committet, nicht im Netz.

- **Der Vertrag** (`tools/contract.py`) kennt `Kind.INCLUSIVE` und bei einer Regression
  `targets` (d) und `dtype` (float16, float32, float64; ohne Angabe float32). Spalten, Kopfzeile
  und der Schlüssel eines unpassenden Werts (`err.class`, neu `err.label`, `err.target`) folgen
  daraus. `as_json()` schreibt die Verträge von vor §47 wie bisher mit drei Feldern, damit die
  Punktetabellen im Netz weiter passen; die neuen nennen dazu `kind`, `targets` oder `dtype`.
  **float16 ist endlich unter 65520:** ab dort rundet `struct` (und IEEE) auf unendlich, gemessen
  in Python; der Validator hat dieselbe Grenze. `values()` gibt ein numpy-Array zurück, (n,) oder
  (n, Breite), statt einer polars-Reihe; Bewertung und gezeigte Hälfte rechnen damit.
- **Der Validator** (`tools/validate.js`) sagt dasselbe Problem für Problem: neue Fälle in
  `tests/test_parity.py` für inklusiv, zwei Werte, float16 und float64, und vier weitere Verträge
  unter den tausend verdorbenen Dateien. Prüfseite und „Entwickeln“ lesen den Vertrag der Seite
  über `CompeteValidator.contractFrom()`, die Kommandozeile kennt `--inclusive`, `--targets D`,
  `--dtype T`, und `cli_line()` druckt sie.
- **Die Metriken** (`METRICS` in `tools/contest.py`): inklusiv Hamming-Accuracy, dann Macro-F1
  über die Klassen (je Klasse das F1 der Einsen, wie scikit-learns `f1_score(average="macro",
  zero_division=0)` auf denselben Zeilen); Regression **MSE** statt RMSE, dann MAE. Im Netz gab es
  keine Tabelle einer Regression: Die Wettbewerbe aus §43.7 sind dort nicht angelegt.
- **Die gezeigte Hälfte bleibt dieselbe:** Sie wird aus denselben Schreibweisen der Labels gehasht
  wie mit polars (eine Klasse als Zahl, ein Wert, wie Python den float druckt); ein Test rechnet
  sie wie vor §47 und vergleicht. Zeilen werden mit `|` zwischen den Einträgen gehasht.
- **Der Harness** gibt `y` je nach Typ (int64; float32-Zeilen aus 0 und 1; float32 (n,) oder
  (n, d)), nimmt von `predict` Zeilen an, wo die Datei mehrere Spalten hat, und teilt `x` nur bei
  `uint8` durch 255 (`Competition.pixels`, bisher immer „uint8“). Das Skript für zu Hause
  (`run_script()`) zeigt dieselben Zeilen, `score_script()` druckt Hamming-Accuracy oder MSE.
- **Gehalten von** `tests/test_tasks.py` (Metriken gegen scikit-learn, Hälfte von Zeilen, Zeilen
  von Seite und Harness für jeden Typ, das Bewertungsskript, zwei Modelle in Pyodide) und den
  erweiterten Vertrags- und Paritätstests.
- **Noch nicht:** die Seiten einer inklusiven Challenge (Vorschaublätter je Klasse, Datenseite,
  Sätze auf „Entwickeln“). Sie entstehen in Stufe 2, wo die Texte aus dem Typ abgeleitet werden.

### §47.10 Stufen 2 und 3 gebaut: Challenges, Generator im eigenen Prozess, Editierseite (2026-11-23)

Auf Konrads „Push und continue“. Nicht committet, nicht im Netz. Die Stufen 2 und 3 hingen enger
zusammen als gedacht (Aufträge und Formulare sind dieselben Felder), also stehen sie zusammen.

- **`tools/challenge.py`** ersetzt `tools/kinds.py` und `tools/shapes.py`: `Entry` (fest:
  Kürzel, Typ, Zahl; änderbar: Generator, Beispiel, Titel, Kurztext, Beschreibung, Klassennamen;
  vom Ziehen: Fakten, Kartenbilder), `checked()` für jedes Feld, `facts_of()` für eine Ziehung
  (mit der Prüfung jedes Arrays gegen den Typ), `files_of()` (Bilddatei und Labels),
  `illustration_of()` und `make()`, das daraus den `Contest` mit allen Texten macht: Aufgabe,
  Datenformat, Abgabe schreiben, Kurztext, je Sprache. Was der Autor schreibt, geht durch
  `esc()`, Klammern werden verdoppelt.
- **`service/generate.py`**: ein Aufruf von `generate(seed)` je Prozess, Anfrage und Antwort
  über stdin und stdout (JSON-Zeile, dann die `.npz`), was `generate()` druckt, nach stderr; der
  Code läuft als eigenes Modul (Dataclasses brauchen es). Lokal ein Unterprozess mit
  `python -I`, auf dem Server über `--generator SOCKET` (die Einheit fehlt noch, Stufe 5).
- **Das Ziehen** (`service/draw.py`): Anlegen und Bearbeiten lassen den Generator mit Seed 0
  zweimal laufen und vergleichen, prüfen das Ergebnis am Typ und schreiben Fakten und
  Kartenbilder in den Eintrag; ein Durchlauf einer Challenge hat einen Seed und hält seinen
  Generator; `complete_challenge()` zieht nach dem Code des Durchlaufs; `end_run()` setzt
  `until`. Ein neuer Generator bei laufendem Durchlauf ohne Häkchen wird abgelehnt, ebenso
  während ein Durchlauf halb gezogen ist. Die alte Fassung eines Eintrags kommt nach
  `<competitions>/.versions/`. Was aus jedem Auftrag wurde, steht in `<tables>/requests.json`.
- **Die Historie** (`service/runs.py`): Dateien bis 400 kB (der Generator steht darin), `until`
  geprüft (nach dem Beginn, vor dem nächsten), `current()` und `run_of()` kennen den beendeten
  Durchlauf; Auswerter, Seiten und Startseite auch (`draw.ended`).
- **Die Moderationsseite**: In der Übersicht steht der Typ statt der Art; „Neu anlegen“ sind
  Links auf `/mod/?neu=<vorlage>`, die das eine Formular aus der Vorlage füllen;
  `/<slug>/mod/?bearbeiten=1` ist dasselbe Formular für eine bestehende Challenge, mit Kürzel,
  Typ und Zahl nur zum Lesen und dem Häkchen „Durchlauf beenden“. Was falsch ist, steht über dem
  Formular, und das Formular behält, was getippt war. Ein Seed-Feld statt zwei bei einer
  Challenge. Formulare bis 700 kB (`FORM_MAX`); CRLF aus Textfeldern wird LF.
- **Vorlagen** in `vorlagen/`: `formen` (drei Formen ohne Störungen, die Einsteiger-Challenge),
  `flaeche` (Fläche des Dreiecks mit Störkreisen, Regression), `leer` (Rauschen, hell oder
  dunkel). Ihr Generator ist der von `tools/shapes.py` mit `generate(seed)`, das Training und
  Test aus zwei Strömen eines `SeedSequence` zieht.
- **Seiten**: „Entwickeln“ hat Sätze für inklusiv (`.labels`) und mehrere Werte (`.targets`),
  den Eingabesatz geteilt in `x` und `y` (für geomforms1 derselbe Wortlaut) und für eine
  Challenge „Das Beispielmodell dieser Challenge“; der Bilder-Browser liest Zeilen von Labels,
  `bool`, `int64` und `float16`; die Vorschaublätter einer inklusiven Challenge zeigen je Klasse
  die Bilder, die sie haben.
- **Gesehen im Probierstand**: Vorlage „Formen“ geöffnet, als `formen3` angelegt (die volle
  Vorlage, 16 384 und 4 000 Bilder), Durchlauf 1 gezogen, die drei Vorschaublätter, umgelegt;
  Wettbewerbs- und Datenseite ganz aus dem Eintrag, der Browser blättert mit Klassennamen.
- **Gehalten von** `tests/test_challenge.py` (Vorlagen, feindliche Einträge und Ziehungen,
  Dateien, Prozess über Pipe und Socket, beendeter Durchlauf, Seiten jedes Typs, Beispiele der
  Vorlagen in Pyodide) und dem neuen `tests/test_competitions.py` (anlegen, umlegen, bearbeiten,
  beenden, weiterziehen, nachziehen aus dem Code des Durchlaufs, löschen, Fehler des Generators
  auf der Seite); `tests/test_kinds.py` ist gestrichen.

**Für Stufe 5 braucht die Rolle** (an die Server-Sitzung, sobald Stufe 4 steht): die Einheit des
Generators (Socket, je Verbindung ein Prozess, `DynamicUser`, kein Netz, kein Weg zu
`/var/lib/compete*`, Grenzen für Speicher, Zeit, Tasks) und `--generator` für `compete-draw`;
Formulare der Moderationsseite bis 700 kB statt 4 kB; GET mit `?neu=` und `?bearbeiten=1` auf
`/mod/` und `/<slug>/mod/`.

**Bekannt und offen:** Die Sätze auf „Entwickeln“ und der Datenseite sprechen von Bildern, auch
wo `x` keine sind (nur der Eingabesatz und das Datenformat wissen es). geomforms1 ist noch ein
Wettbewerb aus dem Repo (Stufe 4).

### §47.11 Stufe 4 gebaut: geomforms1 ist eine Challenge (2026-11-23)

Auf Konrads „Ja, weiter“. Nicht committet, nicht im Netz.

- **Die Vorlage `vorlagen/geomforms1/`** hält die Zeilen von `geomforms1/generator.py` von
  `class Config` bis `to_uint8` wörtlich (ein Test vergleicht sie), dazu das Ziehen in Blöcken
  von `tools/make_data.py` und `generate(seed)`, das Training und Test aus zwei Strömen eines
  `SeedSequence` zieht. Beispiel ist `nullen.py`, die Texte sind die von `evaluate.py` als
  Klartext; Aufgabe, Datenformat und „Datei schreiben“ entstehen jetzt aus dem Typ, wie bei jeder
  Challenge, also mit leicht anderem Wortlaut als bisher.
- **`geomforms1/entry.json`** nennt Kürzel, Vorlage, öffentlich, `brought_first_run` und die
  Fakten mit den Kartenbildern von Seed 0 (ein Test zieht sie einmal ganz nach). `Entry` hat dafür
  das Feld `brought_first_run`; keine Anfrage kann es setzen.
- **`tools/build.py`** macht geomforms1 aus diesem Eintrag (`load_competition()`); der Bau baut
  seine Seiten weiter als Rückfall. `geomforms1/evaluate.py` ist nur noch die Kommandozeile.
- **Das Ziehen legt den Eintrag beim ersten Lauf ins Register** (`draw.migrate()`, ebenso der
  Probierstand vor einem Ziehen); von da an ist der Eintrag im Register geomforms1, die
  Moderationsseite bearbeitet ihn, und ein Schalter für die Website ist da. **Gelöscht wird
  geomforms1 nie**, nur zurückgesetzt.
- **Abweichung von §47.6:** Der Umzug beendet Durchlauf 2 nicht. Die Regel „ein neuer Generator
  beendet den laufenden Durchlauf“ gilt für das Bearbeiten; der Umzug ändert nicht, was
  Durchlauf 2 ist (seine Dateien bleiben, wie sie sind), er ändert nur, woraus der nächste
  gezogen wird. So bleibt im Netz alles stehen, bis Konrad zurücksetzt oder neu zieht.
- **Ein Durchlauf von vor §47** (zwei Seeds, kein Generator in seiner Datei) kann nicht neu
  gezogen werden: Fehlen seine Dateien, sagt das Ziehen es. Seine Seeds zählen weiter als
  benutzt (`draw.used()`), der Trainings-Seed von Durchlauf 1 aus dem Manifest auch.
- **Der Weg mit zwei Seeds ist aus `service/draw.py` gestrichen** (`begin`, `complete`,
  `drawer`, `data_of`); ein Durchlauf hat einen Seed, und ein Auftrag mit zweien wird abgelehnt.
  Auf den Server gehen `geomforms1/evaluate.py`, `geomforms1/generator.py`, die Beispiele und
  `tools/make_data.py` nicht mehr, dafür `geomforms1/entry.json` (44 Dateien).
- **Ein Generator, der das Format einer Abgabe ändert** (Zahl der Testfälle, dtype der Labels),
  wird nur angenommen, solange der Wettbewerb keinen Durchlauf hat: Der Auswerter wertet nach
  jeder Abgabe alle früheren neu, unter dem Vertrag von heute, und ein anderer würde sie alle
  ungültig machen (Nr. 30). Davor kommt ein Reset. Ebenso muss jede Ziehung die Fakten des
  Eintrags treffen (bis auf die Größe des Trainingssatzes).
- **Formulare der Moderationsseite bis 700 kB** brauchen dort ein Limit, das ein zu großes
  Formular an der angekündigten Länge abweist, bevor ein Byte gelesen ist; der Test prüft das
  jetzt so (vorher schickte er 4 kB).
- **Gehalten von** den Tests in `tests/test_challenge.py` (die wörtlichen Zeilen, die Fakten von
  geomforms1), `tests/test_competitions.py` (Umzug einmal, danach bearbeiten, Durchlauf 1 läuft
  weiter; Schalter, aber kein Löschen) und `tests/test_runs.py` (ein Seed, ein Durchlauf von vor
  §47, nachziehen aus dem eigenen Generator, ein schneller Ersatz für den Generator von
  geomforms1 im Probierstand der Tests).

### §47.12 Stufe 5: die Rolle, und was ihre Probe am Ziehen fand (2026-11-23)

Auf Konrads „Commit push und beauftrage Stufe 5“ hat die Server-Sitzung die Rolle gebaut und in
der VM mit `d8daa8a` erprobt (ihr Commit `62e9ac3`, nicht ausgespielt):

- `compete-generate.socket` (`/run/compete-generate/generate.sock`, `Accept=yes`,
  `MaxConnections=2`, nur für compete-score) und `compete-generate@.service` (stdin und stdout
  am Socket, stderr nach `/dev/null`, `DynamicUser`, kein Netz, kein neues Socket, `/srv`, `/var`
  und `/run` leer bis auf App und venv, 1 GB, 8 Tasks, ein Kern, 620 s).
- `compete-draw` mit 45 statt 10 Minuten; `--generator` an einem eigenen Schalter der Rolle,
  `compete_draw_generator`, noch aus. Caddy nimmt Formulare der Moderation bis 700 kB.
- Gemessen: die Vorlage „formen“ in voller Größe angelegt in 16 s (zwei Aufrufe je etwa 7 s und
  263 MB), Durchlauf 1 in 11 s, „Durchlauf beenden“ mit `until` und `.versions/`.
  Feindliche Generatoren scheitern mit ihrer Art auf der Moderationsseite: Labels und Seeds
  lesen, `socket()`, Fork-Schleife, 2 GB, `sleep(700)`. Was sie drucken, auch mit dem Seed des
  Durchlaufs, steht nicht im Journal.
- `/run` ist dicht, weil ein Generator dort `/run/utmp` las (wer per ssh angemeldet ist, von wo).
- Mit `python -I` lässt sich `PYTHONHASHSEED` nicht setzen: Ein Generator, der über eine Menge
  von Zeichenketten läuft, zieht zweimal verschieden, und das doppelte Ziehen weist ihn ab.

Ihre zwei Funde, hier gebaut (nicht committet):

1. **Die Sperre während des Generators.** `carry_out()` hielt `score.locked()` über den ganzen
   Lauf, auch während der Generator lief; eine Abgabe in diesen Minuten ließ den Auswerter nach
   `compete_score_timeout` (2 min) aufgeben. Jetzt lässt `unlocked()` die Sperre für jeden Aufruf
   los (`score.Held.released()`) und wartet danach wieder auf sie. Das geht, weil das Ziehen
   während des Aufrufs nichts schreibt (die verdeckte Datei eines Durchlaufs liegt davor, alles
   andere danach) und der Auswerter nichts schreibt, was das Ziehen liest (Historie, Einträge,
   Labels, Bilddatei neben den Tabellen). Ein Test prüft, dass die Sperre während jedes Aufrufs
   frei ist.
2. **Der Status.** Jeder abgewiesene Generator ließ compete-draw mit 1 enden, und darauf hört die
   Wache. Jetzt endet mit 0, was die Seite als abgewiesen zeigt: ein Generator, der bei Seed 0
   scheitert, ein Seed, den ein Durchlauf schon hatte (er steht jetzt auch in `requests.json`).
   Mit 1 endet, was das Ziehen selbst nicht kann: keine Einheit für den Generator oder ihr Socket
   (`MACHINE`), ein Durchlauf, der sich nicht ziehen oder vervollständigen lässt, Schreiben,
   Auswerten.

Dazu **fail closed**, auf Wunsch der Server-Sitzung: Ohne `--generator` führt das Ziehen keinen
Generator aus (`no_runner`, Art `unit`): Ein Anlegen oder Bearbeiten mit neuem Generator wird
abgewiesen und als Fehler gemeldet, ein Durchlauf wartet in seiner verdeckten Datei, und sein
Auftrag bleibt. Den Unterprozess gibt es nur mit `--generator-subprocess`, für Probierstand und
Tests (die beiden schließen sich aus). Reihenfolge beim Ausliefern: erst Dienst und Seite von §47,
dann auf Konrads Wort ein Lauf der Rolle mit `compete_draw_generator: true`; dazwischen weist das
Ziehen ab, statt als compete-score zu rechnen.

**Bleibt:** Scheitert ein Generator am Seed eines Durchlaufs (bei Seed 0 lief er ja), bleibt der
Durchlauf in seiner verdeckten Datei, und jeder Lauf des Ziehens endet mit 1, bis er gezogen ist
oder ein Reset ihn beiseitelegt; Bearbeiten weist das Ziehen solange ab („a run is being
drawn“). Das ist Absicht: ein Wettbewerb, der seinen Durchlauf nicht ziehen kann, soll die Wache
wecken.

**Im Netz seit dem 2026-11-23, 23:35** (`e5d09eb`, auf Konrads „Ja jetzt“), mit allen Stufen
von §47: `site/deploy-app.sh` um 23:35 (44 Dateien; gelöscht `kinds/`, `tools/shapes.py`,
`tools/kinds.py`, `tools/make_data.py`, `evaluate.py`, Generator und Beispiele von geomforms1;
Web und Moderation ohne Neustart, Ziehen und Auswerter je einmal gelaufen), `site/deploy.sh` um
23:36 (Seiten und Vorschaukarten von geomforms1, `tools/validate.js`). Nicht auf die Probe der
Server-Sitzung gewartet: Ohne `--generator` führt dieser Stand keinen Generator aus. Von außen:
`/geomforms1/` aus dem Baum des Auswerters mit „Durchlauf 2, seit 19.11.2026, 23:41 UTC“, Daten-,
Entwickeln-, Abgabe- und Prüfseiten mit 200, die Bilddatei von Durchlauf 2 und die
Vorschaublätter mit 200, `tools/validate.js` und die Vorschaukarten Byte für Byte der Bau,
`/mod/` mit 401. Den Generator schaltet die Rolle nach der Probe von `e5d09eb` ein
(`compete_draw_generator: true`).

**Den Generator hat die Rolle um 23:46 eingeschaltet** (Server-Sitzung, `compete_draw_generator:
true`; ihre Commits `62e9ac3` und `a2efa4a`). Sie hat gesehen: Das Ziehen um 23:35:32 sagte
„geomforms1: kept in the directory of the challenges“ mit Status 0, kein „completed“ für
geomforms1, `geomforms1.json` mit `brought_first_run` und `public`. In der VM mit `e5d09eb`: ohne
Schalter Art `unit` und Status 1, kein Generator gestartet; mit Schalter `sleep(700)` bei Seed 0
als `time` mit Status 0, der Auswerter daneben in 2 s durch. Auf dem Server nach dem Schalter:
`compete-draw` mit `--generator` und Status 0, ein harmloser Generator über das Socket in 0,3 s,
aus seiner Sicht unter `/srv` nur App und venv, `/var` und `/run` leer. Über das Formular von
`/mod/` lief auf dem Server noch nichts: Das Passwort hat nur Konrad, und sein erstes Anlegen ist
die Gegenprobe.

**Die Gegenprobe auf dem Server ist grün** (2026-11-24, die Server-Sitzung nach dem Journal, nur
lesend): Konrads erstes Anlegen über `/mod/`, `geomforms0` um 14:09, mit zwei Aufrufen von
`compete-generate@` und `compete-draw` mit Status 0. Danach liefen über die Seite Durchlauf 1 von
geomforms0, sein Umlegen, eine Abgabe und `area51` (Regression); davor geomforms1 umgelegt,
zurückgesetzt und neu gezogen. Zusammen waren das 8 Generator-Läufe (Spitze 530 MB von 1 GB) und
8 Ziehungen, alle mit Status 0, ohne Fehlerzeile.

## §48 Die öffentliche Fassung (2026-11-26)

Konrad: „Können wir jetzt offiziell ‚staging‘ beenden? Ich denke, schon. Mach das, damit ich dann
bald wieder SEO Optimization laufen lassen kann und das Tool demnächst erst den Studenten zum
Spielen gebe und dann später im Blog ankündige.“

- **Die Rechtstexte sind freigegeben, so wie sie waren** (Konrads Antwort auf die Frage der Sitzung
  am selben Tag). Gefragt war ausdrücklich nach der HHU-Anschrift wie bei hAInrich2 neben „privat,
  keine Verbindung zur HHU“ und nach den zwei Zusagen im Datenschutztext: Löschen auf Wunsch auch
  aus der Versionsgeschichte, und der Zustand des Dienstes wird mit dem Ende des Wettbewerbs
  gelöscht. `site/site.env` trägt `STAGING=0` und `RECHTSTEXTE_FREIGEGEBEN=2026-11-26`.
- **Die Lizenztexte der Distribution** waren das zweite, was vor der öffentlichen Fassung fehlte
  (ein Test hielt `PYODIDE` an `STAGING`). Jetzt baut `pyodide_files.licences()` eine Textdatei
  `/pyodide/LICENSES.txt` (rund 535 KB) aus den Dateien selbst: je Teil Name, Fassung, Lizenz
  laut Metadaten, Datei und jeder Lizenztext, den sein Rad mitbringt (PyTorch 101, numpy 17).
  Was kein Rad mitbringt, liegt im Repo unter `licenses/`: die MPL-2.0 von Pyodide (Debians
  Fassung aus `/usr/share/common-licenses/`) und die `LICENSE.txt` von CPython 3.14 (aus der
  3.14.6 von uv; die Bedingungen sind die jeder 3.x). Nach außen verlinkt wird nichts (Nr. 8):
  Die Adressen der Quellen stehen als Text in der Datei. Die Seite „Über“ hat einen Abschnitt
  „Lizenzen“ mit dem Link, in beiden Sprachen.
- **Was die Datei nicht hat:** Das WebAssembly-Modul von Pyodide enthält auch die Laufzeit von
  Emscripten und die C-Bibliotheken, die CPython braucht. Ihre Texte liefert die Distribution
  nicht mit; die Datei sagt das und nennt die Quelle von Pyodide (`TODO.md`).
- **Was der Schalter tut:** `robots.txt` erlaubt alles, kein `noindex` im Kopf, kein Banner; der
  Bau prüft beides für jede Seite. Die Seiten des Auswerters folgen, weil `site/site.env` mit dem
  Dienst auf den Server geht. **`X-Robots-Tag: noindex` kommt aus der Rolle** und fällt erst mit
  ihr; darum ist die Server-Sitzung gebeten.
- **Nicht in diesem Schritt:** die `sitemap.xml` mit `hreflang` und die Search Console. Das gehört
  zur Runde der Suchmaschinenoptimierung, die Konrad als Nächstes laufen lässt; die Seiten der
  Wettbewerbe aus der Moderation schreibt der Auswerter, also müsste eine Sitemap von ihm kommen.
- **Gehalten von Tests:** die Lizenzdatei aus den Rädern (über eine Ersatz-Distribution aus
  kleinen echten Rädern, und über die echte, wo sie liegt: jede ihrer Lizenzdateien steht darin),
  der Link auf „Über“ in beiden Sprachen; der Test, der `PYODIDE` an `STAGING` hielt, ist durch
  diesen ersetzt. Ein öffentlicher Bau besteht die Prüfungen des Baus.

**Im Netz seit dem 2026-11-26, 19:39** (`f3807bf`). Erst `site/deploy.sh` um 19:38: alle Seiten
ohne Banner und `noindex`, `robots.txt` mit `Allow: /`, `pyodide/LICENSES.txt` neu. Dann
`site/deploy-app.sh` um 19:39 mit `site/site.env`, `tools/build.py`, `tools/pyodide_files.py` und
`tools/sitelib.py`; compete-web und compete-mod liefen neu an, Ziehen und Auswerter je einmal. Von
außen gemessen:
- `/`, `/en/`, `/geomforms1/` mit Daten-, Entwickeln- und Abgabeseite, `/geomforms0/`, `/ueber/`,
  `/impressum/` und `/datenschutz/` antworten 200, ohne `<meta name="robots">` und ohne Banner.
  Das gilt auch für die Seiten, die der Auswerter schreibt.
- `LICENSES.txt` ist Byte für Byte der Bau und kommt als `text/plain; charset=utf-8`.
- `/mod/` antwortet 401.
- Die Rolle schickt noch `X-Robots-Tag: noindex`. Die Server-Sitzung ist gebeten, die Kopfzeile auf
  Konrads Wort dort zu streichen.

**Seit 20:00 schickt die Rolle kein `X-Robots-Tag: noindex` mehr** (Server-Commit `01e7ca8`, auf
Konrads „Yes, deploy it“ dort: `compete_noindex: false`, wie bei assess und code). Die Server-Sitzung
fand dabei: compete-mod schickt sein eigenes `noindex, nofollow`, aber Caddy streicht es, weil Caddy
die eine Quelle der Kopfzeilen ist. Darum trägt der Bereich der Moderation es jetzt fest aus der
Rolle, unabhängig vom Schalter. Von außen gemessen: `/`, `/en/`, `/pyodide/LICENSES.txt`,
`/geomforms0/`, `/robots.txt` und `/geomforms1/data/` ohne die Kopfzeile; `/mod/` und
`/geomforms0/mod/` 401 mit `noindex, nofollow`.

### §48.1 Die Sitemap (2026-11-26)

Konrad: „Bau die sitemap.xml für die SEO-Runde“, dann „Ja, ausliefern“. Im Netz seit dem 2026-11-26, 20:18 (unten).

- **Aus den Seiten selbst** (`sitemap()` in `tools/build.py`): jede Seite, die sich als Canonical
  nennt, mit genau dem hreflang-Satz aus ihrem Kopf, `x-default` eingeschlossen. Die Sitemap kann
  so nie etwas anderes sagen als die Seiten, und die prüft der Bau schon (`check_languages()`,
  Nr. 8). Weggelassen werden die 404-Seiten und jede Seite mit `noindex`, in einer Vorschau also
  alle. Ohne `lastmod`, `priority` und `changefreq`: Google liest die beiden letzten nicht, und
  ein Datum widerspräche Nr. 9.
- **Zwei Schreiber, eine Definition.** Der Bau schreibt sie für seinen Baum. Auf dem Server
  schreibt sie der Auswerter nach jedem Lauf, der jeden Wettbewerb ausgewertet hat, gleich nach
  den Startseiten (`publish_home()`), in seinen Baum, den Caddy vorzieht. Gelesen wird dafür, was
  ausgeliefert wird (`served_pages()`): sein Baum vor dem gebauten, nie über einen Link, und nichts
  unter einem Wettbewerb, der nicht öffentlich ist. Die Wettbewerbe aus der Moderation stehen
  damit vom ersten Lauf nach ihrem Umlegen darin, ein verdeckter nie, auch wo der Bau noch seine
  Seiten hat (geomforms1 heruntergenommen).
- **`robots.txt`** nennt sie in der öffentlichen Fassung: `Sitemap: <Herkunft>/sitemap.xml`.
- **Gehalten von Tests:** Eine öffentliche Fassung, als XML zurückgelesen, hat je gebaute Seite
  einen Eintrag mit ihrem eigenen hreflang-Satz. Die Sitemap einer Vorschau ist leer, und
  `robots.txt` stimmt. Ein öffentlicher Probierstand prüft die Sitemap des Auswerters:
  geomforms1 und die Startseite; formen1 erst nach dem Umlegen, dann mit Datenseite; geomforms1
  nach dem Herunternehmen nicht mehr, obwohl der Bau seine Seite noch hat.
- **Eingereicht in der Search Console** am 2026-11-26 um 20:30 (auf Konrads Auftrag, von der Sitzung
  im Browser); ob Google sie gelesen hat, steht in `TODO.md`.

**Im Netz seit dem 2026-11-26, 20:18** (`c614517`). Zuerst `site/deploy.sh` um 20:17 mit
`robots.txt` und der `sitemap.xml` des Baus, dann `site/deploy-app.sh` um 20:18 mit
`service/score.py` und `tools/build.py`; der Auswerter lief dabei einmal. Von außen gemessen:
- `robots.txt` nennt die Sitemap; `/sitemap.xml` antwortet 200 als `text/xml; charset=utf-8`,
  ohne `X-Robots-Tag`.
- Sie ist die des Auswerters, nicht die des Baus: 39 Seiten, darunter `area51` und `geomforms0`,
  die der Bau nicht kennt. Jede hat drei hreflang-Einträge, nur die Nutzungsbedingungen (nur
  deutsch) keinen.
- Alle 39 Adressen, auch die hreflang-Ziele, antworten 200.


## §49 Andere Browser, Pyodide in der CI, der statische Prüfer, ein Smoke-Test (2026-11-27)

Konrad: „Ja, testen“ (die Browser-Tests in Firefox und WebKit), dann „mach auch: der statische
Prüfer für eingereichten Code, die Kopfzeile Cross-Origin-Resource-Policy, ein Smoke-Test gegen
die laufende Seite, die Pyodide-Tests in der CI“. Fünf Stücke, jedes mit seinem Test.

### §49.1 Firefox und WebKit

`tests/test_browser.py` läuft in jedem Browser, den `COMPETE_BROWSERS` nennt (Vorgabe
`chromium`; Hook und CI bleiben dabei). Playwrights Firefox 159 und WebKit 27.2 lagen schon seit
dem 2026-11-15 im Cache, es war nichts zu laden. **Alle zehn Abläufe gehen in beiden durch**,
auch die zwei mit Pyodide: „Entwickeln“ startet den Modul-Worker unter der CSP seines Skripts,
das Modell läuft, die Übergabe füllt das Formular. Ebenso das Formular selbst (Firefox und WebKit
bauen ihr multipart selbst, gelesen von `service/multipart.py`), die Dialoge der Übersicht über
`commandfor` und das Neuladen per `<meta http-equiv="refresh">`.

Eine Meldung blieb: Firefox schreibt auf der Datenseite die Warnung „The execution of microtasks
on this page was reordered to avoid unsafe execution.“, ohne Skript und mit Zeile 0, während
seine eigenen Streams die Bilddatei entpacken (`DecompressionStream`). Der Bild-Browser
funktioniert dabei. Sie steht in `HARMLESS` in `tools/smoke.py`, und Browser-Tests wie
Smoke-Test lassen genau die Sätze dieser Liste durch, keinen anderen. Dazu kamen im Smoke-Test
(§49.4) zwei weitere: Firefox warnt auf „Entwickeln“ viermal je Lauf, dass das WebAssembly von
Pyodide oder seinen Rädern die alte Anweisung `try` für Ausnahmen nutzt (ein Risiko für später,
in `TODO.md`), und WebKit sagt auf jeder Seite, dass sie unter COOP ohne COEP nicht
„cross-origin isolated“ ist. Das braucht hier nichts: Kein Skript nutzt `SharedArrayBuffer`, ein
Lauf endet, indem sein Worker beendet wird. Mit der abgebrochenen View Transition von Chromium
(§42.8) sind es vier.

Playwrights WebKit ist die Engine von Safari, nicht Safari, und keiner der drei ist ein Handy.

### §49.2 Pyodide in der CI

`tools/fetch_pyodide.py` holt die Distribution nach ihren Hashes: Kern und Pyodides Räder vom
CDN des Projekts (`cdn.jsdelivr.net/pyodide/v314.0.8/full/`, dieselben Bytes wie im npm-Paket,
§33.1), torch aus dem Release von mmtftr, dessen Rad `TORCH` nennt. Erst wird der Kern gegen
`PINS` gehalten, dann erst nach den Rädern gefragt, die die Lock-Datei nennt; was verändert
ankommt, beendet den Lauf, bevor etwas in `vendor/` liegt (`pyodide_files.install()` wie bisher).
Liegt die Distribution schon da, holt es nichts. Ein Abruf wird nach 5 und 20 Sekunden noch
einmal versucht. `tools/pyodide_files.py` bleibt dabei, nichts zu holen: Es geht mit dem Dienst
auf den Server, das neue Werkzeug nicht.

Workflow und Hook rufen es vor den Tests (`tests/test_hook.py` hält beide gleich); in der CI
laufen damit die 25 Tests mit Pyodide mit, die dort bisher übersprangen. Der Deckel des Jobs
steht auf 25 statt 15 Minuten; ein Lauf dauerte bisher zweieinhalb. Einmal von Hand in einen
leeren Ordner geholt: 10 Dateien, 48,5 MB in fünf Sekunden, Byte für Byte die in `vendor/pyodide/`.
Ohne Cache: 48 MB je Lauf sind weniger als eine weitere Action, die festgenagelt sein will.

**Der erste Lauf auf dem Runner** (`fa99996`, 2026-11-27): grün, 11 Minuten 27 statt
zweieinhalb. Die Distribution kam in zwei Sekunden (10 Dateien, 48,5 MB), und alle 1011 Tests
liefen, keiner übersprungen, in 10 Minuten 54. Der Deckel von 25 Minuten lässt also Luft.

### §49.3 Der statische Prüfer

`service/static_check.py`, gebaut nach §7. Er liest den AST einer Python-Datei und nennt die
Stellen zum Hinsehen, je mit Zeile, Regel und ein paar Zeichen der Datei:

- **`import`**: Module für Prozesse, Dateisystem, Netz oder Code aus Bytes: die Liste von §7
  (`os`, `subprocess`, `socket`, `ctypes`, `shutil`, `urllib`, `requests`, `multiprocessing`),
  dazu `builtins`, `importlib`, `pickle`, `marshal`, `http`, `ssl`, `pty`, `ftplib`, `smtplib`.
  Relative Importe (die eigenen Dateien der Abgabe) nicht.
- **`dynamic`**: `eval`, `exec`, `compile`, `__import__`, als Namen, auch ohne Aufruf. Nicht als
  Attribut: `model.eval()` und `torch.compile` sind gewöhnlicher Code.
- **`dunder`**: `__builtins__`, `__subclasses__`, `__globals__` und ihre Verwandten, als
  Attribut, als Name oder als Zeichenkette (`getattr(f, "__globals__")`).
- **`write`**: `open` zum Schreiben, die Schreibmethoden von `pathlib`, `torch.save` und die
  `save`-Familie von numpy, wenn das Ziel kein ausgeschriebener relativer Pfad im
  Arbeitsverzeichnis ist. Ein berechnetes Ziel ist ein Fund: Der Prüfer kann nicht wissen, wohin.
- **Verschleierung**: lange Literale aus base64 oder Hexziffern und Bytes, die kein Text sind
  (`encoded`); `chr()` dreimal in einer Anweisung oder einmal in einer Comprehension oder in
  `map()` (`chr`); `getattr` und Verwandte mit berechnetem Namen (`getattr`).
- **`coding`**: eine erklärte Kodierung außer UTF-8. Die Seite zeigt die Bytes als UTF-8, Python
  liest sie nach der Angabe: In UTF-7 ist `+AAo-` ein Zeilenumbruch, und aus einer harmlosen Zeile
  werden zwei, deren zweite `import os` ist. Gelesen wird der AST deshalb so, wie Python die Datei
  liest, und der Fund steht in Zeile 3, die es auf der Seite nicht gibt.
- **`unreadable`**: was sich nicht als Python lesen lässt, mit der Art des Fehlers. Darin ist nichts
  geprüft, und die Seite sagt das.

**Wo er läuft:** auf der Seite einer Abgabe (`/<slug>/mod/?id=…`), über jeder Python-Datei unter
`code/`, dazu eine Zeile in der Tabelle der Abgabe. Ohne Knopf: Er führt nichts aus, nur
`ast.parse` und `ast.walk`, also ist das Öffnen der Seite der Abruf, und beim Eingang einer
Abgabe läuft nichts (§6). Andere Dateien als `.py` liest er nicht. Was er aus der Datei zitiert,
geht durch dieselbe Darstellung wie die Datei; ein unsichtbares Zeichen kommt von `ast.unparse`
schon ausgeschrieben an (`'‮'`).

**Was er nie sagt:** dass Code harmlos ist. Ohne Fund steht da „nichts gefunden. Das heißt nur,
dass seine Regeln nichts fanden“. Der Sandkasten bleibt die Grenze (§8.3).

**Gegen fremde Bytes:** Jede Art, wie `ast.parse` scheitern kann (Syntax, Nullbyte, fremde
Kodierung, Rekursion, Speicher), ist ein Fund `unreadable`, nie eine Ausnahme auf der Seite;
gemessen an 100 000 geschachtelten Klammern, einer Million Minuszeichen, 200 000 Attributen und
5 000 geschachtelten Aufrufen, jedes unter einer Zehntelsekunde. `ast.walk` geht ohne Rekursion;
`ast.unparse`, das rekursiert, nennt nur kleine Teile und wird gekappt. Ein Test hält fest, dass
eine Datei, die beim Import schreiben würde, nichts schreibt.

**Gehalten von Tests** (`tests/test_static_check.py`): je Regel Gegenproben, die sie auslösen
müssen, gewöhnlicher Code, der still bleiben muss, und die Beispielmodelle (`geomforms1/examples/`,
`vorlagen/*/beispiel.py`) ohne einen Fund. Auf der Seite (`tests/test_mod.py`): Zeile, Grund,
zitierte Zeichen als Text, Fund vor der Datei, nur Python gelesen. Er geht mit der
Moderationsseite auf den Server (`tools/app_files.py`, 45 Dateien).

**Im Netz seit dem 2026-11-27, 11:24** (`fa99996`, auf Konrads „commit und push und deploy“):
`site/deploy-app.sh`, neu `service/static_check.py`, geändert `service/mod.py`, der Rest nur
Zeitstempel; `compete-web` und `compete-mod` neu gestartet und aktiv, Auswerter und Ziehen je
einmal gelaufen. Von außen: `/mod/` antwortet 401, der Smoke-Test ohne Problem. Die Seite einer
Abgabe liegt hinter dem Passwort; gesehen hat den Prüfer dort noch niemand (`TODO.md`).

### §49.4 Der Smoke-Test gegen die laufende Seite

`tools/smoke.py`, mit Playwright, in den Browsern, die `--browsers` nennt. Von den zwei
Startseiten folgt er jedem Link auf eine Seite der eigenen Herkunft und öffnet sie; jede verlinkte
Datei fragt er einmal ohne Inhalt ab. Jede Antwort muss 200 sein und die Kopfzeilen der Rolle
tragen, und zwar genau die, die `tools/dev.py` spiegelt, mit der CSP je Adresse aus `csp_for()`:
Ein Unterschied zwischen Spiegel und Server fällt damit in beide Richtungen auf. Keine Seite darf
eine fremde Herkunft fragen, etwas werfen oder auf der Konsole etwas sagen. Dann:

- **jede Prüfseite** liest eine kaputte Datei und die Beispielabgabe, beides im Browser;
- **die Datenseite** jedes Wettbewerbs lädt seine Bilder und blättert im Testsatz;
- **„Entwickeln“** jedes Wettbewerbs lädt das Beispiel in den Editor (`#example`), lässt es in
  Pyodide laufen und geht weiter zum Formular, das ungesendet bleibt.

Er liest nur und schickt nichts ab, was jemand aufräumen müsste; die Moderationsseiten lässt er
aus. `--quick` lässt Bilder und Pyodide weg. Damit er nicht verrottet, läuft er in
`tests/test_smoke.py` gegen den lokalen Stack, schnell und mit Pyodide; seine Prüfung der
Kopfzeilen wird an verdorbenen Antworten gehalten.

`tools/dev.py` schickt dafür jetzt auch die übrigen Kopfzeilen der Rolle (`HEADERS`:
COOP, CORP, Permissions-Policy, Referrer-Policy, nosniff, X-Frame-Options), abgelesen am
2026-11-27 mit `curl -I`; nur HSTS nicht, der Stand spricht HTTP. Erst damit sah der lokale
WebKit den Hinweis zur Isolation (§49.1), den Safari im Netz schon immer bekam.

**Gegen die laufende Seite, 2026-11-27:** vor der Kopfzeile von §49.5 der schnelle Lauf in
Chromium: 39 Seiten, 8 Dateien, als einziges Problem die fehlende
`Cross-Origin-Resource-Policy` an jeder Antwort; die CSP stimmte an jeder Adresse mit dem Spiegel
überein. Nach 11:03 der volle Lauf in allen drei Browsern (drei Minuten, je Wettbewerb Bilder und
ein Modell in Pyodide): Chromium ohne Problem, Firefox und WebKit nur mit den Meldungen, die seitdem
in `HARMLESS` stehen, danach der schnelle Lauf in beiden ohne Problem.

### §49.5 Cross-Origin-Resource-Policy

Der offene Wunsch Nr. 2 aus §42.4. Angefragt bei der Server-Sitzung am 2026-11-27; dort auf
Konrads „Yes, deploy it“ **im Netz seit 11:03**: `Cross-Origin-Resource-Policy: same-origin` im
gemeinsamen Header-Block von `compete.caddy.j2`, auf allen Antworten. Die Server-Sitzung hat
vorher gesucht, ob eine andere Rolle oder die Website etwas von compete einbettet: nein. Der
erste schnelle Smoke-Test, kurz davor, fand genau diese Zeile auf allen 39 Seiten und 8
Dateien als fehlend, sonst nichts.

## §50 Das Verwerfen nach §4.9 auf dem Server (2026-11-27)

Konrad: „Ja, bauen“, auf die Frage, ob die Sitzung das automatische Verwerfen über fünf Abgaben
je Team baut. Bisher setzte die Regel nur der Schreibtisch bei Konrad durch (`tools/dev.py
moderate --prune`); auf dem Server verwarf nichts, und Seite wie Datenschutztext versprechen
„höchstens fünf je Teamname“.

### §50.1 Wer entscheidet, wer ausführt

Ränge brauchen die Labels, und die liest nur der Auswerter (Nr. 27); entfernen braucht den
Schlüssel, und den hält nur der Worker. Der Worker kann die Punktetabelle nicht lesen und soll es
nicht: Sie liegt bei den Labels. Also:

- **Der Auswerter schreibt nach jedem Wettbewerb, den er bewertet hat, eine Liste**
  `<discards>/<slug>.json` (`service/discard.py`): Wettbewerb und je Eintrag Schlüssel und Id
  dessen, was die Regel aus dem verwirft, was jetzt im Klon liegt. Geschrieben in einem Umbenennen,
  Modus 0640, nur wenn sie sich ändert.
- **Der Worker liest die Listen bei jedem Lauf** (`discard_listed()` in `service/worker.py`),
  nach den Commits der Schlange und vor dem Push, und nimmt je Wettbewerb in einem Commit heraus,
  was eine Liste nennt und in seinem Baum liegt: „geomforms1: 2 verworfen (je Team bleiben die
  4 besten und die neuste)“. Ein Push für beides. Das Hauptbuch vergisst das Verworfene über
  denselben Weg wie das Gelöschte (`before - in_tree`, `store.forget()`): Damit ist der Rückweg
  vom Verwerfen zum Zähler aus §19.4 geschlossen.
- **Verworfen, nicht gelöscht:** Die Abgabe verlässt den aktuellen Stand und bleibt in der
  Geschichte, wie der Datenschutztext es sagt. Löschen bleibt `service/erasure.py`.

Die Liste ist der Stand der letzten Auswertung; was sie nennt, wird beim nächsten Lauf des
Workers verworfen, nach der nächsten Abgabe oder spätestens mit seinem Zeitgeber. Eine Liste
von früher bleibt richtig: Was zu einem Zeitpunkt weder unter den vier besten noch die neuste war,
wird es durch spätere Abgaben nicht mehr. Nur wenn ein Team seine besten löschen lässt, wäre eine
schon verworfene behalten worden; sie steht dann noch in der Geschichte.

### §50.2 Die Regel, wo §4.9 nichts sagt

§4.9 stammt von vor den Durchläufen (§40). Die Sitzung hat festgelegt:

- **Die Grenze gilt je Team über alle Durchläufe**, wie Seite und Datenschutztext sie sagen.
  Gereiht wird nie über Durchläufe hinweg: Bei den Plätzen geht der spätere Durchlauf vor, darin
  nach den Kennzahlen von §4.9. Wer im laufenden Durchlauf vier gültige Abgaben hat, behält von
  früheren keine, und seine Zeile auf deren Bestenliste verschwindet; mit weniger behält er die
  besten früheren dazu. Die neuste bleibt in jedem Fall.
- **Was vor dem ersten Durchlauf eines Wettbewerbs einging** (§43.6, etwa vor einem Zurücksetzen),
  hat keine Kennzahl und zählt wie eine abgelehnte Abgabe: Es fällt zuerst, außer es ist die
  neuste.
- **Eine Definition:** `discard.to_drop()`; `tools/moderate.py` nimmt sie, statt eine eigene zu
  haben.

### §50.3 Der Worker glaubt einer Liste so wenig wie einem Auftrag

Wie die Schlange (§19.10) und die Löschaufträge (§23): Das Verzeichnis wird einmal geöffnet,
jede Liste darunter nur über den Deskriptor gelesen, als Datei von höchstens `MAX` Bytes unter
einem Namen, der ein Kürzel ist; ihr Inhalt hat genau zwei Felder, der Wettbewerb ist der des
Namens, jeder Eintrag genau Schlüssel und Id, geprüft wie in `erasure.valid()`, höchstens
`STORED_MAX` Einträge, und der Pfad wird aus den geprüften Teilen gebaut (`erasure.path_of`).
Dazu zwei Sperren, die keine Liste aufhebt: **Die neuste Abgabe eines Teams** (die höchste Id im
Baum) **wird nie verworfen**, und nichts, was nicht als Abgabe in seinem Baum liegt. Was keine
Liste ist (ein Link, ein Verzeichnis, kaputtes JSON), wird übersprungen, und der Lauf endet mit
Status 1, damit jemand hinsieht (`unreadable_lists()`). Der Worker schreibt in das Verzeichnis
nie. Eine feindliche Liste könnte also höchstens verwerfen, was die Regel behalten hätte, und das
steht in der Geschichte.

Gehalten von `tests/test_discard.py` (die Regel, das Format, zwölf feindliche Listen, fünf
kaputte Bytefolgen, der Worker gegen die neuste, gegen Fremdes und gegen Link, Verzeichnis und
kaputte Liste) und `tests/test_workflow.py`: sieben Abgaben durch den ganzen Weg, nach jeder
Worker und Auswerter wie auf dem Server; zwei Commits „1 verworfen“, fünf bleiben, alle sieben in
der Geschichte, das Hauptbuch zählt fünf, und am Schreibtisch ist nichts mehr zu verwerfen.

### §50.4 Was die Rolle dafür braucht

Abgeschaltet, bis die Rolle es einschaltet: Ohne `--discards` schreibt der Auswerter keine Liste
und der Worker liest keine.

- **Ein Verzeichnis für die Listen**, Eigentümer der Benutzer des Auswerters, Gruppe die des
  Workers, Modus `2750`: Der Auswerter schreibt, der Worker (und die Moderationsseite, die in
  derselben Gruppe ist) liest, niemand sonst schreibt. Nicht in die Sicherung: Eine Liste nennt
  Teams.
- **`compete-score`:** `--discards DIR` und das Verzeichnis in `ReadWritePaths`.
- **`compete-worker`:** `--discards DIR`, nur lesend.
- **Reihenfolge:** zuerst `site/deploy-app.sh` (die alten Module kennen die Option nicht, und
  Worker wie Auswerter brächen ab), dann die Rolle.

`compete-draw` bewertet nach einem Ziehen ebenfalls (`draw.carry_out()`), ohne Liste; die nächste
gewöhnliche Auswertung schreibt sie.

**Der Code ist seit dem 2026-11-27, 13:24 auf dem Server** (`e4f2b35`, auf Konrads „Ja, alles“):
`site/deploy-app.sh` mit 46 Dateien, neu `service/discard.py`, geändert `service/score.py` und
`service/worker.py`; beide Einheiten aktiv, Auswerter und Ziehen je einmal gelaufen, der
Smoke-Test ohne Problem. Eingeschaltet ist es damit nicht: Um das Verzeichnis und die Option ist
die Server-Sitzung am selben Tag gebeten. Der erste Lauf danach kann bei geomforms1 Abgaben von
vor dem Zurücksetzen verwerfen, wo ein Team dort mehrere hat; die neuste je Team bleibt.

**Eingeschaltet seit dem 2026-11-27, 14:11** (Server-Sitzung, auf Konrads „Yes, deploy it“ dort):
Schalter `compete_verwerfen`, Verzeichnis `/var/lib/compete-score-discards` (`2750`,
`compete-score:compete-worker`, nicht in der Sicherung), `--discards` am Auswerter (mit
`ReadWritePaths`) und am Worker (nur lesend), kein `PathChanged` darauf. Dort gemessen: Um 14:20
schrieb der Auswerter je Wettbewerb seine Liste (0640, Gruppe `compete-worker`); um 14:30 las der
Worker sie zum ersten Mal, Status 0, jede Liste leer (je Wettbewerb eine gewertete Abgabe), kein
Commit „verworfen“, der Auswerter danach mit 0 geänderten Dateien: Die beiden stoßen einander
nicht an. Die Abgaben bei geomforms1 von vor dem Zurücksetzen haben nichts ausgelöst. Von hier
nachgesehen: jede Bestenliste unverändert mit ihrer einen Abgabe, der Smoke-Test ohne Problem.
Ein echtes Verwerfen im Netz hat noch niemand gesehen; das erste kommt mit dem sechsten Eingang
eines Teams.

## §51 Durchsicht der Seite im Netz (2026-11-27)

Konrad: „Schau dir die aktuell ausgespielte Webseite gründlich an und bewerte, ob das so gut ist“,
dann „Ja, beheben“. Durchgesehen im eingebauten Browser: Start- und Wettbewerbsseiten aller drei
Wettbewerbe, Daten, Entwickeln (ein Lauf des Beispiels im Netz, 13,7 s, gültig, weiter zum
Formular, nicht abgeschickt), Prüfen, Einreichen, Handy-Breite, Dunkelmodus, Englisch, „Über“,
die Rechtstexte. Urteil: gut; was folgt, war Feinschliff.

**Behoben:**

- **Die Knöpfe auf Touch-Geräten** (seit §42.7): `a.button` hatte als einziges Element mit
  Mindesthöhe kein `box-sizing: border-box` und stand mit 2,75 rem Inhalt plus Polster 60 px hoch,
  das Wort oben. Jetzt 44 px, und auf Touch-Geräten mittig (`inline-flex`); gemessen in
  Chromium mit „Pixel 7“: vorher 60 px (9 oben, 29 unten), jetzt 44 px (11 und 11), auf dem
  Desktop unverändert 41 px.
- **„Über“, Deutsch und Englisch:** „aus zwei Seeds“ war seit §47.3 falsch; ein Durchlauf hat einen.
- **Ein leerer Editor:** Wer über „Zum Editor“ kam, sah ein leeres Feld; das Beispiel steckte im
  zugeklappten Text. Über dem Editor steht jetzt „Mit dem Beispiel anfangen“, solange er leer ist
  (`develop.take`, `#example-take`): Der Knopf füllt nur einen leeren Editor, wie der im Beispiel,
  und verschwindet mit dem ersten Zeichen. Ein Browser-Test hält das. Beim Bauen überschrieb die
  neue Variable `start` die gleichnamige Funktion, die den Lauf startet; die Browser-Tests mit
  Pyodide fanden es, die Variable heißt jetzt `offer`.
- **„Abgaben werden in Durchläufen ausgewertet“** (`rule.delay`) stieß sich mit „Durchlauf“ als
  Ziehung der Daten (§40) und stimmte nicht mehr: Ausgewertet wird kurz nach dem Eingang.
- **Der Pfad** nannte „prüfen“ und „einreichen“ klein, „Daten“ und „Entwickeln“ groß; englisch
  „check“, „submit“ und „data“ klein. Jetzt alle groß.
- **„Inferenzcode“** im Formular: `model.py` trainiert auch. Jetzt „Dein Code“.
- **„nur die ganzen Zahlen von 0 bis 1“** bei zwei Klassen: jetzt „nur 0 oder 1“
  (`whole_numbers()` in `tools/challenge.py`), ab drei Klassen wie bisher.
- **Die Beispielzeilen einer Regression** zeigten `-1.5` und `2.5e-3`, bei area51 also eine negative
  Fläche. Jetzt `12.5`, `3`, `0.25`, `1.5e2`; dass ein Minus erlaubt ist, sagt weiter der Satz
  darunter. Werte im Bereich des Wettbewerbs wären besser, aber die Fakten einer Challenge kennen
  ihn nicht.

**Für Konrad, Inhalt statt Code** (`TODO.md`, „Vor der Übergabe“ Nr. 7): ein einleitender Satz auf
der Startseite; die Kurzbeschreibungen einheitlich (Punkt am Ende, „Metric: accuracy“ klein oder
groß); die Reihenfolge der Wettbewerbe; Berliner Zeit statt UTC auf den Bestenlisten, wo die
Regeln den Berliner Tag zählen; die Zeile „Beispiel“.

**Im Netz seit dem 2026-11-27, 16:13** (`d25b8ca`, auf Konrads „Ja, alles“): `site/deploy.sh` um
16:12 (`develop.js`, `style.css` und die Seiten mit geänderten Sätzen), `site/deploy-app.sh` um
16:13 (`tools/challenge.py`, `tools/sitelib.py`), der Auswerter rendert damit die Seiten der
Wettbewerbe. Von außen nachgesehen: jeder geänderte Satz auf seiner Seite, der Knopf über dem
Editor füllt ihn mit dem Beispiel, die Link-Knöpfe in Chromium mit „Pixel 7“ 44 px hoch mit 11 px
oben und unten, der Smoke-Test in allen drei Browsern ohne Problem.

Der erste Push scheiterte im Hook an `test_the_overview_asks_in_a_dialog_and_sends_only_from_there`
bei einer Last von 24 auf der Maschine; allein dreimal grün, dann die ganze Suite und der zweite
Push. Am Vortag kippte unter ähnlicher Last schon einmal ein Test (`TODO.md`).

## §52 Browser-Tests, die unter Last kippten (2026-11-27)

Konrad: „Erst Tests stabilisieren“. Zweimal fiel im Hook ein Test, als die Maschine mit anderer
Arbeit beschäftigt war (Last um 12 am 2026-11-26, um 24 am 2026-11-27, zuletzt
`test_the_overview_asks_in_a_dialog_and_sends_only_from_there`); allein und im nächsten Lauf war
er grün. Die Meldung selbst ist nicht festgehalten: Vom Push blieben nur die letzten Zeilen. Wer
einen gescheiterten Hook sieht, liest seine ganze Ausgabe.

**Nachgestellt, aber nicht ausgelöst:** Unter künstlicher Rechenlast (32 Prozesse, die nur rechnen,
auf 16 Kernen, Last über 40) liefen die Browser-Tests dreimal und die ganze Suite zweimal grün.
In 48 Kopien des Dialog-Tests neben den Pyodide-Tests brauchte das Absenden höchstens 0,73 s.
Reine Rechenlast erklärt den Ausfall also nicht; Ein- und Ausgabe oder Speicher anderer Arbeit
auf derselben Maschine (die Platte ist zu 94 % voll) bleiben die wahrscheinlichste Ursache.

**Der Fehler im Aufbau:** `QUICK` (10 s), „wie lange eine Seite für etwas braucht, das sie sofort
tut“, galt nur für Aktionen (`page.set_default_timeout`). Eine Prüfung mit `expect(...)` wartete
die Vorgabe von Playwright, 5 s. Und das Absenden auf der Moderationsseite des Stacks führt den
Auftrag sofort aus (Ziehen, Auswerten, Neubauen); stockt die Maschine, braucht das länger.

**Geändert:** `QUICK` ist 30 s und gilt auch für jede Prüfung ohne eigene Grenze
(`expect.set_options` in `tests/test_browser.py`); der Smoke-Test gibt jeder Prüfung `QUICK`
ausdrücklich mit. Die Schleife, die auf das Neuladen der Übersicht wartet (§45.3), wartet ebenso
lange statt 5 s. Ein bestandener Test wartet darauf nie; die Suite ist nicht langsamer.

**Belegt:** Den Auftrag im Stack künstlich um 12 s verzögert, scheitert der Dialog-Test mit den
alten Grenzen („Locator.click: Timeout 10000ms exceeded“) und besteht mit den neuen. Unter einer
Last um 45 danach: die Browser-Tests in Chromium, Firefox und WebKit samt Smoke-Test (36) und die
ganze Suite (1035) grün.

Ob es im Hook hält, zeigen erst die nächsten Pushes unter echter Last (`TODO.md`).

## §53 Erst train, dann predict, so wie es läuft (2026-11-27)

Konrad: „Dein Code läuft: erst train, dann predict …“ sei unpraktisch; besser stehe erst „Dein
Code läuft: erst train“, und erst wenn train durch ist, komme „, dann predict …“ dazu.

Bisher meldete der Worker nur einmal, dass das Modell beginnt, und die Seite schrieb den ganzen
Satz. Jetzt:

- **`web/harness.py`** nimmt einen Rückruf `phase` (optional) und sagt ihm „train“ unmittelbar vor
  `train()` und „predict“ unmittelbar vor `predict()`. Die Schnittstelle des Modells bleibt, wie sie
  ist (Nr. 32); `run_script()` für zu Hause braucht den Rückruf nicht.
- **`web/runner.js`** reicht ihn als JavaScript-Funktion hinein (`phase`) und meldet jede Phase als
  Nachricht `phase`. Unter Node schreibt die Kommandozeile sie als eigene Zeile `runner: phase …` auf
  den Fehlerkanal, nie zwischen die Ausgabe des Modells.
- **`web/develop.js`** zeigt ab dem Start des Modells „Dein Code läuft: erst train …“
  (`run.training`, neu in `RUN_STATES`) und ab `predict()` den bisherigen Satz „Dein Code läuft:
  erst train, dann predict …“ (`run.running`), in beiden Sprachen.

Gehalten von `tests/test_run.py` (unter Node: die Phasen in dieser Reihenfolge, zwischen dem, was
das Modell druckt; bei einem Fehler in `train()` nur die erste) und `tests/test_browser.py` (ein
Modell, das in `train()` und `predict()` je drei Sekunden schläft: die Seite zeigt erst den einen,
dann den anderen Satz), in Chromium, Firefox und WebKit grün.

**Im Netz seit dem 2026-11-27, 18:16** (`9d331f2`, auf Konrads „Ja, alles“): zuerst
`site/deploy-app.sh` um 18:15 (`tools/sitelib.py`: der neue Satz steht als `data-training` auf der
Seite, die der Auswerter rendert), dann `site/deploy.sh` um 18:16 (`develop.js`, `runner.js`,
`harness.py`). In dieser Reihenfolge, weil ein neues Skript auf einer alten Seite während `train()`
keinen Satz gefunden hätte. An der echten Seite mitgelesen, ein Modell mit je drei Sekunden in
`train()` und `predict()`: 0,0 s „wird geladen“, 4,2 s „erst train …“, 19,0 s „erst train, dann
predict …“, 22,0 s „Fertig nach 17,7 s“. Der Smoke-Test ohne Problem.

**Nachgeschärft** (Konrad: „Ja, nachschärfen“): „erst train“ erschien, sobald Pyodide selbst
geladen war (Nachricht `state`), also vor dem Laden von torch und dem Import des Modells; bis
`train()` wirklich begann, vergingen im Netz rund zwölf Sekunden, und mit derselben Nachricht
begann die Uhr „Läuft seit“. Jetzt beachtet `web/develop.js` `state` nicht mehr (der Läufer
schickt es weiter): Bis zur Phase `train` steht „Pyodide und torch werden geladen …“, mit ihr
kommen Satz und Uhr. Wer davor abbricht, liest „Abgebrochen, bevor dein Code lief“, auch wenn der
Import des Modells schon lief; Code auf oberster Ebene eines Moduls ist selten mehr als Importe.
Der Browser-Test bekam ein Modell, das beim Import eine Zeile druckt und vier Sekunden schläft:
Solange es importiert wird, steht „wird geladen“ da und keine Uhr. Gegen das Skript von 18:16
scheitert der Test, gegen das neue besteht er, in Chromium, Firefox und WebKit.

**Im Netz seit dem 2026-11-28, 01:30** (`e39300f`): `site/deploy.sh`, nur `assets/develop.js`.
An der echten Seite mitgelesen, dasselbe Modell wie im Test: bis 18,4 s „wird geladen“ ohne Uhr,
auch nach der Zeile des Imports bei 14,5 s; dann „erst train …“ mit Uhr, bei 21,4 s „dann
predict …“, bei 24,5 s „Fertig nach 20,8 s“. Der Smoke-Test ohne Problem.
