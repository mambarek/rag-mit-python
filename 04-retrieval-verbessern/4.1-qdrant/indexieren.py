"""Bettet alle Abschnitte des Handbuchs ein und speichert sie in Qdrant."""
import os
import time

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from laden import lade

SAMMLUNG = "handbuch"


def verbinde():
    load_dotenv()
    return QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))


def main():
    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")
    stuecke = lade()

    start = time.time()
    texte = [f"{s.titel}: {s.text}" for s in stuecke]
    vektoren = modell.encode(texte, normalize_embeddings=True)
    print(f"{len(stuecke)} Stücke eingebettet in {time.time() - start:.1f} s")

    client = verbinde()
    if client.collection_exists(SAMMLUNG):
        client.delete_collection(SAMMLUNG)
    client.create_collection(
        SAMMLUNG,
        vectors_config=VectorParams(size=len(vektoren[0]), distance=Distance.COSINE),
    )

    punkte = [
        PointStruct(
            id=i,
            vector=vektor.tolist(),
            payload={"quelle": s.quelle, "titel": s.titel, "text": s.text},
        )
        for i, (s, vektor) in enumerate(zip(stuecke, vektoren))
    ]
    client.upsert(SAMMLUNG, points=punkte)
    print(f"{client.count(SAMMLUNG).count} Punkte in der Sammlung „{SAMMLUNG}“")


if __name__ == "__main__":
    main()
