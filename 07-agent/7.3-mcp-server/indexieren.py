"""Neu in 6.2: Abgleich statt Neuaufbau. Nur was sich geändert hat, kommt neu in Qdrant."""
import json
import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from dokument import fingerabdruck, lade

SAMMLUNG = "handbuch"


def verbinde():
    load_dotenv()
    return QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))


def einbettungstext(stueck):
    """Die Herkunftszeile steht über dem Text, wenn es eine gibt."""
    if stueck.herkunft:
        return f"{stueck.herkunft}\n{stueck.text}"
    return stueck.text


def payload(stueck):
    """Die Payload: was Qdrant zu jedem Punkt speichert, wie in 5.3."""
    return {
        "quelle": stueck.quelle,
        "titel": stueck.abschnitte[0],  # wie in 4.1, alte Skripte laufen weiter
        "herkunft": stueck.herkunft,
        "text": stueck.text,
        "abschnitte": stueck.abschnitte,
        "zugriff": stueck.zugriff,  # danach filtert Qdrant, seit 5.2
    }


def kennung(stueck):
    """Die ID eines Stücks: der Fingerabdruck von allem, was Qdrant speichert."""
    return fingerabdruck(json.dumps(payload(stueck), ensure_ascii=False, sort_keys=True))


def vorhandene(client, sammlung):
    """Alle IDs, die schon in Qdrant stehen, ohne Vektoren und Payload."""
    ids, weiter = set(), None
    while True:
        punkte, weiter = client.scroll(sammlung, limit=256, offset=weiter,
                                       with_payload=False, with_vectors=False)
        ids |= {p.id for p in punkte}
        if weiter is None:
            return ids


def vergleiche(client, stuecke, sammlung=SAMMLUNG):
    """Was ist neu, was ist weg? Dafür reichen die IDs, ein Modell braucht es nicht."""
    lokal = {kennung(s): s for s in stuecke}
    vorhanden = set()
    if client.collection_exists(sammlung):
        vorhanden = vorhandene(client, sammlung)
    neu = [lokal[k] for k in sorted(set(lokal) - vorhanden)]
    weg = sorted(vorhanden - set(lokal), key=str)
    return neu, weg


def fuege_hinzu(client, modell, stuecke, sammlung=SAMMLUNG):
    """Einbetten und hochladen; die Sammlung entsteht beim allerersten Mal."""
    texte = [einbettungstext(s) for s in stuecke]
    vektoren = modell.encode(texte, normalize_embeddings=True)
    if not client.collection_exists(sammlung):
        client.create_collection(
            sammlung,
            vectors_config=VectorParams(size=len(vektoren[0]), distance=Distance.COSINE),
        )
    punkte = [PointStruct(id=kennung(s), vector=v.tolist(), payload=payload(s))
              for s, v in zip(stuecke, vektoren)]
    client.upsert(sammlung, points=punkte)


def main():
    client = verbinde()
    stuecke = lade()
    neu, weg = vergleiche(client, stuecke)
    if neu:  # das Modell laden wir nur, wenn es etwas einzubetten gibt
        from sentence_transformers import SentenceTransformer

        fuege_hinzu(client, SentenceTransformer("BAAI/bge-m3"), neu)
    if weg:  # erst hinzufügen, dann löschen: Die Sammlung ist nie leer
        client.delete(SAMMLUNG, points_selector=weg)
    print(f"{len(neu)} neu, {len(weg)} gelöscht, {len(stuecke) - len(neu)} unverändert")
    gesperrt = sum(s.zugriff == "quarantaene" for s in stuecke)
    print(f"{client.count(SAMMLUNG).count} Punkte in der Sammlung „{SAMMLUNG}“, "
          f"davon {gesperrt} in Quarantäne")


if __name__ == "__main__":
    main()
