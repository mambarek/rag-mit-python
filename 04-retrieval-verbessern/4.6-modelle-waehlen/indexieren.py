"""Bettet die Stücke ein und speichert sie in Qdrant, eine Sammlung je Modell."""
import argparse
import os
import time

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, Memory, PointStruct, VectorParams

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


def indexiere(client, modell, stuecke, sammlung=SAMMLUNG, quantisierung=None):
    texte = [einbettungstext(s) for s in stuecke]
    # encode_document: Texte, nicht Fragen; mit Präfix, wenn das Modell einen will
    vektoren = modell.encode_document(texte, normalize_embeddings=True)
    if client.collection_exists(sammlung):
        client.delete_collection(sammlung)
    # quantisiert: die vollen Vektoren auf die Platte (COLD), die kleinen in den Speicher
    speicher = Memory.COLD if quantisierung else None  # None: Standard von Qdrant
    client.create_collection(
        sammlung,
        vectors_config=VectorParams(size=len(vektoren[0]), distance=Distance.COSINE,
                                    memory=speicher),
        quantization_config=quantisierung,  # None: nur die vollen Vektoren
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
            },
        )
        for i, (s, vektor) in enumerate(zip(stuecke, vektoren))
    ]
    client.upsert(sammlung, points=punkte)


def main():
    from modelle import EMBEDDING, lade_embedding, sammlung

    parser = argparse.ArgumentParser(description="Das Handbuch mit einem Modell einbetten")
    parser.add_argument("--modell", default="bge-m3", choices=EMBEDDING)
    e = parser.parse_args()  # vor dem langsamen Laden, so antwortet --help sofort
    modell = lade_embedding(e.modell)
    client, ziel = verbinde(), sammlung(e.modell)
    modell.encode_document(["aufwärmen"])  # erster Aufruf lädt das Modell, zählt nicht
    start = time.perf_counter()
    indexiere(client, modell, lade(), ziel)
    sekunden = time.perf_counter() - start
    zahlen = client.get_collection(ziel).config.params.vectors.size
    print(f"{client.count(ziel).count} Punkte mit je {zahlen} Zahlen in „{ziel}“, "
          f"{sekunden:.1f} s")


if __name__ == "__main__":
    main()
