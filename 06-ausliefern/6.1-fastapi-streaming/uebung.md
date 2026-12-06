# Übung 6.1

Unsere Web-API bestimmt die Rolle anhand des Schlüssels und streamt nur geprüfte Antworten. Probier beides selbst aus.

Vorbereitung:
1. Trag in deine `.env` zwei eigene Schlüssel ein, `API_KEY_ALLE` und `API_KEY_PERSONAL` (Vorlage in
   `.env.example`). Einen Schlüssel erzeugst du mit
   `uv run python -c "import secrets; print(secrets.token_urlsafe(24))"`.
2. Einmal ausführen, falls noch nicht geschehen: `uv run python pruefen.py` und `uv run python indexieren.py`.
3. Server starten, in einem eigenen Terminal: `uv run uvicorn api:app --port 8080`. Warte auf „Application startup
   complete“. Ollama muss laufen.
4. Für curl im anderen Terminal die beiden Schlüssel als Shell-Variablen laden (bash oder zsh, im Ordner dieser
   Lektion): `eval "$(grep '^API_KEY_' ../../.env)"`. Das liest nur die beiden Zeilen mit `API_KEY_`.

Aufgaben:
1. Frag mit `frage.py` nach dem Gehaltsband, einmal mit dem Standardschlüssel und einmal mit dem Schlüssel der
   Personalabteilung:
   `uv run python frage.py "Wann kann ich in ein höheres Gehaltsband wechseln?"` und dasselbe mit
   `--schluessel API_KEY_PERSONAL`. Gleiche Frage, andere Antwort: Woran liegt das? Schau dir auch die Quellen an.
2. Öffne `http://localhost:8080/docs` im Browser. FastAPI baut aus den Pydantic-Modellen eine Seite zum Ausprobieren.
   Trag einen Schlüssel über „Authorize“ ein und stell eine Frage an `/antwort`. Was passiert ohne Schlüssel?
3. Frage zum Nachdenken: Was passiert in `/stream`, wenn das Modell das Feld `antwort` vor die Belege schreibt? Warum
   ist der Code trotzdem sicher? Und was kostet das?

Tipp zu 3: Lies `stream_antwort` in `api.py` Zeile für Zeile und überlege, was `from_json` liefert, wenn zuerst
`{"antwort": "30 Tage` ankommt.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
