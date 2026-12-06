# Übung 4.4

Im Video ordnet der Reranker die ersten 10 Kandidaten der Hybrid-Suche neu. Warum gerade 10?

1. Miss Treffer@1, MRR und die Zeit je Frage für 3, 5, 10, 20 und alle 47 Kandidaten.
2. Zähle für jede Anzahl, wie oft der richtige Abschnitt überhaupt unter den Kandidaten steht. Was sagt dir
   diese Zahl über die Grenze des Rerankers?
3. Welche Anzahl würdest du nehmen, und warum?

Tipp: `neu_ordnen()` aus `rerank.py` hat einen Parameter `anzahl`. `platz()` und das Testset findest du in
`vergleichen.py`. Die Zeit misst du mit `time.perf_counter()` wie dort.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
