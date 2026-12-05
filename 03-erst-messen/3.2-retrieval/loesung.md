# Musterlösung 3.2

Code: [loesung.py](loesung.py). Start in diesem Ordner:

```bash
uv run python loesung.py
```

Die Lösung benutzt `rangliste` und `treffer` aus `messen.py` und ruft `treffer` für jede Grenze einmal auf.
`np.array(...).mean(axis=0)` mittelt spaltenweise, also je Grenze.

Ergebnis mit bge-m3 (gemessen am 05.12.2026):

| Art | Treffer@1 | Treffer@3 | Treffer@5 |
|---|---|---|---|
| direkt | 1,00 | 1,00 | 1,00 |
| umformuliert | 0,94 | 1,00 | 1,00 |
| kennung | 0,80 | 0,80 | 1,00 |
| mehrere | 1,00 | 1,00 | 1,00 |
| alltag | 0,61 | 0,78 | 0,83 |
| gesamt | 0,87 | 0,93 | 0,96 |

Fünf statt drei Abschnitte bringen gesamt drei Prozentpunkte, am meisten bei den Kennungen (F-24 steht auf Platz 4)
und bei den Alltagsfragen. Der Preis: ein längerer Prompt, also mehr Rechenzeit und mehr Text, in dem das Modell die
Antwort suchen muss. Besser ist es, die Suche selbst zu verbessern. Das machen wir in Abschnitt 4.
