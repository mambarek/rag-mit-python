"""Vergleicht Struktur-Chunking mit fester Länge: Treffer@3 und MRR."""
import json
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np

from dokument import lade, nach_laenge, nach_struktur
from indexieren import indexiere, verbinde

TESTSET = Path(__file__).with_name("testset.jsonl")  # dasselbe wie in 3.2 und 4.1
SAMMLUNG = "vergleich"  # eigene Sammlung, „handbuch“ bleibt unberührt
K = 3


def ohne_herkunft(markdown, quelle, max_zeichen):
    """Wie nach_struktur, aber ohne Herkunftszeile."""
    return [replace(s, herkunft="") for s in nach_struktur(markdown, quelle, max_zeichen)]


VARIANTEN = [
    ("Struktur", nach_struktur, 300),
    ("Struktur ohne Herkunft", ohne_herkunft, 300),
    ("feste Länge 150", nach_laenge, 150),
    ("feste Länge 300", nach_laenge, 300),
    ("feste Länge 500", nach_laenge, 500),
    ("feste Länge 1000", nach_laenge, 1000),
]


def platz(client, vektor, gold):
    """Auf welchem Platz steht das erste Stück aus einem richtigen Abschnitt?"""
    anzahl = client.count(SAMMLUNG).count
    punkte = client.query_points(SAMMLUNG, query=vektor, limit=anzahl).points
    for rang, punkt in enumerate(punkte, 1):
        p = punkt.payload
        if any(f"{p['quelle']}#{a}" in gold for a in p["abschnitte"]):
            return rang
    return float("inf")


def main():
    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")
    client = verbinde()
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]
    fragen = [f for f in fragen if f["quellen"]]
    fragevektoren = modell.encode([f["frage"] for f in fragen], normalize_embeddings=True)

    print(f"{'Variante':<24} {'Stücke':>6} {'Ø Zeichen':>9} "
          f"{'Treffer@3':>9} {'MRR':>5} {'alltag':>6}")
    for name, zerlege, max_zeichen in VARIANTEN:
        stuecke = lade(zerlege, max_zeichen)
        indexiere(client, modell, stuecke, SAMMLUNG)
        werte = defaultdict(list)
        for f, vektor in zip(fragen, fragevektoren):
            rang = platz(client, vektor.tolist(), set(f["quellen"]))
            werte["gesamt"].append((rang <= K, 1 / rang))
            werte[f["art"]].append((rang <= K, 1 / rang))
        gesamt, alltag = np.array(werte["gesamt"]), np.array(werte["alltag"])
        laenge = np.mean([len(s.text) for s in stuecke])
        print(f"{name:<24} {len(stuecke):>6} {laenge:>9.0f} {gesamt[:, 0].mean():>9.2f} "
              f"{gesamt[:, 1].mean():>5.2f} {alltag[:, 0].mean():>6.2f}")


if __name__ == "__main__":
    main()
