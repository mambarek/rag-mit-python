"""Musterlösung 4.1: Wie gut wäre die Suche, wenn wir die richtige Datei schon kennen?"""
import json
from collections import defaultdict

from qdrant_client.models import FieldCondition, Filter, MatchValue

from indexieren import SAMMLUNG, verbinde
from messen import TESTSET, mrr, treffer


def rangliste(client, vektor, quelle=None):
    """Wie in messen.py, aber auf Wunsch nur Stücke aus einer Datei."""
    filter_ = None
    if quelle:
        bedingung = FieldCondition(key="quelle", match=MatchValue(value=quelle))
        filter_ = Filter(must=[bedingung])
    anzahl = client.count(SAMMLUNG).count
    punkte = client.query_points(SAMMLUNG, query=vektor, limit=anzahl, query_filter=filter_)
    liste = []
    for punkt in punkte.points:
        kennung = f"{punkt.payload['quelle']}#{punkt.payload['titel']}"
        if kennung not in liste:
            liste.append(kennung)
    return liste


def main():
    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")
    client = verbinde()
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]
    fragen = [f for f in fragen if f["quellen"]]

    werte = defaultdict(list)
    for f in fragen:
        vektor = modell.encode(f["frage"], normalize_embeddings=True).tolist()
        gold = set(f["quellen"])
        datei = f["quellen"][0].split("#")[0]  # die Datei der ersten richtigen Quelle
        for name, quelle in [("ohne", None), ("mit", datei)]:
            liste = rangliste(client, vektor, quelle)
            werte[f["art"], name].append((treffer(liste, gold), mrr(liste, gold)))
            werte["gesamt", name].append((treffer(liste, gold), mrr(liste, gold)))

    print(f"{'Art':<13} {'Treffer@3 ohne':>15} {'mit':>6} {'MRR ohne':>10} {'mit':>6}")
    for art in ["direkt", "umformuliert", "kennung", "mehrere", "alltag", "gesamt"]:
        ohne, mit = werte[art, "ohne"], werte[art, "mit"]
        t0, m0 = (sum(w[i] for w in ohne) / len(ohne) for i in (0, 1))
        t1, m1 = (sum(w[i] for w in mit) / len(mit) for i in (0, 1))
        print(f"{art:<13} {t0:>15.2f} {t1:>6.2f} {m0:>10.2f} {m1:>6.2f}")


if __name__ == "__main__":
    main()
