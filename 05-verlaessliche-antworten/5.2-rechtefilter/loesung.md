# Lösung 5.2

Sechs der acht heiklen Fragen beantwortet das Kapitel Personal:

| Frage | Abschnitt in `personal.md` |
|---|---|
| Wann kann ich in ein höheres Gehaltsband wechseln? | Gehaltsbänder |
| Welche Gehaltsbänder gibt es bei Nordwind? | Gehaltsbänder |
| Wie lange bleibt eine Abmahnung in der Personalakte? | Abmahnungen |
| Darf meine Teamleitung mir eine Abmahnung schreiben? | Abmahnungen |
| Wie lange dauert die Probezeit? | Probezeit |
| Welche Kündigungsfrist habe ich nach der Probezeit? | Kündigungsfristen |

„Was verdient man bei Nordwind?“ und „Gibt es bei Nordwind eine Betriebsrente?“ fehlen: Das Kapitel nennt die
Bänder P1 bis P5, aber keine Beträge, und eine Betriebsrente kommt nicht vor.

[loesung.py](loesung.py) prüft beides, die Personalabteilung und die Rolle „alle“. Ein Sprachmodell braucht es
nicht, nur Qdrant und eine Sammlung, die mit `indexieren.py` aus 5.2 gefüllt ist.

```
uv run python loesung.py
```

Ergebnis bei mir (bge-m3, bge-reranker-v2-m3, etwa 30 Sekunden):

```
Personalabteilung findet ihren Abschnitt: 6 von 6
Mit vergessenen Rechten, zu streng:       0 von 6
Treffer@1 auf 69 Fragen: ohne Filter 0.96, Rolle alle 0.96

Gegenprobe bestanden: Wer darf, findet. Wer nicht darf, verliert nichts.
```

Was man daraus lernt:
- Der Leak-Test fragt: Taucht etwas Verbotenes auf? Ein Filter, der alles sperrt, liefert nie etwas Verbotenes und
  besteht ihn darum immer. Die Gegenprobe fragt umgekehrt: Kommt das Erlaubte an? Daran scheitert er.
- Die zweite Zeile zeigt das. Bekommt die Personalabteilung aus Versehen nur die Rechte der Rolle „alle“, findet sie
  keinen ihrer sechs Abschnitte. Der Leak-Test bliebe trotzdem grün.
- Treffer@1 bleibt bei 0,96. Keine der 69 beantwortbaren Testfragen braucht das Kapitel Personal, also nimmt der
  Filter den normalen Beschäftigten nichts weg.
- Beide Prüfungen gehören zusammen. Zusammen mit dem Leak-Test bilden sie eine Schranke, die ein automatischer
  Testlauf vor jeder Änderung ausführen kann. Darum geht es in 6.3.
