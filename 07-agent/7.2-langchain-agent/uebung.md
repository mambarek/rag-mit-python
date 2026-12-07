# Übung 7.2

Wie in 7.1 kann unser Agent einen Urlaubsantrag stellen, aber nicht zurücknehmen. Diesmal baust du das vierte
Werkzeug mit LangChain, und die Rückfrage stellt die Middleware.

Vorbereitung:
1. Qdrant läuft (`docker compose up -d` im Hauptordner des Repositorys), deine `.env` aus 6.1 ist da, Ollama
   läuft mit qwen3:8b.
2. Im Hauptordner des Repositorys einmal `uv sync`, damit LangChain installiert ist.
3. Im Ordner dieser Lektion einmal ausführen: `uv run python pruefen.py` und `uv run python indexieren.py`.

Aufgaben:
1. Baue in `werkzeuge.py` ein Werkzeug `antrag_zuruecknehmen(von: date)` mit `@tool`. Ein Antrag ist an seinem
   ersten Tag erkennbar, denn zwei Anträge derselben Person überschneiden sich nie. Dazu gehören:
   - eine Beschreibung für das Modell in `description`,
   - das Argument `runtime: ToolRuntime[Kontext]`, damit das Werkzeug die angemeldete Person kennt,
   - ein Eintrag in `WERKZEUGE`.
2. Es gelten dieselben Regeln wie in 7.1:
   - Nur Anträge der angemeldeten Person.
   - Erst prüfen: Gibt es einen Antrag, der an diesem Tag beginnt? Wenn nicht, geht ein Fehler an das Modell, ohne
     Rückfrage.
   - Dann die Rückfrage, zum Beispiel „Antrag für Alex Neumann: 01.02.2027 bis 03.02.2027 (3 Arbeitstage)
     zurücknehmen? (j/n)“.
   - Erst nach einem Ja die Zeile aus `antraege.jsonl` entfernen. Zurück an das Modell gehen der Zeitraum und der
     neue Resturlaub.
3. Die Rückfrage stellt die Middleware. Gib `interrupt_on` in `agent.py` einen zweiten Eintrag für
   `antrag_zuruecknehmen`, mit einer eigenen Funktion für `when` und einer eigenen für `description`.
4. Schau dir in `frage_agent` an, was das Modell nach einem Nein liest. Passt `ABGELEHNT` auch zum Zurücknehmen?
5. Probiere es aus, im Ordner dieser Lektion. Nimm einen Zeitraum, der mindestens zwei Wochen nach heute beginnt
   (im Video war es der 1. bis 3. Februar 2027):
   ```bash
   uv run python agent.py "Nimm mir den 1. bis 3. Februar 2027 frei."
   uv run python agent.py "Nimm meinen Urlaub ab dem 1. Februar 2027 zurück."
   uv run python agent.py "Wie viele Urlaubstage habe ich noch?"
   ```
   Hast du im Video mitgemacht, steht der Antrag schon in `antraege.jsonl`. Dann fang mit dem zweiten Befehl an.
   Antworte mit `j`. Danach hast du wieder 18 Tage. Stell den Antrag dann noch einmal, nimm ihn zurück und
   antworte diesmal mit `n`. Lies genau, was das Modell daraus macht.
6. Frage zum Nachdenken: `when` hat schon geprüft, ob es den Antrag gibt. Warum prüft dein Werkzeug trotzdem noch
   einmal?

Tipp zum Prüfen: Eine kleine Funktion `finde_antrag(person, von, antraege)` in `werkzeuge.py` brauchst du dreimal:
im Werkzeug, für `when` und für den Text der Rückfrage. `antraege_von` und `next(…, None)` kennst du aus 7.1.

Tipp zum Datum: Für `when` und `description` kommt `von` noch als Text an. Wie du ihn mit dem Schema des Werkzeugs
prüfst, zeigt dir `zeitraum`.

Tipp zur Rückfrage: Das Ende des Antrags steht nicht im Aufruf, sondern in der Datei. Und `rueckfrage` kann mit
einem weiteren Argument auch „zurücknehmen“ fragen.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
