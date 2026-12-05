# Musterlösung 3.1

Code: [loesung.py](loesung.py). Start in diesem Ordner:

```bash
uv run python loesung.py vorschlaege.jsonl
uv run python loesung.py
```

`woerter` sammelt alle Wörter ab vier Buchstaben als Menge (`set`), klein geschrieben mit `casefold`.
Die Schnittmenge `&` mit den Wörtern der Quelle, geteilt durch die Zahl der Wörter in der Frage, ergibt den Anteil.

Bei den Vorschlägen für das ganze Handbuch meldet die Prüfung etwa jede sechste Frage. Im Testset fand sie eine Frage,
die als „umformuliert“ eingetragen war, aber 86 Prozent ihrer Wörter aus der Quelle übernimmt
(„Sind Flüge innerhalb Deutschlands …“). Sie steht jetzt als „direkt“ im Testset.

Die Grenze ist eine Faustregel. Sehr kurze Fragen wie „Wer schreibt eine Abmahnung?“ erreichen schnell 67 Prozent,
weil nur drei Wörter zählen. Eine Warnung heißt also: anschauen, nicht automatisch löschen.
