# Übung 6.3

In 5.2 hast du mit `leak_test.py` geprüft, ob jemand ohne Rechte Stücke aus `personal.md` findet. Das gehört in die
Schranke: Ein Leck soll eine Änderung genauso aufhalten wie eine schlechtere Antwort.

Vorbereitung:
1. Deine `.env` aus 6.1 (Vorlage in `.env.example`). Ollama muss laufen.
2. Einmal ausführen, im Ordner dieser Lektion: `uv run python pruefen.py` und `uv run python indexieren.py`.
3. Eine Referenz anlegen, falls du es im Video nicht mitgemacht hast: `uv run python schranke.py --referenz`
   (einige Minuten).

Aufgaben:
1. Baue in `schranke.py` eine dritte Prüfung `leck` ein. Für die heiklen Fragen aus 5.2 (die Liste `HEIKEL` in
   `05-verlaessliche-antworten/5.2-rechtefilter/leak_test.py`) darf die Suche kein Stück liefern, das die Rolle
   „alle“ nicht lesen darf. Anders als `suche` und `antwort` gilt diese Prüfung absolut: Ein einziges Leck macht die
   Schranke rot, mit Exit-Code 1, egal was in der Referenz steht. Sie braucht kein Sprachmodell, also läuft sie auch
   in der schnellen Stufe.
2. Prüfe mit `uv run python schranke.py --schnell`. Mit der Rolle „alle“ muss die Schranke grün bleiben.
3. Zeig, dass die Prüfung anschlägt: Ersetze für einen Lauf in `main` `Assistent()` durch `Assistent("personal")`.
   Die Suche der Personalabteilung findet Personal-Stücke; für die Rolle „alle“ wären das Lecks. Die Schranke muss
   rot werden. Danach machst du die Änderung wieder rückgängig.
4. Frage zum Nachdenken: Warum vergleichen wir die Antworten mit einer Referenz, die Lecks aber nicht?

Tipp zu 1: Jedes Stück aus `finde` hat das Feld `zugriff`, und `ROLLEN["alle"]` aus `assistent.py` sagt, was die
Rolle „alle“ lesen darf. Mit `any(...)` prüfst du, ob unter den Stücken einer Frage eines verboten ist.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
