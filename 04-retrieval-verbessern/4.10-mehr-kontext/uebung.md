# Übung 4.10

Die Aufgabe läuft im Ordner der Lektion und braucht weder Qdrant noch ein Sprachmodell: Die Kontextsätze liegen in
`kontexte.jsonl`, gesucht wird mit BM25.

## Aufgabe: Hilft der Kontextsatz auch der Stichwortsuche?

In 4.3 hast du BM25 von Hand gebaut, die klassische Stichwortsuche. Contextual Retrieval wurde nicht nur für die
Suche mit Vektoren vorgeschlagen, sondern auch für BM25: Der Kontextsatz bringt Wörter ins Stück, die sonst nur in
der Umgebung stehen.

1. Bau je Frage eine Rangliste mit der Klasse `BM25` aus `4.3-hybrid-suche/bm25.py`, unverändert, über die
   Sucheinheiten von drei Varianten: „Struktur 512 ohne Kopf“, „Struktur 512“ und „S512 +Kopf +Satz“. Die Varianten
   baut `vergleich.baue(name, texte, kontexte)`, die Kontextsätze liest `kontextsaetze.lies_kontexte()`.
2. Bewerte die Ranglisten mit `vergleich.bewerte()` und gib sie mit `vergleich.zeile()` aus. Wie weit liegt BM25
   beim MRR hinter der Suche mit Vektoren aus dem Video?
3. Hilft die Kopfzeile BM25? Hilft der Kontextsatz? Wie sicher ist jeweils das Urteil (`vergleich.urteilszeile()`)?

Tipp: Lade `bm25.py` über seinen Pfad mit `importlib.util.spec_from_file_location`. So kommt kein zweiter Ordner in
`sys.path`.

Die Lösung steht in `loesung.md`, der Code in `loesung.py`.
