# Übung 6.4

Seit 6.3 schickt der Server mit jeder Antwort die Trace-ID im Header `X-Trace-Id` zurück. Damit kann eine App später
melden, ob die Antwort geholfen hat: Daumen hoch oder runter. In Langfuse heißt so ein Urteil Score, und er hängt
direkt am Trace.

Vorbereitung:
1. Langfuse läuft, wie im Video: `uv sync --extra langfuse`, im Ordner dieser Lektion `uv run python einrichten.py`
   und `docker compose up -d`.
2. Deine `.env` aus 6.1 mit den drei Werten für Langfuse (trägt `einrichten.py` ein). Ollama muss laufen.
3. Einmal ausführen: `uv run python pruefen.py` und `uv run python indexieren.py`.

Aufgaben:
1. Baue in `api.py` einen Endpoint `POST /feedback`. Er bekommt im Body eine Trace-ID `trace_id` (Text) und ein
   Urteil `gut` (true oder false) und verlangt denselben Schlüssel wie `/antwort`. Das Urteil schickt er als Score
   `feedback` an Langfuse:
   `create_score(trace_id=…, name="feedback", value=…, data_type="BOOLEAN")`, mit 1 für gut und 0 für schlecht.
2. Probiere es aus: Stell eine Frage mit `curl -i`, nimm die ID aus dem Header und schick sie an `/feedback`. Schau
   dann in Langfuse beim Trace nach.
3. Starte den Server neu und schick als Erstes ein Feedback, noch vor jeder Frage, zum Beispiel zur ID aus Aufgabe 2.
   Klappt das auch?
4. Frage zum Nachdenken: Warum reicht die Trace-ID aus dem Header, damit das Urteil beim richtigen Trace landet?

Tipp zu 1: Den Client hat `LangfuseSpur` im Klassenattribut `client`. Ein Modell für den Body baust du mit
`BaseModel` wie `Anfrage`.

Tipp zu 3: Wann wird `LangfuseSpur.client` angelegt?

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
