# Lösung 8.5

Gerechnet am 11.12.2026 mit den Läufen der Messung im Video (je drei Läufe `rag` und `cag`), lokal mit `qwen3:8b`
und 4.096 Tokens Kontext. Deine Zahlen können etwas abweichen, wenn du andere Läufe nimmst.

## 1. Die Funktion `erst_cag`

Unter `frage_zuerst` in `cag.py`, dazu oben `NICHT_DA` aus `assistent` und `from graph import baue_graph,
finde_im_graph`:

```python
def erst_cag(assistent, ablauf, frage, quellen):
    """Übung: erst das ganze Handbuch, bei „nicht im Handbuch“ die Suche wie in 7.4."""
    text, _, _, _ = beantworte(assistent, frage, quellen)
    if text != NICHT_DA:
        return text, "cag"
    stuecke, _ = finde_im_graph(ablauf, frage)
    text, _ = assistent.entscheide(frage, nummeriert(stuecke))
    return text, "suche"
```

Was darin steckt:
- `beantworte` liefert vier Werte: Text, Sekunden, Tokens, davon aus dem Cache. Wir brauchen nur den Text; die
  Unterstriche nehmen den Rest auf.
- Kommt `NICHT_DA`, fragt `finde_im_graph` den Graphen aus 7.4: suchen, prüfen, notfalls breiter suchen oder
  umformulieren. `entscheide` antwortet dann mit den gefundenen Stücken, mit derselben Belegprüfung wie immer.
- Beide Schritte rufen `entscheide`. Ein Text, der nicht `NICHT_DA` ist, hat also die Belegprüfung bestanden.

In `main` der Schalter und die zweite Schleife:

```python
    parser.add_argument("--dann-suchen", action="store_true", help="Übung: sonst suchen")
    ...
    assistent = Assistent(args.rolle, mit_suche=args.dann_suchen)
    ablauf = baue_graph(assistent) if args.dann_suchen else None
    ...
    for frage in args.fragen:
        if args.dann_suchen:
            text, weg = erst_cag(assistent, ablauf, frage, quellen)
            print(f"\nFrage: {frage}\n  Weg: {weg}\n  Antwort: {text}")
            continue
        ...
```

Wichtig ist `Assistent(args.rolle, …)`: Mit Suche kommen die Rechte für den zweiten Schritt aus dem Assistenten, so
wie in 5.2. `handbuch(args.rolle)` regelt sie für den ersten. Beide müssen dieselbe Rolle bekommen.

Bei uns, mit `uv run python cag.py --dann-suchen "Wann ist die Kernzeit?" "Gibt es ein Jobticket?" "Wie lange muss
ich pausieren, wenn ich mehr als sechs Stunden arbeite?"`:

```text
Frage: Wann ist die Kernzeit?
  Weg: cag
  Antwort: Die Kernzeit liegt zwischen 10 und 15 Uhr [1].

Frage: Gibt es ein Jobticket?
  Weg: suche
  Antwort: Es gibt keinen Jobticket-Zuschuss, aber einen Zuschuss von 50 Euro im Monat zum Deutschlandticket [1].

Frage: Wie lange muss ich pausieren, wenn ich mehr als sechs Stunden arbeite?
  Weg: suche
  Antwort: Du musst mindestens 30 Minuten Pause machen, wenn du mehr als sechs Stunden arbeitest. [1]
```

Dazwischen schreibt der Graph wie in 7.4 seine Schritte, bei uns einmal „prüfen: keiner der drei passt“, dann
„breiter: passt auf Platz 4“. Die Kernzeit beantwortet CAG selbst, die beiden anderen Fragen gehen an die Suche, und
beide Antworten sind jetzt da. Lies die zweite trotzdem genau: Von einem Jobticket steht im Handbuch nichts, und der
Zuschuss gilt in Hamburg. Die Antwort sagt also etwas mehr, als dasteht, und etwas weniger, als nötig wäre.

## 2. Beide Reihenfolgen aus den Läufen

In `messen.py`, neben `vergleiche`. `kombiniere` baut aus zwei Läufen einen:

```python
def kombiniere(erster, zweiter):
    """Übung: ein Lauf aus zwei. Die Zeile des ersten, bei NICHT_DA die des zweiten."""
    zweit = {e["id"]: e for e in zweiter}
    lauf = []
    for e in erster:
        if e["id"] == "vorwaermen" or "fehler" in e:
            continue
        z = zweit.get(e["id"], {})
        if e["text"] == NICHT_DA and "text" in z:
            lauf.append({**z, "sekunden": e["sekunden"] + z["sekunden"], "zweiter": True})
        else:
            lauf.append({**e, "zweiter": False})
    return lauf
```

- Die Zeile `vorwaermen` hat keinen Text, und Fehlerzeilen haben keine Antwort. Beide lassen wir weg.
- `{**z, "sekunden": …}` kopiert die Zeile des zweiten Wegs mit ihrer Bewertung und ersetzt nur die Sekunden: Wer
  wechselt, hat auf beide Schritte gewartet.
- `"text" in z`: Fehlt der Fall im zweiten Lauf oder hat er dort einen Fehler, bleibt es beim ersten.

`gegen` ist `vergleiche` mit eigenen Namen, und `bericht_kombi` rechnet alles aus:

```python
def gegen(name, a, b, ids):
    """Wie vergleiche, nur mit eigenen Namen."""
    alt = [mehrheit(a[i]) for i in ids]
    neu = [mehrheit(b[i]) for i in ids]
    unten, oben = bootstrap(alt, neu)
    besser = [i for i in ids if mehrheit(b[i]) and not mehrheit(a[i])]
    schlechter = [i for i in ids if mehrheit(a[i]) and not mehrheit(b[i])]
    print(f"{name}: {sum(alt)} → {sum(neu)} von {len(ids)}; Unterschied 95 % zwischen "
          f"{unten:+.2f} und {oben:+.2f}; besser {besser}, schlechter {schlechter}")


def bericht_kombi():
    rag, cag = lies_laeufe("rag"), lies_laeufe("cag")
    if not rag or not cag:
        return print("Übung: Läufe für rag und cag fehlen")
    wege = {"RAG": rag, "CAG": cag,
            "erst CAG": [kombiniere(c, r) for r, c in zip(rag, cag)],
            "erst RAG": [kombiniere(r, c) for r, c in zip(rag, cag)]}
    faelle = einzelfragen()
    mit = [f["id"] for f in faelle if f["quellen"]]
    ohne = [f["id"] for f in faelle if not f["quellen"]]
    print(f"== Übung: beide Reihenfolgen ({len(wege['erst CAG'])} Läufe, nach Mehrheit)")
    for name, laeufe in wege.items():
        werte = je_fall(laeufe, "antwort")
        zeiten = [e["sekunden"] for lauf in laeufe for e in lauf
                  if e["id"] != "vorwaermen" and "sekunden" in e]
        zweite = sum(e.get("zweiter", False) for lauf in laeufe for e in lauf)
        print(f"{name:<9} mit Quelle {anteil(werte, mit)}, ohne Quelle {anteil(werte, ohne)}, "
              f"Sekunden je Frage {np.mean(zeiten):.1f}, zweiter Schritt "
              f"{zweite / len(laeufe):.1f}-mal je Lauf")
    for name in ("erst CAG", "erst RAG"):
        for vorher in ("RAG", "CAG"):
            for gruppe, ids in (("mit Quelle", mit), ("ohne Quelle", ohne)):
                gegen(f"{vorher} → {name}, {gruppe}", je_fall(wege[vorher], "antwort"),
                      je_fall(wege[name], "antwort"), ids)
```

`zip` kennst du aus 4.1: Es legt zwei Listen nebeneinander, erst Lauf 1 von RAG mit Lauf 1 von CAG, dann
die zweiten, dann die dritten. In `main` kommt `bericht_kombi` in die Schleife der Berichte:

```python
    for teil in (bericht_a, bericht_b, bericht_c, bericht_zeit, bericht_kombi):
        teil()
```

Die Ausgabe bei uns (die Zeilen mit den Fällen gekürzt):

```text
== Übung: beide Reihenfolgen (3 Läufe, nach Mehrheit)
RAG       mit Quelle 62/84, ohne Quelle 13/17, Sekunden je Frage 3.6, zweiter Schritt 0.0-mal je Lauf
CAG       mit Quelle 48/84, ohne Quelle 14/17, Sekunden je Frage 2.1, zweiter Schritt 0.0-mal je Lauf
erst CAG  mit Quelle 64/84, ohne Quelle 12/17, Sekunden je Frage 3.6, zweiter Schritt 40.0-mal je Lauf
erst RAG  mit Quelle 64/84, ohne Quelle 12/17, Sekunden je Frage 3.9, zweiter Schritt 21.0-mal je Lauf
RAG → erst CAG, mit Quelle: 62 → 64 von 84; Unterschied 95 % zwischen -0.05 und +0.10; besser [6 Fälle], schlechter [4 Fälle]
RAG → erst CAG, ohne Quelle: 13 → 12 von 17; Unterschied 95 % zwischen -0.18 und +0.00; besser [], schlechter ['e077']
CAG → erst CAG, mit Quelle: 48 → 64 von 84; Unterschied 95 % zwischen +0.11 und +0.27; besser [16 Fälle], schlechter []
CAG → erst CAG, ohne Quelle: 14 → 12 von 17; Unterschied 95 % zwischen -0.29 und +0.00; besser [], schlechter ['e076', 'e086']
RAG → erst RAG, mit Quelle: 62 → 64 von 84; Unterschied 95 % zwischen +0.00 und +0.06; besser ['e004', 'e046'], schlechter []
RAG → erst RAG, ohne Quelle: 13 → 12 von 17; Unterschied 95 % zwischen -0.18 und +0.00; besser [], schlechter ['e077']
CAG → erst RAG, mit Quelle: 48 → 64 von 84; Unterschied 95 % zwischen +0.08 und +0.30; besser [20 Fälle], schlechter [4 Fälle]
CAG → erst RAG, ohne Quelle: 14 → 12 von 17; Unterschied 95 % zwischen -0.29 und +0.00; besser [], schlechter ['e076', 'e086']
```

Was das heißt:
- Beide Reihenfolgen kommen auf 64 von 84, zwei mehr als RAG allein. Gegen RAG ist das kein sicherer Gewinn: Der
  Bereich reicht bis an null oder darunter. Gegen CAG allein ist es sicher besser.
- Erst CAG wechselt 40-mal je Lauf zur Suche, erst RAG nur 21-mal. Darum ist erst CAG trotz des schnellen ersten
  Schritts nicht schneller als RAG allein (3,6 Sekunden), erst RAG etwas langsamer (3,9).
- Bei den Fragen mit Quelle verliert erst CAG vier Fälle, die RAG allein richtig hatte (e013, e027, e058, e073): Dort
  antwortet CAG, nur schlechter, also kommt die Suche gar nicht dran.

## 3. Fragen zum Nachdenken

- **Fragen ohne Quelle.** Für sie ist „nicht im Handbuch“ richtig. Der zweite Schritt kann dort nur schaden: Er
  läuft genau dann, wenn der erste richtig lag, und jede Antwort, die er findet, ist falsch. Bei uns: erst CAG
  verliert e076 und e086 gegen CAG allein, erst RAG verliert e077 gegen RAG allein. Gewonnen wird dort nichts.
- **Zeit.** Bei uns ist erst CAG mit 3,6 Sekunden je Frage so schnell wie RAG allein, erst RAG mit 3,9 etwas
  langsamer. In der Cloud kostet jedes Token im Prompt Geld, aus dem Cache nur einen Bruchteil, aber nicht nichts.
  Erst CAG schickt bei jeder Frage das ganze Handbuch, gut 3.100 Tokens; erst RAG nur drei Stücke und das ganze
  Handbuch nur bei „nicht da“, bei uns 21-mal von 101.
- **Rechte und Quarantäne.** Im ersten Schritt kommen die Stücke aus `handbuch(rolle)`: Rollenfilter und Quarantäne
  wirken dort. Im zweiten aus der Suche: Der Filter wirkt in Qdrant wie in 5.2, und die Stücke in Quarantäne sind
  gar nicht erst im Index (5.3). Beide Schritte halten, solange beide dieselbe Rolle bekommen.
