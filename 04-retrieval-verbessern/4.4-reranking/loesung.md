# Lösung 4.4

Die Musterlösung steht in [loesung.py](loesung.py). Qdrant muss laufen und `indexieren.py` einmal gelaufen sein.
Der Lauf dauert etwa eine Minute.

```
uv run python loesung.py
```

Ergebnis bei mir (bge-m3, bge-reranker-v2-m3, Apple M1 Max). „dabei“ heißt: Der richtige Abschnitt steht unter den
Kandidaten der Hybrid-Suche.

| Kandidaten | dabei | Treffer@1 | MRR | alltag Treffer@1 | ms je Frage |
|---|---|---|---|---|---|
| 3 | 0,94 | 0,93 | 0,94 | 0,72 | 39 |
| 5 | 0,96 | 0,94 | 0,96 | 0,78 | 53 |
| **10** | **1,00** | **0,96** | **0,97** | **0,83** | **94** |
| 20 | 1,00 | 0,96 | 0,97 | 0,83 | 168 |
| 47 (alle) | 1,00 | 0,94 | 0,96 | 0,83 | 366 |

Der Reranker kann nur umordnen, was die erste Suche geliefert hat. Bei 3 oder 5 Kandidaten fehlt der richtige
Abschnitt manchmal ganz, dann hilft auch der beste Reranker nicht. Ab 10 ist er immer dabei, mehr Kandidaten
kosten nur noch Zeit: Die Zeit wächst fast gleichmäßig mit der Anzahl, weil der Cross-Encoder jedes Paar einzeln
liest. Bei allen 47 wird eine Frage sogar schlechter, weil mehr falsche Kandidaten mitspielen.

Bei uns ist 10 also eine gute Wahl. Bei größeren Dokumentmengen steht der richtige Abschnitt seltener so weit oben;
dann lohnen sich 20 bis 50 Kandidaten. Miss das mit deinem eigenen Testset, und denk daran: Die Zahl ist hier am
Testset ausgesucht (siehe Lösung 4.3).
