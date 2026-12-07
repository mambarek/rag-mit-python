# Übung 7.1

Unser Agent kann einen Urlaubsantrag stellen, aber nicht zurücknehmen. Wer seine Pläne ändert, steht damit fest.
Baue dafür ein viertes Werkzeug.

Vorbereitung:
1. Qdrant läuft (`docker compose up -d` im Hauptordner des Repositorys), deine `.env` aus 6.1 ist da, Ollama
   läuft mit qwen3:8b.
2. Im Ordner dieser Lektion einmal ausführen: `uv run python pruefen.py` und `uv run python indexieren.py`.

Aufgaben:
1. Baue in `werkzeuge.py` ein Werkzeug `antrag_zuruecknehmen(von)`. Ein Antrag ist an seinem ersten Tag
   erkennbar, denn zwei Anträge derselben Person überschneiden sich nie. Dazu gehören:
   - ein Pydantic-Modell für das Argument `von`,
   - ein Eintrag in `WERKZEUGE` mit einer Beschreibung für das Modell,
   - ein Eintrag im Dictionary von `aufrufen`,
   - eine Methode im `Werkzeugkasten`.
2. Es gelten dieselben Regeln wie beim Beantragen:
   - Nur Anträge der angemeldeten Person.
   - Erst prüfen: Gibt es einen Antrag, der an diesem Tag beginnt? Wenn nicht, geht ein Fehler an das Modell, ohne
     Rückfrage.
   - Dann die Rückfrage, zum Beispiel „Antrag 28.12.2026 bis 30.12.2026 zurücknehmen? (j/n)“.
   - Erst nach einem Ja die Zeile aus `antraege.jsonl` entfernen. Zurück an das Modell gehen der Zeitraum und der
     neue Resturlaub.
3. Probiere es aus, im Ordner dieser Lektion. Nimm einen Zeitraum, der mindestens zwei Wochen nach heute beginnt
   (im Video war es der 28. bis 30. Dezember 2026):
   ```bash
   uv run python agent.py "Nimm mir den 28. bis 30. Dezember frei."
   uv run python agent.py "Nimm meinen Urlaub ab dem 28. Dezember zurück."
   uv run python agent.py "Wie viele Urlaubstage habe ich noch?"
   ```
   Antworte zweimal mit `j`. Danach hast du wieder 18 Tage. Stell den Antrag dann noch einmal, nimm ihn zurück und
   antworte diesmal mit `n`. Lies genau, was das Modell daraus macht.
4. Frage zum Nachdenken: Warum reicht es nicht, in die Beschreibung des Werkzeugs zu schreiben „nur eigene
   Anträge“?

Tipp zum Prüfen: `antraege_von` liefert dir schon alle Anträge der Person. Den ersten passenden findest du mit
`next(…, None)`.

Tipp zum Entfernen: Lies alle Zeilen, behalte die anderen und schreib die Datei mit `write_text` neu.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
