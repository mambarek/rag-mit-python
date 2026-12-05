# Übung 4.3

Im Video bekommt die dichte Suche 80 Prozent Gewicht und BM25 20 Prozent. Woher kommt diese Zahl, und wie
empfindlich ist sie?

1. Miss die gewichtete Hybrid-Suche für alle Gewichte von 0,0 bis 1,0 in Schritten von 0,1. Gib Treffer@3 und
   MRR für Kennung, umformuliert, alltag und gesamt aus. Bei 0,0 ist es reines BM25, bei 1,0 reine dichte Suche.
2. Schalte die Stoppwörter aus und miss noch einmal. Was passiert mit den Alltagsfragen?

Tipp: `gewichtet()` aus `hybrid.py` hat einen Parameter `gewicht`. `platz()` und die Arten findest du in
`vergleichen.py`. Die Stoppwörter schaltest du aus, indem du `bm25.STOPPWOERTER` durch eine leere Menge ersetzt und
danach eine neue `Suche` anlegst.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
