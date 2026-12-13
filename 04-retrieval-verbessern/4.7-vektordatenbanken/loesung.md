# Lösung 4.7

## Aufgabe 1: IVF mit acht Listen

```
uv run python mit_faiss.py --listen 8 --nprobe 1 2 3 4 8
```

Ergebnis bei mir (69 Fragen, die Warnung von FAISS steht davor):

```
Suche             Treffer@1   MRR  ohne  gleich  Urteil zu Treffer@1
exakt (NumPy)          0.87  0.91     0
FAISS Flat             0.87  0.91     0   69/69  kein Unterschied
FAISS HNSW             0.87  0.91     0   69/69  kein Unterschied
IVF 1 von 8 Listen     0.74  0.74    17   51/69  -0.22 bis -0.06 hält
IVF 2 von 8 Listen     0.83  0.84     9   57/69  -0.10 bis +0.00 kann Zufall sein
IVF 3 von 8 Listen     0.87  0.89     3   62/69  kein Unterschied
IVF 4 von 8 Listen     0.87  0.89     3   65/69  kein Unterschied
IVF 8 von 8 Listen     0.87  0.91     0   69/69  kein Unterschied
```

| durchsuchte Listen | ohne | Urteil zu Treffer@1 |
|---|---|---|
| 1 von 8 | 17 | hält: messbar schlechter |
| 2 von 8 | 9 | kann Zufall sein, Bereich von -0,10 bis +0,00 |
| 3 von 8 | 3 | kein Unterschied |
| 4 von 8 | 3 | kein Unterschied |
| 8 von 8 | 0 | kein Unterschied, das ist die exakte Suche |

Mit einer Liste verliert die Suche messbar. Mit zwei sagt das Urteil „kann Zufall sein“. Das heißt nicht „gleich
gut“: Der Bereich liegt fast ganz unter null, und neun Fragen finden ihr Stück gar nicht.

Bei 3 und 4 Listen passen `ohne` und Urteil nicht zusammen: Drei Stücke fehlen, und trotzdem steht da „kein
Unterschied“. Der Grund steht in der Kopfzeile: Das Urteil prüft nur Treffer@1, Frage für Frage. Die drei Fragen
(13, 57 und 67) hatten ihr richtiges Stück auch bei der exakten Suche nicht auf Platz 1, sondern auf Platz 5, 2 und 2.
Ihr Treffer@1 ändert sich also nicht, MRR sinkt aber von 0,91 auf 0,89. Holt dein Assistent fünf Stücke für das
Sprachmodell, fehlt bei diesen Fragen ein Stück, das bei exakter Suche dabei gewesen wäre. Darum zählen `ohne` und
MRR immer mit, nicht nur das Urteil. Ohne fehlendes Stück ist die Suche erst, wenn IVF alle acht Listen durchsucht.

Mit acht Listen ist jede Liste kleiner als mit vier, darum braucht IVF für ein ähnliches Ergebnis mehr davon. Bei 47
Stücken zeigt das nur das Prinzip; bei großen Datenmengen misst du es wie in Teil 4 mit `tempo.py`. Teilt k-means
die Listen bei dir anders, sind deine Zahlen andere, der Zusammenhang bleibt.

## Aufgabe 2: HNSW auf Recall 0,99 einstellen

```
uv run python tempo.py hnsw --werte 40 48 56
```

Ergebnis bei mir:

```
100.000 Vektoren, automatisch erzeugt, 410 MB
exakt               Recall@10 1.000    8.23 ms je Frage
HNSW gebaut in 9.2 s (M 32, efConstruction 64)
HNSW efSearch 40    Recall@10 0.988    0.26 ms je Frage
HNSW efSearch 48    Recall@10 0.992    0.30 ms je Frage
HNSW efSearch 56    Recall@10 0.996    0.33 ms je Frage
```

Der kleinste Wert in Achterschritten ist `efSearch 48` mit einem Recall@10 von 0,992; 40 kommt mit 0,988 knapp
nicht hin. Die Suche braucht dann 0,30 ms statt 8,23 ms, ist also rund 27-mal so schnell wie exakt. Der Recall ist
bei dir derselbe, denn die Vektoren entstehen jedes Mal mit demselben Startwert. Die Zeiten hängen von deinem
Rechner ab, das Verhältnis zählt.

Merk dir: Der Wert gilt für diese Daten. Bei echten Embeddings misst du ihn auf deinen eigenen Vektoren neu.

## Aufgabe 3: Nur erlaubte Quellen

Die Musterlösung steht in [loesung.py](loesung.py). Postgres muss laufen (`docker compose up -d` in diesem Ordner),
Tabelle und Collection aus dem Video müssen da sein:

```
uv run python mit_pgvector.py messen
uv run python mit_chroma.py messen
uv run python loesung.py urlaub.md arbeit.md
```

Ergebnis bei mir:

```
Wie lange ist die Kündigungsfrist? (erlaubt: urlaub.md, arbeit.md)
  Postgres                     Chroma
  0.548  urlaub.md             0.548  urlaub.md
  0.527  urlaub.md             0.527  urlaub.md
  0.525  urlaub.md             0.525  urlaub.md
```

Die Abfrage in Postgres:

```sql
SELECT quelle, 1 - (embedding <=> %(frage)s) FROM stuecke
WHERE quelle = ANY(%(quellen)s) ORDER BY embedding <=> %(frage)s LIMIT %(k)s
```

Der Filter in Chroma:

```python
sammlung.query(query_embeddings=[frage], n_results=k, where={"quelle": {"$in": quellen}})
```

Beide geben dieselben drei Stücke mit derselben Ähnlichkeit zurück. Die Stücke aus `personal.md` mit der echten
Antwort kommen nicht vor, weil die Quelle nicht in der Liste steht. Wichtig ist, wo der Filter sitzt: in der Abfrage
selbst. Holst du erst die drei ähnlichsten Stücke und wirfst danach in Python die gesperrten weg, bleibt hier nur
eines übrig, denn die ersten zwei kommen aus `personal.md`. Wie ein Rechtefilter im Assistenten aussieht und wie du
prüfst, dass nichts durchrutscht, zeigt Lektion 5.2.

## Aufgabe 4: Chroma ohne Kosinus

Mit `"l2"` statt `"cosine"` in `fuelle` zeigt `uv run python mit_chroma.py messen` bei mir:

```
Collection handbuch: 47 Einträge im Ordner chroma_daten
Suche             Treffer@1   MRR  ohne  gleich  Urteil zu Treffer@1
exakt (NumPy)          0.87  0.91     0
Chroma                 0.87  0.91     0   69/69  kein Unterschied
Frage 1, erstes Stück: Distanz 0.6752 = 1 - Ähnlichkeit 0.6624
```

Die Plätze bleiben bei allen 69 Fragen gleich. Die Distanz ist mit 0,6752 genau doppelt so groß wie mit Kosinus
(0,3376), und die Gleichung in der letzten Zeile stimmt nicht mehr. Der Grund: Bei Vektoren der Länge eins ist der
quadrierte Abstand im Raum gleich 2 − 2 · Kosinus, also das Doppelte der Kosinus-Distanz. Kleinerer Abstand heißt
größere Ähnlichkeit, die Reihenfolge ändert sich nicht.

Gefährlich wird l2 an zwei Stellen. Erstens bei Vektoren, die nicht auf Länge eins gebracht sind; nicht jedes Modell
und nicht jeder Server tut das. Dann kann l2 andere Stücke vorn sehen als Kosinus. Zweitens bei einer festen
Schwelle: Wer sagt „nur Stücke mit Distanz unter 0,4“, bekommt mit l2 ganz andere Treffer. Darum stellen wir Kosinus
ausdrücklich ein. Vergiss nicht, wieder `"cosine"` einzustellen und `messen` noch einmal zu starten.
