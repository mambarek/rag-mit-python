# Lösung 7.4

Gemessen am 08. und 09.12.2026 mit qwen3:8b lokal über Ollama, Qdrant lokal, Denkphase aus, Temperatur 0. Während der
Läufe rechnete nichts anderes. Die zwei Läufe `schmal` kamen Frage für Frage gleich heraus: dieselben Antworten,
Wege und Quellen. Verglichen habe ich mit einem Lauf `hand` mit denselben Dateien `assistent.py` und `crag.py`.

## 1. Der Graph ohne `breiter`

Kopiere `graph.py` nach `graph_schmal.py`. In `nach_pruefen` geht es dann zu `umformulieren` statt zu `breiter`:

```python
def nach_pruefen(z):
    """Passt einer, sind wir fertig. Sonst gleich umformulieren, ohne breiter.
    Nach der zweiten Suche Rückfall."""
    if z["stuecke"]:
        return END
    return "umformulieren" if z["suchlaeufe"] < MAX_SUCHLAEUFE else "rueckfall"
```

Die Wegfunktion `nach_breiter` fällt ganz weg, in `baue_graph` auch die Funktion `breiter`. Am Ende von `baue_graph`
bleiben vier Knoten und zwei bedingte Kanten:

```python
    g = StateGraph(Zustand)
    g.add_node("suchen", suchen)
    g.add_node("pruefen", pruefen)
    g.add_node("umformulieren", umformulieren)
    g.add_node("rueckfall", rueckfall)
    g.add_edge(START, "suchen")
    g.add_edge("suchen", "pruefen")
    g.add_conditional_edges("pruefen", nach_pruefen, ["umformulieren", "rueckfall", END])
    g.add_conditional_edges("umformulieren", nach_umformulieren, ["suchen", "rueckfall"])
    g.add_edge("rueckfall", END)
    return g.compile()
```

Dazu passen die Docstrings: oben „Übung 7.4: der Graph aus graph.py ohne den Knoten breiter.“, bei `baue_graph`
„Vier Knoten, zwei Wegfunktionen.“ `uv run python graph_schmal.py --mermaid` zeigt dann diese Kanten:

```text
__start__ --> suchen;
pruefen -.-> __end__;
pruefen -.-> rueckfall;
pruefen -.-> umformulieren;
suchen --> pruefen;
umformulieren -.-> rueckfall;
umformulieren -.-> suchen;
rueckfall --> __end__;
```

Was darin steckt:
- Die Liste der Ziele in `add_conditional_edges` muss zur Wegfunktion passen. Steht dort noch `"breiter"`, bricht
  `compile` ab: „At 'pruefen' node, 'nach_pruefen' branch found unknown target 'breiter'“. Fehlt dagegen
  `"umformulieren"`, baut `compile` den Graphen ohne Klage, und erst der erste Lauf, der dorthin will, endet mit einem
  `KeyError`. Beides habe ich ausprobiert.
- `pruefen` bleibt, wie es ist. Auch nach der neuen Suche prüft es gegen die ursprüngliche Frage, `z["frage"]`, und
  setzt den Weg `neu`.
- Zähler und Grenze bleiben ebenfalls. Der Kreis von `umformulieren` über `suchen` und `pruefen` zurück zu
  `umformulieren` endet nach der zweiten Suche im Rückfall.
- Warum eine Kopie und kein Schalter in `graph.py`? So bleibt `graph.py` für diese Aufgabe unverändert und damit
  auch sein Fingerabdruck. Deine Läufe `graph` bleiben vergleichbar, bis du im Zusatz `graph.py` selbst änderst.

## 2. Die Variante `schmal` in `messen.py`

In `CODE` eine Zeile dazu:

```python
CODE = {"ohne": ["assistent.py"], "hand": ["assistent.py", "crag.py"],  # sucht und prüft
        "graph": ["assistent.py", "crag.py", "graph.py"],
        "schmal": ["assistent.py", "crag.py", "graph_schmal.py"]}  # Übung: ohne breiter
```

In `finde_fuer` wählt eine Bedingung, aus welcher Datei der Graph kommt:

```python
    if variante == "schmal":
        from graph_schmal import baue_graph, finde_im_graph
    else:
        from graph import baue_graph, finde_im_graph

    graph = baue_graph(assistent)
    return lambda frage, spur: finde_im_graph(graph, frage, spur)
```

Und in `main` bei `lauf`:

```python
    p.add_argument("variante", choices=["ohne", "hand", "graph", "schmal"])
```

Was darin steckt:
- Der Fingerabdruck läuft über die Dateien, in denen diese Variante steckt: `assistent.py` sucht und antwortet,
  `crag.py` liefert `pruefe` und `umformuliere`, `graph_schmal.py` den Ablauf. Änderst du eine davon, mischen sich
  alte und neue Läufe nicht.
- Beide Dateien bieten dieselben Namen, `baue_graph` und `finde_im_graph`. Darum bleibt der Rest von `finde_fuer`
  gleich. Der Import steht in der Funktion, wie bei `hand`: Er läuft erst, wenn die Variante gebraucht wird.
- Ohne den Eintrag bei `choices` lehnt `argparse` den Befehl `lauf schmal` ab, bevor etwas gemessen wird.

## 3. Die Messung: `hand` gegen `schmal`

`uv run python messen.py vergleich hand schmal` gibt aus (die zweite Zeile kommt erst mit dem Zusatz aus
Abschnitt 4):

```text
hand: 1 Läufe, schmal: 2 Läufe
Modellaufrufe zum Prüfen je Lauf: hand 141; schmal 137, 137

Gruppe                Anzahl  Suche ohne → mit   Antwort ohne → mit   Sekunden ohne → mit
direkt                    23  23/23 → 23/23      22/23 → 22/23        4.2 → 4.2
umformuliert              18  18/18 → 18/18      14/18 → 14/18        4.4 → 4.3
kennung                    5  5/5 → 5/5          3/5 → 3/5            4.4 → 4.4
mehrere                    5  5/5 → 5/5          3/5 → 3/5            5.6 → 5.7
fehlt                      5  – → –              5/5 → 5/5            6.6 → 4.6
alltag                    18  18/18 → 18/18      10/18 → 11/18        4.3 → 4.3
ähnlich                   12  – → –              8/12 → 7/12          4.9 → 4.5
andere Wörter             15  13/15 → 10/15      10/15 → 8/15         4.2 → 3.9
bekannte Fehltreffer       6  4/6 → 1/6          2/6 → 1/6            5.7 → 5.0
neue Fragen               10  10/10 → 10/10      8/10 → 8/10          3.6 → 3.6

Wege mit schmal:
erste      166 mal, Suche danach bestanden 154 von 154
neu          4 mal, Suche danach bestanden 2 von 2
rückfall    32 mal, Suche danach bestanden 2 von 12
Modellaufrufe zum Prüfen je Frage: Mittel 1.4, höchstens 3
Sekunden je Frage: Mittel 4.3, höchstens 7.2

suche: besser 0  schlechter 3  wackelt 0  gleich 81
  schlechter: Gibt es ein Jobticket?
  schlechter: Kriege ich was für die Monatskarte?
  schlechter: Zahlt die Firma meine Fahrkarte für Bus und Bahn zur Arbeit?
  nach Mehrheit 0.98 -> 0.94: 95 % zwischen -0.08 und +0.00, kann Zufall sein

antwort: besser 1  schlechter 3  wackelt 0  gleich 97
  schlechter: Bekomme ich einen Zuschuss zu den Umzugskosten?
  schlechter: Gibt es ein Jobticket?
  schlechter: Kriege ich was für die Monatskarte?
  nach Mehrheit 0.74 -> 0.72: 95 % zwischen -0.06 und +0.02, kann Zufall sein
```

Die Wege zählen über beide Läufe, je Lauf sind es also 83-mal `erste`, 2-mal `neu` und 16-mal `rückfall`. Mit `hand`
waren es 83-mal `erste`, 7-mal `breiter` und 11-mal `rückfall`.

Welche Frage welchen Weg nahm, zeigt `vergleich` nicht, und auch nicht, welche Frage besser wurde. Das steht in den
Läufen selbst: In `messung/schmal-1.jsonl` hat jede Frage eine Zeile mit `weg`, `text`, `gefunden` und `meldungen`.
Such dort etwa nach `"weg": "neu"` und leg die Zeile neben dieselbe Frage in `messung/hand-1.jsonl`.

**Die bekannten Fehltreffer:** Die Suche findet nur noch einen von sechs statt vier. Mit `hand` kamen alle vier über
`breiter`. Jetzt findet nur noch die Frage nach WhatsApp die richtige Stelle, über den Weg `neu`, dazu gleich mehr.
Verloren sind diese drei: Es wird umformuliert, die neue Suche findet die richtige Stelle nicht, und es kommt der
Rückfall:

| Frage | mit `hand` | mit `schmal`: neue Frage | mit `schmal`: Antwort |
|---|---|---|---|
| Gibt es ein Jobticket? | `breiter`, Platz 4: „Es gibt keinen Jobticket-Zuschuss, aber einen Zuschuss von 50 Euro im Monat zum Deutschlandticket [1].“ | „Existiert ein Jobticket?“ | „Das steht nicht im Handbuch.“ |
| Kriege ich was für die Monatskarte? | `breiter`, Platz 8: „Für die Monatskarte gibt es in Hamburg einen Zuschuss von 50 Euro im Monat zum Deutschlandticket [1].“ | „Welche Leistungen erhalte ich für die Monatskarte?“ | „Das steht nicht im Handbuch.“ |
| Zahlt die Firma meine Fahrkarte für Bus und Bahn zur Arbeit? | `breiter`, Platz 2 und 8: „Die Firma erstattet Bahnfahrten in der zweiten Klasse vollständig. [1]“ (falsch) | „Wird die Fahrtkosten für den öffentlichen Nahverkehr zur Arbeitsstelle von der Firma übernommen?“ (Grammatik vom Modell) | „Das steht nicht im Handbuch.“ |

Bei der Fahrkarte ist das sogar ein Gewinn, den unsere Zählung nicht sieht: Statt einer falschen Antwort kommt
keine. Durchgefallen ist die Frage beide Male.

**Der Weg `neu`:** Er läuft jetzt zweimal je Lauf, mit `hand` kein einziges Mal.
- „Darf ich WhatsApp auf den Firmenlaptop packen?“ wird zu „Darf ich WhatsApp auf dem Firmenlaptop installieren?“.
  Die Antwort: „Du darfst WhatsApp nicht einfach auf den Firmenlaptop packen. Du musst ein Ticket in der Kategorie
  „SW-Freigabe“ beantragen. [1]“ Richtig, mit dem Stichwort SW-Freigabe. Mit `hand` stimmte der Inhalt schon, nur das
  Stichwort fehlte: „… Alle nicht freigegebenen Programme müssen per Ticket beantragt werden.“ Gerettet ist also ein
  Stichwort. Das ist das „besser 1“ bei den Antworten.
- Die Frage „Bekomme ich einen Zuschuss zu den Umzugskosten?“ hat keine Antwort im Handbuch. Sie wird zu „Wird ein
  Zuschuss für die Umzugskosten gewährt?“. Unter den neuen ersten drei findet die strenge Prüfung eine passende, und
  alle drei gehen weiter: Ausstattung im Homeoffice, Sonderurlaub, Reisekosten abrechnen. Die Antwort: „Für den
  eigenen Umzug gibt es einen Tag Sonderurlaub [2]. Es wird kein Zuschuss zu den Umzugskosten gewährt.“ Der erste Satz
  stimmt. Den zweiten gibt das Handbuch nicht her: Es schweigt zu Umzugskosten, und das Modell schließt aus dem
  Schweigen auf ein Nein. Mit `hand` kam richtig „Das steht nicht im Handbuch.“

Der Weg `neu` rettet also ein Stichwort und kostet eine richtige Antwort. Bei zwei weiteren Fragen ändern sich Weg
und Quellen, das Ergebnis nicht: „Kann ich Gleittage nehmen?“ und „Wie viel wird für eine Übernachtung in Wien
erstattet?“ gehen jetzt über den Rückfall mit den ersten drei Treffern statt über `breiter` mit einem Stück.

**Die Zeit:** Im Mittel dauert eine Frage 4,3 statt 4,5 Sekunden, höchstens 3 statt 4 Modellaufrufe. Am meisten
sparen die Fragen der Gruppe `fehlt`, 6,6 → 4,6 Sekunden. Sie brauchen jetzt drei Aufrufe statt vier: prüfen,
umformulieren, prüfen. Weg fällt der mit dem längsten Prompt, `breiter` mit zehn Stücken. Je Lauf sind es aber nur
137 statt 141 Aufrufe. Die 11 Fragen, die schon mit `hand` im Rückfall landeten, sparen je einen Aufruf. Die 7
Fragen, die mit `hand` nach `breiter` fertig waren, brauchten dort zwei und brauchen jetzt drei, ob sie im Rückfall
enden oder über `neu`. Also 141 − 11 + 7 = 137.

**Der Bootstrap** sagt bei Suche und Antwort „kann Zufall sein“, bei der Suche knapp: Der Bereich reicht bis +0,00.
Er schaut auf alle Fragen zusammen, und drei schlechtere unter 84 bei der Suche, drei schlechtere und eine bessere
unter 101 bei den Antworten heben sich nicht genug vom Zufall ab. Deutlicher ist die Zeile „bekannte Fehltreffer“:
4 von 6 → 1 von 6. Es sind dieselben Fragen in beiden Läufen, und an den Meldungen siehst du bei jeder, welcher
Schritt fehlt: `breiter`. Dafür haben wir CRAG gebaut.

Was die Messung zeigt:
- `breiter` bringt den Gewinn bei den bekannten Fehltreffern. Drei davon rettet nur `breiter`, die vierte, WhatsApp,
  rettet ohne `breiter` das Umformulieren.
- Das Umformulieren rettet ein Stichwort und kostet eine richtige Antwort.
- Ohne `breiter` ist CRAG etwas billiger, verliert aber das meiste von dem, wofür wir es gebaut haben. `breiter`
  bleibt. Besser war der Verzicht nur bei WhatsApp, um ein Stichwort, und bei der Fahrkarte: keine Antwort statt einer
  falschen. Mehr zur Fahrkarte in Abschnitt 5.

## 4. Zusatz: wortgleich direkt zum Rückfall

In `graph.py` bekommt `nach_umformulieren` eine zweite Bedingung:

```python
def nach_umformulieren(z):
    """Mit der neuen Frage noch einmal suchen. Gibt es keine oder dieselbe, Rückfall."""
    if not z["suchfrage"] or z["suchfrage"] == z["frage"]:  # Übung: wortgleich hilft nicht
        return "rueckfall"
    return "suchen"
```

Die Liste der Ziele bleibt `["suchen", "rueckfall"]`, denn ein neues Ziel gibt es nicht.

In `messen.py`, vor `finde_fuer`, die Summe je Lauf:

```python
def summen(laeufe):
    """Je Lauf die Summe der Modellaufrufe zum Prüfen, etwa „141, 141“."""
    return ", ".join(str(sum(e["aufrufe"] for e in lauf)) for lauf in laeufe)
```

Und in `vergleich` eine Zeile unter der Zahl der Läufe. Das `\n` am Ende wandert mit in die neue Zeile:

```python
    print(f"{a}: {len(ohne)} Läufe, {b}: {len(mit)} Läufe")
    print(f"Modellaufrufe zum Prüfen je Lauf: {a} {summen(ohne)}; {b} {summen(mit)}\n")
```

Die alten Läufe `graph` habe ich vorher nach `messung/vor-zusatz/` verschoben, wie im Tipp. Dann `lauf graph` und
`vergleich hand graph`, gekürzt:

```text
hand: 1 Läufe, graph: 1 Läufe
Modellaufrufe zum Prüfen je Lauf: hand 141; graph 138
…
Modellaufrufe zum Prüfen je Frage: Mittel 1.4, höchstens 4
Sekunden je Frage: Mittel 4.5, höchstens 7.0

suche: besser 0  schlechter 0  wackelt 0  gleich 84
  nach Mehrheit 0.98 -> 0.98: 95 % zwischen +0.00 und +0.00, kein Unterschied

antwort: besser 0  schlechter 0  wackelt 0  gleich 101
  nach Mehrheit 0.74 -> 0.74: 95 % zwischen +0.00 und +0.00, kein Unterschied
```

Was die Messung zeigt:
- Wortgleich war die neue Frage bei 3 der 11 Rückfälle: „Muss ich den gelben Schein abgeben?“, „Darf ich meinen Hund
  mit ins Büro bringen?“ und „Wie viele Personen passen in den Besprechungsraum Alster?“. Bei ihnen fallen eine Suche
  und eine Prüfung weg: 3 statt 4 Aufrufe, je gut eine Sekunde schneller.
- Alle 101 Ergebnisse sind dieselben wie mit `hand`: Antwort, Weg und Quellen. Das war zu erwarten, denn mit derselben
  Frage hätte die zweite Suche dasselbe gefunden wie die erste.
- Je Lauf 138 statt 141 Aufrufe zum Prüfen, gut 2 Prozent. Zählst du die 101 Aufrufe zum Antworten dazu, ist es gut
  1 Prozent. Im Mittel bleibt es bei 1,4 Aufrufen und 4,5 Sekunden.
- Lohnt es sich? Kaum. Schaden tut die Abkürzung nicht, aber sie fängt nur Fragen, die Zeichen für Zeichen gleich
  sind. Aus „Gibt es ein Jobticket?“ wurde im Lauf `schmal` „Existiert ein Jobticket?“, und das zählt schon als neu.
  Die Idee klang gut, die Messung zeigt, wie wenig sie bringt. Messen statt vermuten.

Geprüft habe ich die Lösung zusätzlich mit 21 Tests, ohne Modelle, Suche und Prüfung gespielt. Für `graph_schmal.py`:
Knoten und Mermaid ohne `breiter`, passt sofort, ohne `breiter` zum Umformulieren, geprüft gegen die ursprüngliche
Frage, Rückfall nach der zweiten Suche und ohne neue Frage. Für den Zusatz: wortgleich, anders und leer, die
gesparte Suche und Prüfung, `graph.py` sonst unverändert und `breiter` noch da. Für `messen.py`: die Variante in
`CODE`, `finde_fuer` und `lauf`, eine unbekannte Variante, die Summen und ihre Zeile in `vergleich`, und dass sich
`schmal` nicht mit anderen Läufen mischt. Zur Gegenprobe habe ich fünf Fehler eingebaut: ohne die Bedingung für
wortgleich, `schmal` prüft locker statt streng, `finde_fuer` nimmt immer `graph.py`, `vergleich` ohne Summen, die
zweite Prüfung gegen die neue statt die ursprüngliche Frage. Jedes Mal schlugen ein oder zwei Tests fehl, ohne die
Fehler bestanden alle 21.

## 5. Frage zum Nachdenken: die Fahrkarte

Im Lauf `hand` stehen bei dieser Frage die Meldungen:

```text
prüfen: keiner der drei passt
breiter: passt auf Platz 2, 8
```

Die Quellen sind [1] `reisen.md#Bahn und Flug` und [2] `buero.md#Parken und Fahrrad`, die Antwort heißt „Die Firma
erstattet Bahnfahrten in der zweiten Klasse vollständig. [1]“.

Woran liegt das? Drei Schritte lassen den Fehler durch:
1. Die lockere Prüfung in `breiter` nimmt „Bahn und Flug“ dazu. Das Thema passt ungefähr, Bahn und Fahrtkosten.
   Geregelt sind dort aber Dienstreisen, nicht der Weg zur Arbeit. Locker ist die Prüfung, damit sie Treffer mit
   anderen Wörtern durchlässt. Hier lässt sie zu viel durch.
2. Das Antwortmodell nimmt den Satz aus [1] und setzt `im_handbuch` auf wahr. Laut Prompt darf es das nur, wenn die
   Belege genau die gefragte Sache regeln.
3. Die Belegprüfung aus 6.3 prüft nur, ob jeder Beleg wörtlich in den Quellen steht. Das tut er. Ob die Quelle die
   Frage beantwortet, prüft sie nicht.

Welcher Schritt könnte das verhindern? Das habe ich in einer Stichprobe ausprobiert. Die drei Versuche zum Antworten
liefen an der Fahrkarte, je zweimal mit Temperatur 0, und kamen beide Male gleich. Die strenge Prüfung lief einmal,
an der Fahrkarte und den zwei anderen Fehltreffern zum Deutschlandticket, Jobticket und Monatskarte. Eine Messung
über das Testset ist das nicht:

| Versuch | Ergebnis |
|---|---|
| antworten mit [1] Bahn und Flug, [2] Parken und Fahrrad, wie im Lauf | „Die Firma erstattet Bahnfahrten in der zweiten Klasse vollständig. [1]“, falsch |
| dieselben zwei Stücke, umgedreht | „Für Bahnfahrten wird die zweite Klasse vollständig erstattet [2]. Für Busfahrten wird nichts erwähnt [1].“, wieder falsch |
| nur Parken und Fahrrad | „Die Firma zahlt einen Zuschuss von 50 Euro im Monat zum Deutschlandticket. [1]“, richtig |
| in `breiter` streng statt locker prüfen | Fahrkarte: keins der zehn passt. Jobticket: keins passt. Monatskarte: Platz 8 passt |

Was die Stichprobe zeigt:
- An der Reihenfolge liegt es hier nicht. Steht „Bahn und Flug“ an zweiter Stelle, kopiert das Modell sogar den Satz
  zum Zuschuss für das Deutschlandticket als Beleg, antwortet aber trotzdem nur zu Bahnfahrten.
- Kommt nur die richtige Stelle beim Antworten an, stimmt die Antwort. Abfangen lässt sich der Fehler also am
  einfachsten davor, in der lockeren Prüfung.
- Einfach streng prüfen hilft aber auch nicht. Dann passt bei der Fahrkarte keins der zehn Stücke, und es ginge weiter
  zum Umformulieren wie bei `schmal`, wo am Ende „Das steht nicht im Handbuch.“ kam. Das wäre besser als falsch, aber
  das Jobticket wäre nicht mehr gerettet.

Gesucht ist also eine Prüfung zwischen streng und locker. Wer sie baut, misst sie danach als eigene Variante über das
ganze Testset, denn sie verändert auch die anderen Rettungen. Ein anderer Weg: eine Prüfung nach dem Antworten, ob die
Antwort die Frage überhaupt beantwortet. So etwas fragt sich auch Self-RAG aus dem Ausblick der Lektion. Dort erledigt
das das eigens trainierte Modell beim Antworten mit, bei uns kostet es einen Modellaufruf mehr je Frage.

Die ersten drei Versuche kannst du nachstellen. Speichere diese Zeilen im Ordner der Lektion, etwa als `probe.py`, und
starte sie mit `uv run python probe.py`:

```python
from assistent import Assistent, nummeriert
from rerank import KANDIDATEN

frage = "Zahlt die Firma meine Fahrkarte für Bus und Bahn zur Arbeit?"
a = Assistent()
liste = a.finde(frage, anzahl=KANDIDATEN)  # die ersten zehn
print([s.herkunft for s in liste])
for stuecke in ([liste[1], liste[7]], [liste[7], liste[1]], [liste[7]]):
    print(a.entscheide(frage, nummeriert(stuecke))[0])
```

Bei uns stehen „Bahn und Flug“ auf Platz 2 und „Parken und Fahrrad“ auf Platz 8, also `liste[1]` und `liste[7]`.
Die erste Zeile der Ausgabe zeigt dir, ob das bei dir auch so ist. Sonst nimm die Plätze aus deiner Liste.
