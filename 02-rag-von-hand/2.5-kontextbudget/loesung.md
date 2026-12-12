# Musterlösung 2.5

Code: [loesung.py](loesung.py). Start in diesem Ordner, mit laufendem Ollama:

```bash
uv run loesung.py
```

Ergebnis bei der Aufnahme (qwen3:8b, Handbuch ohne `einkauf.md`, 42 Stücke):

| Reserve | Verfahren | Stücke | Prompt | bis zur Grenze frei |
|---|---|---|---|---|
| 1.500 | `fuelle` | 36 | 2.544 | 52 |
| 1.500 | `fuelle_luecken` | 36 | 2.544 | 52 |
| 1.700 | `fuelle` | 33 | 2.323 | 73 |
| 1.700 | `fuelle_luecken` | 34 | 2.382 | 14 |

Warum so wenig? Unsere Stücke sind alle ähnlich klein, mit Quellenzeile rund 45 bis 90 Tokens. Passt eins nicht
mehr, passt meist auch das nächste nicht. Bei 1.700 findet `fuelle_luecken` noch ein kurzes Stück („Neue Geräte“),
das in die Lücke passt.

Mehr bringt das Überspringen, wenn die Stücke sehr verschieden groß sind, etwa ganze Abschnitte oder ganze Dateien.
Bedenke aber: Was nachrückt, passt schlechter zur Frage als alles davor. Mehr Text ist nicht automatisch besser.
Darum bleibt `budget.py` beim einfacheren `fuelle`.
