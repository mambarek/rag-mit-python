# Übung 6.6

Im Video haben die Regeln keinen einzigen Namen gefunden. Namen haben kein festes Format wie eine IBAN oder eine
Mail. Manche stehen aber hinter einem Ankerwort: „Herr Fischer“, „Frau Winter“, „mit Herrn …“. Wie viel bringt eine
Regel für diese Fälle, wenn das Sprachmodell ohnehin mitsucht?

Vorbereitung:
1. Deine `.env` aus 6.1 (Vorlage in `.env.example`), Ollama mit qwen3:8b wie im Video.
2. Alle Befehle laufen im Ordner dieser Lektion.

Aufgaben:
1. Miss den Stand vor deiner Änderung am Entwicklungssatz:
   `uv run python erkennung_messen.py regeln --daten personendaten_entwicklung.jsonl`
   und `uv run python erkennung_messen.py beide --daten personendaten_entwicklung.jsonl` (rund eine Minute).
2. Ergänze in `MUSTER` in `personendaten.py` eine Regel `"NAME"` für ein großgeschriebenes Wort nach „Herr“,
   „Herrn“ oder „Frau“. Wie in der Regel für die Personalnummer gehört das Ankerwort nicht zum Fund.
3. Verbessere die Regel nur mit dem Entwicklungssatz, so oft du willst: Welche Namen findet sie, welche Fehlalarme
   bringt sie?
4. Wenn du zufrieden bist, miss **einmal** am Prüfset: `uv run python erkennung_messen.py beide`. Wie viele Namen
   findet `erkenne()` jetzt, und welche neuen Fehlalarme kommen dazu?
5. Frage zum Nachdenken: Du hast im Video gesehen, welche Namen im Prüfset übersehen werden. Was bedeutet das für
   deine Messung in Aufgabe 4?

Danach machst du die Änderung an `personendaten.py` wieder rückgängig.

Tipp zu 2: Ein Lookbehind wie `(?<=Personalnummer )` muss eine feste Länge haben. Für drei Ankerwörter verbindest
du drei Lookbehinds mit `|` in einer Gruppe, etwa `(?:(?<=Herr )|(?<=Frau ))`.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
