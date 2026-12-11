# Lösung zur Übung 9.1

Gemessen mit `qwen3:8b` über Ollama, bge-m3 und dem Reranker aus 4.4, Rolle `alle`. `suche` misst nur Teil A:
Auf welchem Platz steht unter den zehn neu geordneten Stücken das erste richtige? Dafür braucht es kein Modell, und
das Ergebnis ist bei jedem Lauf gleich. Deine Zahlen können leicht abweichen, wenn du andere Modelle oder Versionen
hast.

| Fassung | Treffer@1 | Treffer@3 | MRR | fehlt |
|---|---|---|---|---|
| Ausgangspunkt (so wie im Video) | 0,893 | 0,929 | 0,920 | 1 |
| 1: ohne `similarity_top_k` in der Fusion | 0,905 | 0,940 | 0,923 | 5 |
| 2: `mode="simple"` | 0,893 | 0,929 | 0,921 | 1 |
| 3: ohne die vier Zeilen in `knoten` | 0,917 | 0,952 | 0,937 | 0 |
| 4: `num_queries=4` (zum Vergleich) | 0,905 | 0,929 | 0,926 | 1 |

84 Fragen: Eine Frage macht 0,012 aus. Überraschend? Mir ging es so. Keiner der Werte macht die Mittelwerte
deutlich schlechter. Was sich ändert, zeigt erst der Blick auf die einzelnen Fragen.

## 1. top-k der Fusion
Ohne `similarity_top_k` gilt der Default 2: Die Fusion gibt nur zwei Stücke weiter. Der Reranker ordnet diese zwei,
und in den Prompt kommen nie drei Stücke, sondern höchstens zwei. Treffer@3 heißt in dieser Zeile also eigentlich
Treffer@2.

Die Mittelwerte steigen sogar ein wenig. Die einzelnen Fragen zeigen, warum, und was es kostet:
- **Vier Fragen verlieren** das richtige Stück ganz. Zwei davon standen vorher auf Platz 1: e058 (zwei Wochen
  Urlaub ankündigen) und e070 (Umzug). Die Fusion hatte das richtige Stück dort nur auf Platz 3 oder später; mit
  zehn Kandidaten hat der Reranker es nach vorn geholt, mit zwei bekommt er es nie zu sehen. Dazu e069 (Platz 3)
  und e064 (Software auf dem Firmenlaptop, Platz 5).
- **Fünf Fragen gewinnen**, vor allem die drei zu Bus und Bahn (e087 bis e089, vorher Platz 4, 8 und 8). Dort
  hat die Fusion das richtige Stück vorn, aber unter zehn Kandidaten setzt der Reranker andere davor. Bekommt er nur
  zwei, kann er das nicht mehr.

Das heißt auch: Der Reranker ist nicht unfehlbar. Bei Fragen mit ganz anderen Wörtern als im Handbuch („Jobticket“,
„Monatskarte“; im Handbuch steht es im Abschnitt „Parken und Fahrrad“ unter Deutschlandticket) liegt er hier öfter
daneben als die Fusion.

Das merkst du an keiner Fehlermeldung. Bei den vier Fragen kommt nur noch „Das steht nicht im Handbuch.“, und bei
Fragen, die zwei Abschnitte brauchen, fehlt im Prompt das dritte Stück.

## 2. Mischen ohne Skalieren
Die Scores der beiden Listen liegen in ganz verschiedenen Bereichen. Für „Wie viele Urlaubstage habe ich?“, die
ersten fünf von 42 erlaubten Stücken:
- dichte Suche: 0,67 0,63 0,61 0,61 0,58 (Kosinus-Ähnlichkeit; alle 42 zwischen 0,29 und 0,67)
- BM25: 1,33 1,10 0 0 0 (keine feste Obergrenze; 40 von 42 Stücken haben 0)

`simple` nimmt je Stück den höchsten Score aus beiden Listen, ohne Skalieren und ohne Gewichte. Die zwei Stücke mit
einem Wort der Frage stehen darum ganz vorn, denn 1,33 und 1,10 sind größer als jede Kosinus-Ähnlichkeit. Alle
anderen ordnet die dichte Suche, denn ihr Score ist größer als die 0 von BM25. Die Gewichte 0,8 zu 0,2 spielen keine
Rolle mehr.

Und trotzdem ändert sich fast nichts: Die zehn Kandidaten sind fast dieselben wie mit `relative_score`, und der
Reranker ordnet sie danach selbst. Er sieht, welche zehn Stücke kommen, nicht, in welcher Reihenfolge. Hinter
einem Reranker zählt bei der Fusion vor allem, welche Stücke unter die ersten zehn kommen. Ohne Reranker wäre das
anders, dann bestimmt die Fusion direkt, welche drei Stücke im Prompt stehen.

## 3. Metadaten im Text
Ohne die vier Zeilen stellt LlamaIndex alle Metadaten mit Namen vor den Text, getrennt durch eine Leerzeile:

```text
herkunft: Arbeitszeit und Arbeitsort › Gleitzeit
quelle: arbeit.md
zugriff: alle

Die Kernzeit liegt zwischen 10 und 15 Uhr. Davor und danach teilst du deinen Arbeitstag frei ein. …
```

Mit den vier Zeilen steht dort genau unser Einbettungstext aus 4.1, die Herkunftszeile und darunter der Text. Ohne
sie stehen in jedem Stück zusätzlich die Wörter `herkunft`, `quelle` und `zugriff`, die Rolle und der Dateiname. Das
verändert die Vektoren, die Wörter für BM25, den Text für den Reranker und den Prompt.

Und die Suche wird davon besser, nicht schlechter: Fünf Fragen stehen weiter vorn, e091 („Muss ich stempeln?“)
ist jetzt unter den ersten zehn (Platz 5), und nur eine steht einen Platz weiter hinten. Im Bootstrap wie in 4.5 liegt der Unterschied im MRR
zwischen +0,002 und +0,037, also knapp über null. Die Fragen, die gewinnen, benutzen Wörter, die im Handbuch nicht
vorkommen: Jobticket, Monatskarte und Meetingraum (`buero.md`), stempeln (`arbeit.md`), Taxi (`reisen.md`). Naheliegend ist, dass der
Dateiname dem Stück einen Hinweis auf sein Thema gibt. Ob es wirklich am Dateinamen liegt, zeigt diese Messung
nicht. Dafür müsstest du nur `quelle` im Text lassen und noch einmal messen.

Heißt das: Die vier Zeilen weglassen? Für den Vergleich in dieser Lektion nicht, denn da soll LlamaIndex genau
unseren Text einbetten. Für dein Projekt ist es ein Hinweis, dass ein Stück mit etwas mehr Umfeld besser gefunden
werden kann. Aber dann mit Absicht: mit dem Dateinamen, nicht mit `zugriff: alle` in jedem Stück, und gemessen.

Wichtig: Nach dem Zurückstellen noch einmal `uv run python mit_llamaindex.py indexieren`. Sonst sucht die dichte
Suche weiter in den Vektoren der veränderten Texte. Die Wache `pruefe_sammlung` merkt das nicht, denn sie zählt nur
die Stücke.

## 4. Zusatzaufrufe
Mit `num_queries=4` zeigt der Mitschnitt zwei Anfragen statt einer:

```text
  POST /v1/chat/completions  temperature 0.0  reasoning_effort none  63 Prompt-Tokens  1.1 s
  POST /v1/chat/completions  temperature 0.0  reasoning_effort none  354 Prompt-Tokens  1.4 s
```

Die erste ist neu. LlamaIndex bittet das Modell auf Englisch, zu deiner Frage drei weitere Suchanfragen zu schreiben,
eine je Zeile:

```text
You are a helpful assistant that generates multiple search queries based on a single input query. Generate 3 search queries, one on each line, related to the following input query:
Query: Wie viele Urlaubstage habe ich?
Queries:
```

Die Antwort wird an den Zeilenumbrüchen geteilt, und dann sucht die Fusion mit allen vier Fragen, also in beiden
Listen je viermal. Die drei Fassungen stehen nicht im Mitschnitt, sondern in der Antwort des Modells. Ich habe sie
mir zusätzlich ausgeben lassen; vom Modell geschrieben:

```text
Wie berechnet sich die Anzahl der Urlaubstage in Deutschland?
Wie viele Urlaubstage hat man in der Regel pro Jahr?
Wie viele Urlaubstage sind gesetzlich vorgeschrieben?
```

Die Anweisung ist englisch, die Fassungen sind trotzdem deutsch: Das Modell schreibt in der Sprache der Frage. Gut
für BM25, denn englische Wörter fände es im deutschen Handbuch kaum. Aber das Modell kennt unser Handbuch nicht und
ergänzt, was in der Frage nicht stand: „in Deutschland“, „in der Regel“, „gesetzlich“. Die Fassungen fragen also
nach allgemeinem Wissen, nicht nach unserem Handbuch.

Das kostet je Frage einen Aufruf mehr, im Mitschnitt zwischen 0,8 und 2,0 Sekunden. Messung A dauert mit
`num_queries=4` 148 Sekunden statt rund 20. Bei der Suche bringt es unterm Strich eine Frage mehr auf Platz 1
(Zeile 4 der Tabelle).

## Zu den Fragen zum Nachdenken
- Am meisten kostet Aufgabe 1: Vier Fragen verlieren ihr richtiges Stück, und im Prompt stehen höchstens zwei. In den
  Mittelwerten sieht man das nicht, weil fünf andere Fragen gewinnen. Vorher zu raten ist schwer: Ich hätte auf
  Aufgabe 3 getippt, und genau die macht die Suche hier etwas besser. Keiner der Werte meldet sich mit einem Fehler,
  und die Mittelwerte allein hätten auch Aufgabe 1 harmlos aussehen lassen. Darum: einzelne Fragen ansehen.
- Multi-Query lohnt sich, wenn Fragen kurz oder unklar sind, oder wenn das Handbuch andere Wörter benutzt als die
  Fragenden. Dann findet eine zweite Formulierung, was die erste verfehlt. Dafür wartet jede Frage auf einen Aufruf
  mehr. Für unsere Fragen hat es sich nicht gelohnt. Wenn du es versuchst, dann mit einem eigenen Prompt auf
  Deutsch, der sagt, worum es im Handbuch geht.
- An der Antwort merkst du am ehesten Aufgabe 1 (öfter „Das steht nicht im Handbuch.“) und Aufgabe 4 (die
  Wartezeit). Aufgabe 2 und 3 verschieben vor allem Plätze; das sieht man erst in der Messung.
