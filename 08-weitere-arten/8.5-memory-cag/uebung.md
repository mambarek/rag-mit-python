# Übung 8.5

Im Video hatten beide Wege ihre Schwäche: CAG liest das ganze Handbuch und sagt trotzdem manchmal „nicht im
Handbuch“, die Suche findet manches nicht. Eine Studie von 2024 verbindet beide: erst die Suche, und nur wenn das
Modell die gefundenen Stücke für unzureichend hält, das ganze Wissen im Prompt. Du baust die andere Reihenfolge,
erst CAG, dann suchen, und rechnest danach beide Reihenfolgen aus den Läufen der Messung aus.

Vorbereitung:
1. Ollama läuft mit 4.096 Tokens Kontext wie im Setup, Qdrant läuft (`docker compose up -d`), der Index aus den
   Lektionen davor ist da.
2. Für Aufgabe 2 brauchst du gespeicherte Läufe von `rag` und `cag` im Ordner `messung/`. Hast du die Messung aus
   dem Video nicht selbst laufen lassen, reicht je ein Lauf:
   ```bash
   uv run python messen.py lauf cag
   uv run python messen.py lauf rag
   ```

Aufgaben:
1. Schreib in `cag.py` eine Funktion `erst_cag(assistent, ablauf, frage, quellen)`. Sie beantwortet die Frage mit
   `beantworte`, also mit dem ganzen Handbuch. Kommt `NICHT_DA` zurück, sucht sie wie in 7.4 mit
   `finde_im_graph(ablauf, frage)` und lässt `assistent.entscheide` mit den gefundenen Stücken antworten. Zurück
   kommen der Text und der Weg: `"cag"` oder `"suche"`. Ergänze `main` um einen Schalter `--dann-suchen`. Dafür
   braucht der Assistent die Suche, also `Assistent(args.rolle)`, und den Graphen aus `baue_graph(assistent)` in
   `graph.py`. Probier drei Fragen: „Wann ist die Kernzeit?“, „Gibt es ein Jobticket?“ und eine Frage, bei der CAG
   in deinen Läufen „nicht im Handbuch“ gesagt hat, die Suche aber richtig lag.
2. Rechne beide Reihenfolgen aus, ohne neue Läufe. Schreib in `messen.py` einen Bericht `bericht_kombi()`. Lauf für
   Lauf nimmst du je einen Lauf von `rag` und von `cag` (`zip`) und baust daraus zwei neue Läufe:
   - **erst CAG:** die Zeile von CAG, außer ihr Text ist `NICHT_DA`. Dann die Zeile von RAG.
   - **erst RAG:** die Zeile von RAG, außer ihr Text ist `NICHT_DA`. Dann die Zeile von CAG.

   Die Sekunden einer Frage sind die des ersten Schritts, beim Wechsel plus die des zweiten. Vergleich RAG, CAG und
   beide Reihenfolgen mit `anteil`, getrennt für Fragen mit und ohne Quelle. Zähl, wie oft der zweite Schritt nötig
   war, und gib die mittleren Sekunden je Frage aus. Für den Unterschied zwischen zwei Wegen nimmst du `bootstrap`
   wie in `vergleiche`; `vergleiche` selbst schreibt fest „RAG“ und „CAG“ davor. Häng den Bericht in `main` an.
3. Fragen zum Nachdenken:
   - Bei Fragen ohne Quelle ist „nicht im Handbuch“ richtig. Was kann der zweite Schritt da nur bewirken?
   - Welche Reihenfolge ist bei dir schneller? Und in der Cloud, wo jedes Token im Prompt Geld kostet, auch aus dem
     Cache ein Bruchteil des Preises?
   - Halten Rechte und Quarantäne in beiden Schritten? Schau nach, woher die Stücke jeweils kommen.

Tipp: `{e["id"]: e for e in lauf}` macht aus einem Lauf ein Dictionary von der Nummer der Frage zu ihrer Zeile. Die
Zeile mit der Nummer `"vorwaermen"` gibt es nur bei CAG. Die fertigen Läufe gibst du `je_fall` als Liste, so wie
`lies_laeufe` sie liefert.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
