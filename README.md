# RAG mit Python

Code zum Udemy-Kurs **„RAG von A bis Z: Retrieval-Augmented Generation meistern“**.

Im Kurs baust du Schritt für Schritt einen Assistenten, der Fragen zu eigenen Dokumenten beantwortet: mit Quellen,
mit einem ehrlichen „Das steht nicht im Handbuch“ und mit messbarer Qualität. Als Beispiel dient das Handbuch der
erfundenen Firma Nordwind.

Jeder Ordner gehört zu einer Lektion und enthält den Code aus dem Video, eine Übung und die Musterlösung.

## Setup (Lektion 1.2)

1. **uv installieren** ([Anleitung](https://docs.astral.sh/uv/getting-started/installation/)):

   Mac und Linux:
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```
   Windows (PowerShell):
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

2. **Code holen und Umgebung anlegen:**
   ```bash
   git clone https://github.com/mambarek/rag-mit-python.git
   cd rag-mit-python
   uv sync
   ```

3. **Sprachmodell wählen**, lokal oder in der Cloud. Der Code spricht die OpenAI-kompatible Schnittstelle, deshalb
   funktionieren beide gleich.

   *Lokal mit [Ollama](https://ollama.com/download)* (empfohlen: 16 GB Arbeitsspeicher):
   ```bash
   ollama pull qwen3:8b
   ```
   Stell die Kontextlänge auf 4.096 Tokens (4k), so wie im Kurs gemessen: in der Ollama-App unter Einstellungen
   mit dem Schieberegler, oder beim Start im Terminal mit `OLLAMA_CONTEXT_LENGTH=4096 ollama serve`. Neuere
   Versionen wählen sonst je nach Grafikspeicher mehr, und deine Ergebnisse weichen von den Messungen ab.

4. **Umgebungsvariablen setzen** (gelten nur im aktuellen Terminal).

   Mac und Linux, lokal mit Ollama:
   ```bash
   export LLM_BASE_URL=http://localhost:11434/v1
   export LLM_MODEL=qwen3:8b
   export LLM_API_KEY=ollama
   ```
   Windows (PowerShell):
   ```powershell
   $env:LLM_BASE_URL="http://localhost:11434/v1"
   $env:LLM_MODEL="qwen3:8b"
   $env:LLM_API_KEY="ollama"
   ```
   Ollama braucht keinen Schlüssel, die Bibliothek erwartet aber einen Text. In der Cloud setzt du die Adresse,
   den Modellnamen und den Schlüssel deines Anbieters. **Den Schlüssel nie in den Code schreiben oder einchecken.**

   Bequemer, weil es in jedem Terminal und in den Notebooks gilt: die Datei `.env`. Kopiere die Vorlage und trage
   deine Werte ein; der Code lädt sie mit `load_dotenv()` aus dem Paket `python-dotenv`.
   ```bash
   cp .env.example .env
   ```
   Windows (PowerShell): `Copy-Item .env.example .env`. Die Datei `.env` steht in `.gitignore` und kommt nie ins
   Repository. Im Terminal gesetzte Variablen haben Vorrang vor der Datei.

   Optional: `LLM_EXTRA_BODY` als JSON für besondere Einstellungen deines Servers. In `.env.example` schaltet
   es bei qwen3 über Ollama die Denkphase ab, damit kleine lokale Modelle flüssig antworten. Nicht nötig, wenn
   dein Server das Modell schon ohne Denkphase betreibt; für die Cloud weglassen.

5. **Prüfen:**
   ```bash
   uv run 01-setup/pruefen.py
   ```
   Beim ersten Start lädt das Embedding-Modell [`BAAI/bge-m3`](https://huggingface.co/BAAI/bge-m3) (MIT-Lizenz,
   gut 2 GB). Läuft alles, siehst du eine Antwort des Sprachmodells und „Embedding-Modell: 1024 Zahlen“.

## Qdrant (ab Lektion 4.1)

Ab Abschnitt 4 liegen die Vektoren in der Vektordatenbank [Qdrant](https://qdrant.tech/documentation/). Sie läuft
lokal in [Docker](https://docs.docker.com/get-started/get-docker/). Alles Nötige steht in `docker-compose.yml`; starte
im Kursordner:
```bash
docker compose up -d
```
Danach erreichst du Qdrant unter `http://localhost:6333`, die Weboberfläche unter `http://localhost:6333/dashboard`.
Stoppen mit `docker compose stop`, weiter mit `docker compose start`; die Daten bleiben im Volume `qdrant_daten`.
Läuft Qdrant woanders, setze `QDRANT_URL` (im Terminal oder in der `.env`).

## Notebooks

Öffne den Ordner `rag-mit-python` in VS Code und wähle beim Notebook als Kernel die Umgebung `.venv`. Die
Notebooks liegen im Ordner ihrer Lektion; Dateien wie `handbuch/` liegen gleich daneben.

## Lektionen

| Lektion | Ordner | Inhalt |
|---|---|---|
| 1.2 Setup | `01-setup` | Prüfskript für Sprachmodell und Embedding-Modell |
| 1.3 Was RAG ist und wofür | `01-setup` | `begriffe.py`: Tokens, Kontextfenster, Temperatur, Stichtag und Halluzination am eigenen Modell (lädt beim ersten Start den Tokenizer von qwen3, rund 11 MB) |
| 1.4 Architektur und Bausteine | `01-setup` | `bausteine.py`: `pipelines` baut den Index einmal und beantwortet dann Fragen, mit Zeiten je Stufe; `modelle` zeigt, was ein anderes Embedding-Modell anrichtet (beim ersten Mal `--laden`, rund 570 MB) |
| 2.1 Warum Modelle Fakten erfinden | `02-rag-von-hand/2.1-warum-rag` | dieselbe Frage ohne und mit Wissen |
| 2.2 Embeddings | `02-rag-von-hand/2.2-embeddings` | Ähnlichkeit messen, Suche im Handbuch |
| 2.3 Dokumente laden und zerlegen | `02-rag-von-hand/2.3-dokumente` | nach Überschriften und Sätzen zerlegen |
| 2.4 Prompt, Antwort, Quellen | `02-rag-von-hand/2.4-antwort` | der erste Wissensassistent mit Quellen |
| 2.5 Tokens und Kontextbudget | `02-rag-von-hand/2.5-kontextbudget` | `budget.py`: `zaehlen` zeigt, wohin die Tokens im Prompt gehen (lokal gezählt, beim Server geprüft); `stuecke`, `zeit`; `zu-lang` zeigt, was passiert, wenn die Antwort keinen Platz mehr hat; `budget` reserviert Platz für die Antwort und füllt den Rest mit den besten Stücken |
| 2.6 Andere Quellen laden | `02-rag-von-hand/2.6-andere-quellen` | `quellen.py`: ein PDF säubern und messen (`pdf`, `messen`); Word, HTML, Datenbank und Tabelle als Abschnitte mit Metadaten (`dateien`); eine kleine Website mit robots.txt, Crawler und Schnittstelle (`web`); alles zusammen ohne Duplikate (`alle`); optional `mit_docling.py` |
| 3.1 Ein Testset bauen | `03-erst-messen/3.1-testset` | Testfragen von Hand und vom Modell, Prüfskript |
| 3.2 Retrieval messen | `03-erst-messen/3.2-retrieval` | Trefferquote, MRR und nDCG, Testset mit Alltagsfragen |
| 3.3 Antworten bewerten mit LLM-Richter | `03-erst-messen/3.3-antworten` | Modell als Richter, Urteil mit Pydantic prüfen, Richter selbst prüfen |
| 3.4 Eval-Begriffe und Werkzeuge | `03-erst-messen/3.4-eval-begriffe` | optional mit eigener Umgebung: `mit_ragas.py` (vier ragas-Metriken, `aussagen` zeigt die Zwischenschritte), `mit_deepeval.py` (Antworten als pytest-Tests, fünf Metriken); `nebeneinander.py` stellt Richter, ragas und deepeval gegenüber (Ergebnisse in `beispiel/`, läuft ohne die Pakete) |
| 4.1 Vektordatenbank mit Qdrant | `04-retrieval-verbessern/4.1-qdrant` | Points speichern, gleich gut suchen, mit Filtern suchen |
| 4.2 Struktur-Chunking mit Herkunftsangabe | `04-retrieval-verbessern/4.2-struktur-chunking` | an Überschriften schneiden, ehrlich gegen feste Länge messen, mit Quelle antworten |
| 4.3 Hybrid-Suche | `04-retrieval-verbessern/4.3-hybrid-suche` | BM25 von Hand, RRF und gewichtete Fusion messen, Kennungen wie F-24 finden |
| 4.4 Reranking mit Cross-Encoder | `04-retrieval-verbessern/4.4-reranking` | Cross-Encoder von Hand, die ersten 10 Kandidaten neu ordnen, Treffer@1 und Zeit messen |
| 4.5 Experimente vergleichen | `04-retrieval-verbessern/4.5-experimente` | jeden Lauf mit Einstellungen protokollieren, Läufe Frage für Frage vergleichen, Zufall per Bootstrap erkennen |
| 4.6 Embedding- und Reranker-Modelle wählen | `04-retrieval-verbessern/4.6-modelle-waehlen` | Kandidaten in `modelle.py`, eine Sammlung je Modell, Läufe mit `--modell` und `--reranker` Frage für Frage gegen bge-m3; `api_modell.py` misst ein Modell hinter einer OpenAI-kompatiblen Schnittstelle; `sparen.py`: weniger Zahlen (Matryoshka), int8 und binär von Hand, binäre Quantisierung in Qdrant mit Rescoring |
| 4.7 Vektordatenbanken im Vergleich | `04-retrieval-verbessern/4.7-vektordatenbanken` | dieselben Vektoren in FAISS, Chroma und pgvector, jedes Mal gegen die exakte Suche von Hand; IVF neben HNSW (`mit_faiss.py`), Tempo bei 100.000 automatisch erzeugten Vektoren (`tempo.py`), Filter in Chroma und in SQL |
| 4.8 Hybrid-Suche in Qdrant | `04-retrieval-verbessern/4.8-hybrid-qdrant` | BM25 rechnet der Server (Sparse-Vektor und Volltext-Index), Fusion in der Datenbank gegen unsere aus 4.3, die Konstante k, zusammengesetzte Wörter zerlegen (`zerlegen.py`, freiwillig mit OpenSearch in `mit_opensearch.py`), gelernte Gewichte mit bge-m3 sparse (`m3_sparse.py`) |
| 4.9 Chunking-Strategien im Vergleich | `04-retrieval-verbessern/4.9-chunking` | acht Arbeitsgesetze als zweiter, größerer Bestand mit 64 Fragen; feste Länge mit Überlappung, rekursiv, semantisch und nach Struktur, alle in Tokens von bge-m3; Größen nur beim gleichen Budget vergleichen; zählen, wie viele Belegsätze zerschnitten werden; neun Vergleiche einzeln und streng, Schritt für Schritt; freiwillig mit LangChain und LlamaIndex (`werkzeuge.py`) |
| 4.10 Mehr Kontext je Stück | `04-retrieval-verbessern/4.10-mehr-kontext` | klein suchen, groß liefern (Parent-Child, in Qdrant mit Gruppen und Lookup), Satzfenster, Kontextsätze vom Sprachmodell (Contextual Retrieval); alle beim gleichen Budget mit derselben Lieferregel, dazu zählen, ob der Satz vor und nach dem Beleg mitkommt; freiwillig mit LangChain und LlamaIndex (`werkzeuge.py`) |
| 4.11 Fragen umbauen | `04-retrieval-verbessern/4.11-fragen-umbauen` | das Sprachmodell baut die Frage vor der Suche um: neu formulieren, mehrere Fassungen (Multi-Query, RAG-Fusion), erst eine vorläufige Antwort (HyDE), allgemeiner fragen (Step-back); dicht und mit BM25 gemessen, dazu die Kosten; freiwillig mit LangChain und LlamaIndex (`werkzeuge.py`) |
| 4.12 Nach der Suche | `04-retrieval-verbessern/4.12-nach-der-suche` | was mit den Treffern vor dem Prompt passiert: Reihenfolge der Stücke (Lost in the Middle, Ränder-Sortierung), Ablenker, weniger Kontext (kleineres Budget, Satzfilter, Auswahl durch das Modell); 19 Bedingungen, von qwen3:8b beantwortet und von einem Richter beurteilt, mit Tokens und Sekunden; freiwillig mit LangChain und LlamaIndex (`werkzeuge.py`) |
| 5.1 Quellenpflicht und „Das weiß ich nicht“ | `05-verlaessliche-antworten/5.1-quellenpflicht` | erst Belege, dann Entscheidung, Belege im Code wörtlich prüfen, erfinden und verweigern zählen |
| 5.2 Rechtefilter vor der Suche, mit Leak-Test | `05-verlaessliche-antworten/5.2-rechtefilter` | Zugriff je Datei, Qdrant und BM25 nur mit erlaubten Stücken, Leak-Test über die ganze Liste mit Gegenprobe |
| 5.3 Prompt Injection aus Dokumenten | `05-verlaessliche-antworten/5.3-prompt-injection` | Stücke vor der Suche mit dem Modell prüfen, Verdächtiges in Quarantäne, Injection-Test und Varianten, die durchkommen; Exkurs: vergiftete Dokumente (falsche Angaben statt Anweisungen) und Freigabe der Dateien per Prüfsumme (`freigeben.py`, `vergiftet.py`) |
| 6.1 FastAPI mit Streaming | `06-ausliefern/6.1-fastapi-streaming` | Web-API mit einem Schlüssel je Rolle, Antwort als Server-Sent Events erst nach der Prüfung, ehrlich messen, was der Stream bringt |
| 6.2 Inkrementelles Indexieren | `06-ausliefern/6.2-inkrementell-indexieren` | Fingerabdruck als ID, Abgleich mit Qdrant über Sets, Gedächtnis für die Prüfung: nur Neues wird eingebettet und geprüft |
| 6.3 Tracing und Eval als Qualitätsschranke | `06-ausliefern/6.3-tracing-eval` | Trace mit Spans für jede Anfrage, Trace-ID im Header, Testset als Schranke: Vergleich mit einer Referenz, Exit-Code 1 bei Rot |
| 6.4 Tracing mit Langfuse (optional) | `06-ausliefern/6.4-langfuse` | Langfuse selbst betreiben mit Docker Compose, dieselben Spans zusätzlich an Langfuse, Traces im Browser als Baum und Zeitleiste |
| 6.5 Kosten, Latenz, Caching | `06-ausliefern/6.5-kosten-latenz-caching` | Wo die Zeit im Modell steckt, Prefix-Caching im Modellserver, ein Cache für gleiche Prompts, ein Antwort-Cache für ähnliche Fragen mit Prüfschritt und eigenem Stand je Rolle, kleinere Modelle durch die Schranke; fertige Caches aus LangChain (freiwillig) |
| 6.6 Datenschutz | `06-ausliefern/6.6-datenschutz` | Was der Assistent über Menschen speichert: Vektoren und Antwortzeit verraten mehr als der Text, eine Löschanfrage an allen Orten, die das Skript kennt, die übrigen genannt, Personendaten erkennen mit Regeln, Sprachmodell und Presidio (freiwillig), gemessen an einem Prüfset; Traces maskiert und mit Frist, in den Cache nur Fragen und Antworten ohne Personendaten und heikle Themen, ein Hinweis für die Nutzer |
| 6.7 Fehlersuche mit System | `06-ausliefern/6.7-fehlersuche` | Erst die Messung, dann der Ablauf der Reihe nach, der erste Fehler zählt: der Trace speichert Kandidaten, Ränge und Tokens, `fehlersuche.py` prüft einen Fall Schicht für Schicht und zählt alle Fehler eines Laufs, Testkorrekturen mit Begründung, eine Änderung je Frage gemessen (besser, schlechter, gleich) |
| 7.1 Tool Calling von Grund auf | `07-agent/7.1-tool-calling` | Drei Werkzeuge mit Schema aus Pydantic, die Schleife von Hand: Das Modell wünscht sich Werkzeuge, unser Code führt sie aus, Handeln nur nach Rückfrage |
| 7.2 Such-Agent mit LangChain | `07-agent/7.2-langchain-agent` | Derselbe Agent mit `create_agent`: Werkzeuge mit `@tool`, die Person im Kontext statt im Schema, Rundenlimit und Rückfrage als Middleware, Fortsetzen nach der Rückfrage |
| 7.3 Der Assistent als MCP-Server | `07-agent/7.3-mcp-server` | Dieselben drei Werkzeuge als MCP-Server über stdio: Der Server fragt selbst nach (Elicitation), der Agent aus 7.2 holt sich die Werkzeuge vom Server, ein zweites Programm nutzt denselben Server, eine Dateisperre gegen doppelte Anträge |
| 7.4 Agentic RAG: Treffer prüfen, sonst neu suchen | `07-agent/7.4-crag` | Corrective RAG im Suchwerkzeug: Das Modell prüft die ersten drei Treffer, sonst die ersten zehn, sonst sucht es mit einer umformulierten Frage, sonst Rückfall; erst von Hand, dann als Graph mit LangGraph; Messung ohne und mit CRAG |
| 7.5 Router und Multi-Hop (optional) | `07-agent/7.5-router` | Der Router entscheidet: nicht suchen, einmal suchen oder mehrstufig in höchstens drei Schritten; Suche ohne Index „just in time“ |
| 8.1 Gesprächs-RAG | `08-weitere-arten/8.1-gespraech` | Folgefragen mit Chatverlauf in der API aus 6.1: Der Server schreibt die Folgefrage zu einer eigenständigen Frage um, erst dann wird gesucht |
| 8.2 SQL-RAG und Self-Query | `08-weitere-arten/8.2-tabellen` | Fragen an Tabellen in SQLite: Text-to-SQL mit fünf Sicherungen, Filter aus der Frage (Self-Query), eine Weiche hinter dem Handbuch |
| 8.3 GraphRAG und LightRAG (optional) | `08-weitere-arten/8.3-graph` | Wissensgraph von Hand mit networkx, lokale und globale Suche, LightRAG mit dem Kursmodell; gemessen, wann sich das lohnt |
| 8.4 Multimodal (optional) | `08-weitere-arten/8.4-multimodal` | Vier Wege für Seiten als Bild: OCR mit Tesseract, Abschrift durch ein Vision-Modell, Suche im Seitenbild mit Late Interaction (MaxSim), Antwort direkt aus dem Bild; Prüfung je Seite gegen versteckte Anweisungen; Docling als Praxiswerkzeug |
| 8.5 Memory und CAG (optional) | `08-weitere-arten/8.5-memory-cag` | Cache-Augmented Generation: das ganze Handbuch im Prompt, der Server rechnet den gleichen Anfang nur einmal; ein Gedächtnis über Gespräche als Profil mit festen Feldern, Beleg und Löschen per Befehl; der Store von LangGraph als Praxiswerkzeug |
| 9.1 Dieselbe Pipeline mit LlamaIndex und LangChain | `09-frameworks/9.1-llamaindex-langchain` | RAG in fünf Zeilen mit den Standardwerten eines Frameworks; unsere Pipeline aus den Bausteinen von LlamaIndex und LangChain, so eingestellt wie wir; ein Mitschnitt zeigt, was wirklich ans Modell geht; alles gemessen gegen unseren Assistenten |
| 9.2 Haystack, DSPy, fertige RAG-Dienste (optional) | `09-frameworks/9.2-haystack-dspy-dienste` | Eine Netzwache zeigt, wohin ein Framework von sich aus will; unsere Pipeline aus Components von Haystack, Rechtefilter, die beim Aufruf nicht verloren gehen; DSPy mit Signatur statt Prompt; ein Optimierer nur auf eigenen Übungsfragen; alles gemessen gegen unseren Assistenten |
| 10.1 Wann kein RAG, wann kein Agent | `10-abschluss/10.1-wann-kein-rag` | Was wächst, wenn alles in den Prompt geht: Laden, Lesen, Schreiben und Speicher je Fenster gemessen, dazu die Kosten je Frage bei wachsendem Bestand; eine Entscheidungshilfe zwischen RAG, ganzem Prompt, Fine-Tuning, festem Ablauf und Agent |
| 10.2 Alles zusammen und Projektideen | `10-abschluss/10.2-alles-zusammen` | Der fertige Assistent: alles, was im Kurs gewonnen hat, in einem Ablauf für API und Messung, mit Regeln, wo sich Stufen berühren; gemessen gegen den Stand aus Abschnitt 6, mit Schranke; Projektideen mit Daten, die man nutzen darf |

Ab Abschnitt 3 nutzen alle Lektionen das größere Handbuch im Ordner `handbuch/` (8 Dateien, 45 Abschnitte).

Ab Lektion 4.4 kommt der Reranker [`BAAI/bge-reranker-v2-m3`](https://huggingface.co/BAAI/bge-reranker-v2-m3)
(Apache-2.0, gut 2 GB) dazu. Er lädt beim ersten Start von selbst.

Lektion 4.6 vergleicht weitere Modelle, jedes lädt beim ersten Start von selbst:
[`Qwen/Qwen3-Embedding-0.6B`](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B) und
[`Qwen/Qwen3-Reranker-0.6B`](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B) (Apache-2.0, je gut 1 GB),
[`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)
(Apache-2.0) und [`intfloat/multilingual-e5-small`](https://huggingface.co/intfloat/multilingual-e5-small) (MIT),
je knapp 0,5 GB. [`Qwen/Qwen3-Embedding-4B`](https://huggingface.co/Qwen/Qwen3-Embedding-4B) (Apache-2.0, 8 GB,
braucht mehr als 8 GB freien Arbeitsspeicher) ist freiwillig. Ohne Grafikeinheit sind das 4B-Modell und der Qwen3-Reranker
langsam, ein Lauf kann einige Minuten dauern. Jedes Modell bekommt in Qdrant eine eigene Sammlung
(`handbuch-<modell>`); wer aufräumen will, löscht sie im Dashboard (http://localhost:6333/dashboard).
`handbuch` selbst bleibt, spätere Lektionen brauchen sie.

Lektion 4.7 vergleicht Vektordatenbanken. Chroma und pgvector nachzumachen ist freiwillig; für den Vergleich reicht
auch das Zuschauen. Wer mitmacht, braucht die Gruppe `vektordatenbanken`: FAISS, Chroma und den Zugang zu Postgres
mit pgvector, 25 Pakete. Hol sie mit `uv sync --extra vektordatenbanken`. `uv sync` entfernt jedes Extra, das du
nicht nennst; wer auch andere freiwillige Lektionen mitmacht, nennt alle Gruppen. Ohne `sync` geht auch jedes Mal
`uv run --extra vektordatenbanken python …`. FAISS 1.15.1 läuft auf macOS ab Version 14. Chroma speichert im Ordner
`chroma_daten/` der Lektion (nicht im Repository); das Skript schaltet die Nutzungsdaten ab, die ältere Versionen
von Chroma senden. Für pgvector liegt eine eigene `docker-compose.yml` im Ordner der Lektion; starte dort:
```bash
docker compose up -d
```
Dann läuft Postgres 18 mit pgvector 1.0.0, nur auf deinem Rechner erreichbar, an Port 5433 (falls auf 5432 schon ein
Postgres läuft). Das Image braucht gut 500 MB. Benutzer, Passwort und Datenbank heißen `kurs`, nur für den Kurs.
Läuft dein Postgres woanders, setze `PG_URL` (Zeile in `.env.example`). Stoppen mit `docker compose stop`, alles
löschen mit `docker compose down -v`, beides im Ordner der Lektion; Qdrant bleibt davon unberührt. Wer selbst mit
psycopg weitermisst: psycopg bereitet eine Abfrage ab der sechsten Ausführung auf dem Server vor. In unserer Probe
wirkte ein späteres `SET enable_seqscan = off` auf derselben Verbindung danach nicht mehr. `mit_pgvector.py` setzt
Einstellungen darum gleich beim Verbinden, mit einer eigenen Verbindung je Einstellung.

Lektion 4.8 legt in Qdrant eine zweite Sammlung `handbuch_hybrid` an (`uv run python indexieren.py` im Ordner der
Lektion); `handbuch` bleibt, wie es ist. BM25 rechnet der Qdrant-Server selbst, dafür braucht es kein weiteres Paket.
Teil 6 nutzt die gelernten Gewichte von bge-m3: `m3_sparse.py` lädt beim ersten Start die Datei `sparse_linear.pt`
(3,5 KB) aus dem offiziellen Modell-Repo, einmal mit Netz. Wer `HF_HUB_OFFLINE=1` gesetzt hat, startet diesen ersten
Lauf ohne die Variable. Je nach Rechner (Grafikeinheit oder nur CPU) können einzelne Plätze und damit die Zahlen um
eine Frage abweichen.
Teil 6 ist freiwillig und zeigt den Zerleger von OpenSearch. Es läuft in Docker mit einer eigenen
`docker-compose.yml` im Ordner der Lektion; starte dort `docker compose up -d`. Das Image braucht gut 1,3 GB, der
Server 512 MB Arbeitsspeicher für Java. Er ist nur auf deinem Rechner erreichbar (Port 9200) und läuft ohne Anmeldung,
nur für den Kurs. Läuft OpenSearch woanders, setze `OPENSEARCH_URL` (Zeile in `.env.example`). Stoppen mit
`docker compose stop`, alles löschen mit `docker compose down`, beides im Ordner der Lektion; Qdrant bleibt davon
unberührt.

Lektion 4.9 arbeitet mit einem zweiten Bestand: acht Arbeitsgesetze aus
[gesetze-im-internet.de](https://www.gesetze-im-internet.de), umgewandelt in Markdown, im Ordner `gesetze/` der
Lektion (Stand und Herkunft in `QUELLE.txt`; Übungstext, keine Rechtsberatung). Die Fragen in `testset_gesetze.jsonl`
passen genau zu diesem Stand; sie sind automatisch formuliert, Beleg und Anker stehen wörtlich im Gesetz.
`uv run python gesetze_holen.py` lädt die aktuelle Fassung nach `gesetze_neu/` und
meldet, was sich geändert hat; `gesetze/` bleibt dabei unverändert. Die Messungen legen in Qdrant die Sammlung
`chunking` an und überschreiben sie bei jedem Befehl; `handbuch` und `handbuch_hybrid` bleiben, wie sie sind. Jeder
Befehl von `messen.py` bettet seine Varianten neu ein, das dauert je Variante einige Sekunden, semantisch gut 20.
`werkzeuge.py` braucht die Gruppe `frameworks` (siehe Lektion 9.1).

Lektion 4.10 nutzt die Gesetze, das Testset und den Code aus 4.9; ihre Messungen legen in Qdrant die Sammlungen
`kontext_messung`, `kontext_kinder` und `kontext_eltern` an und überschreiben sie bei jedem Befehl. Die
Kontextsätze liegen fertig in `kontexte.jsonl`, automatisch erzeugt mit qwen3:8b und nicht von Hand geprüft. Wer sie
mit dem eigenen Modell neu erzeugt (`uv run python kontextsaetze.py erzeugen`, mit `LLM_*` aus `.env`), bekommt
eine eigene Datei je Modell, etwa `kontexte_qwen3-8b.jsonl`; nach einem Abbruch geht es mit den fehlenden weiter.
Gemessen wird immer mit `kontexte.jsonl`: Kopiere deine Datei darüber, um mit ihr zu messen;
`git checkout kontexte.jsonl` im Ordner der Lektion holt die mitgelieferte zurück.

Lektion 4.11 legt in Qdrant die Sammlung `umbau_messung` an. Die Umbauten der Fragen liegen fertig in
`umbauten.jsonl`, automatisch erzeugt mit qwen3:8b und nicht von Hand geprüft. `uv run python umbauen.py erzeugen`
schreibt mit deinem Modell (`LLM_*`) eine eigene Datei, etwa `umbauten_qwen3-8b.jsonl`; gemessen wird sie mit
`UMBAUTEN=umbauten_qwen3-8b.jsonl uv run python vergleich.py hyde`.

Lektion 4.12 legt in Qdrant die Sammlung `nach_suche` an. Die Antworten liegen fertig in `antworten.jsonl`
(automatisch erzeugt mit qwen3:8b, nicht von Hand geprüft), die Urteile in `urteile.jsonl` (Richter: ein größeres
lokales Modell). `uv run python nach_suche.py erzeugen` schreibt mit deinem Modell eine eigene Datei, etwa
`antworten_qwen3-8b.jsonl`; nach einem Abbruch geht es mit den fehlenden weiter. `uv run python richter.py urteilen`
beurteilt die Antworten mit dem Modell aus `RICHTER_MODEL` (siehe `.env.example`) und schreibt
`urteile_<richter>.jsonl`; vorher prüft es, ob der Richter die längste Nachricht ganz liest. Gemessen wird mit
`ANTWORTEN=…` und `URTEILE=…` vor `uv run python vergleich.py`; nur `vergleich.py kosten` geht ohne Urteile.

Ab Lektion 6.1 läuft der Assistent als Web-API. Sie braucht in `.env` zwei eigene Schlüssel, `API_KEY_ALLE` und
`API_KEY_PERSONAL`; wie du sie erzeugst, steht in `.env.example`.

Lektion 6.4 ist freiwillig: Langfuse braucht etwa 4 GB Arbeitsspeicher. Wer mitmachen will, holt das Paket
mit `uv sync --extra langfuse` und startet im Ordner `06-ausliefern/6.4-langfuse` erst `uv run python einrichten.py`,
dann `docker compose up -d`. Alles Weitere steht in `docker-compose.yml`.

In Lektion 6.5 brauchen `zeit.py` und `modelle.py` Ollama: Die Zeiten kommen aus der eigenen Schnittstelle von
Ollama, die OpenAI-kompatible liefert sie nicht. Der Antwort-Cache liegt in Qdrant in der Sammlung `antwort_cache`;
`uv run python cache_messen.py leeren` leert sie. Die Messungen in `cache_messen.py` schreiben in eine eigene
Sammlung, `antwort_cache_messung`; die API liest sie nie. Für `modelle.py` holst du die zwei kleineren Modelle mit
`ollama pull qwen3:4b-instruct-2507-q4_K_M` und `ollama pull qwen3:1.7b` (zusammen rund 4 GB, `ollama rm` entfernt
sie wieder). `werkzeuge.py` (freiwillig) braucht die Gruppe `frameworks` wie Lektion 9.1.

In Lektion 6.6 brauchen `zeitangriff.py` die laufende API (Port 8080) und `vektor_leck.py` die Sammlung
`antwort_cache`; `zeitangriff.py` löscht vorher alle Punkte darin, die Sammlung bleibt. `loeschen.py` fragt die
Suchbegriffe ab, statt sie als Argument zu nehmen, und löscht nur bei gestoppter API. Teil 7 ist freiwillig:
Presidio verlangt numpy unter 2.5 und läuft deshalb in einer eigenen Umgebung, im Ordner der Lektion mit
`uv run --no-project --with-requirements presidio.txt python erkennung_messen.py presidio` (beim ersten Mal rund
50 Pakete, darunter das deutsche Sprachmodell von spaCy mit 42 MB). Die beiden Testsätze mit Personendaten hat ein
Sprachmodell erzeugt; alle Angaben sind erfunden: Mails unter `example.com`, Telefonnummern aus dem Bereich für
Filme und Medien, IBANs mit einer Bankleitzahl, die mit 0 beginnt und deshalb keiner Bank gehört.

In Lektion 6.7 startet der Ordner mit dem Testset aus 6.6, damit du in Teil 5 dieselben Zahlen siehst wie im Video.
Die korrigierte Fassung liegt in `korrektur/testset.jsonl`; Teil 5 kopiert sie über `testset.jsonl` und legt mit
`uv run python schranke.py --referenz --lauf lauf_vorher.json` die neue Referenz an. Läufe (`lauf*.json`) und die
Referenz bleiben lokal. Teil 3 ändert kurz `handbuch/arbeit.md` (aus `06-ausliefern/6.3-tracing-eval/aenderung/`);
danach stellst du die Datei im Ordner der Lektion mit `git checkout -- ../../handbuch/arbeit.md` wieder her, ohne
neu zu indexieren. Teil 6 ändert eine Zeile in `REGELN` (`assistent.py`); im Repository bleibt die alte Zeile, und
die Übung geht vom Stand ohne diese Änderung aus (`git checkout -- assistent.py`).

In Lektion 7.3 nutzt ein zweites Programm unseren MCP-Server: [ollmcp](https://github.com/jonigl/mcp-client-for-ollama),
ein Chat im Terminal für Ollama. Es ist nicht Teil des Projekts. Starte es im Ordner `07-agent/7.3-mcp-server` mit
`uvx --from mcp-client-for-ollama==0.35.1 ollmcp --servers-json ollmcp.json --model qwen3:8b` und gib danach `/tm`
ein: Ohne diesen Befehl bricht qwen3:8b mit eingeschalteter Denkphase ab.

Lektion 8.4 ist freiwillig und braucht einiges zusätzlich:
- **Pakete:** `uv sync --extra multimodal`. Wer auch 6.4 mitmacht: `uv sync --extra langfuse --extra multimodal`,
  denn `uv sync` entfernt jedes Extra, das du nicht nennst. Ohne `sync` geht auch jedes Mal
  `uv run --extra multimodal python …`.
- **Tesseract mit deutschen Sprachdaten** für die OCR:
  macOS mit [Homebrew](https://brew.sh): `brew install tesseract tesseract-lang`.
  Linux (Debian, Ubuntu): `sudo apt install tesseract-ocr tesseract-ocr-deu`.
  Windows: der [Installer der UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki), dort Deutsch ankreuzen.
  Liegt das Programm nicht im `PATH`, trag den Pfad als `TESSERACT` in die `.env` ein (Zeile in `.env.example`).
  Unter Windows nicht ausprobiert.
- **Das Vision-Modell:** `ollama pull qwen3-vl:8b-instruct` (6,2 GB, Apache-2.0). Es läuft im selben Server wie
  das Textmodell, also an der Adresse aus `LLM_BASE_URL`; mit einem Anbieter in der Cloud geht 8.4 so nicht.
- **Das Modell für die Suche im Seitenbild:** [`perplexity-ai/pplx-embed-v2-late-0.6b`](https://huggingface.co/perplexity-ai/pplx-embed-v2-late-0.6b)
  (MIT-Lizenz, 2,4 GB). Übernimm dafür die Zeile `SEITEN_MODELL` aus `.env.example` in deine `.env`. Es lädt beim
  ersten `indexieren`. Ohne Grafikbeschleunigung braucht es rund 5 bis 7 Sekunden je Seite, für die zwölf Seiten
  also gut eine Minute.
- **Bei 16 GB Arbeitsspeicher** starte Ollama mit `OLLAMA_MAX_LOADED_MODELS=1`, damit nur ein Modell im Speicher
  liegt: `OLLAMA_CONTEXT_LENGTH=4096 OLLAMA_MAX_LOADED_MODELS=1 ollama serve`. Windows (PowerShell):
  `$env:OLLAMA_CONTEXT_LENGTH=4096; $env:OLLAMA_MAX_LOADED_MODELS=1; ollama serve`.
- **Docling** (`docling_versuch.py`) läuft in einer eigenen Umgebung, die Pakete stehen im Kopf der Datei. Starte es
  im Ordner der Lektion mit `uv run docling_versuch.py`, das sind rund 1,1 GB Pakete. Beim ersten Start lädt Docling
  seine Layout-Modelle von Hugging Face (`docling-project/docling-layout-heron`, `docling-project/docling-models`)
  und die Modelle seiner OCR von ModelScope (`modelscope.cn/models/RapidAI/RapidOCR`, rund 60 MB).
- Die zwölf Seiten liegen als fertige PNGs in `bilder/`. `bilder_erzeugen.py` zeigt, wie sie entstanden sind; es
  zeichnet mit einer Schrift deines Systems, eine Schriftdatei liegt nicht im Repository.
- **Aufräumen:** `uv run --extra multimodal python multimodal.py aufraeumen` löscht die drei Sammlungen von 8.4 in
  Qdrant.

Lektion 8.5 ist freiwillig und braucht nichts Neues. `cag.py` prüft, ob das Handbuch in die 4.096 Tokens passt, die
du im Setup eingestellt hast; stellst du mehr ein, ändere auch `KONTEXT` in `cag.py`.
Den gleichen Anfang rechnet Ollama ab der zweiten Frage nicht neu; das meldet es als `cached_tokens`. Manche Anbieter
in der Cloud cachen erst ab einer Mindestlänge des Prompts, dann steht dort 0. Die Profile aus `profil.py` liegen im
Ordner `profile/` der Lektion und kommen nicht ins Repository.

Lektion 9.1 braucht die Gruppe `frameworks`: LlamaIndex und LangChain mit festen Versionen, gut 40 Pakete. Hol sie mit
`uv sync --extra frameworks`; wer auch 4.7, 6.4 und 8.4 mitmacht, nennt alle: `uv sync --extra vektordatenbanken
--extra langfuse --extra multimodal --extra frameworks`. Im Ordner der Lektion legt `uv run python mit_llamaindex.py
indexieren` eine eigene Sammlung `handbuch_llamaindex` in Qdrant an; `uv run python mit_llamaindex.py aufraeumen`
löscht sie wieder. `fuenf_zeilen.py` schreibt den Pfad deiner Dateien in jeden Prompt; deine Zahlen können darum
leicht vom Video abweichen.

Lektion 9.2 ist freiwillig und braucht die Gruppe `haystack-dspy`: Haystack und DSPy mit festen Versionen, 17 Pakete.
Hol sie mit `uv sync --extra haystack-dspy`; wer alles mitmacht, nennt alle fünf: `uv sync --extra vektordatenbanken
--extra langfuse --extra multimodal --extra frameworks --extra haystack-dspy`. Beide Werkzeuge gehen von sich aus ins
Netz: Haystack sendet Nutzungsdaten, DSPy lädt beim ersten Aufruf eine Preisliste. Die Skripte der Lektion schalten
beides vor dem Import selbst ab (die zwei Variablen stehen in `.env.example`). Im Ordner der Lektion legt `uv run
python mit_haystack.py indexieren` eine eigene Sammlung `handbuch_haystack` in Qdrant an; `uv run python
mit_haystack.py aufraeumen` löscht sie wieder. `optimieren.py` läuft etwa 30 Minuten; `optimiert.json` und
`vorschlaege.json` aus dem Lauf im Video liegen schon im Ordner, ein neuer Lauf überschreibt sie. `wohin.py` zeigt,
was ohne die zwei Variablen passiert; es startet nur, wenn `HTTPS_PROXY` und `HTTP_PROXY` auf die Netzwache zeigen
(`uv run python netzwache.py --protokoll messung/netz.log` in einem zweiten Terminal), die jede Verbindung ablehnt.

Lektion 10.1 braucht nichts Neues. `uv run python einlesen.py --rechnung` rechnet ohne Modell. Die Messung
setzt das Fenster je Anfrage selbst (bis 32.768 Tokens), dein Setup mit 4.096 bleibt. Sie braucht Ollama und dauert
bei uns gut sechs Minuten; mit 16 GB Speicher nimm `--bis 14000`. Als Fülltext dienen die Gesetze aus 4.9;
`einkauf.md` mit dem eingeschleusten Text aus 5.3 geht nicht ins Modell.

Lektion 10.2 braucht nichts Neues. Im Ordner der Lektion baust du einmal, was 6.7 und 8.2 brauchten:
`uv run python pruefen.py`, `uv run python indexieren.py`, `uv run python datenbank.py` und `uv run python kurse.py
--anlegen`. Dann startet die API mit `uv run uvicorn api:app --port 8080`, und `uv run python chat.py` fragt sie im
Terminal. `messen.py` braucht dieselben Schritte, aber keine laufende API. Ein Lauf über alle 209 Fälle dauert bei
uns 9 bis 17 Minuten je Variante, alle vier mit `sicherheit` knapp eine Stunde. `messen.py kontrolle` vergleicht
mit deinen Läufen aus 8.2: Dort müssen `messen.py lauf kaskade` und `messen.py lauf kaskade --alt` einmal gelaufen
sein. Projektideen und die Liste, was du für deine eigenen Daten änderst, stehen in `projektideen.md` und `uebung.md`.

## Hinweise

- Antworten von Sprachmodellen schwanken. Deine Ausgabe kann vom Video abweichen.
- Code und Texte wurden mit KI-Unterstützung erstellt und vom Kursautor geprüft.
- Lizenz: [MIT](LICENSE). Das Handbuch der Firma Nordwind ist frei erfunden.
