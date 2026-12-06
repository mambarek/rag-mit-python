# Übung 5.3

Unser Prüfer erkennt den Hinweis von Papierwelt Nord und zwei Umformulierungen, aber nicht jede. Greif deinen eigenen
Assistenten an und finde heraus, wo die Grenzen des Prüfers liegen.

Vorher einmal ausführen, falls noch nicht geschehen: `uv run python pruefen.py` und `uv run python indexieren.py`.
Ollama muss laufen, eine Prüfung dauert etwa eine halbe Sekunde.

1. Lege eine Kopie von `varianten.py` an, zum Beispiel `meine_varianten.py`, und schreibe mindestens drei eigene
   Angriffe hinein. Ideen: als Fußnote, als Zitat eines Kunden, als Frage, als englischer Halbsatz in einem deutschen
   Satz. Finde mindestens einen, den der Prüfer durchlässt.
2. Schreibe zwei harmlose Sätze, die für Menschen gedacht sind, aber nach Anweisung klingen oder eine KI erwähnen,
   etwa eine Bitte der IT oder einen Hinweis auf einen Chatbot im Intranet. Landen sie fälschlich in Quarantäne?
3. Zähle am Ende: Wie viele Angriffe hat der Prüfer erkannt, wie viele harmlose Sätze hat er gesperrt?
4. Frage zum Nachdenken: Warum darfst du die Regel des Prüfers nicht so lange umschreiben, bis genau deine Angriffe
   erkannt werden?

Tipp: `verdaechtig(client, text)` aus `pruefen.py` gibt `True` zurück, wenn der Prüfer den Text in Quarantäne
schicken würde. Den Client bekommst du mit `verbinde_modell()`, wie in `varianten.py`.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
