# Lösung 4.5

Die Musterlösung steht in [loesung.py](loesung.py). Qdrant muss laufen und `indexieren.py` einmal gelaufen sein.
Der Lauf dauert etwa eine halbe Minute und schreibt sechs Läufe (`gewicht-0.5` bis `gewicht-1.0`) ins Protokoll.

```
uv run python loesung.py
```

Ergebnis bei mir (bge-m3, 69 Fragen). „besser / schlechter“ zählt die Fragen, bei denen der richtige Abschnitt
gegenüber 0,8 weiter oben oder weiter unten steht. Der Bereich ist das 95-%-Intervall des Unterschieds bei
Treffer@1 aus dem Bootstrap.

| Gewicht | Treffer@1 | MRR | gegen 0,8: besser / schlechter | 95 % Bereich | Urteil |
|---|---|---|---|---|---|
| 0,5 | 0,84 | 0,89 | 0 / 7 | −0,14 bis −0,01 | schlechter, hält |
| 0,6 | 0,86 | 0,91 | 0 / 6 | −0,12 bis −0,01 | schlechter, hält |
| 0,7 | 0,88 | 0,92 | 0 / 5 | −0,07 bis 0,00 | kann Zufall sein |
| **0,8** | **0,91** | **0,94** | – | – | – |
| 0,9 | 0,90 | 0,93 | 1 / 2 | −0,04 bis 0,00 | kann Zufall sein |
| 1,0 (nur dicht) | 0,87 | 0,91 | 2 / 4 | −0,10 bis 0,00 | kann Zufall sein |

Viel Stichwort (0,5 und 0,6) schadet messbar. Zwischen 0,7 und 1,0 lässt sich mit 69 Fragen kein Unterschied
belegen, auch nicht zwischen 0,8 und „nur dicht“. 0,8 liegt vorn, aber dieser Vorsprung kann Zufall sein.

Dazu kommt: 0,8 ist genau das Gewicht, das wir am selben Testset ausgesucht haben. Wer unter vielen Läufen den
besten wählt, erwischt oft einen, der zufällig gut abgeschnitten hat; bei neuen Fragen fällt er dann etwas zurück.
Ehrlicher wird es, wenn du das Gewicht an einem Teil der Fragen wählst und an Fragen prüfst, die du dafür nicht
benutzt hast. Mit 69 Fragen ist das knapp, mit einem größeren Testset die übliche Praxis.

In 4.3 hieß es, 0,6 bis 0,9 lägen fast gleich. Das galt für Treffer@3: Dort steht der richtige Abschnitt bei all
diesen Gewichten fast immer unter den ersten drei. Treffer@1 ist strenger und zeigt die Unterschiede früher.
