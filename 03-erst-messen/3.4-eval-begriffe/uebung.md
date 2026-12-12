# Übung 3.4 (optional, braucht die Pakete aus Teil 2)

Die Prompts von Faithfulness sind englisch, mit englischen Beispielen. Unsere Antworten sind deutsch. Liegt es
daran, dass der Richter beim Zerlegen und Prüfen Fehler macht?

ragas kann die Beispiele eines Prompts übersetzen lassen, vom Richter-Modell selbst:

```python
neuer_prompt = await prompt.adapt(target_language="german", llm=llm)
```

Die Anweisung bleibt dabei englisch, nur die Beispiele werden deutsch.

1. Lege eine Faithfulness-Metrik an wie in `mit_ragas.py` und übersetze die Beispiele ihrer beiden Prompts:
   `statement_generator_prompt` (zerlegen) und `nli_statement_prompt` (prüfen). Sieh dir ein übersetztes Beispiel
   an (`prompt.examples`): Ist die Übersetzung brauchbar?
2. Miss Faithfulness damit für alle 74 Antworten, wie in `mit_ragas.py` ohne Zitatnummern. Das dauert etwa acht
   Minuten.
3. Vergleiche Fall für Fall mit `beispiel/ragas.jsonl`: Wie viele Fälle liegen höher, wie viele niedriger? Die
   Funktion `veraendert` aus `nebeneinander.py` hilft dir. Lies zwei Fälle, die sich geändert haben, selbst nach
   (`uv run python ../3.3-antworten/zeige.py ../3.3-antworten/beispiel/urteile.jsonl Nr`): Welches Urteil stimmt?

Würdest du die deutschen Beispiele behalten? Woran machst du das fest?

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
