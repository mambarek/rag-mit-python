"""Hybrid-Suche: dichte Suche aus Qdrant und BM25 zusammenführen."""
import numpy as np

from bm25 import BM25
from dokument import lade
from indexieren import SAMMLUNG, einbettungstext


class Suche:
    def __init__(self, client, modell, sammlung=SAMMLUNG):
        self.client, self.modell, self.sammlung = client, modell, sammlung
        self.stuecke = lade()  # gleiche Reihenfolge wie in Qdrant: id = Platz in der Liste
        self.bm25 = BM25([einbettungstext(s) for s in self.stuecke])

    def dicht(self, frage):
        """Cosine-Ähnlichkeit aus Qdrant, ein Wert je Stück."""
        # encode_query: mit der Anweisung für Fragen, wenn das Modell eine mitbringt
        vektor = self.modell.encode_query(frage, normalize_embeddings=True).tolist()
        anzahl = len(self.stuecke)
        punkte = self.client.query_points(self.sammlung, query=vektor, limit=anzahl).points
        werte = np.zeros(len(self.stuecke))
        for p in punkte:
            werte[p.id] = p.score
        return werte

    def woerter(self, frage):
        return self.bm25.scores(frage)


def rangliste(werte):
    """Stücknummern, bester zuerst."""
    return list(np.argsort(-werte))


def rrf(*ranglisten, k=60):
    """Reciprocal Rank Fusion: nur die Plätze zählen, nicht die Scores."""
    summe = np.zeros(len(ranglisten[0]))
    for liste in ranglisten:
        for platz, i in enumerate(liste, 1):
            summe[i] += 1 / (k + platz)
    return rangliste(summe)


def skaliere(werte):
    """Auf 0 bis 1 bringen, damit beide Scores vergleichbar sind."""
    spanne = werte.max() - werte.min()
    return (werte - werte.min()) / spanne if spanne else np.zeros_like(werte)


def gewichtet(dicht, woerter, gewicht=0.8):
    """80 Prozent Bedeutung, 20 Prozent Stichwort."""
    return rangliste(gewicht * skaliere(dicht) + (1 - gewicht) * skaliere(woerter))
