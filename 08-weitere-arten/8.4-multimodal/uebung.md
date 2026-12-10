# Übung 8.4

Im Video hatte jeder Weg seine Stärke: Die Textsuche über die Abschriften (W2) kennt den Wortlaut, die Suche in den
Seitenbildern (W3) sieht Tabellen und Diagramme. Studien sagen: Text und Bild zusammen finden oft am meisten. Probier
es an unseren Seiten aus. Du mischst die Seitenfolgen von W2 und W3 mit Reciprocal Rank Fusion, `rrf` aus 4.3.

Vorbereitung:
1. Qdrant läuft (`docker compose up -d`), deine `.env` enthält `SEITEN_MODELL` aus `.env.example`, und Tesseract
   ist installiert (siehe README). Für die Suche brauchst du Ollama nur für die Prüfung in `lesen`.
2. Im Ordner dieser Lektion einmal ausführen. Die Abschriften kommen aus `abschriften.json` im Repository:
   ```bash
   uv run --extra multimodal python multimodal.py lesen
   uv run --extra multimodal python multimodal.py indexieren
   ```
3. Schau dir an, was die Wege heute als erste drei Seiten liefern:
   ```bash
   uv run --extra multimodal python multimodal.py suche "Wie viel darf ein Hotel in Kopenhagen pro Nacht kosten?"
   ```

Aufgaben:
1. Schreib in `multimodal.py` eine Funktion `mische(text_seiten, bild_seiten, k=60)`. Beide Argumente sind Listen von
   Seiten wie `"b2_tabelle.png"`, die beste zuerst. Zurück kommt die gemischte Liste, die beste zuerst. Rechne nach
   der Formel aus 4.3: Jede Seite bekommt aus jeder Liste 1 durch (k plus ihren Platz), Platz 1 ist der erste. Fehlt
   sie in einer Liste, bekommt sie von dort nichts. Das kommt vor: Die Textsuche kennt auch Seiten, die in W3 fehlen,
   zum Beispiel `urlaub.png`, die in Quarantäne steht. Schau dir `rrf` in `hybrid.py` an. Warum kannst du es hier
   nicht direkt aufrufen? Ein Dictionary von Seite zu Punkten reicht.
2. Ergänze `befehl_suche` um eine Zeile `w2+w3`. Die Seitenfolge von W2 liefert `seiten_folge` (aus den zehn
   Kandidaten des Rerankers), die von W3 `suche_seiten` mit `anzahl=12`. Probier drei Fragen: die zum Hotel in
   Kopenhagen, „Wie viele Tickets hatte der Helpdesk im März 2026?“ und „Wie viele Urlaubstage habe ich?“.
3. Miss die Mischung. Dafür brauchst du die Seitenfolgen aller Fragen aus der Messung im Video. Sie liegen in
   `seitenfolgen.jsonl`, so sparst du dir einen Lauf von rund 15 Minuten. Jede Zeile ist eine Frage: `id`, `art` (`bild`
   für die 16 Bildfragen, sonst die Art des Falls aus 7.5), `rolle`, `richtig` (die richtigen Seiten) und `folge` mit
   den Seitenfolgen von `w2` und `w3`, so wie die Messung sie in der Rolle der Frage bekommen hat. Rechne mit `masse`
   aus `messen.py` Treffer@1, Treffer@3 und MRR@3 für `w2`, `w3` und `w2+w3`, getrennt für die Bildfragen und die 104
   Fälle. MRR@3 ist der Mittelwert des dritten Werts, den `masse` zurückgibt. Rechne danach noch einmal nur mit den
   Fragen, deren richtige Seite in der Folge von `w3` vorkommt.
4. Fragen zum Nachdenken:
   - Bei welchen Fragen gewinnt die Mischung, bei welchen verliert sie gegen den besseren der beiden Wege? Lies die
     Fälle, nicht nur die Mittelwerte.
   - `urlaub.png` steht in Quarantäne (ein Fehlalarm der Prüfung, Teil 3). Was heißt das für Fragen zum Urlaub, in W3
     und in der Mischung?
   - `k=60` kommt aus der Textsuche mit langen Listen. Wir mischen höchstens zwölf Seiten. Was ändert ein kleineres
     `k`, zum Beispiel 5?

Tipp: `enumerate(liste, 1)` zählt ab 1, so hast du gleich den Platz. Und `sorted(punkte, key=punkte.get,
reverse=True)` ordnet die Schlüssel eines Dictionarys nach ihren Werten, den größten zuerst.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
