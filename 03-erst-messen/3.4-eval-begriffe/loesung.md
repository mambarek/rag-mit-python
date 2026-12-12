# Musterlösung 3.4

Code: [loesung.py](loesung.py). Er hat dieselbe Kopfzeile wie `mit_ragas.py` und läuft darum in derselben Umgebung.
Start in diesem Ordner:

```bash
uv run loesung.py
```

`auf_deutsch` lässt die Beispiele beider Prompts vom Richter-Modell übersetzen und setzt die neuen Prompts in die
Metrik ein. `faithfulness` misst wie `mit_ragas.py` alle 74 Antworten ohne Zitatnummern, nur mit Faithfulness. Am Ende
vergleicht `drucke_veraendert` aus `nebeneinander.py` Fall für Fall mit `beispiel/ragas.jsonl`, auf zwei Stellen.

Ergebnis (`qwen3:8b`, gemessen am 12.12.2026, gut sieben Minuten):

```text
Beispiel jetzt: Er war ein deutscher geborener theoretischer Physiker, der ...

 1 direkt       1.0
 2 direkt       1.0
 3 umformuliert 0.5
…
74 alltag       0.67

Beispiellauf (englische Beispiele) gegen deutsche Beispiele:
faithfulness: Mittel 0.79 -> 0.80
höher: 7 (Nr. 9 14 23 39 58 69 74)
niedriger: 6 (Nr. 6 22 54 60 67 73)
gleich: 61
```

Das Mittel steigt nur um 0,01. Fall für Fall sieht es anders aus. Höher werden fünf richtige Antworten (9, 14, 23,
69, 74), aber auch zwei falsche (39 und 58, Richter-Note 1). Niedriger werden vier richtige Antworten (6, 54, 67, 73),
Fall 22 (Note 4) und die falsche Antwort 60. Sechs Änderungen gehen in die richtige Richtung, sechs in die falsche:
Deutsche Beispiele sind hier kein Gewinn. Schon die erste Zeile zeigt, warum: Das Modell übersetzt „German-born“ mit
„ein deutscher geborener“.

Was du daraus lernst:

- Übersetzt werden nur die Beispiele; die Anweisung bleibt englisch. Die Übersetzung macht dasselbe kleine Modell, das
  danach urteilt. Lies sie, bevor du ihr traust.
- Ein besseres Mittel heißt nicht, dass die einzelnen Urteile besser sind. Erst die Fälle, die sich geändert haben,
  zeigen, ob die Änderung hilft.
- Wie in 3.3: Jede Änderung am Richter verschiebt auch Urteile, die vorher stimmten. Prüfe sie an deinen Handnoten.
