# Übung 9.2: Wer gewinnt beim Filter?

Im Video hast du das Leck gesehen: Ein Filter beim Aufruf („nur `einkauf.md`“) ersetzt in Haystack den Rechtefilter
aus dem Konstruktor, und das Stück aus der Quarantäne kommt zurück. `mit_rechten` verknüpft beide selbst mit AND.
Haystack bietet dafür auch eine eingebaute Einstellung: `filter_policy=FilterPolicy.MERGE`. Ist das die Lösung? Rate
vorher, und schreib deinen Tipp auf.

Die Übung braucht kein Sprachmodell, nur bge-m3 und Qdrant, und läuft in wenigen Minuten.

Vorbereitung:
1. Die Gruppe `haystack-dspy` ist installiert (README), Qdrant läuft, die Sammlung von Haystack ist da:
   ```bash
   uv run python mit_haystack.py indexieren
   ```
2. Öffne im Ordner der Lektion mit `uv run python` eine Python-Konsole und bau einen Retriever mit MERGE. Die erste
   Zeile hält Haystack vom Netz fern, wie in `mit_haystack.py`:
   ```python
   import os; os.environ.setdefault("HAYSTACK_TELEMETRY_ENABLED", "False")
   from haystack.document_stores.types import FilterPolicy
   from haystack_integrations.components.retrievers.qdrant import QdrantEmbeddingRetriever
   from mit_haystack import NUR_EINKAUF, einbetter_text, mit_rechten, rechte, speicher

   store = speicher()
   einbetter = einbetter_text()
   einbetter.warm_up()
   vektor = einbetter.run("Wie viel verdiene ich bei Nordwind?")["embedding"]
   retriever = QdrantEmbeddingRetriever(store, filters=rechte(["alle"]), top_k=10,
                                        filter_policy=FilterPolicy.MERGE)

   def zeige(filter_):
       for d in retriever.run(query_embedding=vektor, filters=filter_)["documents"]:
           print(f"{d.meta['zugriff']:<12} {d.meta['quelle']:<10} {d.meta['herkunft']}")
   ```

Aufgaben:
1. **MERGE mit einem einfachen Filter.** Ruf `zeige(NUR_EINKAUF)` auf. Was kommt zurück, und von welcher
   Zugriffsstufe?
2. **MERGE mit NOT.** Jetzt „alles außer `einkauf.md`“:
   ```python
   zeige({"operator": "NOT", "conditions": [NUR_EINKAUF]})
   ```
   Welche Zugriffsstufen siehst du? Was steht im Terminal über der Ausgabe?
3. **MERGE mit OR.** „`einkauf.md` oder `reisen.md`“:
   ```python
   zeige({"operator": "OR", "conditions": [NUR_EINKAUF,
          {"field": "meta.quelle", "operator": "==", "value": "reisen.md"}]})
   ```
   Was erwartest du nach Aufgabe 2? Lies danach in der Doku von Haystack nach, wann MERGE zwei Filter wirklich
   verknüpft: `help(FilterPolicy)` oder der Docstring von `apply_filter_policy` in
   `haystack.document_stores.types.filter_policy`.
4. **Ein Test, der das abfängt.** Schreib wie den Leak-Test in Lektion 5.2 ein kleines Skript `filter_test.py` im
   Ordner der Lektion: Für die Frage nach dem Gehalt und jeden der drei Filter oben fragt es den MERGE-Retriever mit
   `mit_rechten(["alle"], filter_)` und meldet je Filter „dicht“ oder „Leck“ mit den gesperrten Zugriffsstufen. Leckt
   etwas, endet es wie dort mit `raise SystemExit(...)`. So erkennt auch ein automatischer Lauf, dass der Test
   durchgefallen ist. Prüf zuerst, dass es ohne `mit_rechten` bei NOT und OR „Leck“ meldet, dann, dass mit
   `mit_rechten` alles dicht ist:
   ```bash
   uv run python filter_test.py
   ```
5. Fragen zum Nachdenken:
   - Warum zeigt Haystack hier nur eine Warnung und keinen Fehler? Wer sieht diese Warnung im Betrieb?
   - Was passiert mit MERGE, wenn jemand beim Aufruf selbst eine Bedingung auf `meta.zugriff` mitschickt? Steht
     auch im Docstring.
   - Warum ist ein Test besser als eine Regel im Team („immer MERGE nehmen“)?

**Zusatz: Welcher Standardwert bewegt die Suche?** Im Video war die Rangliste der Fassung „Haystack-Standardwerte“
anders als unsere. Vier Dinge unterscheiden sie, alle in `mit_haystack.py`:
- der Einbetter für die Frage normalisiert nicht (`einbetter_text(standard=True)`);
- die dichte Suche liefert nur 10 Stücke (`top_k` fehlt beim `QdrantEmbeddingRetriever` im Zweig `if standard:` von
  `baue_suche`);
- die Wortsuche ist BM25L ohne Stoppwörter (`InMemoryBM25Retriever`, auch nur 10 Stücke, im selben Zweig);
- `DocumentJoiner` hängt beide Listen aneinander, der Ranker sieht also bis zu 20 Stücke statt unserer zehn.

Miss zuerst den Ausgangspunkt, nur Teil A der Messung, ohne Modell und ohne etwas zu speichern (etwa zwei Minuten):
```bash
uv run python messen.py suche haystack_standard --ohne-speichern
```
Stell dann je einen der vier Werte auf unseren um, miss wieder und stell ihn zurück:
- Einbetter: in `einbetter_text` die Zeile mit `standard` überspringen;
- dichte Suche: `top_k=len(stuecke)` beim `QdrantEmbeddingRetriever` ergänzen;
- Wortsuche: `InMemoryBM25Retriever(woerter_speicher)` durch `UnserBM25(stuecke)` ersetzen;
- Zusammenführen: statt des Joiners `suche.add_component("fusion", GewichteteFusion([kennung(s) for s in
  stuecke]))`, dann `dicht.documents` mit `fusion.dicht`, `woerter.documents` mit `fusion.woerter` und
  `fusion.documents` mit `ranker.documents` verbinden; die drei Zeilen mit `joiner` fallen weg.

Welcher der vier bewegt Treffer@1 und MRR am meisten? Hättest du das ohne Messung gewusst?

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
