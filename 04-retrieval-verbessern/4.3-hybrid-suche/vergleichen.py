"""Vergleicht dichte Suche, BM25 und zwei Arten der Hybrid-Suche: Treffer@3 und MRR."""
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from hybrid import Suche, gewichtet, rangliste, rrf
from indexieren import verbinde

TESTSET = Path(__file__).with_name("testset.jsonl")  # dasselbe wie seit 3.2
K = 3
ARTEN = ["kennung", "umformuliert", "alltag", "gesamt"]


def platz(liste, stuecke, gold):
    """Platz des ersten Stücks aus einem richtigen Abschnitt."""
    for rang, i in enumerate(liste, 1):
        if f"{stuecke[i].quelle}#{stuecke[i].abschnitte[0]}" in gold:
            return rang


def main():
    from sentence_transformers import SentenceTransformer

    suche = Suche(verbinde(), SentenceTransformer("BAAI/bge-m3"))
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]
    fragen = [f for f in fragen if f["quellen"]]

    werte = defaultdict(lambda: defaultdict(list))
    for f in fragen:
        dicht, woerter = suche.dicht(f["frage"]), suche.woerter(f["frage"])
        varianten = {
            "dicht": rangliste(dicht),
            "BM25": rangliste(woerter),
            "hybrid RRF": rrf(rangliste(dicht), rangliste(woerter)),
            "hybrid gewichtet": gewichtet(dicht, woerter),
        }
        for name, liste in varianten.items():
            rang = platz(liste, suche.stuecke, set(f["quellen"]))
            werte[name][f["art"]].append((rang <= K, 1 / rang))
            werte[name]["gesamt"].append((rang <= K, 1 / rang))

    print(f"{'Treffer@3 / MRR':<18}" + "".join(f"{a:>14}" for a in ARTEN))
    for name, je_art in werte.items():
        zellen = [np.array(je_art[a]).mean(axis=0) for a in ARTEN]
        print(f"{name:<18}" + "".join(f"{t:>9.2f} {m:.2f}" for t, m in zellen))


if __name__ == "__main__":
    main()
