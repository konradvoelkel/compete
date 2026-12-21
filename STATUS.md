# Status

Stand 2026-12-21. Die Seite ist seit dem 2026-11-26 öffentlich unter
[compete.konradvoelkel.com](https://compete.konradvoelkel.com/) (§48): Abgabe über das Formular,
Auswertung auf dem Server, Moderationsseite, „Entwickeln“ im Browser. Öffentliche Wettbewerbe
waren zuletzt `geomforms1`, `geomforms0` und `area51`. Fassung 0.1.0, noch ohne Tag. Das Repo ist
seit dem 2026-12-21 öffentlich, das Depot der Abgaben bleibt privat.

| Frage | Datei |
|---|---|
| Was ist offen, was wartet auf Konrad, was ist nicht geprüft? | `TODO.md` |
| Was hat sich wann geändert? | `CHANGELOG.md` |
| Warum ist es so gebaut? | `DEVELOPMENT_PLAN.md` (nur lokal, veraltet) |
| Wie ist es aufgebaut, was beißt? | `CLAUDE.md` |
| Wie benutzt man es? | `README.md` |

Geprüft wird bei jedem Push (CI und `.githooks/pre-push`); gegen die laufende Seite prüft
`tools/smoke.py`, das jemand von Hand startet.

## Abweichung von Playbook §5.1

§5.1 verlangt `CLAUDE.md`, `STATUS.md` und `DEVELOPMENT_PLAN.md` §1 **vor dem Code**. Hier kam diese
Datei nach den ersten beiden Commits: Der Projektstart übernahm einen fertigen Stand aus einer
Cloud-Sitzung, `CLAUDE.md` und `DEVELOPMENT_PLAN.md` §1 entstanden dabei, `STATUS.md` nicht. Die
Reihenfolge ist also einmal verletzt.
