# Übung 8.1

Im Video hat der Prompt zum Umschreiben zwei Felder: erst `thema`, dann `frage`. In meiner Probe war das Feld
`thema` nur in einem Fall entscheidend, beim Formular F-17. Lohnt sich das zweite Feld also wirklich? Das findest du
heraus, indem du es weglässt und an allen Folgefragen misst.

Vorbereitung:
1. Qdrant läuft (`docker compose up -d` im Hauptordner des Repositorys), deine `.env` aus 6.1 ist da, Ollama
   läuft mit qwen3:8b.
2. Im Ordner dieser Lektion einmal ausführen: `uv run python pruefen.py` und `uv run python indexieren.py`.
3. Ein Lauf über die 52 Folgefragen dauert mit `umschreiben` auf meinem Rechner etwa 5 Minuten. Lass währenddessen
   nichts anderes rechnen, sonst stimmen die Zeiten nicht.

Aufgaben:
1. Schreib in `messen.py` eine Funktion `nur_frage(assistent, nachricht, verlauf, spur)`. Sie arbeitet wie
   `eigenstaendig` in `gespraech.py`, aber mit einem Prompt ohne `thema` und einer Klasse `NurFrage`, die nur das Feld
   `frage` hat. Nimm genau diesen Prompt, damit deine Zahlen mit meinen vergleichbar sind:
   ```text
   Du bekommst den Verlauf eines Gesprächs über das Handbuch der Nordwind GmbH und eine neue Nachricht.
   frage: die neue Nachricht als vollständige Frage, die man ohne den Verlauf versteht. Fehlt ihr das Thema, nimm es aus dem Verlauf. Beantworte sie nicht.
   ```
   Das sind genau zwei Zeilen. Im Code teilst du sie wie in `gespraech.py` mit einem Backslash am Zeilenende.
2. Trag eine Variante `nur_frage` ein: in `VARIANTEN`, in `CODE` (mit denselben Dateien wie `umschreiben`) und in
   `texte`, wo sie statt `eigenstaendig` deine Funktion benutzt. `gespraech.py` bleibt unverändert.
3. Miss beide Varianten und vergleiche sie:
   ```bash
   uv run python messen.py lauf umschreiben
   uv run python messen.py lauf nur_frage
   uv run python messen.py vergleich umschreiben nur_frage
   ```
   Ein Lauf je Variante reicht für einen ersten Blick, denn in meiner Messung kamen die drei Läufe einer Variante
   Fall für Fall gleich heraus. Schau dir an: Wie viele Folgefragen mit Bezug bestehen `eindeutig`, bei den
   Probefällen und bei den neuen? Was wird aus dem Fall mit dem Formular F-17 (`f09`)? Und bleiben die Themenwechsel
   unberührt?
4. Frage zum Nachdenken: Das Feld `thema` kostet bei jedem Umschreiben ein paar Wörter mehr, die das Modell schreiben
   muss. Woran würdest du entscheiden, ob es bleibt? Und warum reicht es nicht, nur auf die Gesamtzahl zu schauen?

Tipp zum Fingerabdruck: `messen.py` gehört zum gemeinsamen Fingerabdruck aller Varianten. Sobald du es änderst,
passen die alten Läufe nicht mehr zu den neuen, und `vergleich` bricht mit „Verschieden in den Läufen: gemeinsam“
ab. Verschiebe die alten Läufe in einen Unterordner von `messung/`, etwa `messung/vorher/`, und miss `umschreiben` neu.
Darum steht `lauf umschreiben` oben mit drin.

Tipp zum Span: Gib deiner Funktion einen Span mit dem Namen `umschreiben`, wie in `eigenstaendig`. `messen.py` zählt
Modellaufrufe über die Namen der Spans. So zählt dein Aufruf mit, und die Kosten beider Varianten sind vergleichbar.

Tipp zum Lesen: `vergleich` nennt nur die Fälle, die besser oder schlechter wurden. Wie eine Folgefrage verstanden
wurde, steht in den Läufen selbst: In `messung/nur_frage-1.jsonl` hat jeder Fall eine Zeile mit `eigenstaendig`,
`text` und `gefunden`.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
