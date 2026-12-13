"""Musterlösung 4.6, Aufgabe 1: Gewichte 0,5 bis 1,0 für Qwen3, jedes gegen nur dicht."""
import time

import numpy as np

from experiment import messe, protokolliere
from hybrid import Suche
from indexieren import verbinde
from modelle import lade_embedding, sammlung
from vergleiche import urteil

GEWICHTE = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]


def kopf():
    return (f"{'Gewicht':<9}{'Treffer@1':>10}{'MRR':>7}"
            "  gegen nur dicht: besser / schlechter  Urteil")


def zeile(gewicht, lauf, basis):
    alt, neu = np.array(basis), np.array(lauf["plaetze"])
    text = urteil(alt, neu)[2]
    return (f"{gewicht:<9}{lauf['treffer1']:>10.2f}{lauf['mrr']:>7.2f}"
            f"  {(neu < alt).sum():>20} / {(neu > alt).sum():<11}  {text}")


def main():
    suche = Suche(verbinde(), lade_embedding("qwen3-0.6b"), sammlung("qwen3-0.6b"))
    messe(suche, None, 1.0, 0, anzahl=1)  # aufwärmen, zählt nicht
    laeufe = {}
    for g in GEWICHTE:
        start = time.perf_counter()
        plaetze = messe(suche, None, g, 0)
        ms = (time.perf_counter() - start) * 1000 / len(plaetze)
        einst = {"modell": "qwen3-0.6b", "gewicht": g, "kandidaten": 0, "reranker": None}
        laeufe[g] = protokolliere(f"qwen3-gewicht-{g}", einst, plaetze, ms)

    print(kopf())
    for g, lauf in laeufe.items():
        print(zeile(g, lauf, laeufe[1.0]["plaetze"]))


if __name__ == "__main__":
    main()
