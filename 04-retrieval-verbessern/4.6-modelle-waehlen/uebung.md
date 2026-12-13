# Übung 4.6

## Aufgabe 1: Das richtige Gewicht für Qwen3

Im Video ist bge-m3 mit der Hybrid-Suche gestiegen, Qwen3 aber nicht. Das Gewicht 0,8 haben wir in 4.3 für bge-m3
ausgesucht. Hilft Qwen3 vielleicht ein anderes Gewicht?

1. Lass für Qwen3 (`--modell qwen3-0.6b`) Läufe mit den Gewichten 0,5, 0,6, 0,7, 0,8 und 0,9 laufen, jeden mit
   eigenem Namen. Den Lauf nur dicht (`qwen3`, Gewicht 1,0) hast du schon aus dem Video.
2. Vergleiche jeden Lauf mit `vergleiche.py` gegen `qwen3`. Hilft BM25 bei irgendeinem Gewicht?
3. Was heißt das, wenn du das Modell wechselst?

Tipp: `uv run python experiment.py qwen3-gewicht-0.6 --modell qwen3-0.6b --gewicht 0.6` legt einen Lauf an.

## Aufgabe 2: Qwen3 hinter einer Schnittstelle

Ollama bietet auch Qwen3-Embedding an. Miss es mit `api_modell.py` und vergleiche mit dem Lauf `qwen3` aus dem
Video, bei dem sentence-transformers das Modell selbst geladen hat.

1. Hol das Modell: `ollama pull qwen3-embedding:0.6b` (gut 0,6 GB).
2. Starte `api_modell.py` mit `EMBED_MODEL=qwen3-embedding:0.6b` und einem eigenen Namen für den Lauf.
3. Vergleiche mit `qwen3`. Was fehlt? Denk an `encode_query` aus Teil 2.
4. Setz die Anweisung über `EMBED_ANWEISUNG` selbst davor und miss noch einmal. Wie nah kommst du an `qwen3`?

Tipp: Die Anweisung von Qwen3 lautet
`Instruct: Given a web search query, retrieve relevant passages that answer the query` und danach in einer neuen
Zeile `Query:`. In zsh und bash schreibst du den Zeilenumbruch mit `$'...\n...'`.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
