"""Neu in 9.1: unsere Pipeline mit den Bausteinen von LangChain, so eingestellt wie wir.

Prompt, Schema und Entscheidung kommen aus assistent.py: Das Framework baut nur die Wege
dazwischen.
"""
import argparse
import json
import os

from dotenv import load_dotenv
from langchain_classic.retrievers import EnsembleRetriever
from langchain_classic.retrievers.document_compressors import CrossEncoderReranker
from langchain_community.cross_encoders import HuggingFaceCrossEncoder
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.retrievers import BaseRetriever
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_openai import ChatOpenAI
from langchain_qdrant import QdrantVectorStore

from assistent import K, NICHT_DA, REGELN, ROLLEN, Antwort, belegt, nummeriert
from bm25 import woerter as zerlege
from dokument import lade
from hybrid import nur
from indexieren import SAMMLUNG, einbettungstext, kennung, verbinde
from mitschnitt import Mitschnitt, zeile
from rerank import KANDIDATEN, MODELL

PROMPT = ChatPromptTemplate.from_messages([
    ("system", REGELN),
    ("user", "Quellen:\n\n{quellen}\n\nFrage: {frage}"),  # wie in assistent.py
])


def dokument(stueck):
    """Ein Stück als Document: der Text mit Herkunftszeile, die ID in den Metadaten."""
    return Document(page_content=einbettungstext(stueck),
                    metadata={"_id": kennung(stueck)})


def einbettung():
    return HuggingFaceEmbeddings(model_name="BAAI/bge-m3",
                                 encode_kwargs={"normalize_embeddings": True})


def modell(http_client=None):
    """Wie in 7.2: Temperatur 0 und extra_body selbst setzen."""
    load_dotenv()
    return ChatOpenAI(model=os.environ["LLM_MODEL"], base_url=os.environ["LLM_BASE_URL"],
                      api_key=os.environ.get("LLM_API_KEY", "lokal"), temperature=0,
                      extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
                      http_client=http_client)


def reranker():
    """Ordnet alle zehn Kandidaten; finde schneidet danach."""
    return CrossEncoderReranker(model=HuggingFaceCrossEncoder(model_name=MODELL),
                                top_n=KANDIDATEN)


def pruefe_sammlung(client, darf, erwartet):
    """Passt unsere Sammlung zum Handbuch? Sonst sucht die dichte Suche still im Alten."""
    gezaehlt = 0
    if client.collection_exists(SAMMLUNG):
        gezaehlt = client.count(SAMMLUNG, count_filter=nur(darf)).count
    if gezaehlt != erwartet:
        raise SystemExit(f"„{SAMMLUNG}“ hat {gezaehlt} erlaubte Stücke statt "
                         f"{erwartet}: erst python indexieren.py")


class LangChainAssistent:
    def __init__(self, rolle="alle", http_client=None):
        darf = ROLLEN[rolle]
        erlaubt = [s for s in lade() if s.zugriff in darf]
        self.stuecke = {kennung(s): s for s in erlaubt}
        client = verbinde()
        pruefe_sammlung(client, darf, len(erlaubt))
        # unsere Sammlung aus 4.1: LangChain liest nur den Text, von den Metadaten nur _id
        vektoren = QdrantVectorStore(client=client, collection_name=SAMMLUNG,
                                     embedding=einbettung(), content_payload_key="text")
        dicht = vektoren.as_retriever(search_kwargs={"k": len(erlaubt),
                                                     "filter": nur(darf)})
        # BM25 hat keinen Filter: nur aus erlaubten Stücken bauen. Zerlegen und k1 wie
        # bei uns, sonst trennt er nur an Leerzeichen: „F-24?“ ist dann nicht „F-24“
        woerter = BM25Retriever.from_documents(
            [dokument(s) for s in erlaubt], k=len(erlaubt), preprocess_func=zerlege,
            bm25_params={"k1": 1.2, "b": 0.75})
        self.suche = EnsembleRetriever(
            retrievers=[dicht, woerter],
            weights=[0.8, 0.2],  # gewichtete RRF; Scores mischen kann er nicht
            id_key="_id",  # sonst gilt nur gleicher Text als gleiches Stück
        )
        self.reranker = reranker()
        self.kette = PROMPT | modell(http_client).with_structured_output(
            Antwort, method="json_schema",
            include_raw=True)  # Fehler im JSON als Ergebnis, nicht als Ausnahme

    def finde(self, frage, anzahl=K):
        """Wie in assistent.py: die besten Stücke, so viele wie anzahl."""
        kandidaten = self.suche.invoke(frage)[:KANDIDATEN]  # das Ensemble kürzt nicht
        # über die ID zurück zu unseren Stücken: Der Reranker sieht die Herkunftszeile
        texte = [dokument(self.stuecke[d.metadata["_id"]]) for d in kandidaten]
        besten = self.reranker.compress_documents(texte, frage)[:anzahl]
        return [self.stuecke[d.metadata["_id"]] for d in besten]

    def frage_modell(self, frage, quellen):
        ergebnis = self.kette.invoke({"quellen": quellen, "frage": frage})
        return ergebnis["parsed"] or Antwort(belege=[], im_handbuch=False, antwort="")

    def entscheide(self, frage, quellen):
        """Wie in assistent.py: Der Code entscheidet, nicht das Modell."""
        a = self.frage_modell(frage, quellen)
        if a.im_handbuch and belegt(a.belege, quellen):
            return a.antwort, a
        return NICHT_DA, a

    def antworte(self, frage):
        stuecke = self.finde(frage)
        text, _ = self.entscheide(frage, nummeriert(stuecke))
        return text, stuecke


class UnsereSuche(BaseRetriever):
    """Der Weg ohne classic und community: unsere Suche als Retriever für LangChain."""
    assistent: object  # etwas mit finde(frage), zum Beispiel unser Assistent

    def _get_relevant_documents(self, query, *, run_manager=None):
        return [dokument(s) for s in self.assistent.finde(query)]


def main():
    p = argparse.ArgumentParser(description="Unsere Pipeline mit LangChain")
    befehle = p.add_subparsers(dest="befehl", required=True)
    f = befehle.add_parser("frage")
    f.add_argument("text")
    f.add_argument("--rolle", choices=ROLLEN, default="alle")
    u = befehle.add_parser("unsere-suche", help="unsere Suche als Retriever für LangChain")
    u.add_argument("text")
    args = p.parse_args()
    if args.befehl == "unsere-suche":
        from assistent import Assistent
        for d in UnsereSuche(assistent=Assistent()).invoke(args.text):
            print(d.page_content.splitlines()[0])
        return
    mitschnitt = Mitschnitt()
    assistent = LangChainAssistent(args.rolle, mitschnitt.client())
    text, stuecke = assistent.antworte(args.text)
    print(f"Antwort: {text}")
    for n, s in enumerate(stuecke, 1):
        print(f"  [{n}] {s.quelle} › {s.herkunft}")
    for eintrag in mitschnitt.abholen():
        print(f"  {zeile(eintrag)}")


if __name__ == "__main__":
    main()
