# Übung 9.1

Im Video haben wir in LlamaIndex rund zehn Standardwerte umgestellt, bis es so eingestellt war wie unser Assistent,
und dann suchte es genauso. Aber welcher dieser Werte kostet am meisten, wenn man ihn vergisst? Du stellst je einen
Wert zurück, misst nur die Suche und schaust einmal in den Mitschnitt, was ein weiterer Standardwert ans Modell
schickt. Rate vorher, und schreib deinen Tipp auf.

Vorbereitung:
1. Die Gruppe `frameworks` ist installiert (README), Ollama und Qdrant laufen, die Sammlung von LlamaIndex ist da:
   ```bash
   uv run python mit_llamaindex.py indexieren
   ```
2. Miss einmal den Ausgangspunkt. `suche` misst nur Teil A der Messung, ohne Modell und ohne etwas zu speichern; das
   dauert rund eine Minute:
   ```bash
   uv run python messen.py suche llamaindex
   ```
   Schreib dir Treffer@1, Treffer@3 und MRR auf.

Aufgaben:
1. **top-k der Fusion.** Lösch in `LlamaIndexAssistent.__init__` die Zeile `similarity_top_k=KANDIDATEN` im
   `QueryFusionRetriever` und miss wieder. Wie viele Stücke bekommt der Reranker jetzt? Was heißt das für die drei
   Stücke im Prompt? Stell die Zeile danach wieder her.
2. **Mischen ohne Skalieren.** Setz `mode="simple"` statt `"relative_score"` und miss. `simple` nimmt je Stück den
   höchsten Score aus beiden Listen, ohne sie vorher auf 0 bis 1 zu bringen. Schau dir vorher an, in welchem
   Bereich die Scores der beiden Listen liegen. Im Ordner der Lektion mit `uv run python`:
   ```python
   from mit_llamaindex import LlamaIndexAssistent
   a = LlamaIndexAssistent()
   dicht, woerter = a.suche._retrievers  # der Unterstrich heißt: eigentlich intern
   frage = "Wie viele Urlaubstage habe ich?"
   print([round(n.score, 2) for n in dicht.retrieve(frage)[:5]])
   print([round(n.score, 2) for n in woerter.retrieve(frage)[:5]])
   ```
   Was erwartest du von `simple`? Stell danach `relative_score` wieder her.
3. **Metadaten im Text.** Lösch in `knoten` die vier Zeilen mit `excluded_…`, `metadata_template` und
   `text_template`. Lass dir für ein Stück `knoten(s).get_content(metadata_mode=MetadataMode.EMBED)` ausgeben
   (`from llama_index.core.schema import MetadataMode`): Was steht jetzt vor dem Text? Indexier neu (`indexieren`,
   etwa eine Minute) und miss. Stell danach alles wieder her und indexier noch einmal.
4. **Zusatzaufrufe.** Setz in der Fusion `num_queries=4` und stell eine Frage:
   ```bash
   uv run python mit_llamaindex.py frage "Wie viele Urlaubstage habe ich?"
   ```
   Wie viele Anfragen zeigt der Mitschnitt? Ergänz in `main` hinter der Ausgabe von `zeile(eintrag)` eine Zeile
   `print(eintrag["koerper"]["messages"])`: Worum bittet LlamaIndex das Modell in der ersten Anfrage, und in welcher
   Sprache? Stell `num_queries=1` wieder her und lösch die Zeile.
5. Fragen zum Nachdenken:
   - Welcher der drei Werte aus Aufgabe 1 bis 3 kostet am meisten? Hättest du das ohne Messung gewusst?
   - Aufgabe 4 macht jede Frage teurer. Wann könnte sich das trotzdem lohnen? (Stichwort Multi-Query.)
   - Welche dieser Standardwerte merkst du an der Antwort, welche nur in der Messung?

Tipp: Die Wache `pruefe_sammlung` zählt nur die Stücke, nicht ihren Text. Nach Aufgabe 3 sucht LlamaIndex darum ohne
Fehlermeldung in den neu eingebetteten Stücken; vergiss das zweite `indexieren` am Ende nicht.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
