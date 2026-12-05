# Übung 3.3

Prüfe den Richter. Such dir zehn Antworten aus `beispiel/urteile.jsonl` aus und bewerte sie selbst, mit denselben
zwei Noten wie der Richter:

- **korrekt** (1 bis 5): Stimmt jede Aussage mit den Quellen überein, die der Assistent hatte?
- **vollständig** (1 bis 5): Steht alles Wichtige aus der Musterantwort drin?

Lies dazu jeden Fall mit `zeige.py`, zum Beispiel `uv run python zeige.py beispiel/urteile.jsonl 3 12 22`.
Schau dabei möglichst nicht zuerst auf die Noten des Richters.

Schreib deine Noten in eine Datei `handnoten.jsonl`, eine Zeile je Fall:

```json
{"nr": 3, "korrekt": 5, "vollstaendig": 3}
```

Schreib dann ein kleines Skript, das deine Noten mit denen des Richters vergleicht. Wie oft weicht der Richter um zwei
Punkte oder mehr von dir ab? Bei welchen Fällen, und warum?

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
