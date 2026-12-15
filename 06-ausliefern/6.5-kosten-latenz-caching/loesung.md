# Lösung 6.5

Gemessen mit qwen3:4b-instruct-2507-q4_K_M und qwen3:8b lokal über Ollama, bge-m3, bge-reranker-v2-m3, Qdrant
lokal, mit der Referenz aus dem Video. Deine Zahlen können etwas abweichen, vor allem die Zeiten.

## 1. Der Satz in den Regeln

In `assistent.py` ändert sich in `REGELN` die dritte Zeile:

```python
REGELN = """Du beantwortest Fragen zum Handbuch der Nordwind GmbH.
belege: Kopiere die Sätze aus den Quellen, die die Frage beantworten, wörtlich.
Jeden Satz einzeln, als eigenen Eintrag, ohne Quellennummer wie [1]. Gibt es keinen, bleibt die Liste leer.
im_handbuch: true nur, wenn die Belege genau die gefragte Sache regeln,
nicht nur eine ähnliche.
antwort: höchstens zwei kurze Sätze aus den Quellen, mit Quellennummer wie [1].
Bei false bleibt sie leer."""
```

Die Zeile wird länger als üblich. Brich sie nicht um: Ein Zeilenumbruch statt eines Leerzeichens ist für das Modell
ein anderer Prompt, und deine Zahlen wären nicht mehr vergleichbar.

Nebenbei: Mit den Regeln ändert sich auch der Stand aus `cache.py`. Alle Einträge im Antwort-Cache gelten damit
nicht mehr, genau wie nach einer Änderung am Handbuch.

## 2. Hält das 4b-Modell jetzt die Schranke?

```
                              bestanden    Form   ms je   Median  gegen die Referenz
                                         falsch   Token            besser schlechter
qwen3:4b-instruct-2507-q4_K_M     53/86      15    13,6    1,2 s        8         19
  schlechter: 2, 3, 6, 8, 20, 21, 25, 27, 28, 35, 41, 50, 57, 58, 61, 62, 63, 66, 73
qwen3:8b                          65/86       5    22,3    2,2 s        6          5
  schlechter: 3, 13, 44, 58, 61
```

Im Video stand das 4b-Modell bei 35 von 86, mit 35 Antworten „Form falsch“ und 36 schlechter als die Referenz.

- Der Satz wirkt: „Form falsch“ fällt von 35 auf 15, bestanden steigt von 35 auf 53. Gegen sich selbst vorher sind
  26 Antworten besser und 8 schlechter.
- Die Schranke hält es trotzdem nicht: 19 Fragen, die qwen3:8b richtig beantwortet, beantwortet das 4b-Modell
  falsch. Die Schranke ist rot, und 19 Verluste liest man nicht weg.

## 3. Was derselbe Satz mit qwen3:8b macht

qwen3:8b besteht 65 statt 64 Fragen. Das sieht nach einem Gewinn aus, aber dahinter stehen 6 Antworten, die besser
wurden, und 5, die schlechter wurden. Die Schranke ist auch für qwen3:8b rot. Die fünf Verluste:

- **Dreimal die Form (13, 44, 61).** Das Modell schreibt den Beleg nicht mehr wörtlich ab. Ein Beispiel mit
  `uv run python modelle.py --roh qwen3:8b 61`:

  ```
  Frage 61: Was kostet es, wenn die Karte weg ist?
  belege:      ['Die Ersatzkarte kostet 15 Euro.']
  im_handbuch: True
  antwort:     Die Ersatzkarte kostet 15 Euro. [1]
  belegt: nein → gezeigt: Das steht nicht im Handbuch.
  ```

  Im Handbuch steht „Eine Ersatzkarte kostet 15 Euro.“ Ein Wort anders, und die wörtliche Prüfung aus 5.1 lehnt ab.
- **Einmal fehlt ein Teil (58).** „Du musst mindestens zwei Wochen vorher sagen …“: Die Teamleitung fehlt.
- **Einmal ist die neue Antwort eher besser (3).** Auf „Muss ich den gelben Schein abgeben?“ antwortet es jetzt
  „Nein, du musst den gelben Schein nicht abgeben. Die Personalabteilung ruft die elektronische Krankmeldung
  selbst …“. Das steht so im Handbuch. Das Testset erwartet aber das Stichwort „vierten Tag“ aus der alten Antwort.

## 4. Würdest du den Satz behalten?

Für das 4b-Modell reicht er nicht. Für qwen3:8b bringt er nichts und kostet fünf Antworten, die vorher stimmten.
Wir würden ihn also nicht ausliefern.

Wer ihn trotzdem will, liest zuerst die Verluste, wie hier in Teil 3. Eine der fünf zeigt dabei auch eine Lücke im
Testset: Die Frage zum gelben Schein verlangt ein Stichwort, das eine gute Antwort nicht braucht. Erst wenn jeder
Verlust erklärt ist, legst du mit `uv run python schranke.py --referenz` eine neue Referenz an. Ab dann vergleicht
die Schranke jede weitere Änderung mit dem neuen Stand.

Wie empfindlich die Antworten sind, zeigt der Vergleich mit 6.3: Bei gleichem Prompt änderte sich dort keine der 86
Antworten. Hier reicht ein Satz, und elf Antworten wechseln.

Danach machst du die Änderung an `REGELN` wieder rückgängig.
