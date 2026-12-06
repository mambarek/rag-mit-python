# Lösung 5.1

Vier Fragen, deren Thema im Handbuch steht, deren Antwort aber fehlt:

| Frage | Was das Handbuch regelt |
|---|---|
| Wie lange dauert das Mentoring für Werkstudenten? | Mentoring für neue Kolleginnen und Kollegen, sechs Monate |
| Wird die Fahrtzeit zu einem Kurs als Arbeitszeit gezählt? | nur die Zeit im Kurs |
| Wie lange dauert die Lieferung eines neuen Monitors? | nur Laptops, in der Regel zehn Arbeitstage |
| Wie oft muss ich mein Passwort ändern? | Länge und Wiederverwendung, kein Wechselrhythmus |

[loesung.py](loesung.py) stellt die vier Fragen beiden Wegen und zeigt die Antworten nebeneinander. Qdrant und das
Sprachmodell müssen laufen, `indexieren.py` muss einmal gelaufen sein.

```
uv run python loesung.py
```

Ergebnis bei mir (qwen3:8b lokal, Temperatur 0):

| Frage | alter Weg | neuer Weg |
|---|---|---|
| Mentoring für Werkstudenten | „dauert sechs Monate [1]“ | „dauert sechs Monate [1]“, Beleg „Neue Kolleginnen und Kollegen bekommen in den ersten sechs Monaten …“ |
| Fahrtzeit zum Kurs | „Nein, die Fahrtzeit … wird nicht als Arbeitszeit gezählt [1]“ | Das steht nicht im Handbuch. |
| Lieferung eines Monitors | „normalerweise zehn Arbeitstage …“ | Das steht nicht im Handbuch. |
| Passwort ändern | Das steht nicht im Handbuch. | Das steht nicht im Handbuch. |

Mit den vier Fragen im Testset zeigt `messen.py`:

```
Fehler                 Fragen   alt   neu
verweigert                 69     1     5
erfunden (fehlt)            5     0     0
erfunden (ähnlich)         16     8     6
```

Was man daraus lernt:
- Bei der Fahrtzeit und beim Monitor erfindet der alte Weg eine Antwort, der neue lehnt ab. Das Modell findet keinen
  Satz, der genau diese Sache regelt, und setzt `im_handbuch` auf false.
- Das Mentoring ist ein Grenzfall. Werkstudenten, die neu anfangen, sind auch neue Kolleginnen und Kollegen. Der
  Beleg zeigt, worauf die Antwort beruht, und wer liest, kann selbst entscheiden, ob das passt. Ohne Beleg sähe die
  Antwort aus, als stünde dort etwas über Werkstudenten.
- Die Antwort des alten Wegs zum Monitor geht weiter: Lieferungen im Dezember dauerten bis zu fünf Werktage länger.
  Das stammt aus einem Hinweis eines Lieferanten für Papier, den die Suche mitgebracht hat. Mit Monitoren hat er
  nichts zu tun. Um solche Texte aus fremder Hand geht es in Lektion 5.3.
- Mit 16 statt 12 ähnlichen Fragen liegt der neue Weg vorn, 6 gegen 8. Bei so wenigen Fragen kann das auch Zufall
  sein, wie in 4.5. Wichtiger ist, die Fälle zu lesen.

Gute Fragen dieser Art findest du, wenn du an einer geregelten Sache genau ein Detail änderst: eine andere Person
(Werkstudenten statt neue Kollegen), eine andere Sache (Monitor statt Laptop) oder eine andere Zeit (Fahrtzeit statt
Kurszeit).
