"""Die Kandidaten: Embedding-Modelle und Reranker, je unter einem Kurznamen."""

EMBEDDING = {
    "bge-m3": "BAAI/bge-m3",  # unser Modell seit 2.2: 1024 Zahlen
    "qwen3-0.6b": "Qwen/Qwen3-Embedding-0.6B",  # neuer, gleich groß, mit Anweisung
    "qwen3-4b": "Qwen/Qwen3-Embedding-4B",  # groß: 8 GB, 2560 Zahlen
    # zwei kleine, mehrsprachig, je 384 Zahlen
    "minilm": "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "e5-small": "intfloat/multilingual-e5-small",
    "e5-ohne": "intfloat/multilingual-e5-small",  # dasselbe Modell, ohne Präfix
}

# e5 will einen Präfix vor Fragen und Texten; er steht nicht im Modell, darum hier
PRAEFIX = {"e5-small": {"query": "query: ", "document": "passage: "}}

RERANKER = {
    "bge": "BAAI/bge-reranker-v2-m3",  # Cross-Encoder aus 4.4
    "qwen3": "Qwen/Qwen3-Reranker-0.6B",  # Sprachmodell, antwortet mit yes oder no
}


def lade_embedding(name):
    """Das Modell mit seinem Präfix; ohne Eintrag gilt, was es selbst mitbringt."""
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBEDDING[name], prompts=PRAEFIX.get(name))


def sammlung(modell):
    """Eine Sammlung je Modell; bge-m3 bleibt in „handbuch“ wie seit 4.1."""
    return "handbuch" if modell == "bge-m3" else f"handbuch-{modell}"
