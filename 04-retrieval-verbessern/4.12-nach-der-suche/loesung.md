# Lösung 4.12

Alle Läufe mit den acht Gesetzen und den 64 Fragen aus 4.9, mit den Paragraphen aus 4.10 („Struktur 512“) und mit
bge-m3 für die Fragen und die Sätze. Ein Sprachmodell braucht die Lösung nicht. Gezählt wird wie bei
`nach_suche.py verdichten`: Steht der Belegsatz ganz in einem Stück des Kontexts, und wie viele Tokens hat der Kontext
im Mittel?

## Der Code

```
uv run python loesung.py
```

- `mit_nachbarn(behalten)` bekommt je Satz `True` oder `False` und schaut für jeden Satz auf ein kleines Fenster:
  den Satz davor, ihn selbst und den Satz danach. Ist darin einer `True`, bleibt der Satz. Den Rand erledigt das
  Slicing: `behalten[max(i - 1, 0):i + 2]` hört am Ende der Liste von selbst auf, und `max` verhindert, dass beim
  ersten Satz ein negativer Index von hinten zählt.
- `nachbarfilter()` arbeitet wie `satzfilter` in `nach_suche.py`: dieselben Teile aus `teile_im_budget`, dieselben
  Satzvektoren, dieselbe Schwelle. Nur entscheidet `mit_nachbarn` statt des Vergleichs allein, welche Sätze bleiben.
  Die Kopfzeile bleibt vorn, ein Teil ohne Satz über der Schwelle fällt ganz weg.
- `zeilen()` zählt für vier Wege den Belegsatz im Kontext und die Tokens. Die ersten drei kommen unverändert aus
  `Lauf.stuecke`, also genau aus den Bedingungen im Video.

## Ergebnis

```
Kontext (64 Fragen)     Beleg im Kontext   bge-Tokens Ø
Budget 2.100                          58          1.910
Budget 1.100                          53            899
Sätze ≥ 0,50                          55          1.205
mit Nachbarsatz                       58          1.535
```

## Antworten

**Verliert der Filter mit Nachbarn den Beleg seltener?** Ja. Er hat den Belegsatz bei 58 Fragen im Kontext, so oft wie
die ganzen Stücke. Der Satzfilter allein kommt auf 55. Die drei Fragen, die der Nachbarsatz zurückholt, zeigen zwei
verschiedene Gründe:

- Zeile 44 („Wird mein Urlaub wegen des Mutterschutzes gekürzt?“) und Zeile 59 (Teilzeit für eine bestimmte Zeit): Der
  Belegsatz liegt knapp unter der Schwelle, bei 0,48. Der Satz direkt danach liegt bei 0,55 und bringt ihn mit.
- Zeile 55 („Wer zählt als naher Angehöriger?“): Der Beleg ist eine Aufzählung, und unser Satztrenner aus 4.9 hält
  „sind 1.“ für ein Satzende. So zerfällt der Absatz in vier Teile. Der Anfang liegt bei 0,67 und das Ende knapp bei
  0,50, die beiden mittleren Teile mit Großeltern, Eltern, Ehegatten und Geschwistern bei 0,46 und 0,45. Der
  Satzfilter wirft genau die Mitte der Liste hinaus. Mit Nachbarn kommt sie zurück.

**Wo liegt er bei den Tokens?** Etwa in der Mitte, ein wenig näher am Satzfilter. Mit Nachbarn sind es im Mittel 1.535
Tokens: 330 mehr als beim Satzfilter, aber 375 weniger als bei den ganzen Stücken, also rund ein Fünftel gespart, ohne
einen Beleg zu verlieren. Zum Vergleich das kleinere Budget: Mit 1.100 Tokens bleiben im Mittel 899, aber der Beleg
fehlt dann bei 11 Fragen statt bei 6.

**Was du daraus mitnimmst:** Ein Satz ist für die Suche eine kleine Einheit, für die Bedeutung oft zu klein. Ein Satz
knapp unter der Schwelle oder eine zerschnittene Aufzählung gehen verloren, obwohl ihr Nachbar sicher passt. Das
Fenster aus drei Sätzen fängt das billig ab. Bedenke aber zweierlei: Es sind nur drei Fragen, und „Beleg im Kontext“
sagt noch nicht, dass die Antwort besser wird. Das misst erst der freiwillige Teil mit Sprachmodell und Richter.
