# Lösung 8.1

Gemessen am 09.12.2026 mit qwen3:8b lokal über Ollama, Qdrant lokal, Denkphase aus, Temperatur 0. Ein Lauf
`umschreiben` mit dem geänderten `messen.py`, dazu drei Läufe `nur_frage`. Während der Läufe rechnete sonst nichts.

## 1. Die Funktion `nur_frage` in `messen.py`

Oben bei den Importen kommen dazu:

```python
from pydantic import BaseModel

from assistent import NICHT_DA, Assistent, nummeriert
from crag import frage_modell
from gespraech import LAENGE, Nachricht, eigenstaendig, verlauf_text
```

Nach `CODE` der Prompt, die Klasse und die Funktion:

```python
# Übung: der Prompt aus gespraech.py ohne das Feld thema
NUR_FRAGE = """Du bekommst den Verlauf eines Gesprächs über das Handbuch der Nordwind \
GmbH und eine neue Nachricht.
frage: die neue Nachricht als vollständige Frage, die man ohne den Verlauf versteht. \
Fehlt ihr das Thema, nimm es aus dem Verlauf. Beantworte sie nicht."""


class NurFrage(BaseModel):
    frage: str


def nur_frage(assistent, nachricht, verlauf, spur):
    """Wie eigenstaendig in gespraech.py, nur ohne thema."""
    if not verlauf:
        return nachricht
    with spur.span("umschreiben") as daten:  # so zählt der Aufruf mit
        text = f"Verlauf:\n{verlauf_text(verlauf)}\n\nNeue Nachricht: {nachricht}"
        neu = frage_modell(assistent.client, NUR_FRAGE, text, NurFrage)
        frage = neu.frage.strip() if neu else ""
        if len(frage) > LAENGE:
            frage = ""
        daten.update(nachricht=nachricht, frage=frage or nachricht, ungueltig=not frage)
    return frage or nachricht
```

Was darin steckt:
- Der Backslash am Zeilenende verbindet die Zeilen im Code zu einer Zeile im Text, wie in `gespraech.py`. Das Modell
  sieht genau die zwei Zeilen aus der Aufgabe.
- Die Nachricht an das Modell baut `verlauf_text` aus `gespraech.py`, also genau wie bei `eigenstaendig`. So
  unterscheiden sich die beiden Varianten nur im Prompt und im Schema.
- Ohne Verlauf gibt es auch hier keinen Modellaufruf.
- Der Span heißt `umschreiben`. `messen.py` zählt die Modellaufrufe über die Namen der Spans.

## 2. Die Variante

```python
VARIANTEN = ("ohne", "anhaengen", "anhaengen_suche", "umschreiben", "nur_frage")
GRAPH = ["assistent.py", "crag.py", "graph.py", "messen.py"]  # gemeinsam für alle
CODE = {"ohne": GRAPH, "anhaengen": GRAPH, "anhaengen_suche": GRAPH,  # was jeweils läuft
        "umschreiben": [*GRAPH, "gespraech.py"],
        "nur_frage": [*GRAPH, "gespraech.py"]}  # Übung: ohne das Feld thema
```

In `texte`:

```python
    if variante in ("umschreiben", "nur_frage"):
        verlauf = [Nachricht(**n) for n in fall["verlauf"]]
        umschreiben = eigenstaendig if variante == "umschreiben" else nur_frage
        neu = umschreiben(assistent, frage, verlauf, spur)
        return neu, neu, {"eigenstaendig": neu}
```

`VARIANTEN` steht auch in `choices` von `argparse`. Ohne den Eintrag lehnt `messen.py` den Befehl `lauf nur_frage` ab,
bevor etwas gemessen wird.

## 3. Die Messung: `umschreiben` gegen `nur_frage`

Ein Lauf `umschreiben` dauerte 5 Minuten, die drei Läufe `nur_frage` zusammen 14. Die drei Läufe `nur_frage` kamen im
Wortlaut gleich heraus. Der Lauf `umschreiben` mit dem geänderten `messen.py` stimmte in allen 52 Fällen mit der
Lektion überein, Frage für Frage und Antwort für Antwort.

`uv run python messen.py vergleich umschreiben nur_frage` gibt aus (gekürzt: ohne die Blöcke zu Rechten und erfundenem
Verlauf, die bei beiden gleich sind):

```text
umschreiben: 1 Läufe, nur_frage: 3 Läufe

Gruppe            Anzahl  suche        erster       antwort      eindeutig    fremd        sekunden     aufrufe
bezug                 25  25/25→25/25  22/25→22/25  19/25→18/25  19/25→18/25  1/25→1/25    5.6→5.0      3.1→3.0
antwort                7  7/7→6/7      5/7→4/7      6/7→5/7      6/7→4/7      0/7→2/7      5.8→5.4      3.0→3.0
drei                   6  6/6→6/6      5/6→6/6      3/6→4/6      3/6→4/6      1/6→0/6      5.4→4.8      3.0→3.0
wechsel                5  5/5→5/5      5/5→5/5      5/5→5/5      5/5→5/5      0/5→0/5      5.0→4.7      3.0→3.0
fehlt                  4  –→–          –→–          3/4→3/4      –→–          –→–          7.1→6.5      3.8→4.5
mit Bezug             38  38/38→37/38  32/38→32/38  28/38→27/38  28/38→26/38  2/38→3/38    5.6→5.1      3.1→3.0
mit Bezug, Probe      17  17/17→16/17  15/17→15/17  13/17→12/17  13/17→12/17  0/17→1/17    5.6→5.2      3.0→3.0
mit Bezug, neu        21  21/21→21/21  17/21→17/21  15/21→15/21  15/21→14/21  2/21→2/21    5.7→4.9      3.1→3.0

== mit Bezug (38 Fälle)
eindeutig: besser 1  schlechter 3  wackelt 0  gleich 34
  schlechter: f09 Wofür brauche ich dieses Formular noch?
  schlechter: f26 Und was mache ich mit der Rechnung?
  schlechter: f36 Wie viel habe ich davon im Jahr?
  besser: f49 Wie viele Tage im Jahr gibt es dafür?
  nach Mehrheit 0.74 -> 0.68: 95 % zwischen -0.16 und +0.05, kann Zufall sein

== wechsel (5 Fälle)
suche: besser 0  schlechter 0  wackelt 0  gleich 5
antwort: besser 0  schlechter 0  wackelt 0  gleich 5
```

Was das heißt:
- Ohne `thema` bestehen 26 statt 28 von 38 Folgefragen mit Bezug eindeutig. Fall für Fall: drei schlechter, einer
  besser. Der Bootstrap sagt „kann Zufall sein“: Bei 38 Fällen reicht ein Unterschied von zwei nicht für ein Urteil.
- Die Themenwechsel bleiben unberührt, 5 von 5 wie mit `thema`. Auch bei `fehlt`, den Rechten und dem erfundenen
  Verlauf ändert sich nichts.
- `nur_frage` ist schneller: 5,3 statt 5,8 Sekunden je Folgefrage im Mittel. Die Zahl der Modellaufrufe bleibt
  gleich, es ist ja derselbe eine Aufruf zum Umschreiben. Er wird nur kürzer.

Die vier Fälle im Wortlaut:

| Fall | mit `thema` | ohne `thema` |
|---|---|---|
| f09 (nach F-17) | „Wofür brauche ich das Formular F-17 noch?“ → Reisekosten und Kurse | unverändert → nennt F-22 und F-23 |
| f26 (Kurs selbst gebucht) | „Was mache ich mit der Rechnung, wenn ich einen Kurs selbst gebucht habe?“ → mit F-17 einreichen | „Bis zu welchem Betrag darf ich einen Kurs selbst buchen?“ → 500 Euro |
| f36 (Weiterbildung) | „Wie viel Weiterbildungsbudget steht mir im Jahr zur Verfügung?“ → 1.500 Euro | unverändert → 1.500 Euro und 30 Urlaubstage |
| f49 (Kind krank) | „Wie viele Tage im Jahr gibt es dafür, sich krankzumelden?“ → Krankmeldung | „Wie viele Tage im Jahr darf man krank sein?“ → fünf Kinderkrankentage |

- **f09** ist der Fall aus der Probe, der zum Feld `thema` geführt hat. Er fällt ohne `thema` wieder durch, genau wie
  in der Probe: F-17 stand nur in der Antwort, und ohne das Thema schreibt das Modell es nicht in die Frage.
- **f36** bleibt ebenfalls unverändert. Ohne `thema` lässt das Modell 5 der 38 Folgefragen mit Bezug, wie sie sind, mit
  `thema` nur 3. Das ist der bequeme Ausweg aus dem Video, nur ohne den Satz, der ihn anbietet.
- **f26** wird umgeschrieben, aber zur falschen Frage: Statt nach der Rechnung fragt sie nach dem Betrag.
- **f49** ist kein echter Gewinn. Beide Fassungen verlieren das kranke Kind aus dem Verlauf. Ohne `thema` fragt die
  Frage allgemein nach Krankheitstagen, und die Suche findet zufällig die Kinderkrankentage, darum steht „fünf“ in der
  Antwort.
- Dazu ein Fall, der nur bei `erster` auffällt: Bei **f33** nimmt die Frage ohne `thema` den ganzen Phishing-Vorfall
  mit („… wenn auf einen Link in einer Phishing-Mail geklickt wurde?“). Die Antwort stimmt trotzdem, der erste Treffer
  ist aber ein anderer.

## 4. Frage zum Nachdenken

Woran du entscheidest, ob `thema` bleibt: an dem, was es kostet, und an dem, was ohne es schiefgeht. Es kostet hier
eine halbe Sekunde je Folgefrage. Ohne es gehen Fälle verloren, in denen das Wichtige nur in der Antwort stand (F-17)
oder in denen das Modell die Frage einfach stehen lässt. Das sind genau die Fälle, für die wir umschreiben.

Warum die Gesamtzahl nicht reicht: 28 gegen 26 ist im Bootstrap „kann Zufall sein“. Nach der Gesamtzahl allein müsstest
du sagen: Wir wissen es nicht. Erst die Einzelfälle zeigen, dass die Verluste ein Muster haben, nämlich unverändert
gelassene Fragen und ein Bezug, der nur in der Antwort steht. Der eine Gewinn ist dagegen Glück. Und du siehst, dass
die Messung für diese Frage zu klein ist: Fälle mit einem Bezug auf die Antwort gibt es im Testset nur 7. Willst du
sicher sein, brauchst du mehr davon, bevor du den Prompt änderst.

Ich behalte `thema`. Die halbe Sekunde ist billiger als eine Folgefrage, die nicht verstanden wird. Ein Beweis ist
diese Messung aber nicht, und das sagt sie auch.
