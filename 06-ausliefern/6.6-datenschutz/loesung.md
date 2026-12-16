# Lösung 6.6

Gemessen mit qwen3:8b lokal über Ollama, wie im Video. Deine Zahlen können etwas abweichen, vor allem die Zeiten.
Beide Sätze mit Personendaten hat ein Sprachmodell erzeugt; die Namen sind erfunden.

## 1. Der Stand vorher

Am Entwicklungssatz, 50 Fragen mit 85 Angaben:

```
                regeln    beide
NAME          0 von 41  40 von 41
zusammen     33 von 85  84 von 85
Fehlalarme           1          8
```

Die Regeln finden keinen Namen. Das Modell findet alle bis auf „Lukas Schneider“.

## 2. Die Regel

In `personendaten.py` kommt in `MUSTER` eine Zeile dazu:

```python
    "NAME": r"(?:(?<=Herr )|(?<=Herrn )|(?<=Frau ))[A-ZÄÖÜ][^\W\d_]+",
```

- **Drei Lookbehinds in einer Gruppe.** Jeder hat eine feste Länge, wie `(?<=Personalnummer )`. „Herrn“ braucht
  einen eigenen: Nach „Herr“ steht dort ein „n“, kein Leerzeichen, und `(?<=Herr )` passt nicht.
- **`[A-ZÄÖÜ]`** verlangt einen Großbuchstaben am Anfang. So bleibt „Herr der Lage“ ungeschoren.
- **`[^\W\d_]+`** heißt: alles, was zu `\w` gehört, aber keine Ziffer und kein Unterstrich. Übrig bleiben Buchstaben
  aus jedem Alphabet, also auch das „ı“ in „Yıldız“. Mit `[a-zäöüß]+` bräche der Name dort ab.

## 3. Am Entwicklungssatz

```
                regeln    beide
NAME          4 von 41  40 von 41
zusammen     37 von 85  84 von 85
Fehlalarme           1          8
```

Die Regel findet vier Namen: Fischer, Koch, Winter und Engel. Einen neuen Fehlalarm bringt sie nicht; der eine
Fehlalarm der Regeln war schon vorher da. Auch an den 86 Fragen des Testsets meldet sie nichts.

Mit `beide` ändert sich nichts: Diese vier Namen findet das Modell ohnehin. Am Entwicklungssatz bringt die Regel also
keinen einzigen Fund.

## 4. Einmal am Prüfset

```
                vorher   mit Regel
NAME         36 von 40   40 von 40
zusammen     93 von 99   97 von 99
Fehlalarme           6           6
```

Die Regel findet genau die vier Namen, die das Modell übersieht: Yilmaz, Fuchs, Kaiser und Engel. Übrig bleiben
„Burnout“ und „Hüft-OP“. „Hotel Kaiser“ und „Restaurant Engel“ im Prüfset maskiert sie nicht, denn davor steht kein
Ankerwort.

## 5. Frage zum Nachdenken

Die vier Namen, die das Modell im Prüfset übersieht, standen im Video. Alle vier stehen hinter „Herr“, „Herrn“ oder
„Frau“. Die Idee zur Regel kam also aus dem Prüfset, nicht aus dem Entwicklungssatz, an dem sie nichts brachte.

Damit ist das Prüfset für diese Frage verbraucht. 97 statt 93 misst, wie gut die Regel die Fehler behebt, die du
schon kanntest. Wie viel sie bei neuen Fragen bringt, sagt es nicht. Ehrlich messen kannst du das nur an Fragen, die
du vorher nicht gesehen hast, also an einem neuen Prüfset.

Behalten würden wir die Regel trotzdem: Sie kostet keine Zeit, und Fehlalarme haben wir keine gemessen. Eine Grenze
hat sie: Bei „Herrn Dr. Engel“ findet sie „Dr“, und „Engel“ bleibt stehen.

Danach machst du die Änderung an `personendaten.py` wieder rückgängig.
