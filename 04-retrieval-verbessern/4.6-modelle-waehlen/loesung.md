# Lösung 4.6

## Aufgabe 1: Das richtige Gewicht für Qwen3

Die Musterlösung steht in [loesung.py](loesung.py). Qdrant muss laufen und die Sammlung `handbuch-qwen3-0.6b` aus
dem Video da sein (`uv run python indexieren.py --modell qwen3-0.6b`). Der Lauf schreibt sechs Läufe
(`qwen3-gewicht-0.5` bis `qwen3-gewicht-1.0`) ins Protokoll und vergleicht jeden mit „nur dicht“.

```
uv run python loesung.py
```

Ergebnis bei mir (69 Fragen):

```
Gewicht   Treffer@1    MRR  gegen nur dicht: besser / schlechter  Urteil
0.5            0.83   0.88                     6 / 7            kann Zufall sein
0.6            0.84   0.90                     6 / 6            kann Zufall sein
0.7            0.84   0.90                     4 / 4            kann Zufall sein
0.8            0.83   0.89                     2 / 3            kann Zufall sein
0.9            0.81   0.88                     2 / 3            kann Zufall sein
1.0            0.83   0.89                     0 / 0            kein Unterschied
```

Bei keinem Gewicht hilft BM25 Qwen3 messbar; Treffer@1 bleibt zwischen 0,81 und 0,84. Bei bge-m3 hob dasselbe
BM25 Treffer@1 von 0,87 auf 0,91. Das Gewicht der Hybrid-Suche gehört also zum Modell: Wer das Modell wechselt, misst
auch das Gewicht neu. Und der Abstand zwischen bge-m3 hybrid (0,91) und Qwen3 liegt nicht am Gewicht.

## Aufgabe 2: Qwen3 hinter einer Schnittstelle

```
ollama pull qwen3-embedding:0.6b
EMBED_MODEL=qwen3-embedding:0.6b uv run python api_modell.py qwen3-ollama
EMBED_MODEL=qwen3-embedding:0.6b \
  EMBED_ANWEISUNG=$'Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery:' \
  uv run python api_modell.py qwen3-ollama-anweisung
uv run python vergleiche.py qwen3 qwen3-ollama
uv run python vergleiche.py qwen3 qwen3-ollama-anweisung
```

Ergebnis bei mir:

| Lauf | Treffer@1 | MRR | gegen `qwen3`: besser / schlechter | Urteil (Treffer@1) |
|---|---|---|---|---|
| `qwen3-ollama`, ohne Anweisung | 0,81 | 0,86 | 0 / 10 | kann Zufall sein |
| `qwen3-ollama-anweisung` | 0,83 | 0,89 | 0 / 1 | kein Unterschied |

Ohne Anweisung landet der richtige Abschnitt bei zehn Fragen weiter unten, bei keiner weiter oben. Treffer@1 sinkt
dabei nur um zwei Punkte, und der Bootstrap schaut nur auf Treffer@1; die MRR zeigt den Verlust deutlicher (0,89 →
0,86). Der Grund: Die Schnittstelle kennt keine Anweisung. `encode_query` aus sentence-transformers setzt sie vor jede
Frage, beim Server musst du das selbst tun.

Mit der Anweisung ist das Ergebnis fast gleich: 68 Fragen auf demselben Platz, eine einen Platz anders. Ganz gleich
kann es nicht sein, denn Ollama hält das Modell mit 8 Bit je Parameter (Q8_0), sentence-transformers mit 16 Bit.
Das ist dieselbe Idee wie die Quantisierung aus Teil 6, diesmal bei den Parametern des Modells statt bei den
Vektoren.

Die Lehre: Derselbe Modellname heißt nicht dasselbe Ergebnis. Wer ein Modell über einen anderen Weg nutzt, lokal oder
bei einem Anbieter, misst es mit dem Testset nach.
