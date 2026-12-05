# Musterlösung 3.3

Code: [loesung.py](loesung.py), meine Handnoten: [loesung-handnoten.jsonl](loesung-handnoten.jsonl).
Start in diesem Ordner, mit deinen eigenen Noten als Argument:

```bash
uv run python loesung.py handnoten.jsonl
```

Ohne Argument vergleicht das Skript meine Handnoten mit dem Richter. Je Fall zählt die größere der beiden
Abweichungen (korrekt oder vollständig). Die Nummer ist die Zeile im Testset, darum `richter[h["nr"] - 1]`.

Ergebnis mit meinen Noten und `beispiel/urteile.jsonl` (`qwen3:8b`, gemessen am 05.12.2026):

| Nr. | Frage (kurz) | Hand | Richter | Warum |
|---|---|---|---|---|
| 3 | gelber Schein | 5 / 3 | 5 / 5 | Der Hinweis „ab dem vierten Tag“ fehlt; der Richter behauptet in der Begründung, er sei da. |
| 27 | erste Klasse, fünf Stunden | 2 / 4 | 5 / 5 | Das „Nein“ am Anfang ist falsch; der Richter übersieht den Widerspruch. |
| 62 | F-31? | 5 / 5 | 5 / 1 | Die Begründung sagt „vollständig“, die Note sagt 1. |
| 70 | Umzug | 5 / 1 | 5 / 5 | „Steht nicht im Handbuch“ ist zu den Quellen korrekt, aber der Sonderurlaub fehlt. |

Vier von zehn Fällen liegen um zwei Punkte oder mehr auseinander. Ich habe die Fälle nicht zufällig gezogen, sondern
auffällige ausgesucht; bei einer Zufallsstichprobe wären es weniger. Trotzdem zeigt das Ergebnis: Ein kleines Modell
als Richter liefert brauchbare Mittelwerte, aber einzelne Urteile musst du lesen.

Was du dagegen tun kannst:

- Den Auftrag nach dem Lesen solcher Fälle schärfen und danach wieder mit deinen Handnoten vergleichen.
- Ein stärkeres Modell als Richter nehmen als für den Assistenten.
- Bei Unterschieden zwischen zwei Läufen nicht nur den Mittelwert vergleichen, sondern wie in `vergleiche.py` zählen,
  welche Urteile sich verändert haben.
