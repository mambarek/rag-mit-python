"""Neu in 9.1: unsere Pipeline mit den Bausteinen von LlamaIndex, so eingestellt wie wir.

Prompt, Schema und Entscheidung kommen aus assistent.py: Das Framework baut nur die Wege
dazwischen.
"""
import argparse
import json
import os

from dotenv import load_dotenv
from huggingface_hub.constants import HF_HUB_CACHE
from llama_index.core import StorageContext, VectorStoreIndex
from llama_index.core.llms import ChatMessage
from llama_index.core.postprocessor import SentenceTransformerRerank
from llama_index.core.retrievers import BaseRetriever, QueryFusionRetriever
from llama_index.core.schema import NodeWithScore, TextNode
from llama_index.core.vector_stores import FilterOperator, MetadataFilter, MetadataFilters
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.llms.openai_like import OpenAILike
from llama_index.retrievers.bm25 import BM25Retriever
from llama_index.vector_stores.qdrant import QdrantVectorStore
from pydantic import ValidationError

from assistent import K, NICHT_DA, REGELN, ROLLEN, Antwort, belegt, nummeriert
from bm25 import BM25
from dokument import lade
from hybrid import nur
from indexieren import einbettungstext, kennung, verbinde
from mitschnitt import Mitschnitt, zeile
from rerank import KANDIDATEN, MODELL

SAMMLUNG = "handbuch_llamaindex"  # eigene Sammlung: LlamaIndex speichert anders


def knoten(stueck):
    """Ein Stück als TextNode. Ohne die Vorlagen stünden alle Metadaten als „key: value“
    vor dem Text: beim Einbetten, in BM25, im Reranker und im Prompt."""
    return TextNode(
        id_=kennung(stueck),  # dieselbe ID wie in unserer Sammlung
        text=stueck.text,
        metadata={"herkunft": stueck.herkunft, "quelle": stueck.quelle,
                  "zugriff": stueck.zugriff},
        excluded_embed_metadata_keys=["quelle", "zugriff"],
        excluded_llm_metadata_keys=["quelle", "zugriff"],
        metadata_template="{value}",  # nur der Wert, ohne „herkunft: “
        text_template="{metadata_str}\n{content}",  # Herkunftszeile über dem Text
    )


def nur_erlaubt(darf):
    """Filter für Qdrant in der Sprache von LlamaIndex: zugriff muss in darf stehen."""
    return MetadataFilters(filters=[MetadataFilter(key="zugriff", value=darf,
                                                   operator=FilterOperator.IN)])


def einbettung():
    # cache_folder: sonst lädt LlamaIndex bge-m3 ein zweites Mal in einen eigenen Ordner
    return HuggingFaceEmbedding(model_name="BAAI/bge-m3", cache_folder=HF_HUB_CACHE)


def modell(http_client=None):
    """Umgestellt: Chat statt Completions, Temperatur 0, extra_body wie bei uns."""
    load_dotenv()
    extra = json.loads(os.environ.get("LLM_EXTRA_BODY", "{}"))
    return OpenAILike(model=os.environ["LLM_MODEL"], api_base=os.environ["LLM_BASE_URL"],
                      api_key=os.environ.get("LLM_API_KEY", "lokal"),
                      http_client=http_client, is_chat_model=True, temperature=0,
                      additional_kwargs={"extra_body": extra})


def reranker():
    """Ordnet alle zehn Kandidaten; finde schneidet danach. max_length steht hier auf
    512 Tokens, bei uns auf 8.192: für Stücke bis 300 Zeichen egal."""
    return SentenceTransformerRerank(
        model=MODELL, top_n=KANDIDATEN,
        trust_remote_code=False)  # Standard ist True: fremden Code ausführen


def speicher(client):
    return QdrantVectorStore(client=client, collection_name=SAMMLUNG)


def woerter_suche(erlaubt):
    """BM25 von LlamaIndex, so nah an unserem wie möglich: deutsche Stoppwörter, kein
    Stemmer, F-24 bleibt ein Wort. Fest stehen k1 = 1,5 und englische Stoppwörter der Frage.
    Nur aus erlaubten Stücken bauen: Sein Filter lässt Gesperrte drin (falle)."""
    return BM25Retriever.from_defaults(nodes=erlaubt, similarity_top_k=len(erlaubt),
                                       language="german", skip_stemming=True,
                                       token_pattern=r"(?u)\w+(?:-\w+)*")


def pruefe_sammlung(client, darf, erwartet):
    """Passt die Sammlung zum Handbuch? Sonst sucht die dichte Suche still im Alten."""
    gezaehlt = 0
    if client.collection_exists(SAMMLUNG):
        gezaehlt = client.count(SAMMLUNG, count_filter=nur(darf)).count
    if gezaehlt != erwartet:
        raise SystemExit(f"„{SAMMLUNG}“ hat {gezaehlt} erlaubte Stücke statt "
                         f"{erwartet}: erst python mit_llamaindex.py indexieren")


def indexieren(client):
    """Alle Stücke in die eigene Sammlung, auch gesperrte: Gefiltert wird beim Suchen."""
    if client.collection_exists(SAMMLUNG):
        client.delete_collection(SAMMLUNG)
    platz = StorageContext.from_defaults(vector_store=speicher(client))
    VectorStoreIndex([knoten(s) for s in lade()], storage_context=platz,
                     embed_model=einbettung())


class UnserBM25(BaseRetriever):
    """Unser BM25 aus 4.3 als Retriever für LlamaIndex: nur eine Methode, _retrieve."""

    def __init__(self, stuecke):
        super().__init__()
        self.knoten = [knoten(s) for s in stuecke]
        self.bm25 = BM25([einbettungstext(s) for s in stuecke])

    def _retrieve(self, query_bundle):
        werte = self.bm25.scores(query_bundle.query_str)
        return [NodeWithScore(node=k, score=float(w)) for k, w in zip(self.knoten, werte)]


class LlamaIndexAssistent:
    def __init__(self, rolle="alle", http_client=None, woerter=None):
        """woerter: ein eigener Retriever für die Stichwortsuche, sonst BM25 von
        LlamaIndex."""
        darf = ROLLEN[rolle]
        self.stuecke = {kennung(s): s for s in lade() if s.zugriff in darf}
        erlaubt = [knoten(s) for s in self.stuecke.values()]
        client = verbinde()
        pruefe_sammlung(client, darf, len(erlaubt))
        index = VectorStoreIndex.from_vector_store(speicher(client),
                                                   embed_model=einbettung())
        # beide Listen ganz: Die Skalierung auf 0 bis 1 geht über alle Stücke, wie bei uns
        dicht = index.as_retriever(similarity_top_k=len(erlaubt),
                                   filters=nur_erlaubt(darf))
        woerter = woerter or woerter_suche(erlaubt)
        self.llm = modell(http_client)
        self.suche = QueryFusionRetriever(
            [dicht, woerter],
            mode="relative_score",  # auf 0 bis 1 skalieren, dann gewichten
            retriever_weights=[0.8, 0.2],
            num_queries=1,  # sonst: ein Aufruf mehr, der drei weitere Fragen schreibt
            use_async=False,  # sonst bräuchte Qdrant einen zweiten, asynchronen Client
            similarity_top_k=KANDIDATEN,  # die ersten zehn gehen an den Reranker
            llm=self.llm,  # ohne Angabe sucht LlamaIndex ein Modell in der Cloud
        )
        self.reranker = reranker()

    def finde(self, frage, anzahl=K):
        """Wie in assistent.py: die besten Stücke, so viele wie anzahl."""
        kandidaten = self.suche.retrieve(frage)
        besten = self.reranker.postprocess_nodes(kandidaten, query_str=frage)[:anzahl]
        return [self.stuecke[n.node.node_id] for n in besten]  # Gesperrtes: KeyError

    def frage_modell(self, frage, quellen):
        schema = {"name": "antwort", "schema": Antwort.model_json_schema()}
        nachrichten = [
            ChatMessage(role="system", content=REGELN),
            ChatMessage(role="user", content=f"Quellen:\n\n{quellen}\n\nFrage: {frage}"),
        ]
        antwort = self.llm.chat(nachrichten, response_format={"type": "json_schema",
                                                              "json_schema": schema})
        try:
            return Antwort.model_validate_json(antwort.message.content)
        except ValidationError:
            return Antwort(belege=[], im_handbuch=False, antwort="")  # im Zweifel: nicht da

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


def zeige_falle(frage="Gehalt", anzahl=3):
    """BM25 allein, aus allen Stücken, mit Filter auf „alle“: Was kommt nach vorn?"""
    alle = [knoten(s) for s in lade()]
    bm25 = BM25Retriever.from_defaults(nodes=alle, similarity_top_k=anzahl,
                                       filters=nur_erlaubt(["alle"]))
    treffer = bm25.retrieve(frage)
    for n in treffer:
        daten = n.node.metadata
        print(f"  {n.score:.2f}  {daten['zugriff']:<12} {daten['herkunft']}")
    gesperrt = [n for n in treffer if n.node.metadata["zugriff"] != "alle"]
    print(f"gesperrt unter den ersten {anzahl}: {len(gesperrt)}")
    return gesperrt


def main():
    p = argparse.ArgumentParser(description="Unsere Pipeline mit LlamaIndex")
    befehle = p.add_subparsers(dest="befehl", required=True)
    befehle.add_parser("indexieren", help="eigene Sammlung in Qdrant anlegen")
    befehle.add_parser("falle", help="der Filter von BM25 im Test")
    f = befehle.add_parser("frage")
    f.add_argument("text")
    f.add_argument("--rolle", choices=ROLLEN, default="alle")
    befehle.add_parser("aufraeumen", help="die Sammlung von 9.1 löschen")
    args = p.parse_args()
    if args.befehl == "indexieren":
        indexieren(verbinde())
        print(f"{verbinde().count(SAMMLUNG).count} Punkte in „{SAMMLUNG}“")
    elif args.befehl == "falle":
        zeige_falle()
    elif args.befehl == "aufraeumen":
        verbinde().delete_collection(SAMMLUNG)
    else:
        mitschnitt = Mitschnitt()
        assistent = LlamaIndexAssistent(args.rolle, mitschnitt.client())
        text, stuecke = assistent.antworte(args.text)
        print(f"Antwort: {text}")
        for n, s in enumerate(stuecke, 1):
            print(f"  [{n}] {s.quelle} › {s.herkunft}")
        for eintrag in mitschnitt.abholen():
            print(f"  {zeile(eintrag)}")


if __name__ == "__main__":
    main()
