"""Vergleicht die Suche mit und ohne Reranker: Treffer@1, MRR und Zeit je Frage."""
import json
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

from hybrid import Suche, gewichtet, rangliste
from indexieren import verbinde
from rerank import MODELL, neu_ordnen

TESTSET = Path(__file__).with_name("testset.jsonl")  # dasselbe wie seit 3.2
ARTEN = ["kennung", "umformuliert", "alltag", "gesamt"]


def platz(liste, stuecke, gold):
    """Platz des ersten Stücks aus einem richtigen Abschnitt."""
    for rang, i in enumerate(liste, 1):
        if f"{stuecke[i].quelle}#{stuecke[i].abschnitte[0]}" in gold:
            return rang


def main():
    from sentence_transformers import CrossEncoder, SentenceTransformer

    suche = Suche(verbinde(), SentenceTransformer("BAAI/bge-m3"))
    reranker = CrossEncoder(MODELL)
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]
    fragen = [f for f in fragen if f["quellen"]]

    werte, zeiten = defaultdict(lambda: defaultdict(list)), defaultdict(list)
    for f in fragen:
        frage, stuecke = f["frage"], suche.stuecke
        dicht = suche.dicht(frage)
        hybrid = gewichtet(dicht, suche.woerter(frage))
        varianten = {"dicht": rangliste(dicht), "hybrid": hybrid}
        for name in ["dicht", "hybrid"]:
            start = time.perf_counter()
            neu = neu_ordnen(reranker, frage, varianten[name], stuecke)
            zeiten[f"{name} + Reranker"].append(time.perf_counter() - start)
            varianten[f"{name} + Reranker"] = neu
        for name, liste in varianten.items():
            rang = platz(liste, stuecke, set(f["quellen"]))
            for art in (f["art"], "gesamt"):
                werte[name][art].append((rang == 1, 1 / rang))

    kopf = "".join(f"{a:>14}" for a in ARTEN)
    print(f"{'Treffer@1 / MRR':<18}{kopf}   ms je Frage")
    for name in ["dicht", "hybrid", "dicht + Reranker", "hybrid + Reranker"]:
        zellen = [np.array(werte[name][a]).mean(axis=0) for a in ARTEN]
        ms = f"{np.mean(zeiten[name]) * 1000:8.0f}" if zeiten[name] else ""
        print(f"{name:<18}" + "".join(f"{t:>9.2f} {m:.2f}" for t, m in zellen) + ms)


if __name__ == "__main__":
    main()
