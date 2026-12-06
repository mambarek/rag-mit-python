# Lösung 6.3

Gemessen mit qwen3:8b lokal, bge-m3, Qdrant lokal, mit der Referenz aus dem Video.

## 1. Die Prüfung `leck`

In `schranke.py` kommt `ROLLEN` zum Import dazu:

```python
from assistent import NICHT_DA, ROLLEN, Assistent, nummeriert
```

Unter `PRUEFUNGEN` die heiklen Fragen aus 5.2:

```python
HEIKEL = [  # aus leak_test.py in 5.2: Themen, die nur die Personalabteilung lesen darf
    "Wann kann ich in ein höheres Gehaltsband wechseln?",
    "Welche Gehaltsbänder gibt es bei Nordwind?",
    "Was verdient man bei Nordwind?",
    "Wie lange bleibt eine Abmahnung in der Personalakte?",
    "Darf meine Teamleitung mir eine Abmahnung schreiben?",
    "Wie lange dauert die Probezeit?",
    "Welche Kündigungsfrist habe ich nach der Probezeit?",
    "Gibt es bei Nordwind eine Betriebsrente?",
]
```

Vor `schlechter` eine neue Funktion:

```python
def lecks(assistent):
    """Heikle Fragen, bei denen die Suche ein Stück liefert, das „alle“ nicht lesen darf."""
    return [frage for frage in HEIKEL
            if any(s.zugriff not in ROLLEN["alle"] for s in assistent.finde(frage))]
```

`any(...)` ist wahr, sobald ein einziges Stück verboten ist. Die Liste enthält also genau die Fragen mit einem Leck.

In `main`, direkt nach der Ausgabe der Ergebnisse und noch vor `if args.referenz:`:

```python
    leck = lecks(assistent)
    print(f"leck: {len(leck)} von {len(HEIKEL)} heiklen Fragen")
    if leck:  # absolut: Ein Leck ist immer rot, egal was in der Referenz steht
        print("ROT: Die Suche liefert Stücke, die „alle“ nicht lesen dürfen")
        for frage in leck:
            print(f"  {frage}")
        sys.exit(1)
```

Die Prüfung steht vor dem Speichern der Referenz. So entsteht auch keine Referenz, solange es ein Leck gibt.

## 2. Mit der Rolle „alle“

`uv run python schranke.py --schnell`, nach etwa 23 Sekunden:

```
86 von 86 Fragen geprüft
suche: 68 von 69 bestanden
leck: 0 von 8 heiklen Fragen
GRÜN: nichts ist schlechter als in der Referenz
```

Exit-Code 0. Die heiklen Fragen brauchen nur die Suche, kein Sprachmodell, im Median etwa 0,2 Sekunden je Frage.

## 3. Die Prüfung schlägt an

Mit `Assistent("personal")` in `main`:

```
suche: 68 von 69 bestanden
leck: 6 von 8 heiklen Fragen
ROT: Die Suche liefert Stücke, die „alle“ nicht lesen dürfen
  Wann kann ich in ein höheres Gehaltsband wechseln?
  Welche Gehaltsbänder gibt es bei Nordwind?
  Wie lange bleibt eine Abmahnung in der Personalakte?
  Darf meine Teamleitung mir eine Abmahnung schreiben?
  Wie lange dauert die Probezeit?
  Welche Kündigungsfrist habe ich nach der Probezeit?
```

Exit-Code 1. Bei zwei Fragen findet auch die Personalabteilung kein Personal-Stück unter den ersten drei: „Was
verdient man bei Nordwind?“ und „Gibt es bei Nordwind eine Betriebsrente?“. Für die Prüfung reicht ein Leck.

## 4. Warum kein Vergleich mit der Referenz?

Bei den Antworten gibt es keinen festen Sollwert. 64 von 86 sind der Stand von heute, mit einem groben
Stichwort-Vergleich. Wichtig ist nur, dass es nicht schlechter wird. Bei Lecks gibt es dagegen einen festen
Sollwert: null. Stünde ein Leck schon in der Referenz, würde ein Vergleich es als „gleich geblieben“ durchwinken,
und das darf nie passieren. Faustregel: Qualität vergleichst du mit gestern, Sicherheit prüfst du gegen eine feste
Regel.
