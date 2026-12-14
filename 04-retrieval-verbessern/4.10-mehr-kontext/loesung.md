# Lösung 4.10

Alle Läufe mit den acht Gesetzen und den 64 Fragen aus 4.9 und mit den mitgelieferten Kontextsätzen aus
`kontexte.jsonl`. Die Spalten sind dieselben wie im Video: MRR, B2100 (Belegsatz beim Budget von 2.100 Tokens), U1100
und U2100 (Belegsatz mit Satz davor und danach am Stück), Tok@3 (Tokens der ersten drei Treffer). Das Urteil ist
derselbe Bootstrap wie in 4.5. BM25 rechnet ohne Zufall, die Zahlen sind auf jedem Rechner gleich.

## Der Code

```
uv run python loesung.py
```

- `lade_bm25()` lädt `4.3-hybrid-suche/bm25.py` über seinen Pfad (`importlib.util.spec_from_file_location`). Die
  Klasse bleibt unverändert, und es kommt kein zweiter Ordner in `sys.path`. Das zählt hier: Beide Ordner haben eine
  Datei `loesung.py`. Stünden beide in `sys.path`, hinge es von der Reihenfolge ab, welche Python lädt.
- `ranglisten_bm25()` baut je Variante einen BM25-Index über die Texte der Sucheinheiten, also genau das, was in
  Qdrant den Vektor bekommt: ohne Kopfzeile, mit Kopfzeile, mit Kopfzeile und Kontextsatz. Jede Frage bekommt eine
  vollständige Rangliste; bei gleichem Score kommt die kleinere Nummer zuerst, wie in Qdrant.
- Bewertet wird mit `vergleich.bewerte()`, also mit derselben Lieferregel wie im Video. Nur die Suche ist anders.

## Ergebnis

```
Variante                 Einh. Ø Tok   MRR  B2100  U1100  U2100  Tok@3
BM25 S512 ohne Kopf        194   225  0.39   0.52   0.42   0.50    721
BM25 Struktur 512          194   244  0.39   0.52   0.42   0.50    769
BM25 S512 +Kopf +Satz      194   303  0.43   0.52   0.45   0.52    983
BM25 Struktur 512 gegen BM25 S512 ohne Kopf: MRR ±0.00, kann Zufall sein (+11/−8)
BM25 S512 +Kopf +Satz gegen BM25 Struktur 512: MRR +0.04, hält, knapp (+14/−19)
```

## Antworten

**Wie weit liegt BM25 hinter der Suche mit Vektoren?** Weit. Struktur 512 kommt mit Vektoren auf einen MRR von 0,77,
mit BM25 auf 0,39. Beim Budget findet BM25 den Belegsatz bei gut der Hälfte der Fragen (0,52), die Vektoren bei 0,91.
Der Grund steht schon in 4.3: Unsere Fragen sind Alltagssprache („Wie viele Wochen vor der Geburt darf ich nicht mehr
arbeiten?“), das Gesetz spricht von „Entbindung“ und „Schutzfrist“. BM25 zählt nur gleiche Wörter.

**Hilft die Kopfzeile BM25?** Einen Vorteil konnten wir nicht zeigen. Der MRR bleibt bei 0,39; 11 Fragen werden
besser, 8 schlechter. Bei den Vektoren brachte die Kopfzeile +0,06 (hält). Warum BM25 kaum etwas davon hat: Die Wörter
der Kopfzeile, etwa der Name des Gesetzes und des Abschnitts, stehen in vielen Stücken desselben Gesetzes. Solche
Wörter gewichtet BM25 gering, sie unterscheiden die Stücke kaum. Nur der Titel des Paragraphen ist je Stück eigen.

**Hilft der Kontextsatz?** Der MRR steigt um 0,04, und das Urteil hält, wenn auch knapp. Schau aber auf die Klammer:
14 Fragen werden besser, 19 schlechter. Der Mittelwert steigt, weil einige Fragen viele Plätze nach oben springen,
während viele andere nur ein wenig abrutschen. Beim Budget ändert sich fast nichts (B2100 bleibt 0,52, U2100 steigt
von 0,50 auf 0,52). Für die Praxis heißt das: Der Kontextsatz bringt BM25 neue Wörter, aber bei unseren Fragen nicht
genug, um den Abstand zur Suche mit Vektoren zu verkleinern. In einer Probe mit den Kontextsätzen eines größeren
lokalen Modells stieg der MRR um 0,06, und das Urteil hielt (Probe vom 14.12.2026; diese Sätze liegen nicht im Repo).

**Was du daraus mitnimmst:** Ein Mittelwert, der „hält“, sagt noch nicht, dass die meisten Fragen besser werden. Zähl
immer mit, wie viele Fragen gewinnen und wie viele verlieren. Und: Contextual Retrieval wurde für die Suche mit
Vektoren und für BM25 zusammen vorgeschlagen, verbunden durch eine Fusion wie in 4.3. Wenn du weitermachen willst:
Verbinde beide Ranglisten mit der Fusion aus 4.3 und miss, ob der Kontextsatz in der Fusion mehr bringt als allein.
