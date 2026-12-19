"""Hybrid-Suche wie in 5.2: Beide Suchwege sehen nur erlaubte Stücke.
Neu im Exkurs von 5.3: eigene Stücke und Sammlung, für vergiftet.py."""
import numpy as np
from qdrant_client.models import FieldCondition, Filter, MatchAny

from bm25 import BM25
from dokument import lade
from indexieren import SAMMLUNG, einbettungstext


def nur(darf):
    """Qdrant-Filter: nur Punkte, deren Feld zugriff in der Liste darf steht."""
    return Filter(must=[FieldCondition(key="zugriff", match=MatchAny(any=darf))])


class Suche:
    def __init__(self, client, modell, darf=None, stuecke=None, sammlung=SAMMLUNG):
        """darf: erlaubte Werte für zugriff, zum Beispiel ["alle"].
        None heißt ohne Filter, wie in 5.1. stuecke: so, wie sie in sammlung stehen."""
        self.client, self.modell, self.darf = client, modell, darf
        self.sammlung = sammlung
        # gleiche Reihenfolge wie in Qdrant: id = Platz in dieser Liste
        alle = lade() if stuecke is None else stuecke
        self.ids = [i for i, s in enumerate(alle) if darf is None or s.zugriff in darf]
        self.stuecke = [alle[i] for i in self.ids]  # nur erlaubte Stücke, auch für BM25
        self.bm25 = BM25([einbettungstext(s) for s in self.stuecke])

    def dicht(self, frage):
        """Cosine-Ähnlichkeit aus Qdrant, ein Wert je erlaubtem Stück."""
        vektor = self.modell.encode(frage, normalize_embeddings=True).tolist()
        filter_ = None if self.darf is None else nur(self.darf)
        punkte = self.client.query_points(self.sammlung, query=vektor, query_filter=filter_,
                                          limit=len(self.stuecke)).points
        if not punkte:
            raise RuntimeError("Qdrant liefert nichts: indexieren.py aus 5.3 ausführen")
        platz = {id_: n for n, id_ in enumerate(self.ids)}
        werte = np.zeros(len(self.stuecke))
        for p in punkte:
            werte[platz[p.id]] = p.score  # ein verbotener Treffer wäre hier ein KeyError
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
