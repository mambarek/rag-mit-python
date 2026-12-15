"""Lektion 4.12, freiwillig: Bausteine aus der Praxis für die Zeit nach der Suche.

- LongContextReorder (LangChain und LlamaIndex): die Ränder-Sortierung, wie raender().
- EmbeddingsFilter mit ContextualCompressionRetriever über QdrantVectorStore (LangChain):
  ganze Stücke behalten oder verwerfen.
- LLMChainExtractor (LangChain): ein Aufruf je Stück, das Modell schreibt den Auszug.
- SentenceEmbeddingOptimizer (LlamaIndex): Sätze nach Ähnlichkeit, mit Nachbarn.

Jeder Baustein hat eine Falle; die Ausgabe nennt sie. Die LangChain-Bausteine hängen am
Paket langchain-community, das nicht mehr gepflegt wird: Beim Import kommt eine Warnung.

Aufruf (mit den Zusatzpaketen; LLM_* wie in 3.3, dazu Qdrant):
  uv run --extra frameworks python werkzeuge.py reorder     # Sekunden, ohne Modell
  uv run --extra frameworks python werkzeuge.py filter      # 64 Fragen, ohne Sprachmodell
  uv run --extra frameworks python werkzeuge.py extractor   # eine Frage, rund 30 s
  uv run --extra frameworks python werkzeuge.py optimizer   # ein Stück, ohne Sprachmodell
"""
import sys
import textwrap
import time
import warnings

from langchain_core.embeddings import Embeddings

import nach_suche as N  # liegt daneben; hängt die Ordner aus 4.10 und 4.9 an sys.path
from messen import MODELL  # aus 4.9: bge-m3
from zerlegen import saetze  # aus 4.9

E, K = N.E, N.K
SCHWELLE = 0.5


def komma(x: float, stellen=1) -> str:
    return f"{x:.{stellen}f}".replace(".", ",")


# ---------- Hilfen ----------
class BgeM3(Embeddings):
    """bge-m3 als Embeddings für LangChain, wie in 4.11. einbetten merkt sich schon
    berechnete Vektoren (Messung aus 4.10)."""

    def __init__(self, einbetten):
        self.einbetten = einbetten

    def embed_documents(self, texte):
        return self.einbetten(texte).tolist()

    def embed_query(self, text):
        return self.embed_documents([text])[0]


def chat():
    """Das Sprachmodell aus LLM_* für LangChain, mit LLM_EXTRA_BODY: So denkt qwen3:8b
    nicht nach, sonst landet das Nachdenken im Auszug."""
    from langchain_openai import ChatOpenAI

    client, modell, extra = K.sprachmodell()
    return ChatOpenAI(model=modell, base_url=str(client.base_url), api_key=client.api_key,
                      temperature=0, max_tokens=1000, extra_body=extra, timeout=300)


def mit_warnung(importieren) -> tuple[object, str]:
    """Führt den Import aus und gibt die erste Warnung dabei als Text zurück. Python zeigt
    diese DeprecationWarning sonst nicht an, weil sie in einem Paket entsteht."""
    with warnings.catch_warnings(record=True) as gesehen:
        warnings.simplefilter("always")
        ergebnis = importieren()
    texte = [str(w.message) for w in gesehen if "langchain-community" in str(w.message)]
    return ergebnis, (texte[0].split(". ")[0] + ".") if texte else ""


# ---------- reorder ----------
def reihenfolge_langchain(n: int) -> list[int]:
    """LangChain vertraut der Eingabe: Die Liste muss schon nach Rang sortiert sein."""
    from langchain_community.document_transformers import LongContextReorder
    from langchain_core.documents import Document

    docs = [Document(page_content=str(rang)) for rang in range(1, n + 1)]
    return [int(d.page_content) for d in LongContextReorder().transform_documents(docs)]


def reihenfolge_llamaindex(n: int) -> list[int]:
    """LlamaIndex sortiert selbst nach dem Score; die Eingabe darf durcheinander sein."""
    from llama_index.core.postprocessor import LongContextReorder
    from llama_index.core.schema import NodeWithScore, TextNode

    knoten = [NodeWithScore(node=TextNode(text=str(rang)), score=1 - rang / 100)
              for rang in reversed(range(1, n + 1))]  # absichtlich falsch herum
    return [int(k.node.text) for k in LongContextReorder().postprocess_nodes(knoten)]


def befehl_reorder() -> list[str]:
    def importieren():
        import langchain_community.document_transformers  # noqa: F401

    _, warnung = mit_warnung(importieren)
    zeilen = [f"{'Stücke':>6}  {'LangChain (Rang)':<24}{'LlamaIndex':>11}{'raender':>9}"]
    for n in (4, 5, 6, 7, 10):
        lc, li = reihenfolge_langchain(n), reihenfolge_llamaindex(n)
        hand = N.raender(list(range(1, n + 1)))
        zeilen.append(f"{n:>6}  {' '.join(map(str, lc)):<24}"
                      f"{'gleich' if li == lc else 'anders':>11}"
                      f"{'gleich' if hand == lc else 'anders':>9}")
    if warnung:
        zeilen.append(textwrap.shorten(f"Warnung: {warnung}", 86, placeholder=" …"))
    return zeilen


# ---------- filter ----------
def ganze_ab(lauf, nr: int, schwelle: float) -> list[str]:
    """Von Hand: die ganzen Stücke von „bestes zuerst“, deren Vektor der Frage mindestens
    so ähnlich ist wie schwelle. Ganze Stücke, nicht Sätze."""
    stuecke = lauf.stuecke("bestes zuerst", nr)
    vektoren = lauf.messung.einbetten(stuecke)
    frage = lauf.fragevektoren[nr - 1]
    return [t for t, v in zip(stuecke, vektoren) if float(v @ frage) >= schwelle]


def filter_zeilen(werte: dict[str, tuple[int, float]], unveraendert: int,
                  n: int) -> list[str]:
    """werte: Zeilenname → (Beleg im Kontext, Tokens Ø). unveraendert: Fragen, bei denen der
    Filter mit Defaults alle Stücke behielt."""
    kopf = f"{f'Kontext ({n} Fragen)':<38}{'Beleg im Kontext':>18}{'bge-Tokens Ø':>15}"
    zeilen = [kopf]
    zeilen += [f"{name:<38}{beleg:>18}{N.zahl(tokens):>15}"
               for name, (beleg, tokens) in werte.items()]
    zeilen.append(f"Defaults: nichts verworfen bei {unveraendert} von {n} Fragen "
                  "(k = 20, keine Schwelle)")
    return zeilen


def befehl_filter(lauf, schwelle=SCHWELLE) -> list[str]:
    """EmbeddingsFilter über QdrantVectorStore, mit den Defaults und mit Schwelle, neben
    den Zeilen von Hand. Der Retriever liefert je Frage so viele Stücke wie von Hand."""
    from langchain_classic.retrievers import ContextualCompressionRetriever
    from langchain_classic.retrievers.document_compressors import EmbeddingsFilter
    from langchain_qdrant import QdrantVectorStore

    emb = BgeM3(lauf.messung.einbetten)
    speicher = QdrantVectorStore.from_texts(  # im Speicher dieses Prozesses, nur für hier
        [e.text for e in lauf.gross.einheiten], emb, location=":memory:",
        collection_name="werkzeuge")
    wege = {"Defaults": EmbeddingsFilter(embeddings=emb),
            "Schwelle": EmbeddingsFilter(embeddings=emb, similarity_threshold=schwelle)}
    s = komma(schwelle, 2)
    stuecke = {"von Hand: ganze Stücke, Budget 2.100": [], "EmbeddingsFilter, Defaults": [],
               f"EmbeddingsFilter, Schwelle {s}": [], f"von Hand: ganze Stücke ≥ {s}": [],
               f"von Hand: Sätze ≥ {s}": []}
    namen, unveraendert = list(stuecke), 0
    for nr, f in enumerate(lauf.fragen, 1):
        hand = lauf.stuecke("bestes zuerst", nr)
        ergebnis = {}
        for weg, filt in wege.items():
            retriever = ContextualCompressionRetriever(
                base_compressor=filt,
                base_retriever=speicher.as_retriever(search_kwargs={"k": len(hand)}))
            ergebnis[weg] = [d.page_content for d in retriever.invoke(f["frage"])]
        unveraendert += len(ergebnis["Defaults"]) == len(hand)
        saetze_ab = lauf.stuecke(f"Sätze ≥ {komma(schwelle, 2)}", nr)
        for name, st in zip(namen, (hand, ergebnis["Defaults"], ergebnis["Schwelle"],
                                    ganze_ab(lauf, nr, schwelle), saetze_ab)):
            stuecke[name].append((N.gold_nr(st, f["beleg"]) is not None,
                                  sum(E.tokens_text(t) for t in st)))
    werte = {name: (sum(b for b, _ in xs), sum(t for _, t in xs) / len(xs))
             for name, xs in stuecke.items()}
    return filter_zeilen(werte, unveraendert, len(lauf.fragen))


# ---------- extractor ----------
def extractor_zeilen(frage: str, zeile: int, auszuege: list[str], stuecke: int,
                     sekunden: float, beleg: bool) -> list[str]:
    zeilen = [textwrap.shorten(f"Zeile {zeile}: {frage}", 86, placeholder=" …"),
              (f"{stuecke} Stücke, {stuecke} Aufrufe (einer je Stück), "
               f"{komma(sekunden)} s; unsere Auswahl: ein Aufruf"),
              (f"behalten {len(auszuege)}, als NO_OUTPUT verworfen "
               f"{stuecke - len(auszuege)}; Beleg im Auszug: {'ja' if beleg else 'nein'}")]
    zeilen += [textwrap.shorten(f"„{' '.join(a.split())}“", 86, placeholder=" …")
               for a in auszuege[:4]]
    zeilen.append("Englischer Prompt; „nichts gefunden“ nur bei genau NO_OUTPUT.")
    return zeilen


def befehl_extractor(lauf, zeile=N.ZEILE_BEISPIEL, llm=None) -> list[str]:
    """LLMChainExtractor auf die Stücke von „bestes zuerst“ einer Frage. llm: sonst das
    Sprachmodell aus LLM_* (chat())."""
    from langchain_classic.retrievers.document_compressors import LLMChainExtractor
    from langchain_core.documents import Document

    f = lauf.fragen[zeile - 1]
    stuecke = lauf.stuecke("bestes zuerst", zeile)
    extraktor = LLMChainExtractor.from_llm(llm or chat())
    start = time.perf_counter()
    auszuege = [d.page_content for d in extraktor.compress_documents(
        [Document(page_content=t) for t in stuecke], f["frage"])]
    sekunden = time.perf_counter() - start
    beleg = N.gold_nr(auszuege, f["beleg"]) is not None
    return extractor_zeilen(f["frage"], zeile, auszuege, len(stuecke), sekunden, beleg)


# ---------- optimizer ----------
def punkt_saetze(text: str) -> list[str]:
    """Der Satztrenner, den SentenceEmbeddingOptimizer ohne tokenizer_fn nimmt: Punkt aus
    NLTK, ohne Sprachmodell."""
    from llama_index.core.utils import globals_helper

    return globals_helper.punkt_tokenizer.tokenize(text)


def beispielsatz(texte: dict) -> str:
    """Der erste Satz im Bestand mit „Abs.“ und einer Zahl, nicht zu lang."""
    return next(s for t in texte.values() for s in saetze(t)
                if " Abs. " in s and 60 <= len(s) <= 200)


def optimizer_zeilen(satz: str, teile: list[str], saetze_49: int,
                     laengen: dict) -> list[str]:
    zeilen = [textwrap.shorten(f"Beispiel: „{satz}“", 86, placeholder=" …"),
              (f"Satztrenner von SentenceEmbeddingOptimizer: {len(teile)} Teile, "
               f"saetze aus 4.9: {saetze_49}")]
    zeilen += [textwrap.shorten(f"  {i}: „{t}“", 86, placeholder=" …")
               for i, t in enumerate(teile[:3], 1)]
    zeilen += [f"{name:<38}{n:>8} Zeichen" for name, n in laengen.items()]
    return zeilen


def befehl_optimizer(zeile=N.ZEILE_BEISPIEL, schwelle=SCHWELLE, modell=None) -> list[str]:
    """Der Satztrenner an einem Gesetzessatz, dann der Optimizer am Beleg-Stück einer Frage:
    ohne Grenze und mit threshold_cutoff. modell: sonst bge-m3 über LlamaIndex."""
    from llama_index.core.postprocessor import SentenceEmbeddingOptimizer
    from llama_index.core.schema import NodeWithScore, QueryBundle, TextNode

    if modell is None:
        from huggingface_hub.constants import HF_HUB_CACHE
        from llama_index.embeddings.huggingface import HuggingFaceEmbedding

        modell = HuggingFaceEmbedding(model_name=MODELL, cache_folder=HF_HUB_CACHE)
    texte, fragen = E.lies_gesetze(), N.testset()
    satz = beispielsatz(texte)
    f = fragen[zeile - 1]
    alle = [N.stueck(t) for ts in E.struktur(texte).teile.values() for t in ts]
    gold = alle[N.gold_nr(alle, f["beleg"]) - 1]
    laengen = {f"Beleg-Stück zu Zeile {zeile}": N.zahl(len(gold))}
    for name, grenze in (("  ohne Grenze (Defaults)", None),
                         (f"  threshold_cutoff {komma(schwelle, 2)}", schwelle)):
        optimierer = SentenceEmbeddingOptimizer(embed_model=modell, threshold_cutoff=grenze)
        knoten = [NodeWithScore(node=TextNode(text=gold), score=1.0)]
        try:
            ergebnis = optimierer.postprocess_nodes(knoten, QueryBundle(f["frage"]))
            laengen[name] = N.zahl(len(ergebnis[0].node.text))
        except ValueError:  # kein Satz über der Schwelle
            laengen[name] = "0"
    return optimizer_zeilen(satz, punkt_saetze(satz), len(saetze(satz)), laengen)


def main():
    a = sys.argv[1:]
    if a == ["reorder"]:
        print("\n".join(befehl_reorder()))
    elif a == ["filter"]:
        print("\n".join(befehl_filter(N.Lauf())))
    elif a == ["extractor"]:
        print("\n".join(befehl_extractor(N.Lauf())))
    elif a == ["optimizer"]:
        print("\n".join(befehl_optimizer()))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
