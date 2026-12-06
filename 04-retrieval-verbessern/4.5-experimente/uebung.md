# Übung 4.5

In 4.3 haben wir das Gewicht der Hybrid-Suche auf 0,8 gesetzt, ausgesucht am Testset. Ist 0,8 wirklich besser als
die Nachbarn?

1. Lass für die Gewichte 0,5, 0,6, 0,7, 0,9 und 1,0 je einen Lauf mit `experiment.py` laufen, jeden mit eigenem
   Namen. Den Lauf mit 0,8 hast du schon aus dem Video (`hybrid`).
2. Schau dir mit `uebersicht.py` alle Läufe an.
3. Vergleiche jeden Lauf mit `vergleiche.py` gegen `hybrid`. Welche Unterschiede halten, welche können Zufall sein?
4. Was heißt das für die Wahl des Gewichts?

Tipp: `uv run python experiment.py gewicht-0.6 --gewicht 0.6` legt einen Lauf an. Wer lieber Python schreibt: Die
Funktionen `messe()` und `protokolliere()` aus `experiment.py` und `bootstrap()` aus `vergleiche.py` lassen sich auch
in einer eigenen Schleife benutzen.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
