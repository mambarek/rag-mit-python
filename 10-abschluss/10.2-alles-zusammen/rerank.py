"""Reranking: die ersten Kandidaten mit einem Cross-Encoder neu ordnen.
Neu in 6.7: die Werte des Rerankers für den Trace (neu_ordnen_mit_werten)."""
import sys

import numpy as np

from indexieren import einbettungstext

MODELL = "BAAI/bge-reranker-v2-m3"  # Cross-Encoder: liest Frage und Text zusammen
KANDIDATEN = 10


def bewerte(reranker, frage, kandidaten, stuecke):
    """Eine Zahl je Paar aus Frage und Text: Wie gut beantwortet der Text die Frage?"""
    paare = [(frage, einbettungstext(stuecke[i])) for i in kandidaten]
    return reranker.predict(paare)


def neu_ordnen_mit_werten(reranker, frage, liste, stuecke, anzahl=KANDIDATEN):
    """Neu in 6.7: wie neu_ordnen, dazu der Wert jedes Kandidaten (Index -> Wert)."""
    kandidaten = liste[:anzahl]
    scores = bewerte(reranker, frage, kandidaten, stuecke)
    neu = [kandidaten[j] for j in np.argsort(-scores)]
    werte = {i: float(w) for i, w in zip(kandidaten, scores)}
    return neu + liste[anzahl:], werte


def neu_ordnen(reranker, frage, liste, stuecke, anzahl=KANDIDATEN):
    """Die ersten Kandidaten nach dem Reranker sortieren, der Rest bleibt dahinter."""
    return neu_ordnen_mit_werten(reranker, frage, liste, stuecke, anzahl)[0]


def main():
    from sentence_transformers import CrossEncoder, SentenceTransformer

    from hybrid import Suche, gewichtet
    from indexieren import verbinde

    frage = sys.argv[1] if len(sys.argv) > 1 else "Ich ziehe um, krieg ich frei?"
    suche = Suche(verbinde(), SentenceTransformer("BAAI/bge-m3"))
    reranker = CrossEncoder(MODELL)
    vorher = gewichtet(suche.dicht(frage), suche.woerter(frage))
    nachher = neu_ordnen(reranker, frage, vorher, suche.stuecke)
    print(f"Frage: {frage}")
    print(f"{'':3}{'hybrid':55}mit Reranker")
    for platz, (a, b) in enumerate(zip(vorher[:3], nachher[:3]), 1):
        print(f"{platz:<3}{suche.stuecke[a].herkunft:55}{suche.stuecke[b].herkunft}")


if __name__ == "__main__":
    main()
