# Lösung 4.9

Alle Läufe mit den acht Gesetzen und den 64 Fragen aus `testset_gesetze.jsonl`. „ohne“ zählt die Fragen, deren
Belegsatz in keinem Stück ganz steht. B2100 ist Treffer beim Budget von 2.100 Tokens, Tok@3 die Tokens der ersten drei
Stücke. Das Urteil ist derselbe Bootstrap wie in 4.5 (10.000 Ziehungen). Je nach Rechner können einzelne Plätze und
damit die Zahlen leicht abweichen.

## Aufgabe 1: Feste Länge 384

```
uv run python loesung.py fest_384
```

```
Variante                   Stücke Ø Tok ohne   T@3   MRR  B2100  Tok@3
fest 256                      182   252    8  0.70  0.59   0.84    768
fest 384                      122   376    8  0.72  0.67   0.77  1.139
fest 384 +10 %                137   372    0  0.80  0.68   0.86  1.145
fest 384 +20 %                151   377    0  0.83  0.70   0.88  1.149
fest 512                       93   494    3  0.75  0.65   0.81  1.518
```

- 384 liegt nicht einfach zwischen 256 und 512. Ohne Überlappung zerschneidet sie 8 Belegsätze, so viele wie 256 und
  mehr als 512. Ihr MRR liegt über beiden, beim Budget liegt sie unter beiden. Ein Urteil haben wir dafür nicht
  gerechnet; die Zahlen sind Hinweise.
- Die Lehre: Bei fester Länge hängt viel davon ab, wo die Schnitte zufällig fallen. Eine Größe mehr oder weniger
  verschiebt alle Schnittstellen.
- Schon 10 % Überlappung bringen „ohne“ auf 0. Der Preis: 137 statt 122 Stücke, mit 20 % sind es 151.

## Aufgabe 2: Rekursiv ohne Satzebene

```
uv run python loesung.py ohne_satzebene
```

```
Variante                   Stücke Ø Tok ohne   T@3   MRR  B2100  Tok@3
rekursiv 128                  465    99    0  0.75  0.67   0.94    300
rekursiv 128 ohne Satz        435   105   10  0.64  0.59   0.78    323
rekursiv 256                  235   195    0  0.75  0.67   0.91    619
rekursiv 256 ohne Satz        233   197    1  0.75  0.66   0.91    624
rekursiv 128 ohne Satz gegen rekursiv 128: MRR -0.08  kann Zufall sein
rekursiv 256 ohne Satz gegen rekursiv 256: MRR -0.01  kann Zufall sein
```

- Ohne Satzebene werden bei 128 Tokens 10 Belegsätze zerschnitten, bei 256 einer, bei 512 keiner (siehe
  `messen.py satzebene` im Video).
- Warum erst bei kleinen Größen: Die Satzebene kommt nur zum Zug, wenn eine Zeile größer ist als die Grenze. In
  unseren Gesetzen sind Absätze und Listenpunkte meist kürzer als 256 Tokens. Erst bei 128 sind viele Zeilen zu lang,
  und ohne Sätze wird dann an irgendeinem Leerzeichen geteilt.
- Beim MRR kann der Unterschied Zufall sein. Gezählt ist dagegen sicher: 10 Antworten kommen nur noch halb an. Das ist
  die Standardliste von LangChain (Absätze, Zeilen, Wörter); bei kleinen Stücken lohnt es sich, Satzgrenzen
  dazuzunehmen.
- Nebenbei: Beim Budget von 2.100 Tokens kommt rekursiv 128 mit Satzebene auf 0,94, mehr als jede Variante im Video
  (dort höchstens 0,91). Ein Urteil haben wir dafür nicht gerechnet. Die Zahl passt aber zum Merksatz der Lektion:
  Solange kein Satz zerschnitten wird, nutzen auch kleine Stücke ein festes Budget gut, weil mehr von ihnen
  hineinpassen.

## Aufgabe 3: Das Perzentil beim semantischen Zerlegen

```
uv run python loesung.py perzentile
```

```
Variante                   Stücke Ø Tok ohne   T@3   MRR  B2100  Tok@3    Zeit
semantisch p80                287   160    1  0.78  0.67   0.83  1.122    22 s
semantisch p90                150   306    0  0.86  0.72   0.83  1.996    23 s
semantisch p95                 80   574    0  0.84  0.75   0.78  3.024    22 s
```

- Je höher das Perzentil, desto weniger Schnitte: 287, 150, 80 Stücke, im Mittel 160, 306, 574 Tokens.
- Mit weniger Schnitten steigt der MRR (0,67 auf 0,75): Große Stücke enthalten den Belegsatz öfter. Dafür kosten drei
  Stücke fast dreimal so viele Tokens (1.122 gegen 3.024), und beim Budget fällt p95 auf 0,78. Ein Urteil haben wir
  dafür nicht gerechnet.
- Die Zeit bleibt gleich: Sie geht fast ganz ins Einbetten der Sätze, nicht ins Schneiden.
- Bei p80 wird ein Beleg zerschnitten, die Liste der nahen Angehörigen im Pflegezeitgesetz. Der Schnitt fällt zwischen
  den Einleitungssatz („Nahe Angehörige im Sinne dieses Gesetzes sind“) und den ersten Listenpunkt. Für das Modell
  ähneln sich die beiden kaum, inhaltlich gehören sie zusammen. Mit mehr Schnitten trifft es solche Stellen öfter.

## Aufgabe 4: Welcher Teil der Kopfzeile wirkt?

```
uv run python loesung.py kopfzeile
```

```
Variante                   Stücke Ø Tok ohne   T@3   MRR  B2100  Tok@3
Struktur 512 ohne Kopf        194   225    0  0.78  0.71   0.88    797
Struktur 512 nur §            194   235    0  0.80  0.74   0.84    920
Struktur 512                  194   244    0  0.83  0.77   0.91    905
Struktur 512 nur § gegen Struktur 512 ohne Kopf: MRR +0.03  kann Zufall sein
Struktur 512 gegen Struktur 512 nur §: MRR +0.03  kann Zufall sein
```

- Jeder Schritt bringt beim MRR +0,03, und beide Schritte können Zufall sein. Erst die ganze Kopfzeile gegen gar keine
  hält (K6 im Video, +0,06).
- Welcher Teil wirkt, lässt sich mit 64 Fragen also nicht sagen. Eine Vermutung zum Prüfen: Das Gesetz im Namen hilft
  bei Fragen, die ein Gesetz nennen („im Mutterschutz“), der Titel des Paragraphen bei Fragen, die sein Thema nennen.
  Zum Prüfen bräuchte es mehr Fragen, nach diesen beiden Arten getrennt.
