# Lösung 4.2

Die Musterlösung steht in [loesung.py](loesung.py). Qdrant muss laufen (`docker compose up -d` im Kursordner).

```
uv run python loesung.py
```

Ergebnis bei mir (bge-m3, Qdrant 1.20.3):

| Variante | Stücke | Ø Zeichen | Treffer@3 | MRR | alltag |
|---|---|---|---|---|---|
| Struktur 100 | 117 | 79 | 0.97 | 0.95 | 0.89 |
| Struktur 150 | 93 | 110 | 0.94 | 0.92 | 0.78 |
| Struktur 200 | 67 | 153 | 0.94 | 0.91 | 0.78 |
| Struktur 300 | 47 | 199 | 0.93 | 0.91 | 0.78 |
| Struktur 500 | 45 | 206 | 0.93 | 0.91 | 0.78 |
| Struktur ganze Abschnitte | 45 | 206 | 0.93 | 0.91 | 0.78 |

Am besten findet die kleinste Grenze: Mit 100 Zeichen ist fast jedes Stück ein einzelner Satz, und Treffer@3 steigt
auf 0,97. Ab 300 Zeichen ändert sich nichts mehr, weil fast alle Abschnitte im Handbuch kürzer sind.

Aber: Ein einzelner Satz ist oft zu wenig Kontext für die Antwort. Bei drei Stücken bekommt das Modell nur drei
Sätze. Bei so kleinen Unterschieden (69 Fragen) ist außerdem viel Zufall dabei. Den Ausweg sehen wir später:
klein suchen, aber den ganzen Abschnitt an das Modell geben.
