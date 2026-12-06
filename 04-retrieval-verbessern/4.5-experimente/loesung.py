"""Musterlösung 4.5: Gewichte 0,5 bis 1,0 als eigene Läufe, jeder gegen 0,8 verglichen."""
import numpy as np

from experiment import messe, protokolliere
from hybrid import Suche
from indexieren import verbinde
from vergleiche import bootstrap

GEWICHTE = [0.5, 0.6, 0.7, 0.8, 0.9, 1.0]


def main():
    from sentence_transformers import SentenceTransformer

    suche = Suche(verbinde(), SentenceTransformer("BAAI/bge-m3"))
    laeufe = {}
    for g in GEWICHTE:
        plaetze = messe(suche, None, g, 0)
        laeufe[g] = protokolliere(f"gewicht-{g}", {"gewicht": g, "kandidaten": 0}, plaetze)

    basis = np.array(laeufe[0.8]["plaetze"])
    print(f"{'Gewicht':<9}{'Treffer@1':>10}{'MRR':>7}"
          "  gegen 0,8: besser/schlechter  95 % Bereich")
    for g, lauf in laeufe.items():
        neu = np.array(lauf["plaetze"])
        unten, oben = bootstrap(basis, neu)
        print(f"{g:<9}{lauf['treffer1']:>10.2f}{lauf['mrr']:>7.2f}"
              f"  {(neu < basis).sum():>11} / {(neu > basis).sum():<17}"
              f"  {unten:+.2f} bis {oben:+.2f}")


if __name__ == "__main__":
    main()
