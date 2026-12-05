"""Misst die Suche aus 2.4 mit dem Testset: Trefferquote, MRR und nDCG, insgesamt und je Art."""
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from laden import lade

TESTSET = Path(__file__).with_name("testset.jsonl")  # 3.1 plus Alltagsfragen
K = 3  # so viele Abschnitte bekommt das Modell in 2.4


def rangliste(frage, stuecke, vektoren, embed):
    """Kennungen der Abschnitte, bester zuerst; jeder Abschnitt zählt nur einmal."""
    werte = vektoren @ embed([frage])[0]
    liste = []
    for i in np.argsort(werte)[::-1]:
        if stuecke[i].kennung not in liste:
            liste.append(stuecke[i].kennung)
    return liste


def treffer(liste, gold, k=K):
    """1, wenn mindestens eine richtige Quelle unter den ersten k steht."""
    return float(any(q in gold for q in liste[:k]))


def mrr(liste, gold):
    """Kehrwert des Rangs der ersten richtigen Quelle: Platz 1 gibt 1, Platz 2 gibt 0,5."""
    for rang, q in enumerate(liste, 1):
        if q in gold:
            return 1 / rang
    return 0.0


def ndcg(liste, gold, k=K):
    """Wie gut stehen alle richtigen Quellen oben? 1 heißt: alle ganz vorn."""
    dcg = sum(1 / math.log2(rang + 1) for rang, q in enumerate(liste[:k], 1) if q in gold)
    ideal = sum(1 / math.log2(rang + 1) for rang in range(1, min(len(gold), k) + 1))
    return dcg / ideal


def main():
    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")

    def embed(texte):
        return modell.encode(texte, normalize_embeddings=True)

    stuecke = lade()
    vektoren = embed([f"{s.titel}: {s.text}" for s in stuecke])
    datei = Path(next((a for a in sys.argv[1:] if not a.startswith("-")), TESTSET))
    fragen = [json.loads(z) for z in datei.read_text(encoding="utf-8").splitlines() if z.strip()]
    fragen = [f for f in fragen if f["quellen"]]  # „steht nicht drin“ misst erst 3.3

    je_art = defaultdict(list)
    for f in fragen:
        liste = rangliste(f["frage"], stuecke, vektoren, embed)
        gold = set(f["quellen"])
        werte = (treffer(liste, gold), mrr(liste, gold), ndcg(liste, gold))
        je_art[f["art"]].append(werte)
        je_art["gesamt"].append(werte)
        if "-v" in sys.argv and werte[1] < 1:
            print(f"{werte[1]:.2f}  {f['frage']}")
            print(f"      erwartet {sorted(gold)}\n      gefunden {liste[:3]}")

    print(f"\n{'Art':<13} {'Fragen':>6} {'Treffer@' + str(K):>10} {'MRR':>6} {'nDCG@' + str(K):>8}")
    for art in ["direkt", "umformuliert", "kennung", "mehrere", "alltag", "gesamt"]:
        if not je_art[art]:
            continue
        w = np.array(je_art[art])
        print(f"{art:<13} {len(w):>6} {w[:, 0].mean():>10.2f} "
              f"{w[:, 1].mean():>6.2f} {w[:, 2].mean():>8.2f}")


if __name__ == "__main__":
    main()
