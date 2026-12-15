# Übung 6.5

Im Video ist das 4b-Modell durch die Schranke gefallen. Ein Grund war die Form: Als Beleg stand oft nur die
Quellennummer, etwa `['[1]']`, statt des Satzes aus der Quelle. Die Prüfung aus 5.1 nimmt Quellennummern wie `[1]`
heraus, bevor sie vergleicht. Vom Beleg bleibt nichts übrig, und ein leerer Beleg zählt nicht. Also zeigt der
Assistent „Das steht nicht im Handbuch.“, auch wenn die Antwort stimmt. Lässt sich das mit einem Satz in den Regeln
beheben?

Vorbereitung:
1. Deine `.env` aus 6.1 (Vorlage in `.env.example`). Ollama muss laufen, denn `modelle.py` misst über die eigene
   Schnittstelle von Ollama.
2. Die zwei kleineren Modelle aus dem Video: `ollama pull qwen3:4b-instruct-2507-q4_K_M` und
   `ollama pull qwen3:1.7b` (für diese Übung reicht das erste).
3. Im Ordner dieser Lektion: `uv run python pruefen.py` und `uv run python indexieren.py`, dann eine Referenz mit den
   Regeln aus dem Video: `uv run python schranke.py --referenz` (einige Minuten).

Aufgaben:
1. Ergänze in `REGELN` in `assistent.py` den Satz über die Belege: Aus „Jeden Satz einzeln.“ wird „Jeden Satz
   einzeln, als eigenen Eintrag, ohne Quellennummer wie [1].“ Die Referenz legst du danach nicht neu an: Sie bleibt
   der Stand aus dem Video.
2. Lass `uv run python modelle.py qwen3:4b-instruct-2507-q4_K_M qwen3:8b` laufen (rund 5 bis 6 Minuten). Hält das
   4b-Modell jetzt die Schranke? Wie viele Antworten sind besser, wie viele schlechter als die Referenz?
3. Was macht derselbe Satz mit qwen3:8b? Lies mit `uv run python modelle.py --roh qwen3:8b NR` zwei Antworten, die
   schlechter geworden sind. Ihre Nummern stehen unter der Zeile des Modells, nach „schlechter:“.
4. Frage zum Nachdenken: Würdest du den Satz behalten? Was müsstest du tun, bevor du ihn auslieferst?

Danach machst du die Änderung an `REGELN` wieder rückgängig.

Tipp zu 2: Die Spalte „Form falsch“ zählt Antworten, deren Inhalt stimmt, deren Belege aber die Prüfung nicht
bestehen. Wird sie kleiner, wirkt der Satz.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
