# Übung 8.3

Im Video hat der Graph bei Fragen nach einer ganzen Art von Dingen verloren. Ein Beispiel ist „Welche Formulare gibt es
im Handbuch?“. Die lokale Suche nimmt die zwei Entitäten, die der Frage am ähnlichsten sind. Das sind höchstens zwei
Formulare, im Handbuch stehen aber fünf. Dabei kennt unser Graph die Art jeder Entität. In Teil 3 hast du mit einer Zeile
alle Knoten der Art „Formular“ geholt. Daraus baust du jetzt einen eigenen Weg.

Vorbereitung:
1. Ollama läuft mit qwen3:8b, deine `.env` aus 6.1 ist da.
2. Im Ordner dieser Lektion einmal ausführen: `uv run python pruefen.py`. Die Extraktion aus dem Video liegt als
   `wissensgraph.jsonl` im Repository. Damit sparst du dir die sieben Minuten für `extrahiere`.
3. Schau dir an, was die lokale Suche heute liefert:
   ```bash
   uv run python wissensgraph.py frage "Welche Formulare gibt es im Handbuch?" --weg lokal
   uv run python wissensgraph.py frage "Welche Formulare gibt es im Handbuch?" --weg vektor10
   ```

Aufgaben:
1. Schreib in `wissensgraph.py` eine Funktion `art_in_frage(frage)`. Sie gibt die Art aus `ARTEN` zurück, die die
   Frage nennt, in der Einzahl oder Mehrzahl. Nennt die Frage keine Art, gibt sie `None` zurück. Die Arten als Tupel
   bekommst du mit `typing.get_args(ARTEN)`. Achte darauf, dass „Personalportal“ nicht als „Person“ zählt.
2. Schreib `nach_art(wissensgraph, frage, kennungen)`. Sie liefert die Abschnitte aller Knoten dieser Art, in der
   Reihenfolge von `kennungen`, also wie im Korpus. Nennt die Frage keine Art, liefert sie eine leere Liste.
3. Mach daraus einen Weg: In `Wege.abschnitte` gibt `weg == "art"` die Abschnitte aus `nach_art` zurück, ohne
   Kanten-Zeilen. Und `"art"` kommt ans Ende von `WEGE`. Dann probier es aus:
   ```bash
   uv run python wissensgraph.py frage "Welche Formulare gibt es im Handbuch?" --weg art
   ```
   Wie viele Abschnitte bekommt das Modell? Wie viele der fünf Formulare nennt die Antwort, und stimmt, wofür jedes ist?
   Im Handbuch nachzählen kannst du so: `grep -oh "F-[0-9]*" ../../handbuch/*.md | sort -u`. Das `-h` lässt die
   Dateinamen weg, sonst stünde F-17 zweimal da.
4. Probier noch zwei Fragen: „Welche Fristen muss ich kennen?“ und „Welche Beträge nennt das Handbuch?“. Vergleiche
   jeweils mit `--weg vektor10`.
5. Fragen zum Nachdenken:
   - Die Arten hat ein 8B-Modell vergeben. In Teil 2 hast du gesehen, dass es dabei Fehler macht. Was passiert mit
     deinem Weg, wenn eine Frist als „Regel“ im Graphen steht?
   - Bei manchen Arten hängen sehr viele Abschnitte. Passt das noch in den Kontext von 4.096 Tokens? Was würdest du
     tun, wenn nicht?
   - Wann sollte der Assistent diesen Weg nehmen und wann die Vektorsuche? Erinnere dich an die Weiche aus 8.2.

Tipp zur Mehrzahl: „Formulare“, „Fristen“ und „Regeln“ hängen nur etwas an. „Beträge“, „Vorgänge“ und „Gegenstände“
ändern den Vokal. Ein kleines Dictionary für diese drei reicht.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
