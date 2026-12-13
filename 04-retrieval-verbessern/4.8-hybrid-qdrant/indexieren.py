"""Eine Sammlung für die Hybrid-Suche: Qdrant speichert die Vektoren und rechnet BM25.

Aufruf: python indexieren.py   (legt handbuch_hybrid neu an; handbuch aus 4.1 bleibt)
"""
import os

from dotenv import load_dotenv
from qdrant_client import QdrantClient, models

from daten import einbettungstext, lade_daten

SAMMLUNG = "handbuch_hybrid"
MITTLERE_LAENGE = 22.2  # Wörter je Stück im Mittel, gezählt mit unserem BM25 aus 4.3
# dieselben Optionen beim Speichern und bei jeder Frage
OPTIONEN = {"language": "german", "avg_len": MITTLERE_LAENGE}


def verbinde():
    load_dotenv()
    return QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))


def bm25_dokument(text, optionen=OPTIONEN):
    """Text statt Zahlen: den Sparse-Vektor für BM25 rechnet der Server."""
    return models.Document(text=text, model="Qdrant/bm25", options=optionen)


def lege_an(client, daten, sammlung=SAMMLUNG):
    if client.collection_exists(sammlung):
        client.delete_collection(sammlung)
    groesse = daten.vektoren.shape[1]  # 1024 bei bge-m3
    client.create_collection(
        sammlung,
        vectors_config={"dicht": models.VectorParams(size=groesse,
                                                     distance=models.Distance.COSINE)},
        sparse_vectors_config={  # IDF: der Server zählt, in wie vielen Stücken ein Wort ist
            "bm25": models.SparseVectorParams(modifier=models.Modifier.IDF),
            "bm25_std": models.SparseVectorParams(modifier=models.Modifier.IDF),
        },
    )
    punkte = []
    for i, (stueck, vektor) in enumerate(zip(daten.stuecke, daten.vektoren)):
        text = einbettungstext(stueck)
        vektoren = {"dicht": vektor.tolist(),
                    "bm25": bm25_dokument(text),            # deutsch eingestellt
                    "bm25_std": bm25_dokument(text, None)}  # Standardwerte, zum Vergleich
        payload = {"text": text, "quelle": stueck.quelle, "herkunft": stueck.herkunft}
        punkte.append(models.PointStruct(id=i, vector=vektoren, payload=payload))
    client.upsert(sammlung, points=punkte, wait=True)
    # zweiter Weg zu BM25: ein Volltext-Index auf dem Text
    client.create_payload_index(sammlung, "text", field_schema=models.TextIndexParams(
        type="text", tokenizer="word", lowercase=True,
        stemmer=models.SnowballParams(type="snowball", language="german"),
        stopwords=models.StopwordsSet(languages=["german"]),
        scoring=models.TextScoringParams(type="bm25"),
    ), wait=True)


def main():
    daten = lade_daten()
    client = verbinde()
    lege_an(client, daten)
    info = client.get_collection(SAMMLUNG)
    vektoren = [*info.config.params.vectors, *info.config.params.sparse_vectors]
    print(f"{SAMMLUNG}: {info.points_count} Stücke")
    print("Vektoren:", ", ".join(vektoren))
    print("Volltext-Index auf:", ", ".join(info.payload_schema))


if __name__ == "__main__":
    main()
