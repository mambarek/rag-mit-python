"""Lösung 10.2, Aufgabe 3: die Suche des Assistenten am eigenen Testset messen, wie in 3.2.
Gesucht wird wie im Assistenten, mit Hybrid-Suche und Reranker, noch ohne CRAG.

Läuft in deiner Kopie dieses Ordners mit dem Gesetz (loesung.md, Teil 3), nicht hier:

    uv run python loesung.py loesung-burlg-fragen.jsonl
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from assistent import K, Assistent, schluessel


def rangliste(assistent, frage):
    """Die Stücke in der Reihenfolge des Rerankers, als Datei#Paragraf. Die ersten K
    bekommt das Modell."""
    o = assistent.ordne(frage)
    return [schluessel(assistent.suche.stuecke[i]) for i in o.reranker]


def treffer(liste, gold, k=K):
    """1, wenn ein richtiges Stück unter den ersten k steht, also im Prompt."""
    return float(any(q in gold for q in liste[:k]))


def mrr(liste, gold):
    """Kehrwert des Rangs des ersten richtigen Stücks, wie in 3.2."""
    return next((1 / rang for rang, q in enumerate(liste, 1) if q in gold), 0.0)


def main():
    pfad = Path(sys.argv[1])
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]
    fragen = [f for f in fragen if f["quellen"]]  # „steht nicht drin“: erst die Antwort
    assistent = Assistent()
    je_art = defaultdict(list)
    for f in fragen:
        liste, gold = rangliste(assistent, f["frage"]), set(f["quellen"])
        werte = (treffer(liste, gold), mrr(liste, gold))
        je_art[f["art"]].append(werte)
        je_art["gesamt"].append(werte)
        if werte[1] < 1:
            print(f"{werte[1]:.2f}  {f['frage']}\n      erwartet {sorted(gold)}\n"
                  f"      gefunden {liste[:K]}")
    print(f"\n{'Art':<13} {'Fragen':>6} {'Treffer@' + str(K):>10} {'MRR':>6}")
    for art, w in je_art.items():
        w = np.array(w)
        print(f"{art:<13} {len(w):>6} {w[:, 0].mean():>10.2f} {w[:, 1].mean():>6.2f}")


if __name__ == "__main__":
    main()
