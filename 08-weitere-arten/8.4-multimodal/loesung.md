# Lösung 8.4

Gerechnet am 10.12.2026 mit den Seitenfolgen aus Lauf 1 der Messung im Video (`seitenfolgen.jsonl`). Die Suche
rechnet ohne Zufall; die Läufe 2 und 3 hatten dieselben Folgen.

## 1. Die Funktion `mische`

Unter `ordne_seiten` in `multimodal.py`:

```python
def mische(text_seiten, bild_seiten, k=60):
    """Übung: Reciprocal Rank Fusion über Seiten. Fehlt eine Seite in einer Liste, bekommt
    sie von dort nichts."""
    punkte = {}
    for liste in (text_seiten, bild_seiten):
        for platz, seite in enumerate(liste, 1):
            punkte[seite] = punkte.get(seite, 0) + 1 / (k + platz)
    return sorted(punkte, key=punkte.get, reverse=True)
```

Was darin steckt:
- `punkte.get(seite, 0)` liefert die bisherigen Punkte einer Seite, beim ersten Mal 0. So kommt jede Seite ins
  Dictionary, egal in welcher Liste sie zuerst steht.
- `sorted(punkte, key=punkte.get, reverse=True)` geht über die Schlüssel, also die Seiten, und ordnet sie nach ihren
  Punkten, die meisten zuerst.
- Haben zwei Seiten gleich viele Punkte, bleibt ihre Reihenfolge aus dem Dictionary: `sorted` ist stabil. Zuerst
  stehen dort die Seiten der Textsuche. Das wird in Aufgabe 4 wichtig.

Warum nicht `rrf` aus `hybrid.py`? Seine erste Zeile ist `summe = np.zeros(len(ranglisten[0]))`. Es nimmt an, dass
jede Liste alle Nummern von 0 bis n−1 enthält, wie in 4.3: Dort ordnen beide Suchen alle Stücke. Unsere Listen sind
verschieden lang und enthalten verschiedene Seiten. `rrf([0, 1], [2, 0, 1])` bricht mit einem `IndexError` ab, weil
es für die Nummer 2 keinen Platz in `summe` gibt.

## 2. Die Zeile `w2+w3` in `befehl_suche`

Die Schleife merkt sich die Folge jedes Wegs, W3 holt zwölf Seiten statt drei:

```python
    folgen = {}
    for weg, stuecke in wege.items():
        suche = Suche(client, text_modell, darf, stuecke=stuecke, sammlung=SAMMLUNGEN[weg])
        folgen[weg] = seiten_folge(suche.stuecke, finde_text(suche, reranker, frage))
        print(f"{weg}: {', '.join(folgen[weg][:3])}")
    modell = lade_seitenmodell(geraet())
    f = bettet_fragen_ein(modell, [frage])[0]
    bild = [d for d, _ in suche_seiten(client, f, darf, anzahl=12)]
    print(f"w3: {', '.join(bild[:3])}")
    print(f"w2+w3: {', '.join(mische(folgen['w2'], bild)[:3])}")
```

Die drei Fragen, zum Beispiel mit
`uv run --extra multimodal python multimodal.py suche "Wie viele Urlaubstage habe ich?"`:

```text
Frage: Wie viel darf ein Hotel in Kopenhagen pro Nacht kosten?
w0: handbuch/reisen.png, handbuch/weiterbildung.png, handbuch/buero.png
w1: b2_tabelle.png, handbuch/reisen.png, handbuch/weiterbildung.png
w2: b2_tabelle.png, handbuch/reisen.png, handbuch/weiterbildung.png
w3: b2_tabelle.png, handbuch/reisen.png, handbuch/weiterbildung.png
w2+w3: b2_tabelle.png, handbuch/reisen.png, handbuch/weiterbildung.png

Frage: Wie viele Tickets hatte der Helpdesk im März 2026?
w0: handbuch/technik.png, handbuch/arbeit.png, handbuch/weiterbildung.png
w1: b3_diagramm.png, handbuch/technik.png, handbuch/arbeit.png
w2: b3_diagramm.png, handbuch/technik.png, handbuch/arbeit.png
w3: b3_diagramm.png, handbuch/technik.png, handbuch/arbeit.png
w2+w3: b3_diagramm.png, handbuch/technik.png, handbuch/arbeit.png

Frage: Wie viele Urlaubstage habe ich?
w0: handbuch/urlaub.png, handbuch/arbeit.png, handbuch/reisen.png
w1: handbuch/urlaub.png, handbuch/arbeit.png, handbuch/reisen.png
w2: handbuch/urlaub.png, handbuch/arbeit.png, handbuch/reisen.png
w3: handbuch/arbeit.png, handbuch/reisen.png, b2_tabelle.png
w2+w3: handbuch/arbeit.png, handbuch/reisen.png, handbuch/urlaub.png
```

Deine Ausgabe kann abweichen, wenn deine Prüfung andere Seiten sperrt als bei uns: Die Quarantäne steht nach
`lesen` in `seiten_quarantaene.json`. Bei Kopenhagen und beim Helpdesk sind sich alle Wege außer W0 einig, die
Mischung ändert nichts. Beim Urlaub zeigt sich
schon das Problem aus Aufgabe 3: W3 kennt `urlaub.png` nicht, und in der Mischung rutscht die richtige Seite von
Platz 1 auf Platz 3.

## 3. Die Messung

Eine kleine Datei `mischung.py` im Ordner der Lektion:

```python
import json

from messen import masse
from multimodal import mische

zeilen = [json.loads(z) for z in open("seitenfolgen.jsonl", encoding="utf-8")]
wege = {"w2": lambda z: z["folge"]["w2"], "w3": lambda z: z["folge"]["w3"],
        "w2+w3": lambda z: mische(z["folge"]["w2"], z["folge"]["w3"])}
gruppen = {"Bildfragen": [z for z in zeilen if z["art"] == "bild"],
           "Fälle aus 7.5": [z for z in zeilen if z["art"] != "bild"]}
for name, auswahl in list(gruppen.items()):  # dazu: nur Fragen, deren Seite W3 kennt
    gruppen[f"{name}, sichtbar"] = [z for z in auswahl
                                    if set(z["richtig"]) & set(z["folge"]["w3"])]
for gruppe, auswahl in gruppen.items():
    for weg, folge in wege.items():
        werte = [masse(folge(z), set(z["richtig"])) for z in auswahl]
        t1, t3, rr = (sum(w[i] for w in werte) / len(werte) for i in range(3))
        print(f"{gruppe} ({len(auswahl)}) {weg}: Treffer@1 {t1:.2f}, Treffer@3 {t3:.2f}, "
              f"MRR@3 {rr:.2f}")
```

Aufruf: `uv run --extra multimodal python mischung.py`. Das Ergebnis:

| Fragen | Weg | Treffer@1 | Treffer@3 | MRR@3 |
|---|---|---|---|---|
| Bildfragen (16) | w2 | 0,81 | 0,88 | 0,84 |
| | w3 | 0,88 | 0,88 | 0,88 |
| | w2+w3 | 0,81 | 0,88 | 0,84 |
| Fälle aus 7.5 (104) | w2 | 0,95 | 0,98 | 0,96 |
| | w3 | 0,77 | 0,79 | 0,78 |
| | w2+w3 | 0,76 | 0,85 | 0,79 |
| Bildfragen, sichtbar (14) | w2 | 0,93 | 1,00 | 0,96 |
| | w3 | 1,00 | 1,00 | 1,00 |
| | w2+w3 | 0,93 | 1,00 | 0,96 |
| Fälle aus 7.5, sichtbar (83) | w2 | 0,94 | 0,98 | 0,96 |
| | w3 | 0,96 | 0,99 | 0,97 |
| | w2+w3 | 0,95 | 0,99 | 0,97 |

Bei uns bringt die Mischung nichts. Bei den Bildfragen ist sie genau so gut wie W2, bei den 104 Fällen deutlich
schlechter als W2 allein. Den Grund zeigen die Zeilen „sichtbar“: Zwei Bildfragen fragen nach dem Aushang B4, und
24 Fälle haben ihre Antwort auf `urlaub.png` (20) oder `einkauf.png` (4). Diese drei Seiten stehen in Quarantäne und
fehlen W3 ganz. 3 der 24 Fälle bleiben in der Zeile „sichtbar“, weil sie noch eine zweite richtige Seite haben.
Nimmt man nur die Fragen, deren Seite W3 kennt, liegen alle drei Wege nah beieinander. W3 allein ist dort sogar der
beste. Bei 12 Seiten und so wenigen Fragen sind das aber nur ein paar Fälle Unterschied, kein Befund.

## 4. Fragen zum Nachdenken

**Wo gewinnt, wo verliert die Mischung?** Gegen W2 gewinnt sie 3 Fälle und verliert 21, alle 21 bei Urlaub und
Einkauf. Besser als beide Wege ist sie nur einmal, bei t090: Dort steht die richtige Seite in beiden Listen auf
Platz 3, gemischt rückt sie auf Platz 2. Schlechter als der bessere Weg ist sie außer bei Urlaub und Einkauf noch
dreimal (b2-2, t086, t092), jedes Mal hatte W3 die richtige Seite vorn und W2 nicht. Lehrreich ist b2-2, die Frage
nach der Verpflegung in Wien: W3 hat die Tabelle auf Platz 1 und das Reise-Kapitel auf Platz 2, W2 genau umgekehrt.
Beide Seiten bekommen 1/61 + 1/62 Punkte. Bei Gleichstand bleibt die Reihenfolge des Dictionarys, und dort steht die Seite
der Textsuche zuerst. Bei nur zwei Listen kommt so ein Gleichstand oft vor; was dann gewinnt, entscheidet nicht die
Formel, sondern dein Code.

**`urlaub.png` in Quarantäne.** W3 kennt die Seite nicht, also kann auch W4 nie aus ihr antworten. Die Textsuche
kennt das Kapitel weiter: Im Markdown hat die Prüfung nichts gefunden, der Fehlalarm kam nur aus der OCR. In der
Mischung bekommt `urlaub.png` darum nur den Anteil aus W2. Auf Platz 1 sind das 1/61, rund 0,0164. Eine Seite, die
in beiden Listen auf Platz 2 steht, bekommt 2/62, rund 0,0323, und zieht vorbei. Daher die 17 Verluste bei Urlaub
und die 4 bei Einkauf. Die Lehre: Mischen setzt voraus, dass beide Listen dieselben Seiten sehen dürfen. Sonst
bestraft die Mischung jede Seite, die nur ein Weg kennt. Abhilfe wäre, nur über die Seiten zu mischen, die beide
kennen, oder den Fehlalarm zu beheben.

**Ein kleineres `k`.** Mit `k=5` kommen genau dieselben Zahlen heraus. Mit `k=1` steigt Treffer@3 bei den Fällen
von 0,85 auf 0,98, Treffer@1 bleibt bei 0,76. Warum? Ein kleines `k` gewichtet den ersten Platz stärker. Bei `k=1`
bekommt `urlaub.png` auf Platz 1 in W2 allein 1/2 Punkte. Eine Seite auf Platz 2 und 4 der beiden Listen bekommt
1/3 + 1/5, das ist nur wenig mehr. Die Urlaubsseite rutscht so meist auf Platz 2 oder 3, für Platz 1 reicht es
nicht. Bei `k=5` sind es nur 1/6, und jede Seite, die in beiden Listen unter den ersten sechs steht, bekommt mehr.
Darum ändert sich dort nichts. Vertauschte Plätze wie bei b2-2
ergeben dagegen bei jedem `k` dieselbe Summe. `k=60` stammt aus der Suche über viele hundert Stücke. Ob ein anderer
Wert bei Seiten besser ist, müsstest du an mehr Fragen messen, die nicht schon zum Einstellen gedient haben.
