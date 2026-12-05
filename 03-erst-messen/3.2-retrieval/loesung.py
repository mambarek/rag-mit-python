"""Musterlösung 3.2: Treffer@1, Treffer@3 und Treffer@5 nebeneinander, je Art."""
import json
from collections import defaultdict

import numpy as np

from messen import TESTSET, rangliste, treffer
from laden import lade

GRENZEN = (1, 3, 5)


def main():
    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")

    def embed(texte):
        return modell.encode(texte, normalize_embeddings=True)

    stuecke = lade()
    vektoren = embed([f"{s.titel}: {s.text}" for s in stuecke])
    fragen = [json.loads(z) for z in TESTSET.read_text(encoding="utf-8").splitlines() if z.strip()]

    je_art = defaultdict(list)
    for f in fragen:
        if not f["quellen"]:
            continue
        liste = rangliste(f["frage"], stuecke, vektoren, embed)
        werte = [treffer(liste, set(f["quellen"]), k) for k in GRENZEN]
        je_art[f["art"]].append(werte)
        je_art["gesamt"].append(werte)

    print(f"{'Art':<13}" + "".join(f"{'Treffer@' + str(k):>11}" for k in GRENZEN))
    for art in ["direkt", "umformuliert", "kennung", "mehrere", "alltag", "gesamt"]:
        mittel = np.array(je_art[art]).mean(axis=0)
        print(f"{art:<13}" + "".join(f"{m:>11.2f}" for m in mittel))


if __name__ == "__main__":
    main()
