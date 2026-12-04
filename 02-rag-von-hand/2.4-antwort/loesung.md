# Musterlösung 2.4

Code: [loesung.py](loesung.py). Start in diesem Ordner:

```bash
uv run python loesung.py
```

Die Funktion liefert Paare aus Nummer und Quelle, damit die Nummern zur Antwort passen.
Einbau in `rag.py`: Antwort in der Variablen `antwort` speichern und die Quellenschleife ersetzen durch
`for n, (wert, a) in zitierte(antwort, treffer):`, ohne `enumerate`.
