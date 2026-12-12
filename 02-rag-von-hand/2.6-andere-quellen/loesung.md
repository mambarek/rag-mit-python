# Lösung zur Übung 2.6

Der Code steht in [loesung.py](loesung.py). Aufruf in diesem Ordner: `uv run loesung.py`.

```python
def aehnlichkeit(a, b):
    """0 bis 1: wie viel der beiden Texte übereinstimmt; Groß und klein zählen nicht."""
    # autojunk=False: sonst übergeht SequenceMatcher bei langen Texten häufige Zeichen
    return SequenceMatcher(None, a.lower(), b.lower(), autojunk=False).ratio()


def fast_gleich(a, b, schwelle):
    return aehnlichkeit(a, b) >= schwelle


def fast_doppelte(abschnitte, schwelle):
    """Alle Paare ab der Schwelle als (Ähnlichkeit, erster, zweiter), ähnlichste zuerst."""
    paare = [(aehnlichkeit(a.text, b.text), a, b)
             for a, b in itertools.combinations(abschnitte, 2)]
    return sorted((p for p in paare if p[0] >= schwelle), key=lambda p: -p[0])
```

`itertools.combinations` bildet jedes Paar genau einmal. Bei 46 Abschnitten sind das 1035
Vergleiche, das geht schnell. Bei Zehntausenden Abschnitten wächst die Zahl der Paare mit
dem Quadrat; dann nimmt man Verfahren, die nur ähnliche Kandidaten vergleichen, etwa
MinHash.

Das Ergebnis:

```
Schwelle 0.9:
   1.00  Bahn und Flug (handbuch.pdf) · Bahn und Flug (reisen.html)
   1.00  Hotel (handbuch.pdf) · Hotel (reisen.html)
Schwelle 0.85:
   … dieselben zwei, dazu
   0.88  Verpflegung (handbuch.pdf) · Verpflegung (reisekosten.docx)
Schwelle 0.7:
   … dieselben drei, dazu
   0.74  Formular F-24 (nordwind.db) · Formular F-31 (nordwind.db)
```

- **0,9** findet nur, was auch `ohne_doppelte` findet.
- **0,85** findet die Verpflegung: gleicher Inhalt, einmal als flache Tabelle, einmal als
  Sätze.
- **0,7** ist zu niedrig. F-24 und F-31 sind zwei verschiedene Formulare. Ihre Sätze sind
  nur nach derselben Vorlage gebaut und darum ähnlich.

Hier passt also 0,85. Eine Schwelle prüfst du immer an echten Paaren aus deinen eigenen
Daten, so wie hier: Lies die Paare knapp über und knapp unter der Schwelle.

Und Vorsicht: fast gleich heißt nicht gleicher Inhalt. Schreibst du in „Bahn und Flug“
„fünf Stunden“ statt „vier Stunden“, liegt die Ähnlichkeit bei 0,98. Die Regel ist aber
eine andere. Würdest du alles ab 0,85 löschen, wäre eine der beiden Regeln einfach weg,
und du wüsstest nicht, welche gilt. Gerade solche Paare willst du sehen, nicht löschen.

Und welche Verpflegung behalten? `ohne_doppelte` behält die neuere Fassung. Das wäre hier
das PDF (1. März) und nicht die Word-Datei (1. Februar). Das PDF hat aber die Tabelle
verloren: „Abwesenheit Pauschale mehr als acht Stunden 14 Euro voller Tag 28 Euro“. Die
Word-Fassung schreibt dieselben Werte mit Spaltennamen. Bei gleichem Inhalt ist also die
besser lesbare Fassung die bessere Wahl. Bei verschiedenem Inhalt gilt weiter die neuere.
Deshalb schauen wir ein fast gleiches Paar lieber einmal an, statt es blind zu löschen.

Ein Satz zu `autojunk=False`: Ab 200 Zeichen übergeht `SequenceMatcher` sonst Zeichen, die
sehr oft vorkommen, etwa Leerzeichen und „e“. Bei unseren Abschnitten ändert das nichts,
bei langen Texten kann die Ähnlichkeit dadurch deutlich zu niedrig ausfallen.
