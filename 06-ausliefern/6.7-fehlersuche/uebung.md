# Übung 6.7

Im Video hast du einige der nicht bestandenen Fälle gelesen. Drei weitere liest du jetzt selbst: Wo liegt jeweils der
erste Fehler, und welche Änderung würde nicht nur diesen einen Fall reparieren?

Vorbereitung:
1. Deine `.env` aus 6.1 (Vorlage in `.env.example`), Ollama mit qwen3:8b wie im Video.
2. Alle Befehle laufen im Ordner dieser Lektion.
3. Stand wie am Ende von Teil 5: das korrigierte Testset (`cp korrektur/testset.jsonl testset.jsonl`) und
   `assistent.py` ohne die Änderung aus Teil 6 (`git checkout -- assistent.py`). Dann gelten die Nummern und Zahlen
   der Lösung.

Aufgaben:
1. Speichere Referenz und Lauf in einem Durchgang: `uv run python schranke.py --referenz --lauf lauf_vorher.json`
   (rund fünf Minuten). Nach jeder Änderung am Testset brauchst du eine neue Referenz, eine alte passt sonst nicht
   mehr. Hast du Teil 5 mitgemacht und seitdem nichts geändert, hast du beides schon. Dann
   `uv run python fehlersuche.py --alle lauf_vorher.json`.
2. Nimm drei Fälle aus der Tabelle, die im Video nicht gelesen wurden, zum Beispiel die Fragen 51, 59 und 76. Fällt
   einer davon bei dir nicht durch, nimm einen anderen. Prüfe jeden einzeln: `uv run python fehlersuche.py 59`.
3. Bestimme für jeden Fall die Schicht mit dem ersten Fehler. Lies dazu die Antwort, die Belege und die Quelle im
   Handbuch. Stimmt das, was der Code sagt, mit dem überein, was du liest? Ist der Test vielleicht zu streng?
4. Schlage für jeden Fall eine Änderung vor, die eine ganze Gruppe von Fällen trifft, nicht nur diesen einen.
5. Probiere eine davon aus, zum Beispiel eine geänderte Zeile in `REGELN` in `assistent.py`. Miss sie mit
   `uv run python schranke.py --lauf lauf_nachher.json` und vergleiche:
   `uv run python schranke.py --vergleiche lauf_vorher.json lauf_nachher.json`.
6. Frage zum Nachdenken: Welche Fragen werden besser, welche schlechter? Was kostet die Änderung an Länge und Zeit,
   und würdest du sie behalten?

Danach machst du die Änderung an `assistent.py` wieder rückgängig.

Tipp zu 5: Ohne Änderung gibt derselbe Lauf bei uns Wort für Wort dieselben Antworten. Jede Änderung am Prompt
verschiebt aber auch Fragen, die mit ihr nichts zu tun haben. Eine einzelne Frage, die kippt, ist darum noch kein
Beweis. Lies die Antworten der Fragen, die sich ändern, und schau auch auf die Fragen, die „gleich“ bleiben: Eine
halbe Antwort, die zu „Das steht nicht im Handbuch“ wird, zählt `--vergleiche` nicht als schlechter.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
