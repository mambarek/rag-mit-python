# Übung 5.2

Der Leak-Test prüft, dass nichts Verbotenes auftaucht. Ob die Richtigen noch finden, was sie brauchen, prüft er
nicht. Diese Gegenprobe haben wir im Video von Hand gemacht, mit einer einzigen Frage. Mach sie automatisch.

1. Schreibe `gegenprobe.py`. Lege für die heiklen Fragen aus `leak_test.py` fest, welcher Abschnitt in
   `handbuch/personal.md` sie beantwortet. Zwei der acht Fragen beantwortet das Kapitel nicht, die lässt du weg.
2. Suche als Rolle „personal“ und prüfe bei jeder Frage: Steht der richtige Abschnitt unter den drei Quellen?
3. Prüfe außerdem, dass die Rolle „alle“ nichts verliert: Treffer@1 auf den beantwortbaren Fragen aus
   `testset.jsonl`, einmal ohne Filter und einmal mit der Rolle „alle“.
4. Lass das Skript wie `leak_test.py` mit `SystemExit` enden, wenn eine der beiden Prüfungen scheitert.
5. Ein Filter, der alles sperrt, besteht jeden Leak-Test. Warum scheitert er an deiner Gegenprobe? Probier es aus:
   Gib der Personalabteilung testweise nur die Rechte der Rolle „alle“.

Tipp: Die Funktion `lecks` in `leak_test.py` zeigt, wie du an die drei Quellen kommst. Für Treffer@1 zählt nur die
erste. Ein Stück `s` passt zu einer Quelle aus dem Testset, wenn `f"{s.quelle}#{s.abschnitte[0]}"` in deren Liste
`quellen` steht, wie in 4.3 und 4.4.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
