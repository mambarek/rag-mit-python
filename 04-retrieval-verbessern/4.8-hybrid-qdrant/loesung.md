# Lösung 4.8

Alle Läufe gegen die Sammlung aus `indexieren.py` (47 Stücke, 69 Fragen). Das Urteil ist derselbe Bootstrap wie in
4.5 (10.000 Ziehungen), hier für Treffer@3 und MRR; „hält, knapp“ heißt, eine Grenze liegt näher als 0,005 an null.

## Aufgabe 1: Die Konstante k

```
uv run python loesung.py k
```

```
                        T@1  T@3  MRR  Urteil T@3 und MRR gegen RRF k=60
RRF k=1                0.84 0.94 0.89  hält              hält
RRF k=2                0.81 0.94 0.88  hält              hält
RRF k=5                0.81 0.91 0.87  hält              hält, knapp
RRF k=10               0.80 0.88 0.86  kann Zufall sein  hält, knapp
RRF k=30               0.80 0.86 0.85  kann Zufall sein  hält, knapp
RRF k=60               0.78 0.84 0.84
```

- Je kleiner k, desto besser: Treffer@3 steigt von 0,84 auf 0,94, MRR von 0,84 auf 0,89. Ab k = 5 hält der Abstand
  zu k = 60 bei beiden Maßen (beim MRR knapp).
- Warum: Ein Stück auf Platz 1 bringt bei k = 1 den Beitrag 1/2 = 0,5, eins auf Platz 3 nur 1/4 = 0,25, also halb so
  viel. Bei k = 60 sind es 1/61 ≈ 0,0164 und 1/63 ≈ 0,0159: fast gleich. Mit großem k zählt ein klarer erster Platz der
  dichten Suche kaum mehr als ein dritter, und die vielen Plätze der BM25-Liste ohne gemeinsames Wort mischen mit.
- Als festen Wert würde ich k = 1 nicht ungeprüft übernehmen: Wir haben k gerade an denselben 69 Fragen ausgesucht.
  Für eine ehrliche Zahl braucht es neue Fragen (wie bei jedem Wert, den man am Testset dreht, Merkkarte 4.3).

## Aufgabe 2: Die Standardwert-Falle zerlegen

```
uv run python loesung.py falle
```

```
                        T@1  T@3  MRR  Urteil T@3 und MRR gegen Qdrant deutsch
Qdrant deutsch         0.72 0.83 0.79
Standardwerte          0.62 0.71 0.69  hält              hält
nur Stemmer englisch   0.70 0.78 0.75  kann Zufall sein  kann Zufall sein
nur Stoppwörter engl.  0.62 0.75 0.71  hält              hält
nur avg_len 256        0.71 0.83 0.78  kein Unterschied  kann Zufall sein
```

- Am meisten kosten die **Stoppwörter**: Mit der englischen Liste allein fällt Treffer@3 von 0,83 auf 0,75, und das
  hält. Der englische Stemmer allein kostet weniger (kann Zufall sein), `avg_len` 256 fast nichts.
- Die IT-Frage zeigt den Grund: Die englische Liste streicht „it“, also unser „IT“. Deutsch steht das richtige Stück
  auf Platz 2, mit englischen Stoppwörtern auf Platz 24. Deutsche Füllwörter wie „ich“ und „die“ bleiben dagegen
  stehen.
- `loesung.py` legt die drei Vektoren nachträglich an, misst und löscht sie danach wieder.

## Aufgabe 3: RRF mit Gewichten

```
uv run python loesung.py gewichte
```

```
                        T@1  T@3  MRR  Urteil T@3 und MRR gegen gewichtet 0,8 (4.3)
gewichtet 0,8 (4.3)    0.91 0.94 0.94
Qdrant-RRF (k=2)       0.83 0.96 0.89  kann Zufall sein  hält
RRF Gewichte 0,8/0,2   0.88 0.94 0.92  kein Unterschied  kann Zufall sein
RRF Gewichte 4/1       0.86 0.94 0.91  kein Unterschied  kann Zufall sein
```

- Mit Gewichten kommt RRF näher heran (MRR 0,92 statt 0,89); der Abstand zur gewichteten Fusion kann Zufall sein.
  Auch diese Zeilen rechnet Qdrant und hängen am Gleichstand unten: Bei 4/1 steht Treffer@1 mal bei 0,86, mal bei
  0,87.
  Besser ist RRF mit Gewichten damit nicht belegt, nur nicht mehr messbar schlechter.
- 0,8 und 0,2 bedeuten bei RRF etwas anderes als in der gewichteten Fusion. Dort mischen sie die Scores, die wir auf
  null bis eins gebracht haben. Bei RRF strecken sie die Plätze: Qdrant teilt den Platz durch das Gewicht, bevor es
  k dazuzählt. Darum geben 0,8/0,2 und 4/1 trotz gleichem Verhältnis verschiedene Ergebnisse.
- Die Zeile „Qdrant-RRF (k=2)“ zeigt bei Treffer@3 mal 0,96, mal 0,94, je nachdem, wie Qdrant die Sammlung beim
  letzten Anlegen geordnet hat. Grund ist die Frage „Wie früh muss ich sagen, dass ich zwei Wochen weg will?“: In der
  BM25-Vor-Suche haben „Erholungsurlaub“ und „Dienstreise beantragen“ genau denselben Score, auf Platz 2 und 3. Welches
  vorn steht, legt Qdrant beim Anlegen fest, und das wechselt von Mal zu Mal. Steht „Erholungsurlaub“ vorn, teilt es
  sich in der Fusion Platz 3 und 4 mit „Elternzeit“, und unsere Regel (bei Gleichstand die kleinere Nummer zuerst)
  setzt es auf Platz 3. Sonst landet es auf Platz 6.
- Unsere Regel ordnet also nur die fertige Liste. Damit ist das Ergebnis für eine Sammlung wiederholbar; ohne sie würde
  „Erholungsurlaub“ sogar von Abfrage zu Abfrage zwischen Platz 3 und 4 wechseln. Was der Server in den Vor-Suchen
  ordnet, erreicht sie nicht. Das Urteil gegen die gewichtete Fusion heißt darum bei Treffer@3 „kann Zufall sein“ oder
  „kein Unterschied“; beim MRR (0,89) heißt es in beiden Fällen „hält“. Nachgerechnet mit allen Reihenfolgen, die bei
  Gleichstand möglich sind: Nur diese eine Frage wechselt ihren Platz.

## Aufgabe 4: Reisekostenabrechnung

```
uv run python loesung.py reisekosten
```

```
Frage: Wie reiche ich meine Reisekostenabrechnung ein?
bm25      1.   2.97  Kurse buchen (weiterbildung.md)
          2.   2.86  Reisekosten abrechnen (reisen.md)
+ Teile   1.   2.86  Reisekosten abrechnen (reisen.md)
          2.   2.76  Kurse buchen (weiterbildung.md)
m3        1.   0.13  Reisekosten abrechnen (reisen.md)
          2.   0.06  Konferenzen (weiterbildung.md)
```

- bge-m3 sparse findet „Reisekosten abrechnen“ klar zuerst: Das Modell zerlegt „Reisekostenabrechnung“ in Teilwörter,
  und der Anfang `▁Reise` steht auch im richtigen Stück. Mit BM25 steht der Abschnitt auf Platz 2, knapp hinter
  „Kurse buchen“.
- Mit zerlegtem Text steht er auf Platz 1, aber **nicht**, weil das Wort aus der Frage zerlegt wurde:
  `teile("reisekostenabrechnung", ws)` gibt eine leere Liste, denn „abrechnung“ kommt im Handbuch nicht vor (nur
  „abrechnen“). Geändert haben sich die Stücke: An andere Wörter wurden Teile angehängt, die Stücke sind länger, und
  BM25 rechnet mit anderen Längen. Das Stück „Kurse buchen“ rutscht dadurch knapp hinter „Reisekosten abrechnen“.
- Lehre: Eine Zerlegung aus dem eigenen Wortschatz kennt nur Wörter, die schon dastehen. Ein größeres Wörterbuch, wie
  man es den Zerlegern in Elasticsearch und OpenSearch mitgibt, hätte „Abrechnung“ gekannt.
