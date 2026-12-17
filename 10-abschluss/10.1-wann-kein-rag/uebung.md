# Übung 10.1

Im Video hast du die Entscheidungshilfe an fünf Fällen gesehen. Hier wendest du sie selbst an, rechnest mit deinen
eigenen Zahlen und misst, wenn du magst, auf deinem Rechner.

## Die Entscheidungshilfe zum Nachschlagen

0. **Braucht die Antwort Wissen, das das Modell nicht hat** (eigene, neue oder geschützte Dokumente)? Nein: kein
   RAG, ein gutes Modell und ein guter Prompt. Will jemand ein Dokument finden statt einer Antwort: eine Suche ohne
   Sprachmodell.
1. **Was fehlt: Wissen, Verhalten oder eine Handlung?** Fehlt mehreres, beantworte die Fragen je Teil.
   - Verhalten (Form, Ton, Fachsprache, „steht nicht drin“ sagen): erst Regeln und Beispiele im Prompt, am Testset
     messen; reicht das nicht, Fine-Tuning.
   - Handlung (beantragen, anlegen, rechnen, etwas ändern): weiter mit Frage 2.
   - Wissen: weiter mit Frage 3. Auch Wissen in Tabellen ist Wissen; dann fragst du es mit SQL ab wie in 8.2.
2. **Handlung: Stehen die Schritte vorher fest?** Ja: fester Ablauf, das Modell füllt aus oder urteilt, der Code
   führt aus. Nur zwischen wenigen Wegen wählen: Router. Offene Schritte, häufige Ausnahmen, Rückfragen: Agent, mit
   Grenzen und gemessener Verlässlichkeit.
3. **Wissen: Passt es ins Fenster, und ändert es sich selten genug?** Ins Fenster heißt: in das Fenster, das du
   einstellst (`num_ctx`), mit Platz für Frage und Antwort und deutlich unter der Länge, die das Modell verspricht:
   Nutzen kann es oft weniger. Selten genug heißt: Du kannst den Prompt bei jeder Änderung neu bauen. Beides ja: alles
   in den Prompt kommt in Frage, mit Cache, bei wenigen Rollen ein Prompt je Rolle; nimm es, wenn es am Testset
   mithält. Sonst, oder bei Rechten je Person, verlangten Belegen, vielen ähnlichen Regeln: RAG mit Index. Welche Art,
   sagen die drei Fragen aus 1.5: Wo im Ablauf? Wer steuert? Welche Form hat das Wissen?

- **Sonderfall genaue Wörter, schnell wechselnde Daten, kein Index erlaubt** (Nummern, Paragrafen, Fehlercodes;
  Daten, die sich schneller ändern, als ein Index nachkommt; heikle Daten, die keine zweite Kopie bekommen dürfen):
  Wortsuche dazu oder Suche zur Laufzeit, meist zusätzlich.
- **Sonderfall Fragen über den ganzen Bestand:** mehr Treffer oder, bei kleinem Bestand, alles in den Prompt; ein
  Graph nur, wenn die Messung es trägt.
- **Immer:** Testset, Zeit und Kosten mitmessen, und klären, was den Rechner verlässt.

## Aufgaben

1. Ordne fünf Fälle ein. Schreib je Fall auf, welche Frage der Entscheidungshilfe entscheidet, was du nimmst und
   was du misst, bevor du dich festlegst:
   - ein Chat zu den Bedienungsanleitungen eines Geräteherstellers, mit vielen Geräten in mehreren Versionen;
   - Kundenbriefe im Ton der eigenen Firma zusammenfassen;
   - ein Bot, der Fragen zum Kantinenplan der Woche beantwortet;
   - Fehlercodes in Protokollen finden, die jede Stunde wachsen;
   - ein Assistent, der aus einer Nachricht ein Ticket anlegt und es einer Abteilung zuweist.
2. Rechne mit deinen eigenen Zahlen. Oben in `einlesen.py` stehen die Annahmen: `FRAGEN_AM_TAG`, `PREIS_PROMPT`,
   `PREIS_ANTWORT`, `ANTWORT_TOKENS`, `CACHE_ANTEIL` und die Größen in `GROESSEN`. Setz deine ein und starte
   ```bash
   uv run python einlesen.py --rechnung
   ```
   Ab welcher Größe des Bestands kostet „alles in den Prompt“ am Tag mehr als 10 €, ohne Cache und mit Cache? Was
   kostet RAG dann?
3. Freiwillig, mit Ollama: Miss auf deinem Rechner. Mit 16 GB Speicher nimm nur die Stufen bis 14.000 Tokens:
   ```bash
   uv run python einlesen.py --bis 14000
   ```
   Wie verändert sich die Lesezeit je 1.000 Tokens von Stufe zu Stufe? Und das Schreiben, obwohl der Anfang aus dem
   Cache kommt? Passt der Unterschied im Speicher zwischen zwei Fenstern zu den rund 144 KB je Token aus 2.5?
