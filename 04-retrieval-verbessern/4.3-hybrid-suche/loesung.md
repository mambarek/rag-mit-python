# Lösung 4.3

Die Musterlösung steht in [loesung.py](loesung.py). Qdrant muss laufen und `indexieren.py` einmal gelaufen sein.
Der Lauf dauert etwa eine Minute.

```
uv run python loesung.py
```

Ergebnis bei mir (bge-m3, Qdrant 1.20.3), Treffer@3 / MRR:

| Gewicht dicht | kennung | umformuliert | alltag | gesamt |
|---|---|---|---|---|
| 0,0 (nur BM25) | 1,00 / 1,00 | 0,61 / 0,59 | 0,56 / 0,51 | 0,77 / 0,73 |
| 0,5 | 1,00 / 1,00 | 0,89 / 0,86 | 0,78 / 0,76 | 0,91 / 0,89 |
| 0,6 | 1,00 / 1,00 | 1,00 / 0,88 | 0,78 / 0,78 | 0,94 / 0,91 |
| 0,7 | 1,00 / 1,00 | 1,00 / 0,94 | 0,78 / 0,78 | 0,94 / 0,92 |
| **0,8** | **1,00 / 1,00** | **1,00 / 0,97** | **0,78 / 0,79** | **0,94 / 0,94** |
| 0,9 | 1,00 / 0,90 | 1,00 / 0,97 | 0,78 / 0,79 | 0,94 / 0,93 |
| 1,0 (nur dicht) | 0,80 / 0,84 | 1,00 / 0,97 | 0,78 / 0,73 | 0,93 / 0,91 |

Zwischen 0,6 und 0,9 liegen die Werte dicht beieinander. Das Gewicht ist also nicht empfindlich, 0,8 ist knapp
vorn. Vorsicht: Wir haben das Gewicht am Testset ausgesucht. Je mehr man am Testset dreht, desto besser sehen die
Zahlen aus, ohne dass der Assistent bei neuen Fragen besser wird. Darum gehören wenige, robuste Stellschrauben
zum Vorgehen, und für die endgültige Wahl ein zweites Testset, das man vorher nicht anschaut.

Ohne Stoppwörter wird BM25 deutlich schlechter, bei den Alltagsfragen von 0,56 auf 0,44. Wörter wie „und“, „die“
oder „du“ stehen in zwei Dritteln bis fast allen der 47 Stücke und verwässern den Score. Bei 0,8 fällt das kaum auf (gesamt 0,94 / 0,93),
weil die dichte Suche den Großteil trägt.
