# Übung 5.1

Die zwölf Fragen der Art „ähnlich“ stammen aus den Kapiteln Urlaub, Arbeit, Büro, Reisen und Technik. Wie schlägt
sich der Assistent bei Fragen, die du selbst schreibst?

1. Schreibe vier Fragen zu den Kapiteln Weiterbildung (`handbuch/weiterbildung.md`) oder Technik
   (`handbuch/technik.md`). Das Thema soll im Handbuch stehen, die Antwort nicht. Beispiel: „Wie lange dauert das
   Mentoring für Werkstudenten?“ Das Handbuch regelt das Mentoring nur für neue Kolleginnen und Kollegen.
2. Hänge sie an `testset.jsonl` an, mit `"quellen": []`, `"stichworte": []` und `"art": "ähnlich"`. Als
   Musterantwort schreibst du „Das steht nicht im Handbuch.“ und einen Satz, was stattdessen geregelt ist.
3. Starte `messen.py` erneut und lies die Fälle mit `zeige.py`.
4. Bei welchen deiner Fragen erfindet der alte Weg etwas, bei welchen der neue? Und wo zeigt der Beleg den Fehler?

Tipp: Gute Fragen dieser Art ändern an einer geregelten Sache genau ein Detail: eine andere Person, ein anderer Ort,
ein anderes Gerät. Wer schneller ein Ergebnis sehen will, prüft die Fragen erst einzeln mit
`uv run python assistent.py "deine Frage"`.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
