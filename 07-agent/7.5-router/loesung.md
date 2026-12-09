# Lösung 7.5

Gemessen am 09.12.2026 mit qwen3:8b lokal über Ollama, Qdrant lokal, Denkphase aus, Temperatur 0. Je ein Lauf `zwei`
und `umgedreht`, wie in der Aufgabe. Verglichen habe ich mit den drei Läufen `mehrstufig` und `router` aus der
Lektion; deren drei Läufe kamen jeweils Frage für Frage gleich heraus. Während der Läufe rechnete sonst nichts, bis auf
einen kurzen Aufruf von `vergleich`, der nur Dateien liest.

## 1. Die Variante `zwei` in `messen.py`

Oben bei den Varianten:

```python
VARIANTEN = ("einmal", "mehrstufig", "router", "ohne_index", "zwei", "umgedreht")
GRAPH = ["assistent.py", "crag.py", "graph.py", "mehrstufig.py", "messen.py"]
CODE = {"einmal": GRAPH, "mehrstufig": GRAPH, "router": GRAPH,  # was je Variante läuft
        "zwei": GRAPH, "umgedreht": GRAPH,  # Übung: Grenze 2, Reihenfolge umgedreht
        "ohne_index": ["assistent.py", "dokument.py", "indexieren.py", "ohne_index.py",
                       "messen.py"]}
```

`umgedreht` aus dem Zusatz steht gleich mit drin. In `beantworter`:

```python
    import mehrstufig
    from assistent import Assistent
    from mehrstufig import baue_graph, beantworte

    if variante == "zwei":
        mehrstufig.MAX_SCHRITTE = 2  # Übung: höchstens zwei Schritte
    graph = baue_graph(Assistent(), router=variante in ("router", "umgedreht"))
    weg = {"einmal": "einfach", "mehrstufig": "mehrstufig", "zwei": "mehrstufig",
           "router": "", "umgedreht": ""}[variante]
```

Was darin steckt:
- `nach_schritt` liest `MAX_SCHRITTE` erst, wenn der Graph läuft, und zwar aus dem Modul `mehrstufig`. Darum
  `import mehrstufig` und `mehrstufig.MAX_SCHRITTE = 2`. Ein `from mehrstufig import MAX_SCHRITTE` legt nur einen
  eigenen Namen an; setzt du den auf 2, merkt das Modul nichts davon.
- Bei `zwei` gibt `weg` den Weg `mehrstufig` vor, ohne Router, genau wie bei `mehrstufig`. So unterscheiden sich die
  beiden Varianten nur in der Grenze.
- `mehrstufig.py` bleibt unverändert. Die Läufe `mehrstufig` aus der Lektion bleiben damit vergleichbar.
- `messen.py` gehört zum Fingerabdruck. Das ist hier kein Problem: `vergleich` prüft den Code nur innerhalb einer
  Variante, und von `zwei` gibt es nur Läufe mit dem neuen Stand.
- `VARIANTEN` steht auch in `choices` von `argparse`. Ohne den Eintrag lehnt `messen.py` den Befehl `lauf zwei` ab,
  bevor etwas gemessen wird.

## 2. Die Messung: `mehrstufig` gegen `zwei`

`uv run python messen.py vergleich mehrstufig zwei` gibt aus (gekürzt: die Blöcke „bisher (aus 7.4)“ und
„kette (neu)“ fehlen, sie zeigen nichts Neues):

```text
mehrstufig: 3 Läufe, zwei: 1 Läufe

Gruppe                  Anzahl  Suche          Beide          Antwort        Sekunden       Aufrufe
direkt                      23  23/23 → 23/23  – → –          22/23 → 22/23  11.6 → 9.1     6.1 → 4.6
umformuliert                18  18/18 → 18/18  – → –          16/18 → 15/18  15.8 → 10.7    7.8 → 5.2
kennung                      5  5/5 → 5/5      – → –          3/5 → 3/5      14.4 → 10.3    7.4 → 5.0
mehrere                     10  10/10 → 10/10  10/10 → 10/10  7/10 → 7/10    15.9 → 11.5    7.3 → 5.1
fehlt                        5  – → –          – → –          5/5 → 5/5      14.2 → 13.2    10.8 → 10.0
alltag                      18  18/18 → 18/18  – → –          13/18 → 13/18  15.2 → 11.0    8.1 → 5.9
ähnlich                     12  – → –          – → –          4/12 → 4/12    15.5 → 11.5    9.6 → 7.0
andere Wörter               15  13/15 → 13/15  – → –          10/15 → 10/15  16.3 → 11.2    8.7 → 6.3
kette                       15  15/15 → 15/15  14/15 → 14/15  13/15 → 11/15  13.5 → 9.7     7.2 → 5.1
ohne Handbuch               16  – → –          – → –          15/16 → 15/16  14.8 → 13.5    10.8 → 9.9
kette (Probe)               10  10/10 → 10/10  9/10 → 9/10    8/10 → 6/10    13.7 → 9.4     7.4 → 5.0
kette (neu)                  5  5/5 → 5/5      5/5 → 5/5      5/5 → 5/5      13.3 → 10.3    6.8 → 5.2
mehrere (neu)                2  2/2 → 2/2      2/2 → 2/2      2/2 → 2/2      18.6 → 12.3    8.0 → 5.0
mehrere (Probe)              3  3/3 → 3/3      3/3 → 3/3      2/3 → 2/3      16.7 → 11.3    8.3 → 5.0
ohne Handbuch (Probe)       10  – → –          – → –          9/10 → 9/10    15.0 → 13.5    10.7 → 9.7
ohne Handbuch (neu)          6  – → –          – → –          6/6 → 6/6      14.6 → 13.6    11.0 → 10.2
bekannte Fehltreffer         6  4/6 → 4/6      – → –          2/6 → 2/6      16.2 → 12.2    9.7 → 7.5

Kosten mehrstufig:
sekunden       Mittel   14.6, höchstens 26.0
aufrufe        Mittel    8.2, höchstens 12
schritte       Mittel    2.4, höchstens 3
teilantworten  Mittel    1.6, höchstens 3
laenge         Mittel  161.1, höchstens 538
echo           24 Folgefragen waren der Prompt
ungültig       0 Modellantworten ohne gültiges JSON
fehler         0 Fragen mit Fehler (zählen als nicht bestanden)

Kosten zwei:
sekunden       Mittel   10.9, höchstens 15.71
aufrufe        Mittel    6.2, höchstens 11
schritte       Mittel    1.9, höchstens 2
teilantworten  Mittel    1.2, höchstens 2
laenge         Mittel  125.5, höchstens 332
echo           7 Folgefragen waren der Prompt
ungültig       0 Modellantworten ohne gültiges JSON
fehler         0 Fragen mit Fehler (zählen als nicht bestanden)

== alle (137 Fragen)
suche: besser 0  schlechter 0  wackelt 0  gleich 104
  nach Mehrheit 0.98 -> 0.98: 95 % zwischen +0.00 und +0.00, kein Unterschied

beide: besser 0  schlechter 0  wackelt 0  gleich 25
  nach Mehrheit 0.96 -> 0.96: 95 % zwischen +0.00 und +0.00, kein Unterschied

antwort: besser 0  schlechter 3  wackelt 0  gleich 134
  schlechter: Werden Stunden, die ich zu viel arbeite, bezahlt?
  schlechter: Wie weit im Voraus kann ich in Leipzig einen Parkplatz buchen?
  schlechter: Mein Diensthandy ist weg. Wie komme ich wieder ins Personalportal?
  nach Mehrheit 0.79 -> 0.77: 95 % zwischen -0.05 und +0.00, kann Zufall sein

== kette (15 Fragen)
suche: besser 0  schlechter 0  wackelt 0  gleich 15
  nach Mehrheit 1.00 -> 1.00: 95 % zwischen +0.00 und +0.00, kein Unterschied

beide: besser 0  schlechter 0  wackelt 0  gleich 15
  nach Mehrheit 0.93 -> 0.93: 95 % zwischen +0.00 und +0.00, kein Unterschied

antwort: besser 0  schlechter 2  wackelt 0  gleich 13
  schlechter: Wie weit im Voraus kann ich in Leipzig einen Parkplatz buchen?
  schlechter: Mein Diensthandy ist weg. Wie komme ich wieder ins Personalportal?
  nach Mehrheit 0.87 -> 0.73: 95 % zwischen -0.33 und +0.00, kann Zufall sein
```

**Die Ketten:** 11 statt 13 von 15. Bei den Ketten aus meiner Probe 6 statt 8, bei den neuen 5 von 5 wie vorher. Mit
`einmal` waren es 9. Zwei Schritte holen also zwei der vier Ketten, die die Schleife gewinnt, der dritte Schritt die
anderen zwei. `beide` bleibt bei 14 von 15: Die Stellen liegen auch mit zwei Schritten beim Modell.

**Was verloren geht:** drei Fragen, zwei Ketten und eine umformulierte. Bei allen dreien brachte die erste Folgefrage
nicht, was fehlte. Erst die zweite traf, und die gibt es mit der Grenze 2 nicht mehr:

| Frage | erste Folgefrage | zweite Folgefrage | was der dritte Schritt brachte |
|---|---|---|---|
| Werden Stunden, die ich zu viel arbeite, bezahlt? | „Welche Arbeitszeitregelungen sind im Handbuch festgelegt?“ | „Welche Regelungen sind im Handbuch zur Bezahlung von Überstunden festgelegt?“ | „Überstunden werden nicht ausgezahlt, sondern mit Freizeit ausgeglichen. [1]“ |
| Wie weit im Voraus kann ich in Leipzig einen Parkplatz buchen? | „Wie lange vor der Abfahrt kann ein Parkplatz in Leipzig gebucht werden?“ | „Wie lange ist die Vorabbuchungsdauer für Parkplätze in Leipzig?“ | „Die Vorabbuchungsdauer für Parkplätze in Leipzig beträgt zwei Wochen. [1]“ |
| Mein Diensthandy ist weg. Wie komme ich wieder ins Personalportal? | „Wie kann ich sicherstellen, dass mein Personalportal-Zugang nicht durch den Verlust des Handys kompromittiert wird?“ | „Wie wird der Zugang zum Personalportal nach der Sperrung wiederhergestellt?“ | „Die IT setzt den zweiten Faktor nach einem Rückruf zurück. [1]“ |

Beim Parkplatz zielt schon die erste Folgefrage richtig, aber die Antwort darauf wiederholt nur, dass man in der App
„Platzwahl“ bucht. Die zweite fragt dasselbe mit anderen Worten, und erst dann steht die Frist da.

**Was gleich bleibt:** Besser wird keine Frage. Auch bei `ähnlich` bleibt es bei 4 von 12. Der Schaden durchs
Nachfassen kommt also schon mit zwei Schritten.

**Die Kosten:** Eine Frage dauert im Mittel 10,9 statt 14,6 Sekunden, höchstens 15,7 statt 26,0. Sie braucht 6,2
statt 8,2 Modellaufrufe. Die Antworten werden kürzer, 125,5 statt 161,1 Zeichen im Mittel. Das Echo kommt 7-mal im
einen Lauf, mit drei Schritten waren es 8-mal je Lauf.

**Der Bootstrap** sagt bei allen Fragen und bei den Ketten „kann Zufall sein“. Drei schlechtere Fragen und ein einziger
Lauf `zwei` reichen nicht für mehr. Zufällig verloren sind die drei trotzdem nicht: Bei allen dreien siehst du in den
Läufen, welcher Schritt fehlt.

**Lohnt sich der dritte Schritt?** Er kostet auf dem Weg `mehrstufig` fast vier Sekunden je Frage und rettet bei uns
drei Fragen. Dabei ist er nicht der dritte Sprung einer langen Kette: Jede unserer Ketten braucht genau zwei Stellen.
Er ist eine zweite Chance, wenn die erste Folgefrage danebengeht. Mit dem Router läuft ohnehin nur ein kleiner Teil
der Fragen durch die Schleife, 12 von 137. Darum bleibt es im Kurs bei der Grenze 3.

## 3. Zusatz: die Reihenfolge der Wege

In `mehrstufig.py`, Klasse `Einordnung`:

```python
    weg: Literal["keine", "mehrstufig", "einfach"]
```

Der Prompt `EINORDNEN` bleibt, wie er ist. Damit `vergleich` auch für `umgedreht` die Tabelle „Art × Weg“ und die
Handbuchfragen bei `keine` zeigt, braucht es noch eine Zeile in `vergleich`:

```python
    if b in ("router", "umgedreht"):
```

`uv run python messen.py vergleich router umgedreht` gibt aus (gekürzt auf die Tabelle der Wege und den Block für
alle Fragen). Die Überschrift heißt weiter „Router“, die Tabelle zählt aber die Wege der zweiten Variante, hier
`umgedreht`:

```text
Router, Art × Weg:
Art                    keine     einfach  mehrstufig
direkt                     0          22           1
umformuliert               1          17           0
kennung                    0           5           0
mehrere                    0           2           8
fehlt                      0           5           0
alltag                     0          18           0
ähnlich                    0          12           0
andere Wörter              0          15           0
kette                      0          13           2
ohne Handbuch             12           3           1

Fragen mit Handbuchbezug bei „keine“: 1 nach Mehrheit, 1 in irgendeinem Lauf
  Mehrheit: Meine Tochter hat Fieber und kann nicht in die Kita. Was muss ich tun?

== alle (137 Fragen)
suche: besser 0  schlechter 0  wackelt 0  gleich 104
  nach Mehrheit 0.97 -> 0.97: 95 % zwischen +0.00 und +0.00, kein Unterschied

beide: besser 0  schlechter 0  wackelt 0  gleich 25
  nach Mehrheit 0.96 -> 0.96: 95 % zwischen +0.00 und +0.00, kein Unterschied

antwort: besser 0  schlechter 0  wackelt 0  gleich 137
  nach Mehrheit 0.75 -> 0.75: 95 % zwischen +0.00 und +0.00, kein Unterschied
```

Die Reihenfolge allein ändert bei uns nichts. Eine Handbuchfrage landet bei `keine`, die Kita, wie mit `router`. Und
nicht nur das: Alle 137 Fragen nehmen denselben Weg wie im ersten Lauf `router`, mit denselben Folgefragen und Wort für
Wort derselben Antwort. Auch die Zeit bleibt gleich, 5,8 statt 5,7 Sekunden je Frage.

Ob der Lauf wirklich mit der umgedrehten Reihenfolge rechnete, zeigt der Fingerabdruck: Er passt nur zu der Fassung
von `mehrstufig.py` mit `Literal["keine", "mehrstufig", "einfach"]`.

Warum ändert sich nichts? Welchen Weg das Modell wählt, steuert vor allem der Prompt `EINORDNEN`, der die drei Wege
beschreibt. Das Schema legt nur fest, welche Werte gültig sind. Bei einem anderen Modell oder ohne Temperatur 0 kann
das anders aussehen. Dann misst du es genauso.

Danach die Reihenfolge wieder zurück: `Literal["einfach", "mehrstufig", "keine"]`.

## 4. Woher kommen die Wiederholungen?

Zwei Stellen in `mehrstufig.py`:
- In `schritt` ruft jeder Schritt `entscheide` mit der Folgefrage und **allen Stücken bisher** auf. Die Stücke aus
  Schritt 1 liegen also wieder beim Modell, und es beantwortet die Folgefrage oft mit denselben Fakten, in anderen
  Worten.
- `beantworte` hängt die Teilantworten mit `" ".join` aneinander. Davor filtert `schritt` nur Teilantworten heraus,
  die Wort für Wort gleich sind (`text not in antworten`).

Grob nachgezählt in den drei Läufen `mehrstufig`: 68 von 137 Fragen haben zwei oder drei Teilantworten. Bei 19 davon
steht ein Satz fast doppelt da, also mit mindestens der Hälfte gleicher Wörter. In jedem Lauf sind es dieselben.
Beispiel: „Du musst mindestens 30 Minuten Pause machen, wenn du mehr als sechs Stunden arbeitest.“ und danach „Bei
mehr als sechs Stunden Arbeit sind mindestens 30 Minuten Pause vorgeschrieben.“

Wo man es verhindern könnte, und was es kostet:
1. **Am Ende zusammenfassen.** Ein Aufruf mehr, der die Teilantworten zu einer Antwort ohne Wiederholungen
   zusammenfasst und die Quellennummern behält. Das kostet auf dem Weg `mehrstufig` je Frage einen Modellaufruf, also
   einige Sekunden. Dabei kann das Modell Quellennummern verlieren oder etwas weglassen. Ob es sich lohnt, zeigt nur
   eine Messung.
2. **Nicht:** am Ende `entscheide` noch einmal mit der ursprünglichen Frage und allen Stücken. Das ist genau, was
   `einmal` tut. Bei 14 von 15 Ketten lagen schon mit `einmal` alle Stellen beim Modell, und trotzdem fehlte oft der
   zweite Teil. Der Gewinn der Schleife kam vom ausdrücklichen Nachfragen. Ein solcher Schlussaufruf würde ihn
   wahrscheinlich wieder verschenken.
3. **Im Schritt nur die neuen Stücke zeigen.** Dann wiederholt das Modell weniger. Aber die Nummern `[1]`, `[2]`
   passen nicht mehr zu `stuecke`, und bei einer Kette fehlt dem zweiten Schritt der Zusammenhang aus dem ersten.
4. **Ohne Modell im Code gleiche Sätze entfernen.** Kostet nichts, findet aber nur Sätze, die Wort für Wort gleich
   sind. „Du darfst bis zu 20 Arbeitstage im Jahr arbeiten.“ und „Sie dürfen bis zu 20 Arbeitstage im Jahr arbeiten“
   bleiben beide stehen.
