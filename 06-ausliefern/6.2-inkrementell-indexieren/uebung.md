# Übung 6.2

Nach dem Abgleich kennt ein laufender Server das geänderte Stück nicht. Bisher hilft nur ein Neustart, und der lädt
die Modelle neu. Das geht auch ohne.

Vorbereitung:
1. Deine `.env` aus 6.1 mit `API_KEY_ALLE` und `API_KEY_PERSONAL` (Vorlage in `.env.example`).
2. Einmal ausführen, im Ordner dieser Lektion: `uv run python pruefen.py` und `uv run python indexieren.py`.
3. Server starten, in einem eigenen Terminal: `uv run uvicorn api:app --port 8080`. Warte auf „Application startup
   complete“. Ollama muss laufen.
4. Für curl im anderen Terminal die beiden Schlüssel als Shell-Variablen laden (bash oder zsh):
   `eval "$(grep '^API_KEY_' ../../.env)"`.

Aufgaben:
1. Erst den Fehler sehen. Ändere den Zuschuss und gleiche ab:
   `cp aenderung/arbeit.md ../../handbuch/arbeit.md`, dann `uv run python pruefen.py` und
   `uv run python indexieren.py`. Frag den laufenden Server:
   ```
   curl localhost:8080/antwort -H "X-API-Key: $API_KEY_ALLE" \
     --json '{"frage": "Wie hoch ist der Zuschuss für Stuhl und Schreibtisch?"}'; echo
   ```
   Was antwortet er, und was steht in seinem Terminal?
2. Baue in `api.py` einen Endpoint `POST /neu-laden`, der für jede Rolle die Suche neu aufbaut. Die Modelle sollen
   geladen bleiben. Er soll zurückgeben, wie viele Stücke jede Rolle jetzt durchsucht. Starte den Server danach
   einmal neu, damit er den Endpoint kennt. Dann:
   `curl -X POST localhost:8080/neu-laden -H "X-API-Key: $API_KEY_ALLE"; echo` und
   `uv run python frage.py "Wie hoch ist der Zuschuss für Stuhl und Schreibtisch?"`.
   Die Antwort muss 400 Euro sein, ohne weiteren Neustart.
3. Hol das Handbuch zurück: `git checkout ../../handbuch/arbeit.md`, dann `pruefen.py`, `indexieren.py`,
   `/neu-laden` und noch einmal fragen. Jetzt muss es wieder 300 Euro sein.
4. Frage zum Nachdenken: Wer sollte `/neu-laden` aufrufen dürfen? Reicht der Schlüssel für alle?
5. Frage zum Nachdenken: Du wechselst das Embedding-Modell oder änderst `REGEL` in `pruefen.py`. Was passiert beim
   nächsten Lauf von `indexieren.py` und `pruefen.py`? Wie bringst du das in den Fingerabdruck?

Tipp zu 2: In `lifespan` siehst du, wie für jede Rolle eine Suche entsteht. Genau das brauchst du noch einmal,
mit `client` und `modell` aus der Suche, die schon da ist.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
