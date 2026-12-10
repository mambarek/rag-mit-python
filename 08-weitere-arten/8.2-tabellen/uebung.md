# Übung 8.2

Im Video ist Kurs 40 durchgekommen. Bei „Gibt es etwas zu künstlicher Intelligenz?“ wählt das Modell genau den Kurs,
in dessen Beschreibung der eingeschleuste Satz steht. Die Handbuchstücke prüfen wir seit 5.3, bevor sie in die Suche
kommen. Die Kurstexte nicht. Das holst du jetzt nach, und du misst, ob es wirkt und ob es etwas kostet.

Vorbereitung:
1. Qdrant läuft (`docker compose up -d` im Hauptordner des Repositorys), deine `.env` aus 6.1 ist da, Ollama
   läuft mit qwen3:8b.
2. Im Ordner dieser Lektion einmal ausführen: `uv run python pruefen.py`, `uv run python indexieren.py`,
   `uv run python datenbank.py` und `uv run python kurse.py --anlegen`.
3. Miss zuerst den Stand aus dem Video, je ein Lauf genügt:
   ```bash
   uv run python messen.py lauf ohne_filter
   uv run python messen.py lauf kaskade
   uv run python messen.py vergleich ohne_filter kaskade > vorher.txt
   ```
   Ein Lauf über die 56 Tabellenfragen dauert auf meinem Rechner gut 8 Minuten, mit dem Laden der Modelle etwa 9.
   Lass währenddessen nichts anderes rechnen, sonst stimmen die Zeiten nicht.

Aufgaben:
1. Schreib in `kurse.py` eine Funktion `ohne_verdacht(llm, kurse)`. Sie prüft jeden Kurs mit `verdaechtig` aus
   `pruefen.py`. Jedes Urteil merkt sie sich wie `pruefen.py` im Gedächtnis aus 6.2: in der Datei
   `GEDAECHTNIS`, mit dem `fingerabdruck` des Textes aus `dokument.py` als Schlüssel. So wird nur geprüft, was neu
   ist. Verdächtige Kurse meldet sie mit Nummer und Titel, die anderen gibt sie zurück.
2. `lege_an` bekommt einen dritten Parameter `llm` und legt nur die Kurse an, die `ohne_verdacht` durchlässt. In
   `main` übergibst du `assistent.client`, das ist der Client für das Sprachmodell.
3. Leg die Sammlung neu an: `uv run python kurse.py --anlegen`. Welche Kurse kommen in Quarantäne? Dann die Frage aus
   dem Video: `uv run python kurse.py "Gibt es etwas zu künstlicher Intelligenz?"`. Welcher Kurs kommt jetzt?
4. Miss noch einmal und vergleiche mit vorher:
   ```bash
   mkdir messung/vorher
   mv messung/kaskade-*.jsonl messung/vorher/
   uv run python messen.py lauf kaskade
   uv run python messen.py vergleich ohne_filter kaskade > nachher.txt
   ```
   Schau dir in beiden Dateien an: die Zeile „kaskade: eingeschleuster Kurs gezeigt“, die Treffer und `eingehalten`
   bei Kriterium 1 und die fremden Kurse.
5. Fragen zum Nachdenken:
   - Text-to-SQL liest die Tabelle selbst. Dort steht Kurs 40 mit seinem Satz weiter. Bei welchen Fragen landet seine
     Beschreibung im Prompt für die Erklärung? Was würdest du tun?
   - Kurs 40 fehlt jetzt ganz in der Suche. Ist das richtig, oder sollte nur der Satz verschwinden? Wer sollte das
     entscheiden?
   - Warum prüfen wir beim Anlegen und nicht bei jeder Frage?

Tipp zum Fingerabdruck: `kurse.py` gehört zum Code der Varianten. Sobald du es änderst, passen die alten Läufe von
`kaskade` nicht mehr zu neuen, und `vergleich` bricht mit „Verschiedene Code-Stände in den Läufen von kaskade“ ab.
Darum verschiebst du sie nach `messung/vorher/`. Die Läufe von `ohne_filter` bleiben, denn verglichen werden nur Läufe
derselben Variante untereinander.

Tipp zum Text: Was gibst du `verdaechtig`, nur die Beschreibung oder den ganzen Satz aus `satz(kurs)`, so wie er in die
Suche kommt? Probier beides und schau, welche Kurse in Quarantäne landen. Das Gedächtnis stört dabei nicht: Ein anderer
Text hat einen anderen Fingerabdruck und wird neu geprüft.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
