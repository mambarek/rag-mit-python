# Lösung 4.11

Alle Läufe mit den acht Gesetzen und den 64 Fragen aus 4.9, mit den Paragraphen aus 4.10 („Struktur 512“) und mit den
mitgelieferten HyDE-Absätzen aus `umbauten.jsonl`. Gesucht wird nur mit BM25, ohne Zufall: Die Zahlen sind auf jedem
Rechner gleich. Das Urteil ist derselbe Bootstrap wie in 4.5.

## Der Code

```
uv run python loesung.py
```

- `bester_score()` holt je Frage den höchsten BM25-Score ohne Umbau. Er misst, wie gut das beste Stück zur Frage passt.
  Ist er niedrig, hat BM25 kaum gleiche Wörter gefunden: Die Suche ist unsicher.
- `schwellen()` legt drei Schwellen mit `numpy.quantile`: Ein Viertel, die Hälfte und drei Viertel der Fragen liegen
  darunter.
- `kaskade()` nimmt je Frage die Rangliste mit HyDE, wenn die Frage unter der Schwelle liegt, sonst die ohne Umbau.
  Beide Ranglisten kommen aus `vergleich.WEGE`, also genau aus den Wegen „BM25“ und „BM25 HyDE“ im Video.
- `zeilen()` bewertet jede Kaskade mit derselben Lieferregel wie im Video und vergleicht den MRR mit dem Bootstrap:
  gegen „ohne Umbau“ und gegen „HyDE immer“. Die Spalte „Aufrufe“ zählt, wie oft das Sprachmodell einen HyDE-Absatz
  schreiben müsste.
- `gewinn_je_viertel()` teilt die Fragen an denselben Schwellen in vier Viertel, das unsicherste zuerst, und rechnet je
  Viertel aus, um wie viel der MRR mit HyDE steigt oder fällt.

## Ergebnis

```
Weg                Aufrufe   MRR  gegen ohne             gegen immer
BM25 ohne Umbau          0  0.39                         -0.16 hält
Kaskade 25 %            16  0.50  +0.10 hält             -0.05 kann Zufall sein
Kaskade 50 %            32  0.53  +0.14 hält             -0.02 kann Zufall sein
Kaskade 75 %            48  0.57  +0.18 hält             +0.02 kann Zufall sein
HyDE immer              64  0.55  +0.16 hält
MRR-Gewinn durch HyDE je Viertel, unsicherstes zuerst: +0.42 +0.12 +0.19 -0.09
```

## Antworten

**Wie viele Aufrufe brauchst du für den größten Teil des Gewinns?** Weniger als gedacht. HyDE bei jeder Frage hebt den
MRR von 0,39 auf 0,55 und kostet 64 Aufrufe. Schon mit einem Viertel der Aufrufe (16) steigt er auf 0,50, das sind fast
zwei Drittel des Gewinns. Mit der Hälfte (32) sind es 0,53, mit drei Vierteln (48) 0,57, im Mittel sogar etwas mehr
als bei jeder Frage. Gegen „HyDE immer“ konnten wir bei keiner Schwelle einen Unterschied zeigen. Für die Wartezeit
heißt das: Ein HyDE-Absatz dauert bei uns rund 8 Sekunden. Baut die Kaskade nur bei der Hälfte der Fragen um, wartet
eine Frage im Mittel rund 4 Sekunden weniger.

**Gewinnen die unsicheren Fragen mehr als die sicheren?** Ja, deutlich. Im unsichersten Viertel steigt der MRR um
0,42, in den beiden mittleren um 0,12 und 0,19. Im sichersten Viertel sinkt er sogar um 0,09. Darum liegt die Kaskade
mit drei Vierteln etwas über „HyDE immer“: Sie lässt genau die Fragen in Ruhe, bei denen HyDE eher schadet. Eine
Vermutung zum Grund: Wo BM25 schon ein Stück mit vielen gleichen Wörtern gefunden hat, bringt der HyDE-Absatz vor allem
weitere Wörter mit, und die schieben andere Stücke nach vorn. Bedenke: Jedes Viertel hat nur 16 Fragen.

**Was du daraus mitnimmst:** Ein teurer Umbau muss nicht bei jeder Frage laufen. Ein billiges Signal aus der Suche
selbst, hier der beste BM25-Score, sagt schon gut, wo er sich lohnt. Aber die Schwelle haben wir an denselben 64 Fragen
gewählt, an denen wir messen; das Ergebnis ist darum eher zu günstig. Ein BM25-Score hängt außerdem an deinen
Dokumenten und an der Länge der Frage, die Zahl lässt sich nicht übertragen. Im Projekt wählst du die Schwelle an
anderen Fragen und prüfst sie dann am Testset. Wenn du weitermachen willst: Probier dasselbe bei der dichten Suche,
mit dem höchsten Kosinus ohne Umbau als Signal. Hilft HyDE dort den unsicheren Fragen auch mehr?
