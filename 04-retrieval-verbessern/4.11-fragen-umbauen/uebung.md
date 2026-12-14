# Übung 4.11

Die Aufgabe läuft im Ordner der Lektion und braucht weder Qdrant noch ein Sprachmodell: Die HyDE-Absätze liegen in
`umbauten.jsonl`, gesucht wird mit BM25.

## Aufgabe: Nur umbauen, wenn die Suche unsicher ist

Im Video hat HyDE der Stichwortsuche viel gebracht, aber jeder HyDE-Absatz kostet einen Aufruf ans Sprachmodell und
mehrere Sekunden. Eine Kaskade spart: Erst suchen wir ohne Umbau. Nur wenn die Suche unsicher ist, bauen wir die Frage
um und suchen noch einmal.

1. Bau je Frage zwei Ranglisten: „BM25“ (ohne Umbau) und „BM25 HyDE“ (Frage und HyDE-Absatz). Beide Wege stehen in
   `vergleich.WEGE`; das Objekt `vergleich.Suche()` liest die Gesetze, die Fragen und die Umbauten.
2. Woran erkennt man eine unsichere Suche? Nimm den höchsten BM25-Score ohne Umbau (`Suche.woerter(frage)` gibt alle
   Scores). Ist er niedrig, passt kein Stück gut zur Frage.
3. Setz die Schwelle so, dass ein Viertel, die Hälfte und drei Viertel der Fragen darunter liegen (`numpy.quantile`).
   Unter der Schwelle nimmst du die Liste mit HyDE, sonst die ohne.
4. Bewerte jede Kaskade mit `vergleich.V10.bewerte()` und vergleiche den MRR mit `vergleich.V10.vergleiche()`: gegen
   „ohne Umbau“ und gegen „HyDE immer“. Zähl die Aufrufe ans Sprachmodell.

Wie viele Aufrufe brauchst du für den größten Teil des Gewinns? Und gewinnen die unsicheren Fragen mehr als die
sicheren?

Achtung: Wir wählen die Schwelle an denselben 64 Fragen, an denen wir messen. Das Ergebnis ist darum eher zu günstig.
Im Projekt wählt man die Schwelle an anderen Fragen und prüft sie dann am Testset.

Die Lösung steht in `loesung.md`, der Code in `loesung.py`.
