# Übung 7.4

Im Video hat CRAG zwei Rettungsversuche: erst den breiten Blick auf die ersten zehn, dann die neue Frage. Welcher
Schritt bringt was? Das findest du heraus, indem du einen weglässt und misst.

Vorbereitung:
1. Qdrant läuft (`docker compose up -d` im Hauptordner des Repositorys), deine `.env` aus 6.1 ist da, Ollama
   läuft mit qwen3:8b.
2. Im Ordner dieser Lektion einmal ausführen: `uv run python pruefen.py` und `uv run python indexieren.py`.
3. Ein Lauf über alle 101 Fragen dauert mit CRAG etwa 8 Minuten. Lass währenddessen nichts anderes rechnen, sonst
   stimmen die Zeiten nicht.

Aufgaben:
1. Kopiere `graph.py` nach `graph_schmal.py` und nimm den Knoten `breiter` heraus: Passen die ersten drei nicht,
   geht es von `pruefen` direkt zu `umformulieren`. Ändere dafür die Knoten, die Kanten und die Wegfunktion
   `nach_pruefen` samt ihrer Liste der Ziele. Ob der Graph stimmt, zeigt dir
   `uv run python graph_schmal.py --mermaid`.
2. Trag in `messen.py` eine Variante `schmal` ein: in `CODE`, in `finde_fuer` und bei den `choices` von `lauf`.
3. Miss beide Varianten und vergleiche sie:
   ```bash
   uv run python messen.py lauf hand
   uv run python messen.py lauf schmal
   uv run python messen.py vergleich hand schmal
   ```
   Hast du `hand` schon gemessen und seitdem `assistent.py` und `crag.py` nicht geändert, kannst du den ersten
   Befehl weglassen. Bei uns waren alle Läufe einer Variante gleich, ein Lauf je Variante reicht für einen ersten
   Blick. Schau dir dann an: Wie viele der sechs bekannten Fehltreffer findet die Suche noch? Wie oft läuft jetzt der
   Weg `neu`, und rettet er eine Frage? Wie lange dauert eine Frage im Mittel?
4. Zusatz: Manchmal schreibt das Modell die Frage beim Umformulieren unverändert ab, Zeichen für Zeichen. Dann bringt
   die zweite Suche nichts, sie findet dasselbe wie die erste. Baue in `graph.py`, in `nach_umformulieren`, eine
   Bedingung ein, die in diesem Fall direkt zum Rückfall geht. Lass `messen.py` beim Vergleich zusätzlich die Summe der Modellaufrufe je
   Lauf ausgeben. Dann miss `graph` neu und vergleiche mit `hand`: Wie viel spart das, und lohnt es sich?
5. Frage zum Nachdenken: Bei „Zahlt die Firma meine Fahrkarte für Bus und Bahn zur Arbeit?“ steht die richtige Stelle
   unter den Treffern, und trotzdem ist die Antwort falsch. Woran liegt das, und welcher Schritt im Ablauf könnte
   das verhindern? Die Meldungen und Quellen dieser Frage stehen in deinem Lauf `hand` in `messung/`.

Tipp zum Namen: `vergleich` liest alle Dateien, die mit dem Namen der Variante und einem Bindestrich beginnen.
Nennst du deine Variante etwa `hand-schmal`, landen ihre Läufe auch bei `hand`. Mit `schmal` passiert das nicht.

Tipp zu den Einzelfällen: `vergleich` nennt nur die Fragen, die schlechter wurden oder wackeln. Welchen Weg eine Frage
nahm und was sie antwortete, steht in den Läufen selbst: In `messung/schmal-1.jsonl` hat jede Frage eine Zeile mit
`weg`, `text`, `gefunden` und `meldungen`. Such dort etwa nach `"weg": "neu"` und vergleiche mit derselben Frage in
deinem Lauf `hand`.

Tipp zum Zusatz: `graph.py` hat sich geändert, also auch sein Fingerabdruck. Hast du `graph` schon gemessen, bricht
`vergleich` mit „Verschiedene Code-Stände“ ab. Verschiebe die alten Läufe in einen Unterordner von `messung/`, wie
es die Meldung sagt.

Tipp zur Summe: Jeder Eintrag eines Laufs hat das Feld `aufrufe`. Eine kleine Funktion, die je Lauf zusammenzählt,
und eine Zeile in `vergleich`, die das Ergebnis ausgibt, reichen.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
