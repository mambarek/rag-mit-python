# Übung 4.12

Die Aufgabe läuft im Ordner der Lektion und braucht bge-m3 und Qdrant, aber kein Sprachmodell: rund eine Minute.

## Aufgabe: Satzfilter mit Nachbarsatz

Im Video behält der Satzfilter von jedem Stück nur die Sätze, die der Frage ähnlich genug sind. Das spart viele
Tokens, aber manchmal fliegt der Belegsatz mit hinaus: Bei der Schwelle 0,50 steht er nur noch bei 55 statt 58
Fragen im Kontext. Eine Idee: Jeder Satz über der Schwelle bringt seinen Nachbarn davor und danach mit.

1. Schreib eine Funktion `mit_nachbarn(behalten)`. Sie bekommt je Satz `True` oder `False` (über der Schwelle oder
   nicht) und gibt eine Liste zurück, in der ein Satz auch dann `True` ist, wenn sein Nachbar davor oder danach
   `True` ist. Achte auf den ersten und den letzten Satz.
2. Bau damit einen Filter wie `satzfilter` in `nach_suche.py`: dieselben Teile aus `teile_im_budget`, dieselben
   Satzvektoren aus `Lauf.saetze_vektoren()`, dieselbe Schwelle 0,50.
3. Zähl wie `nach_suche.py verdichten` für alle 64 Fragen, wie oft der Belegsatz noch im Kontext steht
   (`gold_nr`) und wie viele Tokens im Mittel bleiben (`E.tokens_text`). Stell die Zeile neben „Budget 2.100“,
   „Budget 1.100“ und „Sätze ≥ 0,50“.

Verliert der Filter mit Nachbarn den Beleg seltener? Und wo liegt er bei den Tokens: näher am Satzfilter oder näher
an den ganzen Stücken?

Freiwillig, mit Sprachmodell: Nimm deinen Filter als neue Bedingung in `nach_suche.py` auf (Liste `SUCHE` und
`Lauf.stuecke`). Kopier vorher `antworten.jsonl` nach `antworten_qwen3-8b.jsonl`. Dann erzeugt
`nach_suche.py erzeugen` mit qwen3:8b nur die 64 neuen Antworten. Beurteilen kann sie `richter.py urteilen` mit
`ANTWORTEN=antworten_qwen3-8b.jsonl`. Ein eigener Richter beurteilt dabei alle Antworten der Datei neu; mit einem
lokalen Modell dauert das gut anderthalb Stunden. Vorher prüft `richter.py`, ob der Richter die längste Nachricht
ganz liest; bei Ollama braucht er dafür ein größeres Fenster (siehe `.env.example`).

Zum Messen trägst du den Namen deiner Bedingung in `vergleich.py` ein: in die Liste `TABELLEN["saetze"]` und als
Vergleich `("", "bestes zuerst", "<dein Name>", "richtig")` in `URTEILE["saetze"]`. Dann zeigen
`vergleich.py saetze` und `vergleich.py urteile saetze` deine Zeile, mit
`ANTWORTEN=antworten_qwen3-8b.jsonl URTEILE=urteile_<richter>.jsonl` vor dem Befehl. Ohne diese beiden Angaben
bricht `vergleich.py` ab, denn der mitgelieferten Datei fehlt deine Bedingung.

Die Lösung steht in `loesung.md`, der Code in `loesung.py`.
