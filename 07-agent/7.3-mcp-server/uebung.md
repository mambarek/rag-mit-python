# Übung 7.3

Wie in 7.1 und 7.2 kann unser Assistent einen Urlaubsantrag stellen, aber nicht zurücknehmen. Diesmal baust du das
vierte Werkzeug in den Server, und die Rückfrage stellt der Server selbst.

Vorbereitung:
1. Qdrant läuft (`docker compose up -d` im Hauptordner des Repositorys), deine `.env` aus 6.1 ist da, Ollama
   läuft mit qwen3:8b.
2. Im Hauptordner des Repositorys einmal `uv sync`, damit das MCP-Paket installiert ist.
3. Im Ordner dieser Lektion einmal ausführen: `uv run python pruefen.py` und `uv run python indexieren.py`.

Aufgaben:
1. Baue in `server.py`, innerhalb von `baue_server`, ein Werkzeug `antrag_zuruecknehmen(von: date)` mit
   `@mcp.tool` und einer Beschreibung für das Modell in `description`. Ein Antrag ist an seinem ersten Tag
   erkennbar, denn zwei Anträge derselben Person überschneiden sich nie. Wer angemeldet ist, weiß das Werkzeug wie
   `resturlaub`: aus `person`, beim Start des Servers festgelegt.
2. Es gelten dieselben Regeln wie in 7.1 und 7.2:
   - Nur Anträge der angemeldeten Person.
   - Erst prüfen: Gibt es einen Antrag, der an diesem Tag beginnt? Wenn nicht, geht ein Fehler an das Modell, ohne
     Rückfrage.
   - Dann die Rückfrage, zum Beispiel „Antrag für Alex Neumann: 01.02.2027 bis 03.02.2027 (3 Arbeitstage)
     zurücknehmen?“
   - Erst nach einem Ja die Zeile aus `antraege.jsonl` entfernen. Zurück an das Modell gehen der Zeitraum und der
     neue Resturlaub.
   - Prüfen und Entfernen stehen unter der Dateisperre, wie beim Beantragen.
3. Die Rückfrage kommt über `Resolve` und `Elicit`, mit einer eigenen Funktion wie `frage_nach`.
4. Schau dir an, was das Modell nach einem Nein liest. Passt `NEIN` auch zum Zurücknehmen?
5. Probiere es aus, im Ordner dieser Lektion. Nimm einen Zeitraum, der mindestens zwei Wochen nach heute beginnt
   (im Video war es der 1. bis 3. Februar 2027):
   ```bash
   uv run python agent.py "Nimm mir den 1. bis 3. Februar 2027 frei."
   uv run python agent.py "Nimm meinen Urlaub ab dem 1. Februar 2027 zurück."
   uv run python agent.py "Wie viele Urlaubstage habe ich noch?"
   ```
   Antworte beide Male mit `j`. Danach hast du wieder 18 Tage. Stell den Antrag dann noch einmal, nimm ihn zurück
   und antworte diesmal mit `n`. Lies genau, was das Modell daraus macht.
6. Zusatz: Biete das Inhaltsverzeichnis des Handbuchs als Resource an, also die Kapitel mit ihren Abschnitten. Starte
   dann ollmcp wie in Teil 4 und rufe die Resource dort ab. Überlege vorher: Welche Kapitel darf sie zeigen?
7. Frage zum Nachdenken: Warum musst du `agent.py` für das neue Werkzeug nicht anfassen?

Tipp zum Prüfen: Eine kleine Funktion `finde_antrag(person, von, antraege)` in `werkzeuge.py` brauchst du zweimal:
im Werkzeug und in der Funktion für die Rückfrage. Hast du die Übung aus 7.2 gemacht, kannst du sie von dort
übernehmen.

Tipp zur Rückfrage: Das Ende des Antrags steht nicht im Aufruf, sondern in der Datei. `rueckfrage` kann mit einem
weiteren Argument auch „zurücknehmen“ fragen. Und gibt es nichts zu fragen, gibt deine Funktion wie `frage_nach`
gleich eine `Bestaetigung` zurück statt `Elicit`.

Tipp zur Resource: Eine Resource meldest du mit `@mcp.resource` an. Als Erstes bekommt sie eine Adresse, zum Beispiel
`handbuch://inhalt`. Kapitel und Abschnitte einer Datei liefert `gliedere` aus `dokument.py`. Wer eine Datei lesen
darf, steht in ihrem Kopf, das kennst du aus 5.2. In ollmcp zeigt `/res` die Resources an, dort steht auch, wie du
eine abrufst.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
