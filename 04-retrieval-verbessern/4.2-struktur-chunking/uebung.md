# Übung 4.2

Im Video haben wir Struktur-Chunking mit höchstens 300 Zeichen je Stück gemessen. Passt diese Grenze?

Miss Struktur-Chunking mit verschiedenen Höchstlängen: 100, 150, 200, 300 und 500 Zeichen, dazu ganze Abschnitte
ohne Teilen. Gib für jede Variante Treffer@3, MRR und die Trefferquote der Alltagsfragen aus.
Welche Länge findet am besten? Und was bekommt das Sprachmodell dann zu lesen?

Tipp: Du musst `vergleichen.py` nicht kopieren. Importiere das Modul und ersetze die Liste `VARIANTEN`, bevor du
`main()` aufrufst. Ganze Abschnitte bekommst du mit einer sehr großen Grenze, zum Beispiel `10_000`.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
