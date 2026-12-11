"""Neu in 9.2: unsere Pipeline mit Haystack, so eingestellt wie wir.

Haystack baut alles aus Components (Bausteinen), die man in einer Pipeline verbindet.
Zwei Pipelines: eine sucht (finde), eine antwortet (entscheide). Prompt, Schema und
Entscheidung kommen aus assistent.py.
"""
import os

# Vor dem ersten Import von Haystack: Sonst sendet es Nutzungsdaten an seinen Hersteller.
os.environ.setdefault("HAYSTACK_TELEMETRY_ENABLED", "False")

import argparse
import json

from dotenv import load_dotenv
from haystack import Document, Pipeline, component
from haystack.components.builders import ChatPromptBuilder
from haystack.components.generators.chat import OpenAIChatGenerator
from haystack.components.joiners import DocumentJoiner
from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
from haystack.core.errors import PipelineRuntimeError
from haystack.document_stores.in_memory import InMemoryDocumentStore
from haystack.dataclasses import ChatMessage
from haystack.document_stores.types import DuplicatePolicy
from haystack.utils import Secret
from haystack_integrations.components.embedders.sentence_transformers import (
    SentenceTransformersDocumentEmbedder, SentenceTransformersTextEmbedder)
from haystack_integrations.components.rankers.sentence_transformers import (
    SentenceTransformersSimilarityRanker)
from haystack_integrations.components.retrievers.qdrant import (
    QdrantEmbeddingRetriever)
from haystack_integrations.document_stores.qdrant import QdrantDocumentStore
from openai import LengthFinishReasonError
from pydantic import ValidationError

from assistent import K, NICHT_DA, REGELN, ROLLEN, Antwort, belegt, nummeriert
from bm25 import BM25
from dokument import lade
from hybrid import gewichtet
from indexieren import einbettungstext, kennung, verbinde
from mitschnitt import Mitschnitt, zeile
from rerank import KANDIDATEN, MODELL

SAMMLUNG = "handbuch_haystack"  # eigene Sammlung: Haystack speichert anders
DIM = 1024  # bge-m3; Standard wären 768
NUR_EINKAUF = {"field": "meta.quelle", "operator": "==", "value": "einkauf.md"}


def dokument(stueck):
    """Ein Stück als Document: unser Text im content, der Rest in meta."""
    return Document(id=kennung(stueck), content=einbettungstext(stueck),
                    meta={"id": kennung(stueck), "quelle": stueck.quelle,
                          "herkunft": stueck.herkunft, "zugriff": stueck.zugriff})


def rechte(darf):
    """Der Rechtefilter in der Sprache von Haystack: zugriff muss in darf stehen."""
    return {"field": "meta.zugriff", "operator": "in", "value": darf}


def mit_rechten(darf, filter_):
    """Ein Filter beim Aufruf ersetzt den aus dem Konstruktor. Also selbst verknüpfen."""
    if filter_ is None:
        return rechte(darf)
    return {"operator": "AND", "conditions": [rechte(darf), filter_]}


def speicher(**ort):
    """Ohne Angabe der Qdrant-Server; in Tests location=":memory:"."""
    load_dotenv()
    ort = ort or {"url": os.getenv("QDRANT_URL", "http://localhost:6333")}
    return QdrantDocumentStore(**ort, index=SAMMLUNG, embedding_dim=DIM, progress_bar=False)


def einbetter_text(standard=False):
    if standard:  # nur der Modellname, sonst lüde es ein englisches Modell
        return SentenceTransformersTextEmbedder(model="BAAI/bge-m3")
    return SentenceTransformersTextEmbedder(model="BAAI/bge-m3", normalize_embeddings=True,
                                            progress_bar=False)


def einbetter_dokumente():
    return SentenceTransformersDocumentEmbedder(model="BAAI/bge-m3",
                                                normalize_embeddings=True,
                                                progress_bar=False)


def ranker(standard=False):
    if standard:
        return SentenceTransformersSimilarityRanker(model=MODELL)
    return SentenceTransformersSimilarityRanker(model=MODELL, top_k=KANDIDATEN)


def indexieren(store):
    """Alle Stücke in die eigene Sammlung, auch gesperrte: Gefiltert wird beim Suchen."""
    store.delete_all_documents(recreate_index=True)
    einbetter = einbetter_dokumente()
    einbetter.warm_up()
    dokumente = einbetter.run([dokument(s) for s in lade()])["documents"]
    return store.write_documents(dokumente, policy=DuplicatePolicy.OVERWRITE)


def pruefe_sammlung(store, darf, erwartet):
    """Passt die Sammlung zum Handbuch? Sonst sucht die dichte Suche still im Alten."""
    gezaehlt = store.count_documents_by_filter(rechte(darf))
    if gezaehlt != erwartet:
        raise SystemExit(f"„{SAMMLUNG}“ hat {gezaehlt} erlaubte Stücke statt "
                         f"{erwartet}: erst python mit_haystack.py indexieren")


@component
class UnserBM25:
    """Unser BM25 aus 4.3 als Component: ein Wert je erlaubtem Stück."""

    def __init__(self, stuecke):
        self.dokumente = [dokument(s) for s in stuecke]
        self.bm25 = BM25([einbettungstext(s) for s in stuecke])

    @component.output_types(documents=list[Document])
    def run(self, query: str):
        werte = self.bm25.scores(query)
        return {"documents": [Document(id=d.id, content=d.content, meta=d.meta,
                                       score=float(w))
                              for d, w in zip(self.dokumente, werte)]}


@component
class GewichteteFusion:
    """Wie hybrid.gewichtet: beide Listen auf 0 bis 1, dann 80 zu 20. Nur die ersten
    zehn gehen weiter an den Ranker, wie in rerank.neu_ordnen."""

    def __init__(self, ids, gewicht=0.8, kandidaten=KANDIDATEN):
        self.ids, self.gewicht, self.kandidaten = ids, gewicht, kandidaten

    def werte(self, dokumente):
        platz = {id_: n for n, id_ in enumerate(self.ids)}
        werte = [0.0] * len(self.ids)
        for d in dokumente:
            werte[platz[d.meta["id"]]] = d.score  # ein fremdes Stück wäre ein KeyError
        return werte

    @component.output_types(documents=list[Document])
    def run(self, dicht: list[Document], woerter: list[Document]):
        import numpy as np
        nach_id = {d.meta["id"]: d for d in woerter + dicht}
        reihenfolge = gewichtet(np.array(self.werte(dicht)), np.array(self.werte(woerter)),
                                self.gewicht)[: self.kandidaten]
        return {"documents": [nach_id[self.ids[i]] for i in reihenfolge]}


def baue_suche(store, darf, stuecke, einbetter, ranker_, standard=False):
    """Die Suche als Pipeline: Frage einbetten, zwei Listen, zusammenführen, Ranker."""
    suche = Pipeline()
    suche.add_component("einbetter", einbetter)
    suche.add_component("ranker", ranker_)
    if standard:  # unser Aufbau mit den Standardwerten der Bausteine
        woerter_speicher = InMemoryDocumentStore()  # BM25L, ohne Stoppwörter
        woerter_speicher.write_documents([dokument(s) for s in stuecke])
        suche.add_component("dicht", QdrantEmbeddingRetriever(store, filters=rechte(darf)))
        suche.add_component("woerter", InMemoryBM25Retriever(woerter_speicher))
        suche.add_component("joiner", DocumentJoiner())  # concatenate: beide Listen
        suche.connect("dicht.documents", "joiner.documents")
        suche.connect("woerter.documents", "joiner.documents")
        suche.connect("joiner.documents", "ranker.documents")
    else:
        # top_k: alle erlaubten Stücke, die Skalierung geht über alle, wie bei uns
        suche.add_component("dicht", QdrantEmbeddingRetriever(
            store, filters=rechte(darf), top_k=len(stuecke)))
        suche.add_component("woerter", UnserBM25(stuecke))
        suche.add_component("fusion", GewichteteFusion([kennung(s) for s in stuecke]))
        suche.connect("dicht.documents", "fusion.dicht")
        suche.connect("woerter.documents", "fusion.woerter")
        suche.connect("fusion.documents", "ranker.documents")
    suche.connect("einbetter.embedding", "dicht.query_embedding")
    return suche


def prompt_bauer():
    """Dieselben zwei Nachrichten wie in assistent.py, als Vorlage mit Jinja-Platzhaltern.
    Jede Variable ist Pflicht: Fehlt eine, gibt es einen Fehler statt eines leeren Texts."""
    return ChatPromptBuilder(template=[
        ChatMessage.from_system(REGELN),
        ChatMessage.from_user("Quellen:\n\n{{ quellen }}\n\nFrage: {{ frage }}"),
    ], required_variables="*")  # ausdrücklich, auch wenn es der Standardwert ist


def generator(http_client_kwargs=None):
    """Alles ausdrücklich: Ohne Angaben nähme Haystack ein Modell in der Cloud, den
    Schlüssel aus der Variable des Anbieters, 30 s Timeout und 5 Wiederholungen."""
    load_dotenv()
    schema = {"name": "antwort", "schema": Antwort.model_json_schema()}
    return OpenAIChatGenerator(
        model=os.environ["LLM_MODEL"], api_base_url=os.environ["LLM_BASE_URL"],
        api_key=Secret.from_env_var("LLM_API_KEY"),  # unsere Variable
        generation_kwargs={
            "temperature": 0,
            "extra_body": json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
            "response_format": {"type": "json_schema", "json_schema": schema},
        },
        timeout=600, max_retries=2,
        http_client_kwargs=http_client_kwargs)


def haken(mitschnitt):
    """Die Haken des Mitschnitts für den HTTP-Client, den der Generator selbst baut."""
    return {"event_hooks": {"request": [mitschnitt.gesendet],
                            "response": [mitschnitt.zurueck]}}


def baue_antwort(generator_):
    """Die Antwort als Pipeline: Prompt bauen, Modell fragen."""
    antwort = Pipeline()
    antwort.add_component("prompt", prompt_bauer())
    antwort.add_component("generator", generator_)
    antwort.connect("prompt.prompt", "generator.messages")
    return antwort


class HaystackAssistent:
    def __init__(self, rolle="alle", standard=False, http_client_kwargs=None, store=None):
        """standard: unser Aufbau mit den Standardwerten der Bausteine, nur für
        Messung A."""
        darf = ROLLEN[rolle]
        self.stuecke = {kennung(s): s for s in lade() if s.zugriff in darf}
        store = store or speicher()
        pruefe_sammlung(store, darf, len(self.stuecke))
        self.suche = baue_suche(store, darf, list(self.stuecke.values()),
                                einbetter_text(standard), ranker(standard), standard)
        self.http_client_kwargs = http_client_kwargs
        self.antwort = None
        self.lesefehler = False  # die letzte Antwort war nicht lesbar

    def finde(self, frage, anzahl=K):
        """Wie in assistent.py: die besten Stücke, so viele wie anzahl."""
        ergebnis = self.suche.run({"einbetter": {"text": frage},
                                   "woerter": {"query": frage},
                                   "ranker": {"query": frage}})
        besten = ergebnis["ranker"]["documents"][:anzahl]
        return [self.stuecke[d.meta["id"]] for d in besten]  # Gesperrtes: KeyError

    def frage_modell(self, frage, quellen):
        if self.antwort is None:  # erst hier: Die Suche allein braucht kein Modell
            self.antwort = baue_antwort(generator(self.http_client_kwargs))
        self.lesefehler = False
        leer = Antwort(belege=[], im_handbuch=False, antwort="")  # im Zweifel: nicht da
        try:
            ergebnis = self.antwort.run({"prompt": {"quellen": quellen, "frage": frage}})
        except PipelineRuntimeError as fehler:  # Haystack verpackt jeden Fehler darin
            if isinstance(fehler.__cause__, LengthFinishReasonError):  # abgeschnitten
                self.lesefehler = True
                return leer
            raise fehler.__cause__ or fehler  # etwa ein APIError: kostet nur diesen Fall
        try:
            return Antwort.model_validate_json(ergebnis["generator"]["replies"][0].text)
        except ValidationError:
            self.lesefehler = True
            return leer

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


def zeige_filter(store=None, frage="Lieferant"):
    """Für das Video: ein Filter beim Aufruf, einmal allein, einmal mit mit_rechten."""
    store = store or speicher()
    einbetter = einbetter_text()
    einbetter.warm_up()
    vektor = einbetter.run(frage)["embedding"]
    darf = ROLLEN["alle"]
    retriever = QdrantEmbeddingRetriever(store, filters=rechte(darf), top_k=10)
    gesperrt = {}
    for name, filter_ in (("nur einkauf.md", NUR_EINKAUF),
                          ("mit_rechten", mit_rechten(darf, NUR_EINKAUF))):
        treffer = retriever.run(query_embedding=vektor, filters=filter_)["documents"]
        print(f"{name}:")
        for d in treffer:
            print(f"  {d.score:.2f}  {d.meta['zugriff']:<12} {d.meta['herkunft']}")
        gesperrt[name] = [d for d in treffer if d.meta["zugriff"] not in darf]
        print(f"  gesperrt: {len(gesperrt[name])}")
    return gesperrt


def vergleiche(frage):
    """Für das Video: die zehn Stücke, so eingestellt wie wir und mit Standardwerten."""
    eingestellt = HaystackAssistent("alle").finde(frage, anzahl=KANDIDATEN)
    standard = HaystackAssistent("alle", standard=True).finde(frage, anzahl=KANDIDATEN)
    print(f"Frage: {frage}")
    print(f"{'':3}{'so eingestellt wie wir':45}mit Standardwerten")
    for platz, (a, b) in enumerate(zip(eingestellt, standard), 1):
        print(f"{platz:<3}{a.herkunft[:43]:45}{b.herkunft[:43]}")


def main():
    p = argparse.ArgumentParser(description="Unsere Pipeline mit Haystack")
    befehle = p.add_subparsers(dest="befehl", required=True)
    befehle.add_parser("indexieren", help="eigene Sammlung in Qdrant anlegen")
    befehle.add_parser("filter-falle", help="ein Filter beim Aufruf, ohne und mit Rechten")
    v = befehle.add_parser("vergleich", help="so eingestellt wie wir gegen Standardwerte")
    v.add_argument("text")
    f = befehle.add_parser("frage")
    f.add_argument("text")
    f.add_argument("--rolle", choices=ROLLEN, default="alle")
    befehle.add_parser("aufraeumen", help="die Sammlung von 9.2 löschen")
    args = p.parse_args()
    if args.befehl == "indexieren":
        print(f"{indexieren(speicher())} Stücke in „{SAMMLUNG}“")
    elif args.befehl == "filter-falle":
        zeige_filter()
    elif args.befehl == "vergleich":
        vergleiche(args.text)
    elif args.befehl == "aufraeumen":
        verbinde().delete_collection(SAMMLUNG)  # nur unsere, nicht „handbuch“
    else:
        mitschnitt = Mitschnitt()
        assistent = HaystackAssistent(args.rolle, http_client_kwargs=haken(mitschnitt))
        text, stuecke = assistent.antworte(args.text)
        print(f"Antwort: {text}")
        for n, s in enumerate(stuecke, 1):
            print(f"  [{n}] {s.quelle} › {s.herkunft}")
        for eintrag in mitschnitt.abholen():
            print(f"  {zeile(eintrag)}")


if __name__ == "__main__":
    main()
