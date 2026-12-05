# Lösung 4.1

Die Musterlösung steht in [loesung.py](loesung.py). Qdrant muss laufen und `indexieren.py` einmal gelaufen sein.

```
uv run python loesung.py
```

Ergebnis bei mir (bge-m3, Qdrant 1.20.3):

| Art | Treffer@3 ohne | mit | MRR ohne | mit |
|---|---|---|---|---|
| direkt | 1.00 | 1.00 | 1.00 | 1.00 |
| umformuliert | 1.00 | 1.00 | 0.97 | 1.00 |
| kennung | 0.80 | 1.00 | 0.85 | 1.00 |
| mehrere | 1.00 | 1.00 | 1.00 | 1.00 |
| alltag | 0.78 | 0.94 | 0.72 | 0.80 |
| gesamt | 0.93 | 0.99 | 0.91 | 0.95 |

Am meisten gewinnen die Alltagsfragen: Treffer@3 steigt von 0,78 auf 0,94. Die Kennungsfrage zu F-24 wird mit
Filter gefunden, weil in `arbeit.md` nur wenige Stücke übrig bleiben.

Das ist eine Obergrenze, kein echtes Ergebnis: Wir haben dem Filter die richtige Datei verraten. In einem echten
Assistenten müsste jemand sie erst bestimmen, zum Beispiel ein Auswahlmenü oder das Modell selbst. Filter auf
die Payload brauchen wir in 5.2 wieder, dort für Rechte: Wer darf welche Abschnitte sehen?
