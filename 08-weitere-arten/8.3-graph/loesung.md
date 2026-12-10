# Lösung 8.3

Gemessen am 10.12.2026 mit qwen3:8b lokal über Ollama, Denkphase aus, Temperatur 0, mit `wissensgraph.jsonl` aus dem
Repository (die Extraktion aus dem Video). Jede Frage mit jedem Weg zehnmal; alle zehn Antworten waren jeweils gleich.
Während der Läufe rechnete sonst nichts.

## 1. Die Funktion `art_in_frage`

Oben bei den Importen kommt `re` dazu, und aus `typing` zusätzlich `get_args`:

```python
import re
...
from typing import Literal, get_args
```

Unter `Entitaetssuche` die neue Funktion, dazu ein kleines Dictionary:

```python
# Die Mehrzahl mit Umlaut erkennt das Muster unten nicht von selbst.
MEHRZAHL = {"Betrag": "Beträge", "Vorgang": "Vorgänge", "Gegenstand": "Gegenstände"}


def art_in_frage(frage):
    """Übung: die Art aus ARTEN, die die Frage nennt, in Einzahl oder Mehrzahl; sonst None.
    Wortgrenze hinten, damit „Personalportal“ nicht als „Person“ zählt."""
    for art in get_args(ARTEN):
        formen = "|".join(re.escape(f) for f in (art, MEHRZAHL.get(art, art)))
        if re.search(rf"\b({formen})(e|en|n)?\b", frage, re.IGNORECASE):
            return art
    return None
```

Was darin steckt:
- `get_args(ARTEN)` liefert die zehn erlaubten Wörter als Tuple, in der Reihenfolge aus dem Code.
- Das Muster hat drei Teile. Vorn `\b`: Das Wort beginnt hier. In der Mitte die Art selbst oder ihre Mehrzahl aus dem
  Dictionary. Dann eine der Endungen `e`, `en` oder `n`, die auch fehlen darf (`?`): Aus „Formular“ wird
  „Formulare“, aus „Frist“ „Fristen“, aus „Regel“ „Regeln“. Hinten wieder `\b`: Das Wort endet hier.
- Das hintere `\b` ist der Schutz vor „Personalportal“. Nach „Person“ kommt dort ein „a“, also keine Wortgrenze.
  Genauso zählen „Regelung“ und „fristgerecht“ nicht.
- `re.escape` schützt Zeichen, die in regulären Ausdrücken eine Bedeutung haben. Bei unseren zehn Wörtern kommt keins
  vor, aber so bleibt die Funktion richtig, wenn jemand die Liste erweitert.
- `re.IGNORECASE`: Groß und klein zählen gleich, „welche formulare“ geht also auch.
- Nennt eine Frage zwei Arten, gewinnt die, die in `ARTEN` zuerst steht. Für die Übung reicht das; mehr dazu bei den
  Fragen zum Nachdenken.

## 2. Die Funktion `nach_art`

```python
def nach_art(wissensgraph, frage, kennungen):
    """Übung: nennt die Frage eine Art, die Abschnitte aller Knoten dieser Art, wie im
    Korpus sortiert; sonst eine leere Liste."""
    art = art_in_frage(frage)
    if art is None:
        return []
    treffer = {k for _, daten in wissensgraph.nodes(data=True) if daten["art"] == art
               for k in daten["abschnitte"]}
    return [k for k in kennungen if k in treffer]
```

- Die Zeile aus Teil 3 steckt in der Set Comprehension: alle Knoten der Art, und von jedem alle Abschnitte. Ein Set,
  weil derselbe Abschnitt bei mehreren Formularen vorkommen kann.
- Die letzte Zeile bringt die Abschnitte in die Reihenfolge des Korpus. Ein Set hat keine feste Reihenfolge; ohne diese
  Zeile könnte der Kontext bei jedem Lauf anders aussehen.

## 3. Der Weg „art“

In `Wege.abschnitte`, vor der Zeile mit `self.entitaeten.lokal`:

```python
        if weg == "art":  # Übung: alle Abschnitte der Knoten dieser Art
            return nach_art(self.entitaeten.wissensgraph, frage, list(self.texte)), []
```

Und `WEGE` bekommt `"art"` ans Ende. Weil die Auswahl bei `--weg` aus `WEGE` gebaut wird, kennt das Terminal den neuen
Weg sofort.

Ein Hinweis, falls du messen willst: `messen.py` nimmt alle Wege aus `WEGE` und merkt sich in jedem Lauf die Prüfsumme
von `wissensgraph.py`. Mischst du Läufe von vorher mit neuen, bricht `zusammenfassen` ab mit „Läufe nicht vergleichbar:
md5 von wissensgraph.py verschieden“. Mach in diesem Fall drei neue Läufe in einem eigenen Ordner.

## 4. Was herauskommt

Zum Nachzählen habe ich vorher festgelegt, was im Handbuch steht:
- **Fünf Formulare:** F-17 (Kurse und Reisekosten abrechnen), F-22 (Bestellungen über 500 Euro), F-23 (neuer
  Lieferant), F-24 (Arbeit aus dem EU-Ausland), F-31 (Bildungsurlaub).
- **Zwölf Fristen, die du selbst einhalten musst:** Arbeitszeit spätestens am folgenden Arbeitstag eintragen;
  Freigabe für Arbeit aus dem Ausland vier Wochen vorher; Schreibtisch höchstens zwei Wochen im Voraus buchen und bis
  10 Uhr einchecken; Gäste einen Tag vorher anmelden; Urlaub zwei Wochen vorher beantragen; Resturlaub bis 31. März;
  krank melden am ersten Tag bis 9 Uhr, Bescheinigung ab dem vierten Tag; Bildungsurlaub sechs Wochen vorher;
  Elternzeit sieben Wochen vorher; Auslandsreisen zwei Wochen vorher anmelden; Belege innerhalb von vier Wochen;
  Weiterbildungsbudget verfällt am Jahresende.
- **Elf Beträge in Euro:** 1.500 Weiterbildungsbudget, 500 für Kurse, 500 für Bestellungen, 300 Zuschuss für Stuhl und
  Schreibtisch, 150 und 120 für ein Hotel, 60 Bewirtung, 50 Deutschlandticket, 28 und 14 Verpflegung, 15 Ersatzkarte.

| Frage | Weg | Abschnitte | gefunden | dazu in der Antwort |
|---|---|---|---|---|
| Welche Formulare gibt es im Handbuch? | lokal | 2 | 1 von 5 | – |
| | vektor10 | 10 | 4 von 5, F-24 fehlt | – |
| | art | 12 | 5 von 5 | – |
| Welche Fristen muss ich kennen? | vektor10 | 10 | 5 von 12 | 3 Fristen für andere, 1 Punkt ohne Frist |
| | art | 12 | 5 von 12 | 3 Fristen für andere, 3 Punkte ohne Frist |
| Welche Beträge nennt das Handbuch? | vektor10 | 10 | 6 von 11 | „30 Tage“, kein Betrag |
| | art | 19 | 9 von 11 | „30 Euro“ für Stuhl und Schreibtisch, falsch; 1.500 doppelt |

„Fristen für andere“ heißt: richtig, aber nicht deine. Die Buchhaltung zahlt Rechnungen innerhalb von 30 Tagen, die
Teamleitung entscheidet über Urlaub in fünf Arbeitstagen, die IT gibt Software in bis zu fünf Arbeitstagen frei.

**Formulare: Der neue Weg gewinnt.** Alle fünf Formulare stehen im Graphen mit der Art „Formular“, also findet `art`
alle fünf. Die Vektorsuche mit zehn Treffern verpasst F-24, weil der Abschnitt über Arbeit aus dem Ausland der Frage
nicht ähnlich genug ist. Die Hälfte der zwölf Abschnitte ist aber überflüssig. Sie kommen von vier Knoten, die das
Modell ebenfalls „Formular“ genannt hat: Antrag, Beleg, Ticket und Urlaubsantrag. Hier schadet das nicht, die Antwort
bleibt richtig. Wofür jedes Formular ist, sagt die Antwort nicht; danach hat die Frage auch nicht gefragt.

**Fristen: kein Gewinn.** Beide Wege finden fünf von zwölf, nur andere: `art` findet die vier Wochen für Arbeit aus
dem Ausland, die Vektorsuche die sechs Wochen für den Bildungsurlaub. Der Grund steht im Graphen. Viele Fristen tragen
dort eine andere Art, mehr dazu bei der ersten Frage unten. Und umgekehrt bringen Knoten mit der Art „Frist“
Abschnitte ohne Frist mit: Die Fahrtdauer holt „Bahn und Flug“, und der Knoten „arbeitstag“ holt „Neue Geräte“. Daraus
werden in der Antwort die Punkte über die erste Klasse, über Flüge und über den Laptop-Tausch nach vier Jahren.

**Beträge: mehr gefunden, mehr Text.** `art` findet neun von elf, die Vektorsuche sechs. Dafür bekommt das Modell 19
von 41 Abschnitten, fast das halbe Handbuch, und schreibt prompt einen Fehler hinein: 30 Euro Zuschuss für Stuhl und
Schreibtisch, gleich in der ersten Zeile; die richtigen 300 Euro stehen weiter unten. Es fehlen 14 und 28 Euro
Verpflegung. Der Abschnitt „Verpflegung“ hat nur zwei Knoten, und beide hat das Modell „Regel“ genannt.

Was du daraus mitnimmst: Ein Weg über die Art ist genau so gut wie die Arten im Graphen. Wo sie stimmen, wie bei den
Formularen, schlägt er die Vektorsuche. Wo sie wackeln, wie bei den Fristen, ist er nicht besser.

## 5. Fragen zum Nachdenken

**Eine Frist steht als „Regel“ im Graphen.** Dann findet dein Weg sie nicht. Die Suche nach Art ist genau so gut wie
die Arten, die das Modell vergeben hat, und in Teil 2 hast du gesehen, dass es sich dabei irrt. In unserem Graphen
steht die Elternzeit mit ihren sieben Wochen nur als „Vorgang“, die Krankmeldung ebenso. Der Bildungsurlaub mit seinen
sechs Wochen ist eine „Regel“, und der 31. März ist ein „Ort“. Keine dieser Fristen kommt deshalb beim Weg `art` an.
Die vier Wochen für Arbeit aus dem Ausland kamen nur durch Zufall dazu: Dort hat das Modell „20 Arbeitstage“ als
Entität „Arbeitstag“ mit der Art „Betrag“ erkannt. Gleiche und sehr ähnliche Namen werden ein Knoten, und der Knoten
„arbeitstag“ bekommt die häufigste Art seiner Entitäten, hier „Frist“ (Zeiterfassung, Software, Urlaub). So bringt
dieser allgemeine Knoten alle Abschnitte mit, in denen Arbeitstage vorkommen. Abhilfen: die Arten nach der Extraktion
von Hand prüfen, die Art in einem zweiten Aufruf bestätigen lassen, oder den Weg mit der Vektorsuche kombinieren wie
`vektor5_lokal`.

**Zu viele Abschnitte für den Kontext.** Am meisten Abschnitte hat die Art „Vorgang“: 21 von 41. Danach kommen
„Betrag“ und „Werkzeug“ mit je 19. Unser Fenster hat 4.096 Tokens, das ganze Handbuch braucht etwa 2.800; bei uns
passt es also noch. Bei einem großen Handbuch reicht es nicht mehr. Dann kannst du die Abschnitte nach Ähnlichkeit zur
Frage sortieren und nur so viele nehmen, wie hineinpassen; oder Map-Reduce wie bei der globalen Suche: jeden Teil
einzeln fragen, dann zusammenführen; oder nachfragen, welche Formulare genau gemeint sind. Und schon bei uns zeigen die
Beträge: Mehr Text gibt dem Modell auch mehr Gelegenheit für Fehler.

**Wann dieser Weg, wann die Vektorsuche?** Wenn die Frage eine ganze Art nennt, meist in der Mehrzahl und mit „welche“
oder „alle“, kann die Vektorsuche mit wenigen Treffern grundsätzlich nicht alles liefern. Für alle anderen Fragen
bleibt die Vektorsuche besser, das zeigt Messung A. Und auch bei „welche“-Fragen hilft der Weg nur, wenn die Arten im
Graphen stimmen; prüf das an ein paar Stichproben, bevor du dich darauf verlässt. Die Entscheidung kann eine Weiche
treffen wie in 8.2: Erst `art_in_frage`, das kostet keinen Aufruf des Modells; liefert sie eine Art, nimmt der
Assistent diesen Weg, sonst die Vektorsuche. Ein Router mit dem Modell wie in 7.5 erkennt auch Fragen, die eine Art
umschreiben („Welche Papiere muss ich ausfüllen?“), kostet aber einen Aufruf mehr.
