"""Musterlösung 4.3: Wie stark soll BM25 mitreden, und was bringen die Stoppwörter?"""
import json
from collections import defaultdict

import numpy as np

import bm25
from hybrid import Suche, gewichtet
from indexieren import verbinde
from vergleichen import ARTEN, K, TESTSET, platz


def messe(suche, fragen, gewicht):
    werte = defaultdict(list)
    for f in fragen:
        liste = gewichtet(suche.dicht(f["frage"]), suche.woerter(f["frage"]), gewicht)
        rang = platz(liste, suche.stuecke, set(f["quellen"]))
        werte[f["art"]].append((rang <= K, 1 / rang))
        werte["gesamt"].append((rang <= K, 1 / rang))
    return [np.array(werte[a]).mean(axis=0) for a in ARTEN]


def main():
    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    fragen = [f for f in map(json.loads, filter(str.strip, zeilen)) if f["quellen"]]

    for stopp in (True, False):
        if not stopp:
            bm25.STOPPWOERTER = set()  # die Liste leeren, BM25 neu aufbauen
        suche = Suche(verbinde(), modell)
        print(f"\nStoppwörter {'an' if stopp else 'aus'}")
        print(f"{'Gewicht dicht':<14}" + "".join(f"{a:>14}" for a in ARTEN))
        for gewicht in np.arange(0, 1.01, 0.1):
            zellen = messe(suche, fragen, gewicht)
            print(f"{gewicht:<14.1f}" + "".join(f"{t:>9.2f} {m:.2f}" for t, m in zellen))


if __name__ == "__main__":
    main()
