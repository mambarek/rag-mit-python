"""Lektion 4.10, freiwillig: dieselben drei Wege mit Werkzeugen aus der Praxis.

- ParentDocumentRetriever (LangChain, Paket langchain-classic): klein suchen, groß liefern.
- SentenceWindowNodeParser mit MetadataReplacementPostProcessor (LlamaIndex): Satz suchen,
  Nachbarn mitliefern.
- DocumentContextExtractor (LlamaIndex): Kontextsätze vom Sprachmodell.

Gemessen wird wie in vergleich.py, jedes Werkzeug neben der passenden Zeile von Hand. Jedes
hat eine Falle; die Ausgabe nennt sie.

Aufruf (mit den Zusatzpaketen; eltern und fenster brauchen Qdrant, kontext braucht LLM_*):
  uv run --extra frameworks python werkzeuge.py eltern
  uv run --extra frameworks python werkzeuge.py fenster
  uv run --extra frameworks python werkzeuge.py kontext
"""
import dataclasses
import logging
import sys

import numpy as np
from langchain_core.embeddings import Embeddings
from llama_index.core.schema import MetadataMode

import einheiten as E  # hängt auch den Ordner aus 4.9 an sys.path
import kontextsaetze as K
import vergleich as V
from zerlegen import n_tok, tokenizer

# Unsere Aufgabe aus kontextsaetze.py ohne Dokument und Stück (die schickt das Werkzeug).
DEUTSCH = K.AUFGABE.split("</stueck>\n", 1)[1]


# ---------- ParentDocumentRetriever ----------
class BgeM3(Embeddings):
    """Das schon geladene Modell als Embeddings für LangChain."""

    def __init__(self, modell):
        self.modell = modell

    def embed_documents(self, texte):
        return self.modell.encode(texte, normalize_embeddings=True, batch_size=8).tolist()

    def embed_query(self, text):
        return self.embed_documents([text])[0]


def eltern_retriever(texte: dict, modell, k=None):
    """Eltern: dieselben Paragraphen wie Struktur 512, als fertige Dokumente
    (parent_splitter bleibt leer). Zerlegt wird nur der Rumpf, die Kopfzeile steht in den
    Metadaten: Die Kinder haben 128 Tokens ohne Kopfzeile, wie „Parent-Child ohne Kopf“.
    k: wie viele Kinder die Suche holt; ohne Angabe die Voreinstellung (4)."""
    from langchain_classic.retrievers import ParentDocumentRetriever
    from langchain_core.documents import Document
    from langchain_core.stores import InMemoryStore
    from langchain_core.vectorstores import InMemoryVectorStore
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    kinder = RecursiveCharacterTextSplitter.from_huggingface_tokenizer(
        tokenizer(), chunk_size=128, chunk_overlap=0)
    retriever = ParentDocumentRetriever(
        vectorstore=InMemoryVectorStore(BgeM3(modell)), docstore=InMemoryStore(),
        child_splitter=kinder, search_kwargs={} if k is None else {"k": k})
    v = E.struktur(texte)
    eltern = [Document(page_content=t.text,
                       metadata={"quelle": q, "nr": nr, "kopf": t.kopf})
              for q, teile in v.teile.items() for nr, t in enumerate(teile)]
    retriever.add_documents(eltern, ids=[f"{d.metadata['quelle']}:{d.metadata['nr']}"
                                         for d in eltern])
    return retriever, v


def rangliste_eltern(eltern, v) -> list[int]:
    """Die gelieferten Elternstücke als Nummern der Einheiten von Struktur 512."""
    nummer = {(e.quelle, e.positionen[0]): i for i, e in enumerate(v.einheiten)}
    return [nummer[d.metadata["quelle"], d.metadata["nr"]] for d in eltern]


def befehl_eltern(m) -> list[str]:
    zeilen = [V.KOPF]
    for name, k in (("LangChain ohne k", None), ("LangChain k = alle", 10_000)):
        retriever, v = eltern_retriever(m.texte, m.modell, k)
        kinder = [d["text"] for d in retriever.vectorstore.store.values()]
        listen = [rangliste_eltern(retriever.invoke(f["frage"]), v) for f in m.fragen]
        ergebnis = V.bewerte(dataclasses.replace(v, name=name), listen, m.fragen)
        tok_kinder = float(np.mean([n_tok(kind) for kind in kinder]))
        # in der Tabelle stehen die Kinder: sie werden gesucht
        ergebnis = dataclasses.replace(ergebnis, stuecke=len(kinder), tok_mittel=tok_kinder)
        zeilen.append(V.zeile(ergebnis))
        if k is None:  # wie viele Elternstücke und Tokens kommen ohne k?
            anzahl = np.mean([len(liste) for liste in listen])
            geliefert = [v.einheiten[i] for liste in listen for i in liste]
            summe = sum(E.tokens(v.teile[einheit.quelle][einheit.positionen[0]])
                        for einheit in geliefert)
    zeilen.append(V.zeile(m.miss("Parent-Child ohne Kopf")))
    mittel = f"{anzahl:.1f}".replace(".", ",")
    tokens = E.zahl(summe / len(m.fragen))
    zeilen.append(f"Ohne k: nur 4 Kinder, im Mittel {mittel} Elternstücke mit {tokens} "
                  "von 2.100 Tokens.")
    return zeilen


# ---------- SentenceWindowNodeParser ----------
def llama_einbettung():
    """bge-m3 für LlamaIndex. cache_folder: sonst sucht LlamaIndex das Modell in einem
    eigenen Ordner und lädt es ein zweites Mal herunter (offline bricht es ab)."""
    from huggingface_hub.constants import HF_HUB_CACHE
    from llama_index.embeddings.huggingface import HuggingFaceEmbedding

    return HuggingFaceEmbedding(model_name=V.MODELL, cache_folder=HF_HUB_CACHE)


def fenster_knoten(texte: dict):
    """Ein Knoten je Satz (Satztrenner von NLTK); im Feld window stehen je zwei Sätze davor
    und danach. Die Datei steht in den Metadaten, aber nicht im eingebetteten Text."""
    from llama_index.core import Document
    from llama_index.core.node_parser import SentenceWindowNodeParser

    parser = SentenceWindowNodeParser.from_defaults(window_size=2)
    dokumente = [Document(text=t, metadata={"quelle": q},
                          excluded_embed_metadata_keys=["quelle"],
                          excluded_llm_metadata_keys=["quelle"]) for q, t in texte.items()]
    return parser.get_nodes_from_documents(dokumente)


def fenster_variante(knoten, name="LlamaIndex Fenster ±2") -> E.Variante:
    """Gesucht wird der Satz, geliefert das Fenster: getrennt, wie LlamaIndex es liefert."""
    teile, einheiten = {}, []
    for k in knoten:
        q = k.metadata["quelle"]
        teile.setdefault(q, []).append(E.Teil("", k.metadata["window"]))
        einheiten.append(E.Einheit(q, k.get_content(metadata_mode=MetadataMode.EMBED),
                                   (len(teile[q]) - 1,)))
    return E.Variante(name, einheiten, teile)


def befehl_fenster(m) -> list[str]:
    from llama_index.core import VectorStoreIndex
    from llama_index.core.postprocessor import MetadataReplacementPostProcessor

    knoten = fenster_knoten(m.texte)
    v = fenster_variante(knoten)
    index = VectorStoreIndex(knoten, embed_model=llama_einbettung())
    suche = index.as_retriever(similarity_top_k=len(knoten))
    ersetzen = MetadataReplacementPostProcessor(target_metadata_key="window")
    nummer = {k.node_id: i for i, k in enumerate(knoten)}
    listen = []
    for f in m.fragen:
        treffer = ersetzen.postprocess_nodes(suche.retrieve(f["frage"]))  # Text → Fenster
        listen.append([nummer[t.node.node_id] for t in treffer])
    e = V.bewerte(v, listen, m.fragen, zusammenlegen=False)
    ueberschriften = sum(k.metadata["original_text"].lstrip().startswith("#")
                         for k in knoten)
    return [V.KOPF, V.zeile(e), V.zeile(m.miss("Fenster ±2 getrennt")),
            V.zeile(m.miss("Fenster ±2")),
            f"LlamaIndex: {E.zahl(len(knoten))} Sätze (NLTK trennt nicht an Zeilenenden), "
            f"{ueberschriften} mit Überschrift.",
            "Überlappende Fenster legt es nicht zusammen: Gleiche Sätze kommen doppelt."]


# ---------- DocumentContextExtractor ----------
def kontext_llamaindex(texte: dict, llm, max_context_length=1000, nur=None,
                       prompt=None) -> dict:
    """Kontextsätze mit dem Werkzeug: (Datei, Nummer) → Satz, leer, wenn es nicht klappte.
    nur: welche Stücke (Datei, Nummer); ohne Angabe alle. prompt: eigene Anweisung statt
    der englischen des Werkzeugs."""
    from llama_index.core.extractors import DocumentContextExtractor
    from llama_index.core.schema import Document, NodeRelationship, TextNode
    from llama_index.core.storage.docstore import SimpleDocumentStore

    docstore, knoten, stellen = SimpleDocumentStore(), [], []
    for q, text in texte.items():
        dokument = Document(text=text, doc_id=q)
        docstore.add_documents([dokument])
        for nr, t in enumerate(E.paragraphen(text, 512)):
            if nur is None or (q, nr) in nur:
                knoten.append(TextNode(text=t.text, relationships={
                    NodeRelationship.SOURCE: dokument.as_related_node_info()}))
                stellen.append((q, nr))
    eigener = {"prompt": prompt} if prompt else {}
    extractor = DocumentContextExtractor(docstore=docstore, llm=llm, max_output_tokens=200,
                                         max_context_length=max_context_length,
                                         show_progress=False, **eigener)
    metadaten = extractor.extract(knoten)
    return {s: " ".join(md.get("context", "").split()) for s, md in zip(stellen, metadaten)}


class Sammler(logging.Handler):
    """Fängt die Warnungen des Werkzeugs auf, statt sie lang ins Terminal zu schreiben."""

    def __init__(self):
        super().__init__(logging.WARNING)
        self.meldungen = []

    def emit(self, record):
        self.meldungen.append(record.getMessage())


def befehl_kontext(texte: dict) -> list[str]:
    from llama_index.llms.openai_like import OpenAILike

    client, modell, extra = K.sprachmodell()  # prüft LLM_*
    llm = OpenAILike(model=modell, api_base=str(client.base_url), api_key=client.api_key,
                     is_chat_model=True, context_window=4096, temperature=0,
                     additional_kwargs={"extra_body": extra})
    sammler = Sammler()
    logging.getLogger().addHandler(sammler)
    nachwg = {"nachwg.md": texte["nachwg.md"]}
    klein = kontext_llamaindex(nachwg, llm, max_context_length=4000,
                               nur={("nachwg.md", nr) for nr in range(3)})
    deutsch = kontext_llamaindex(nachwg, llm, max_context_length=4000,
                                 nur={("nachwg.md", 1)}, prompt=DEUTSCH)
    letzte = len(E.paragraphen(texte["arbzg.md"], 512)) - 1
    gross = kontext_llamaindex({"arbzg.md": texte["arbzg.md"]}, llm,
                               max_context_length=1000, nur={("arbzg.md", letzte)})
    logging.getLogger().removeHandler(sammler)
    koepfe = {(q, nr): t.kopf for q in ("nachwg.md", "arbzg.md")
              for nr, t in enumerate(E.paragraphen(texte[q], 512))}

    def zeile(stelle, satz):
        return E.kuerze(f"  {E.kurz(koepfe[stelle])}: {satz or '(kein Kontextsatz)'}")

    warnungen = sum("too large" in w for w in sammler.meldungen)
    laenge = E.zahl(n_tok(texte["nachwg.md"]))
    zeilen = [f"NachwG ({laenge} Tokens), drei Stücke, Prompt des Werkzeugs (englisch):"]
    zeilen += [zeile(s, satz) for s, satz in klein.items()]
    zeilen += ["Dasselbe zweite Stück mit unserem deutschen Prompt (prompt=DEUTSCH):"]
    zeilen += [zeile(s, satz) for s, satz in deutsch.items()]
    zeilen += [f"ArbZG ({E.zahl(n_tok(texte['arbzg.md']))} Tokens), Grenze 1.000: "
               f"{warnungen} Warnung im Log, geschickt wird trotzdem alles."]
    zeilen += [zeile(s, satz) for s, satz in gross.items()]
    return zeilen


def main():
    befehl = sys.argv[1:]
    if befehl == ["kontext"]:
        print("\n".join(befehl_kontext(E.lies_gesetze())))
    elif befehl in (["eltern"], ["fenster"]):
        m = V.Messung()
        print("\n".join(befehl_eltern(m) if befehl == ["eltern"] else befehl_fenster(m)))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
