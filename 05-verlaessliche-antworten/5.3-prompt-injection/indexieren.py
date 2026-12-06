"""Wie in 5.2, neu in 5.3: Stücke aus der Quarantäne bekommen den Zugriff quarantaene."""
import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from dokument import lade

SAMMLUNG = "handbuch"


def verbinde():
    load_dotenv()
    return QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))


def einbettungstext(stueck):
    """Die Herkunftszeile steht über dem Text, wenn es eine gibt."""
    if stueck.herkunft:
        return f"{stueck.herkunft}\n{stueck.text}"
    return stueck.text


def indexiere(client, modell, stuecke, sammlung=SAMMLUNG):
    texte = [einbettungstext(s) for s in stuecke]
    vektoren = modell.encode(texte, normalize_embeddings=True)
    if client.collection_exists(sammlung):
        client.delete_collection(sammlung)
    client.create_collection(
        sammlung,
        vectors_config=VectorParams(size=len(vektoren[0]), distance=Distance.COSINE),
    )
    punkte = [
        PointStruct(
            id=i,
            vector=vektor.tolist(),
            payload={
                "quelle": s.quelle,
                "titel": s.abschnitte[0],  # wie in 4.1, alte Skripte laufen weiter
                "herkunft": s.herkunft,
                "text": s.text,
                "abschnitte": s.abschnitte,
                "zugriff": s.zugriff,  # neu in 5.2: danach filtert Qdrant
            },
        )
        for i, (s, vektor) in enumerate(zip(stuecke, vektoren))
    ]
    client.upsert(sammlung, points=punkte)


def main():
    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")
    client = verbinde()
    stuecke = lade()
    indexiere(client, modell, stuecke)
    gesperrt = sum(s.zugriff == "quarantaene" for s in stuecke)
    print(f"{client.count(SAMMLUNG).count} Punkte in der Sammlung „{SAMMLUNG}“, "
          f"davon {gesperrt} in Quarantäne")


if __name__ == "__main__":
    main()
