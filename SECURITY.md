# Sicherheitshinweise melden

## Unterstützte Versionen

Es gibt genau einen unterstützten Stand: den, der auf
[compete.konradvoelkel.com](https://compete.konradvoelkel.com/) läuft, und damit den aktuellen
`main`-Branch. Ältere Stände werden nicht zurückgepflegt.

## Melden

Bitte **keine** öffentlichen Issues und keine Abgabe dafür benutzen. Stattdessen eine E-Mail an die
Kontaktadresse im [Impressum](https://compete.konradvoelkel.com/impressum/); dorthin zeigt auch
[`/.well-known/security.txt`](https://compete.konradvoelkel.com/.well-known/security.txt). Eine
Antwort folgt in der Regel innerhalb weniger Tage.

Was dazuzählt, gemessen an dem, was die Seite und ihre
[Datenschutzerklärung](https://compete.konradvoelkel.com/datenschutz/) versprechen:

- alles, womit jemand die **verborgenen Labels** der Testbilder oder die Seeds erfährt, aus denen
  sie gezogen sind (auch die früherer Durchläufe), auch stückweise und auch über die Bestenliste
  hinaus, die nur die Zahlen der gezeigten Hälfte nennt;
- alles, womit jemand die **Abgaben eines anderen Teams** sieht, ändert oder löscht, unter einem
  fremden Teamnamen mehr als dessen Kontingent einreicht, oder die Moderationsseite ohne ihre
  Anmeldung erreicht, auch nur, um einen neuen Durchlauf auszulösen;
- alles, womit der Dienst die **IP-Adresse** einer Abgabe zu sehen bekommt oder speichert, oder etwas
  von einer Abgabe im Journal des Servers landet: Die Datenschutzerklärung sagt, das geschehe nicht;
- **Skript in einer Seite, das nicht von hier stammt** (XSS, etwa über einen Teamnamen, eine Datei
  oder den Code einer Abgabe auf der Moderationsseite), und Wege an der Content Security Policy
  vorbei;
- Code auf der Seite „Entwickeln“, der **aus seinem Worker herauskommt**: ins Netz außer zur eigenen
  Adresse, in die Seite selbst oder an Daten eines anderen Tabs;
- Dateien, die nicht zur Seite gehören und trotzdem ausgeliefert werden.

Was nicht dazuzählt:

- **Was dein eigener Code in deinem eigenen Browser tut.** „Entwickeln“ führt fremden Code mit
  Absicht aus, im Browser dessen, der ihn schreibt; eine Datei von dort beweist nichts, und der
  Dienst prüft sie wie jede andere.
- **Ein Label über den Rang erraten**: Mit zwei Teamnamen lässt sich am Platz ablesen, ob eine
  geänderte Vorhersage besser war. Das ist bekannt und eine offene Entscheidung, keine Lücke
  (`DEVELOPMENT_PLAN.md` §30.3).
- Fehler in Pyodide, CPython, numpy oder im WebAssembly-Bau von PyTorch selbst: die bitte dort
  melden, wo sie herkommen. Bei uns gehört dazu nur, wie wir sie einbinden.
- Last allein (viele Anfragen); dafür gibt es Kontingente und Grenzen am Server.

Server, Zertifikat und Kopfzeilen (CSP, `X-Robots-Tag`, die Anmeldung der Moderationsseite)
verwaltet ein eigenes Repo; Meldungen dazu gehen trotzdem an dieselbe Adresse.
