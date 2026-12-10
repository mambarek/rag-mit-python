# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["lightrag-hku==1.5.8", "ollama==0.6.5"]
# ///
"""Neu in 8.3: LightRAG als Praxiswerkzeug, mit qwen3:8b und bge-m3 über Ollama.

Eigene Umgebung: Die Kopfzeilen oben nennen die Pakete (Inline-Metadaten nach PEP 723).
uv baut daraus beim ersten Aufruf eine Umgebung neben der des Kurses; LightRAG braucht über
eine Abhängigkeit die ältere Version eines Pakets, das der Kurs neuer hat.

  ollama pull bge-m3                            # Embeddings über Ollama, einmal
  uv run python messen.py korpus                # Korpus und Fragen als JSON (Kurs-Umgebung)
  uv run lightrag_versuch.py einfuegen          # gut sechs Minuten
  uv run lightrag_versuch.py frage "Was zahlt Nordwind nicht?" --modus mix
  uv run lightrag_versuch.py kontexte           # Messung: nur der Kontext je Modus
  uv run lightrag_versuch.py eigene             # Messung: Antworten von LightRAG selbst
"""
import argparse
import asyncio
import collections
import json
import time
from pathlib import Path

ORDNER = Path(__file__).parent
DATEN = ORDNER / "lightrag-daten"
KORPUS = ORDNER / "messung/korpus.json"
AUSGABE = ORDNER / "messung/lightrag"
MODI = ("naive", "local", "global", "hybrid", "mix")
MODELL = "qwen3:8b"
# 32k Kontext verlangt die Doku von LightRAG; num_predict begrenzt jede Antwort.
OPTIONEN = {"num_ctx": 32768, "temperature": 0, "think": False, "num_predict": 3000}
# Für die Messung: so wenig Kontext, dass er mit unserem Prompt und 1.000 Tokens Antwort in
# 4.096 Tokens passt. Geeicht am 10.12.2026: höchstens 3.006 Tokens im Prompt, so viel wie
# das ganze Handbuch (2.790).
GRENZEN = {"top_k": 20, "chunk_top_k": 3, "max_entity_tokens": 600,
           "max_relation_tokens": 600, "max_total_tokens": 3500}
AUFRUFE = collections.Counter()
# Diesen Text liefert LightRAG statt eines Kontexts, wenn es nichts gefunden hat.
KEIN_KONTEXT = "[no-context]"


def lies_korpus(pfad=KORPUS):
    if not Path(pfad).exists():
        raise SystemExit("Erst das Korpus schreiben: uv run python messen.py korpus")
    return json.loads(Path(pfad).read_text(encoding="utf-8"))


def dokumente(texte):
    """Je Datei ein Dokument, Abschnitte mit Überschrift; zerlegen tut LightRAG selbst."""
    je_datei = collections.defaultdict(list)
    for kennung, text in texte.items():
        datei, titel = kennung.split("#", 1)
        je_datei[datei].append(f"## {titel}\n\n{text}")
    return ["\n\n".join(teile) for teile in je_datei.values()], list(je_datei)


def abfrage(modus, nur_kontext):
    """Einstellungen einer Abfrage. Für die Messung nur der Kontext, begrenzt; sonst die
    Voreinstellungen von LightRAG. Ohne Reranker (keiner eingerichtet)."""
    einstellungen = {"mode": modus, "only_need_context": nur_kontext,
                     "enable_rerank": False}
    return {**einstellungen, **GRENZEN} if nur_kontext else einstellungen


def ohne_kontext(text):
    """Leer oder die Absage von LightRAG: Dann hat die Suche nichts geliefert."""
    return not text.strip() or KEIN_KONTEXT in text


def pruefe_status(status, erwartet):
    """LightRAG meldet auch dann Erfolg, wenn Dokumente scheitern; darum selbst zählen."""
    if status.get("failed", 0):
        raise SystemExit(f"{status['failed']} Dokumente failed: {status}")
    if status.get("processed", 0) != erwartet:
        raise SystemExit(f"nur {status.get('processed', 0)} von {erwartet} Dokumenten "
                         f"processed: {status}")
    return status


async def modell(prompt, **kwargs):
    """Zählt die Aufrufe; was LightRAG im Cache hat, ruft das Modell nicht noch einmal."""
    from lightrag.llm.ollama import ollama_model_complete

    AUFRUFE["modell"] += 1
    return await ollama_model_complete(prompt, **kwargs)


def einstellungen():
    """Alles für LightRAG außer den beiden Funktionen (die gibt es nur mit LightRAG)."""
    return {
        "working_dir": str(DATEN.relative_to(Path.cwd(), walk_up=True)),  # fürs Protokoll
        "llm_model_name": MODELL,
        "llm_model_kwargs": {"host": "http://localhost:11434", "options": OPTIONEN},
        "addon_params": {"language": "German"},
        # Ollama rechnet eine Anfrage nach der anderen. Mit den Voreinstellungen (vier
        # gleichzeitig, 240 s) liefen wartende Aufrufe in die Zeitgrenze, Dateien fehlten.
        "llm_model_max_async": 1,
        "default_llm_timeout": 900,
        # Abfragen nicht aus dem Cache: Sonst bekäme eine zweite Abfrage die Stichwörter
        # der ersten geschenkt und wirkte billiger. Die Extraktion bleibt im Cache.
        "enable_llm_cache": False,
        "enable_llm_cache_for_entity_extract": True,
    }


async def oeffne():
    from lightrag import LightRAG  # erst hier: nur in der eigenen Umgebung vorhanden
    from lightrag.llm.ollama import ollama_embed

    rag = LightRAG(llm_model_func=modell, embedding_func=ollama_embed,  # nimmt bge-m3
                   **einstellungen())
    await rag.initialize_storages()
    return rag


def schreibe_kopf(eintraege):
    pfad = AUSGABE / "kopf.json"
    kopf = json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}
    kopf.update(eintraege)
    pfad.write_text(json.dumps(kopf, ensure_ascii=False, indent=1), encoding="utf-8")


async def einfuegen():
    import networkx as nx  # kommt mit LightRAG

    if DATEN.exists() and any(DATEN.iterdir()):
        raise SystemExit(f"{DATEN.name} gibt es schon. Für einen Neubau Ordner löschen.")
    korpus = lies_korpus()
    AUSGABE.mkdir(parents=True, exist_ok=True)
    rag = await oeffne()
    texte, namen = dokumente(korpus["texte"])
    beginn = time.time()
    await rag.ainsert(texte, file_paths=namen)
    sekunden = round(time.time() - beginn)
    status = await rag.get_processing_status()
    await rag.finalize_storages()
    wissensgraph = nx.read_graphml(DATEN / "graph_chunk_entity_relation.graphml")
    knoten, kanten = wissensgraph.number_of_nodes(), wissensgraph.number_of_edges()
    print(f"{len(namen)} Dateien in {sekunden} s, {AUFRUFE['modell']} Aufrufe; "
          f"{knoten} Knoten, {kanten} Kanten")
    schreibe_kopf({"md5": korpus["md5"], "modell": MODELL, "optionen": OPTIONEN,
                   "einfuegen": {"sekunden": sekunden, "aufrufe": AUFRUFE["modell"],
                                 "status": status, "knoten": knoten, "kanten": kanten}})
    pruefe_status(status, len(namen))  # erst nach dem Kopf: der Fehler steht auch dort


async def frage(text, modus, nur_kontext):
    from lightrag import QueryParam

    rag = await oeffne()
    beginn = time.time()
    antwort = await rag.aquery(text, param=QueryParam(**abfrage(modus, nur_kontext)))
    print(antwort)
    print(f"\n{time.time() - beginn:.0f} s, {AUFRUFE['modell']} Aufrufe des Modells")
    await rag.finalize_storages()


async def messung(nur_kontext):
    """Alle Fragen: nur Kontexte (alle Modi) oder Antworten von LightRAG selbst (mix)."""
    from lightrag import QueryParam

    korpus = lies_korpus()
    rag = await oeffne()
    modi = MODI if nur_kontext else ("mix",)
    ziel = AUSGABE / ("kontexte.jsonl" if nur_kontext else "eigene.jsonl")
    with open(ziel, "w", encoding="utf-8") as aus:
        for f in korpus["fragen"]:
            for modus in modi:
                vorher, beginn, fehler = AUFRUFE["modell"], time.time(), None
                try:
                    text = await rag.aquery(f["frage"],
                                            param=QueryParam(**abfrage(modus, nur_kontext)))
                except Exception as e:  # Abbruch wird gezählt, die Messung läuft weiter
                    text, fehler = "", type(e).__name__
                zeile = {"id": f["id"], "modus": modus,
                         "sekunden": round(time.time() - beginn, 2),
                         "aufrufe": AUFRUFE["modell"] - vorher}
                if not fehler and ohne_kontext(text):  # nichts gefunden, kein Fehler
                    zeile["kein_kontext"] = True
                    text = "" if nur_kontext else text
                if nur_kontext:  # Tokens so gezählt wie in LightRAG
                    tokens = len(rag.tokenizer.encode(text))
                    zeile.update(kontext=text, kontext_tokens=tokens)
                else:
                    zeile["antwort"] = text
                if fehler:
                    zeile["fehler"] = fehler
                aus.write(json.dumps(zeile, ensure_ascii=False) + "\n")
                aus.flush()
                print(f"{f['id']} {modus:7} {zeile['sekunden']:6.1f} s", flush=True)
    await rag.finalize_storages()
    schreibe_kopf({"kontexte" if nur_kontext else "eigene": {
        "grenzen": GRENZEN if nur_kontext else "Voreinstellungen",
        "ende": time.strftime("%Y-%m-%d %H:%M")}, "ende": time.strftime("%Y-%m-%d %H:%M")})


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    befehle = parser.add_subparsers(dest="befehl", required=True)
    befehle.add_parser("einfuegen")
    p = befehle.add_parser("frage")
    p.add_argument("text")
    p.add_argument("--modus", choices=MODI, default="mix")
    p.add_argument("--nur-kontext", action="store_true")
    befehle.add_parser("kontexte")
    befehle.add_parser("eigene")
    a = parser.parse_args()
    if a.befehl == "einfuegen":
        asyncio.run(einfuegen())
    elif a.befehl == "frage":
        asyncio.run(frage(a.text, a.modus, a.nur_kontext))
    else:
        asyncio.run(messung(nur_kontext=a.befehl == "kontexte"))


if __name__ == "__main__":
    main()
