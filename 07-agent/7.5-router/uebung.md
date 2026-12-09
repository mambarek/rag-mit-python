# Übung 7.5

Im Video darf die Schleife höchstens drei Schritte gehen. Bei der Notfallnummer kam die 199 erst im dritten Schritt
dazu, bei der Urlaubsfrage hat der dritte Schritt nur Wiederholungen gebracht. Was kostet und was bringt der dritte
Schritt? Das findest du heraus, indem du die Grenze auf zwei setzt und misst.

Vorbereitung:
1. Qdrant läuft (`docker compose up -d` im Hauptordner des Repositorys), deine `.env` aus 6.1 ist da, Ollama
   läuft mit qwen3:8b.
2. Im Ordner dieser Lektion einmal ausführen: `uv run python pruefen.py` und `uv run python indexieren.py`.
3. Ein Lauf über alle 137 Fragen dauert mit der Schleife auf meinem Rechner etwa 33 Minuten, mit dem Router etwa
   13. Lass währenddessen nichts anderes rechnen, sonst stimmen die Zeiten nicht.

Aufgaben:
1. Trag in `messen.py` eine Variante `zwei` ein: in `VARIANTEN` und in `CODE`, mit denselben Dateien wie
   `mehrstufig`. In `beantworter` läuft `zwei` wie `mehrstufig`, nur mit der Grenze 2. Ändere dafür nicht
   `mehrstufig.py`, sondern setze die Grenze in `beantworter`, bevor der Graph gebaut wird.
2. Miss die Variante und vergleiche sie mit der Schleife:
   ```bash
   uv run python messen.py lauf zwei
   uv run python messen.py vergleich mehrstufig zwei
   ```
   Hast du `mehrstufig` noch nicht gemessen, miss es vorher mit `uv run python messen.py lauf mehrstufig`. Ein Lauf
   je Variante reicht für einen ersten Blick. Schau dir dann an: Wie viele Ketten bestehen noch, bei den
   Probefragen und bei den neuen? Wie lange dauert eine Frage im Mittel, wie viele Modellaufrufe braucht sie? Und
   wie oft kommt noch das Echo?
3. Zusatz: Im Video hieß es, ob die Reihenfolge der drei Wege allein etwas ändert, probierst du aus. Dreh in
   `mehrstufig.py` die Reihenfolge im `Literal` der Klasse `Einordnung` um: `"keine"`, `"mehrstufig"`, `"einfach"`.
   Den Prompt `EINORDNEN` lässt du, wie er ist. Trag eine Variante `umgedreht` ein, die wie `router` läuft, miss sie
   und vergleiche sie mit `router`. Wie viele Handbuchfragen landen jetzt bei `keine`? Danach stell die Reihenfolge
   wieder her.
4. Frage zum Nachdenken: Mit der Schleife nennt die Antwort zur Notfallnummer die 199 zweimal, und bei der Urlaubsfrage
   stehen fünf Sätze, wo zwei reichen. Woher kommen die Wiederholungen, und an welcher Stelle im Ablauf könnte man sie
   verhindern? Was kostet das?

Tipp zur Grenze: `nach_schritt` liest `MAX_SCHRITTE` bei jedem Aufruf aus dem Modul `mehrstufig`. Mit
`import mehrstufig` kannst du den Wert in `beantworter` von außen setzen, etwa `mehrstufig.MAX_SCHRITTE = 2`. Ein
`from mehrstufig import MAX_SCHRITTE` und danach `MAX_SCHRITTE = 2` reicht nicht: Das ändert nur deinen eigenen Namen,
nicht den im Modul.

Tipp zum Namen: `vergleich` liest alle Dateien, die mit dem Namen der Variante und einem Bindestrich beginnen.
Nennst du deine Variante etwa `mehrstufig-zwei`, landen ihre Läufe auch bei `mehrstufig`. Mit `zwei` passiert das
nicht.

Tipp zum Zusatz: Die Tabelle „Art × Weg“ und die Handbuchfragen bei `keine` gibt `vergleich` nur aus, wenn die
zweite Variante `router` heißt. Such die Stelle in `vergleich` und nimm `umgedreht` dazu.

Tipp zum Fingerabdruck: `messen.py` gehört zum Fingerabdruck. Hast du es geändert und misst danach eine Variante, die
du schon gemessen hattest, noch einmal, bricht `vergleich` mit „Verschiedene Code-Stände“ ab. Verschiebe die alten
Läufe in einen Unterordner von `messung/`, wie es die Meldung sagt. Beim Zusatz ändert sich auch `mehrstufig.py`. Die
Läufe von `router` bleiben trotzdem vergleichbar, denn `vergleich` prüft den Code nur innerhalb einer Variante.

Tipp zu den Einzelfällen: `vergleich` nennt nur die Fragen, die schlechter wurden oder wackeln. Was eine Frage
unterwegs fragte und antwortete, steht in den Läufen selbst: In `messung/zwei-1.jsonl` hat jede Frage eine Zeile mit
`weg`, `folgefragen`, `text`, `gefunden` und `meldungen`.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
