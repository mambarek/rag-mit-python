"""Musterlösung 4.4: Wie viele Kandidaten soll der Reranker neu ordnen?"""
import json
import time
from collections import defaultdict

import numpy as np

from hybrid import Suche, gewichtet
from indexieren import verbinde
from rerank import MODELL, neu_ordnen
from vergleichen import TESTSET, platz

ANZAHLEN = [3, 5, 10, 20, 47]  # 47 = alle Stücke


def main():
    from sentence_transformers import CrossEncoder, SentenceTransformer

    suche = Suche(verbinde(), SentenceTransformer("BAAI/bge-m3"))
    reranker = CrossEncoder(MODELL)
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]
    fragen = [f for f in fragen if f["quellen"]]

    werte, zeiten = defaultdict(list), defaultdict(list)
    for f in fragen:
        frage, gold = f["frage"], set(f["quellen"])
        hybrid = gewichtet(suche.dicht(frage), suche.woerter(frage))
        vorher = platz(hybrid, suche.stuecke, gold)
        for n in ANZAHLEN:
            start = time.perf_counter()
            neu = neu_ordnen(reranker, frage, hybrid, suche.stuecke, anzahl=n)
            zeiten[n].append(time.perf_counter() - start)
            rang = platz(neu, suche.stuecke, gold)
            # dabei: Stand der richtige Abschnitt überhaupt unter den n Kandidaten?
            werte[n].append((vorher <= n, rang == 1, 1 / rang))

    alltag = np.array([f["art"] == "alltag" for f in fragen])
    print(f"{'Kandidaten':>10}{'dabei':>8}{'Treffer@1':>11}{'MRR':>7}{'alltag T@1':>12}{'ms':>7}")
    for n in ANZAHLEN:
        w = np.array(werte[n])  # Spalten: dabei, Treffer@1, 1/Platz
        dabei, t1, mrr = w.mean(axis=0)
        ms = np.mean(zeiten[n]) * 1000
        print(f"{n:>10}{dabei:>8.2f}{t1:>11.2f}{mrr:>7.2f}{w[alltag, 1].mean():>12.2f}{ms:>7.0f}")


if __name__ == "__main__":
    main()
