"""Sucht in Qdrant: uv run python suchen.py "Frage" [--quelle reisen.md]"""
import sys

from qdrant_client.models import FieldCondition, Filter, MatchValue

from indexieren import SAMMLUNG, verbinde


def suche(client, vektor, k=3, quelle=None):
    """Die k ähnlichsten Stücke, auf Wunsch nur aus einer Datei."""
    filter_ = None
    if quelle:
        bedingung = FieldCondition(key="quelle", match=MatchValue(value=quelle))
        filter_ = Filter(must=[bedingung])
    antwort = client.query_points(SAMMLUNG, query=vektor, limit=k, query_filter=filter_)
    return antwort.points


def main():
    from sentence_transformers import SentenceTransformer

    frage = sys.argv[1]
    quelle = sys.argv[sys.argv.index("--quelle") + 1] if "--quelle" in sys.argv else None

    modell = SentenceTransformer("BAAI/bge-m3")
    vektor = modell.encode(frage, normalize_embeddings=True).tolist()

    for punkt in suche(verbinde(), vektor, quelle=quelle):
        p = punkt.payload
        print(f"{punkt.score:.3f}  {p['quelle']}#{p['titel']}")
        print(f"       {p['text'][:80]}…")


if __name__ == "__main__":
    main()
