"""Dieselben Wege mit den Werkzeugen aus der Praxis, gleich gemessen (freiwillig).

    uv sync --extra frameworks
    uv run python werkzeuge.py
"""
from messen import KOPF, Messung, urteilszeile, zeile
from zerlegen import einheitlich, fest, kopfzeile, tokenizer


def fest_werkzeug(groesse: int):
    """Feste Länge in Tokens; lädt dafür das Modell und nimmt dessen Tokenizer."""
    from langchain_text_splitters import SentenceTransformersTokenTextSplitter

    teiler = SentenceTransformersTokenTextSplitter(
        model_name="BAAI/bge-m3", tokens_per_chunk=groesse, chunk_overlap=0)
    return teiler.split_text


def rekursiv_werkzeug(groesse: int):
    """Absätze, Zeilen, Wörter; die Größe zählt der Tokenizer von bge-m3."""
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    teiler = RecursiveCharacterTextSplitter.from_huggingface_tokenizer(
        tokenizer(), chunk_size=groesse, chunk_overlap=0)
    return teiler.split_text


def struktur_werkzeug(groesse: int):
    """Erst an den Überschriften teilen; sie landen in den Metadaten. Daraus bauen wir die
    Kopfzeile wie in zerlegen.py, lange Paragraphen teilt der rekursive Teiler."""
    from langchain_text_splitters import MarkdownHeaderTextSplitter

    ueberschriften = MarkdownHeaderTextSplitter(
        [("#", "gesetz"), ("##", "abschnitt"), ("###", "paragraph")])
    rest = rekursiv_werkzeug(groesse)

    def zerlege(text: str) -> list[str]:
        stuecke = []
        for teil in ueberschriften.split_text(text):
            meta = teil.metadata  # z. B. {"gesetz": "Arbeitszeitgesetz (ArbZG)", …}
            if "paragraph" not in meta:
                continue  # nur Überschriften, noch kein Paragraph
            zeile = kopfzeile(f"# {meta['gesetz']}", meta.get("abschnitt", ""),
                              meta["paragraph"])
            stuecke += [f"{zeile}\n{s}" for s in rest(teil.page_content)]
        return stuecke

    return zerlege


def semantisch_werkzeug(perzentil: int):
    """LlamaIndex: Schnitt an den größten Abständen benachbarter Sätze, ohne Höchstgröße."""
    from huggingface_hub.constants import HF_HUB_CACHE
    from llama_index.core import Document
    from llama_index.core.node_parser import SemanticSplitterNodeParser
    from llama_index.embeddings.huggingface import HuggingFaceEmbedding

    modell = HuggingFaceEmbedding(model_name="BAAI/bge-m3", cache_folder=HF_HUB_CACHE)
    teiler = SemanticSplitterNodeParser(embed_model=modell, buffer_size=1,
                                        breakpoint_percentile_threshold=perzentil)
    return lambda text: [knoten.text for knoten in
                         teiler.get_nodes_from_documents([Document(text=text)])]


def vergleiche_fest(werkzeug: list[str], eigen: list[str]) -> str:
    """Das Werkzeug macht aus Tokens wieder Text; dabei gehen Zeilenumbrüche verloren."""
    if werkzeug == eigen:
        return "genau dieselben Stücke"
    if len(werkzeug) != len(eigen):
        return f"andere Stücke ({len(werkzeug)} statt {len(eigen)})"
    gleich = sum(einheitlich(a) == einheitlich(b) for a, b in zip(werkzeug, eigen))
    text = f"{gleich} von {len(eigen)} Stücken gleich"
    if not any("\n" in s for s in werkzeug) and any("\n" in s for s in eigen):
        text += ", ohne Zeilenumbrüche"
    return text


WERKZEUGE = {
    "LangChain fest 512": lambda: fest_werkzeug(512),
    "LangChain rekursiv 512": lambda: rekursiv_werkzeug(512),
    "LangChain Struktur 512": lambda: struktur_werkzeug(512),
    "LlamaIndex semantisch p95": lambda: semantisch_werkzeug(95),
}


def main():
    m = Messung()
    teiler = {name: bauen() for name, bauen in WERKZEUGE.items()}
    zeilen = [KOPF] + [zeile(m.miss(name, teiler=t)) for name, t in teiler.items()]
    werkzeug = [s for t in m.texte.values() for s in teiler["LangChain fest 512"](t)]
    eigen = [s for t in m.texte.values() for s in fest(t, 512)]
    zeilen.append(f"LangChain fest 512 gegen fest 512: {vergleiche_fest(werkzeug, eigen)}")
    for name in ("rekursiv 512", "Struktur 512"):
        zeilen.append(urteilszeile("", m.miss(name), m.miss(f"LangChain {name}"), "MRR"))
    print("\n".join(zeilen))


if __name__ == "__main__":
    main()
