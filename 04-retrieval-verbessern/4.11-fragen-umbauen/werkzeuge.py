"""Lektion 4.11, freiwillig: Fragen umbauen mit Werkzeugen aus der Praxis.

- MultiQueryRetriever (LangChain, Paket langchain-classic): mehrere Fassungen.
- HypotheticalDocumentEmbedder (LangChain): HyDE als Embeddings-Klasse.
- QueryFusionRetriever (LlamaIndex): mehrere Fassungen, gemischt (einfach oder RRF).
- HyDEQueryTransform (LlamaIndex): HyDE mit der Frage.

Jedes Werkzeug läuft mit dem Prompt, den es mitbringt, über alle 64 Fragen, gemessen wie
in vergleich.py und neben der passenden Zeile von Hand. Jedes hat eine Falle; die Ausgabe
nennt sie. Die Werkzeuge rufen das Sprachmodell selbst auf: je Befehl 2 bis 15 Minuten.

Aufruf (mit den Zusatzpaketen; LLM_* wie in 3.3, dazu Qdrant):
  uv run --extra frameworks python werkzeuge.py multiquery
  uv run --extra frameworks python werkzeuge.py hyde-lc
  uv run --extra frameworks python werkzeuge.py fusion
  uv run --extra frameworks python werkzeuge.py hyde-li
"""
import ast
import contextlib
import dataclasses
import io
import logging
import re
import sys
import time

import numpy as np
from langchain_core.embeddings import Embeddings

import vergleich as V  # hängt auch die Ordner aus 4.10 und 4.9 an sys.path
import kontextsaetze as K  # noqa: E402  (aus 4.10: sprachmodell())
from messen import MODELL  # noqa: E402  (aus 4.9)

KOPF = f"{'Weg':<30}{'MRR':>6}{'B2100':>7}{'Ø Liste':>9}{'s je Frage':>11}"


# ---------- Hilfen ----------
class BgeM3(Embeddings):
    """bge-m3 als Embeddings für LangChain. einbetten merkt sich schon berechnete
    Vektoren (Messung aus 4.10)."""

    def __init__(self, einbetten):
        self.einbetten = einbetten

    def embed_documents(self, texte):
        return self.einbetten(texte).tolist()

    def embed_query(self, text):
        return self.embed_documents([text])[0]


def chat():
    """Das Sprachmodell aus LLM_* (aus 4.10: kontextsaetze.sprachmodell) für LangChain.
    max_tokens wie in umbauen.py: Ohne Grenze lief bei uns ein HyDE-Absatz in die
    Zeitgrenze, und der Befehl brach nach einer halben Stunde ab."""
    from langchain_openai import ChatOpenAI

    client, modell, extra = K.sprachmodell()
    return ChatOpenAI(model=modell, base_url=str(client.base_url), api_key=client.api_key,
                      temperature=0, max_tokens=V.U.MAX_TOKENS, extra_body=extra,
                      timeout=300)


def llama_llm():
    """Dasselbe Sprachmodell für LlamaIndex, wie in 4.10, mit derselben Grenze."""
    from llama_index.llms.openai_like import OpenAILike

    client, modell, extra = K.sprachmodell()
    return OpenAILike(model=modell, api_base=str(client.base_url), api_key=client.api_key,
                      is_chat_model=True, context_window=4096, temperature=0, timeout=300,
                      max_tokens=V.U.MAX_TOKENS, additional_kwargs={"extra_body": extra})


def llama_index(s):
    """Die Einheiten als Knoten in einem VectorStoreIndex, mit bge-m3 (wie 4.10)."""
    from huggingface_hub.constants import HF_HUB_CACHE
    from llama_index.core import VectorStoreIndex
    from llama_index.core.schema import TextNode
    from llama_index.embeddings.huggingface import HuggingFaceEmbedding

    knoten = [TextNode(text=e.text, id_=str(i)) for i, e in enumerate(s.variante.einheiten)]
    modell = HuggingFaceEmbedding(model_name=MODELL, cache_folder=HF_HUB_CACHE)
    return knoten, VectorStoreIndex(knoten, embed_model=modell)


def nummern(treffer) -> list[int]:
    """Dokumente (LangChain: id) oder Knoten (LlamaIndex: node_id) → Nummern der
    Einheiten."""
    return [int(t.node.node_id) if hasattr(t, "node") else int(t.id) for t in treffer]


def fassungen_aus_log(meldung: str) -> list[str]:
    """„Generated queries: ['a', 'b']“ → ['a', 'b']. Mit literal_eval nur gelesen, nie
    ausgeführt: Der Text kommt vom Sprachmodell."""
    if not meldung.startswith("Generated queries: "):
        return []
    try:
        wert = ast.literal_eval(meldung.split(": ", 1)[1])
    except (ValueError, SyntaxError):
        return []
    return [str(x) for x in wert] if isinstance(wert, list) else []


def fassungen_aus_ausgabe(ausgabe: str) -> list[str]:
    """Was QueryFusionRetriever mit verbose=True nach „Generated queries:“ ausgibt."""
    teile = ausgabe.split("Generated queries:\n")[1:]
    return [z.strip() for t in teile for z in t.splitlines() if z.strip()]


DEUTSCH = {"der", "die", "das", "und", "ist", "nicht", "wie", "ein", "eine", "zu", "bei",
           "für", "den", "dem", "von", "mit", "darf", "ich", "vor", "welche", "wird"}
# nur Wörter, die es im Deutschen nicht gibt: „in“, „an“, „am“, „was“ fehlen darum
ENGLISCH = {"the", "and", "is", "not", "how", "to", "for", "of", "with", "can", "what",
            "are", "i", "before", "which", "does", "many", "much", "when", "my"}


def englisch(text: str) -> bool:
    """Grob: Gibt es englische kleine Wörter, und mehr als deutsche?"""
    w = re.findall(r"[a-zäöüß]+", text.lower())
    en = sum(x in ENGLISCH for x in w)
    return en > 0 and en > sum(x in DEUTSCH for x in w)


class Sammler(logging.Handler):
    """Sammelt die Meldungen eines Loggers."""

    def __init__(self):
        super().__init__(logging.INFO)
        self.meldungen = []

    def emit(self, record):
        self.meldungen.append(record.getMessage())


# ---------- Messen und ausgeben ----------
def gemessen(s, name: str, listen: list[list[int]]):
    e = V.V10.bewerte(s.variante, listen, s.fragen, s.zusammenlegen)
    return dataclasses.replace(e, name=name)


def zeile(e, laenge: float, sekunden: float | None) -> str:
    """Ø Liste: wie viele Einheiten das Werkzeug je Frage liefert."""
    zeit = "–" if sekunden is None else f"{sekunden:.1f}"
    return f"{e.name:<30}{V.je_frage(e, 'MRR').mean():>6.2f}" \
           f"{np.mean(e.budget[2100]):>7.2f}{laenge:>9.1f}{zeit:>11}"


def von_hand(s, name: str) -> str:
    """Die Zeile aus vergleich.py: alle Einheiten, Sekunden aus umbauten.jsonl."""
    art = V.WEGE[name][0]
    sekunden = np.mean(V.sekunden(s, art)) if art else None
    e = dataclasses.replace(s.miss(name), name=f"{name} (von Hand)" if art else name)
    return zeile(e, len(s.variante.einheiten), sekunden)


def befehl_multiquery(s) -> list[str]:
    from langchain_classic.retrievers.multi_query import MultiQueryRetriever
    from langchain_core.vectorstores import InMemoryVectorStore

    texte = [e.text for e in s.variante.einheiten]
    store = InMemoryVectorStore(embedding=BgeM3(s.messung.einbetten))
    store.add_texts(texte, ids=[str(i) for i in range(len(texte))])
    mq = MultiQueryRetriever.from_llm(retriever=store.as_retriever(), llm=chat())
    sammler = Sammler()  # die Fassungen stehen nur im Log
    log = logging.getLogger("langchain_classic.retrievers.multi_query")
    log.setLevel(logging.INFO)
    log.addHandler(sammler)
    listen, start = [], time.time()
    for f in s.fragen:
        listen.append(nummern(mq.invoke(f["frage"])))
    sekunden = (time.time() - start) / len(s.fragen)
    log.removeHandler(sammler)
    fassungen = [q for m in sammler.meldungen for q in fassungen_aus_log(m)]
    e = gemessen(s, "MultiQueryRetriever", listen)
    return ["MultiQueryRetriever: Prompt englisch, 3 Fassungen, je Fassung k = 4",
            KOPF, von_hand(s, "ohne Umbau"), von_hand(s, "Multi-Query"),
            zeile(e, np.mean([len(x) for x in listen]), sekunden),
            V.V10.urteilszeile("", s.miss("ohne Umbau"), e, "MRR"),
            f"Fassungen auf Englisch: {sum(map(englisch, fassungen))} von {len(fassungen)}",
            "Falle: Treffer nur aneinandergehängt, ohne die Frage (include_original=False)"]


def befehl_hyde_lc(s) -> list[str]:
    from langchain_classic.chains.hyde.base import HypotheticalDocumentEmbedder
    from langchain_core.vectorstores import InMemoryVectorStore

    # kein Standard-Prompt: prompt_key wählt einen der mitgelieferten (englisch)
    hyde = HypotheticalDocumentEmbedder.from_llm(chat(), BgeM3(s.messung.einbetten),
                                                 prompt_key="web_search")
    texte = [e.text for e in s.variante.einheiten]
    store = InMemoryVectorStore(embedding=hyde)  # Einheiten mit bge-m3, Fragen über HyDE
    store.add_texts(texte, ids=[str(i) for i in range(len(texte))])
    allein, mit, start = [], [], time.time()
    for f in s.fragen:
        v = np.asarray(hyde.embed_query(f["frage"]))  # Absatz schreiben lassen, einbetten
        frage = s.messung.einbetten([f["frage"]])[0]
        allein.append(nummern(store.similarity_search_by_vector(v.tolist(), k=len(texte))))
        mit.append(nummern(store.similarity_search_by_vector(
            V.normiert(v + frage).tolist(), k=len(texte))))  # + Frage: von Hand
    sekunden = (time.time() - start) / len(s.fragen)
    e_allein = gemessen(s, "HyDE-Embedder, nur Absatz", allein)
    e_mit = gemessen(s, "HyDE-Embedder + Frage", mit)
    return ["HypotheticalDocumentEmbedder: ohne Standard-Prompt, hier „web_search“",
            KOPF, von_hand(s, "ohne Umbau"), von_hand(s, "HyDE + Frage"),
            zeile(e_allein, len(texte), sekunden), zeile(e_mit, len(texte), sekunden),
            V.V10.urteilszeile("", s.miss("ohne Umbau"), e_allein, "MRR"),
            "Falle: bettet nur den Absatz ein, die Frage nicht; Prompt englisch"]


def fusion_kopf(standard: int, gleich: int, fragen: int) -> str:
    """gleich: bei so vielen Fragen kam die Frage selbst als eine der Fassungen zurück."""
    return (f"QueryFusionRetriever: top-k Standard {standard} (hier 10), "
            f"Frage als Fassung: {gleich} von {fragen}")


def befehl_fusion(s) -> list[str]:
    from llama_index.core.retrievers import QueryFusionRetriever

    knoten, index = llama_index(s)
    llm = llama_llm()
    standard = QueryFusionRetriever([index.as_retriever()], llm=llm).similarity_top_k
    zeilen, gleich = [], 0
    for modus, name in (("simple", "QueryFusion, einfach"),
                        ("reciprocal_rerank", "QueryFusion, RRF")):
        # num_queries=4 (Standard) zählt die Frage mit: drei neue Fassungen
        fusion = QueryFusionRetriever([index.as_retriever(similarity_top_k=10)], llm=llm,
                                      mode=modus, similarity_top_k=10, num_queries=4,
                                      use_async=False, verbose=True)
        listen, start = [], time.time()
        for f in s.fragen:
            ausgabe = io.StringIO()
            with contextlib.redirect_stdout(ausgabe):  # dort stehen die Fassungen
                listen.append(nummern(fusion.retrieve(f["frage"])))
            if modus == "simple":
                frage = " ".join(f["frage"].lower().split())
                fassungen = fassungen_aus_ausgabe(ausgabe.getvalue())
                gleich += frage in [" ".join(q.lower().split()) for q in fassungen]
        sekunden = (time.time() - start) / len(s.fragen)
        e = gemessen(s, name, listen)
        zeilen.append((e, np.mean([len(x) for x in listen]), sekunden))
    return [fusion_kopf(standard, gleich, len(s.fragen)),
            KOPF, von_hand(s, "ohne Umbau"), von_hand(s, "Multi-Query"),
            von_hand(s, "RAG-Fusion"), *[zeile(*z) for z in zeilen],
            V.V10.urteilszeile("", s.miss("ohne Umbau"), zeilen[0][0], "MRR")]


def befehl_hyde_li(s) -> list[str]:
    from llama_index.core.indices.query.query_transform import HyDEQueryTransform
    from llama_index.retrievers.bm25 import BM25Retriever

    knoten, index = llama_index(s)
    n = len(knoten)
    hyde = HyDEQueryTransform(llm=llama_llm(), include_original=True)
    vektor = index.as_retriever(similarity_top_k=n)
    bm25 = BM25Retriever.from_defaults(nodes=knoten, similarity_top_k=n, language="german")
    listen, woerter, gleich, start = [], [], 0, time.time()
    for f in s.fragen:
        # Das macht TransformRetriever: erst umbauen, dann mit dem Bündel suchen. Wir
        # bauen einmal um und geben das Bündel beiden Retrievern.
        buendel = hyde.run(f["frage"])  # Absatz und Frage stehen im Bündel
        listen.append(nummern(vektor.retrieve(buendel)))
        woerter.append(len(buendel.custom_embedding_strs[0].split()))
        gleich += nummern(bm25.retrieve(buendel)) == nummern(bm25.retrieve(f["frage"]))
    sekunden = (time.time() - start) / len(s.fragen)
    e = gemessen(s, "HyDEQueryTransform", listen)
    return ["HyDEQueryTransform: include_original=True, Absatz und Frage gemittelt",
            KOPF, von_hand(s, "ohne Umbau"), von_hand(s, "HyDE + Frage"),
            zeile(e, n, sekunden),
            V.V10.urteilszeile("", s.miss("ohne Umbau"), e, "MRR"),
            f"HyDE-Absatz: im Mittel {np.mean(woerter):.0f} Wörter, höchstens "
            f"{max(woerter)} (max_tokens {V.U.MAX_TOKENS} am Modell)",
            f"Falle: BM25Retriever sucht nur mit der Frage, gleiche Liste bei {gleich} von "
            f"{len(s.fragen)}"]


BEFEHLE = {"multiquery": befehl_multiquery, "hyde-lc": befehl_hyde_lc,
           "fusion": befehl_fusion, "hyde-li": befehl_hyde_li}


def main():
    argumente = sys.argv[1:]
    if len(argumente) == 1 and argumente[0] in BEFEHLE:
        print("\n".join(BEFEHLE[argumente[0]](V.Suche())))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
