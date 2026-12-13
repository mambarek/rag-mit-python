"""Tempo bei vielen Vektoren: exakt, HNSW und IVF, Recall@10 gegen die exakte Suche.

Die Vektoren sind automatisch erzeugt. Echte Embeddings tragen ihre Bedeutung in wenigen
Richtungen, ähnliche Texte liegen nah beieinander. Reine Zufallsvektoren hätten das nicht.
Darum mischen wir 16 zufällige Grundrichtungen und geben etwas Rauschen dazu.
"""
import argparse
import time

import faiss
import numpy as np

ZAHLEN, K = 1024, 10  # so viele Zahlen wie bge-m3; Recall über die zehn nächsten


def richtungen(rng, anzahl=16):
    return rng.standard_normal((anzahl, ZAHLEN), dtype=np.float32)


def erzeuge(anzahl, rng, grund):
    """Je Vektor: eine zufällige Mischung der Grundrichtungen, dazu Rauschen."""
    mischung = rng.standard_normal((anzahl, len(grund)), dtype=np.float32)
    rauschen = rng.standard_normal((anzahl, ZAHLEN), dtype=np.float32)
    vektoren = mischung @ grund + 0.5 * rauschen
    faiss.normalize_L2(vektoren)  # auf Länge eins, direkt im Array
    return vektoren


def recall(gefunden, wahr):
    """Anteil der echten zehn nächsten Nachbarn, den die Suche auch gefunden hat."""
    return np.mean([len(set(g) & set(w)) / K for g, w in zip(gefunden, wahr)])


def ms_je_frage(index, fragen):
    """Wie ein Assistent: eine Frage nach der anderen, die Zeit gemittelt."""
    start = time.perf_counter()
    for frage in fragen:
        index.search(frage[None, :], K)  # [None, :] macht aus dem Vektor eine Zeile
    return (time.perf_counter() - start) * 1000 / len(fragen)


def zeige(name, wert, ms):
    print(f"{name:<20}Recall@10 {wert:.3f}  {ms:6.2f} ms je Frage")


def main(argv=None):
    p = argparse.ArgumentParser(description="Tempo bei vielen Vektoren")
    p.add_argument("art", choices=["hnsw", "ivf"])
    p.add_argument("--anzahl", type=int, default=100_000)
    p.add_argument("--werte", type=int, nargs="+", help="efSearch bei hnsw, nprobe bei ivf")
    args = p.parse_args(argv)

    rng = np.random.default_rng(47)  # fester Startwert: jedes Mal dieselben Vektoren
    grund = richtungen(rng)
    vektoren, fragen = erzeuge(args.anzahl, rng, grund), erzeuge(1000, rng, grund)
    anzahl = f"{args.anzahl:,}".replace(",", ".")
    print(f"{anzahl} Vektoren, automatisch erzeugt, {vektoren.nbytes / 1e6:.0f} MB")
    exakt = faiss.IndexFlatIP(ZAHLEN)
    exakt.add(vektoren)
    _, wahr = exakt.search(fragen, K)  # die echten zehn nächsten je Frage
    zeige("exakt", 1.0, ms_je_frage(exakt, fragen[:200]))

    start = time.perf_counter()
    if args.art == "hnsw":
        index = faiss.IndexHNSWFlat(ZAHLEN, 32, faiss.METRIC_INNER_PRODUCT)  # M = 32
        index.hnsw.efConstruction = 64  # beim Bauen 64 Kandidaten je Schritt
        index.add(vektoren)
        sekunden = time.perf_counter() - start
        print(f"HNSW gebaut in {sekunden:.1f} s (M 32, efConstruction 64)")
    else:
        listen = int(4 * np.sqrt(args.anzahl))  # Faustregel: 4 mal Wurzel aus der Anzahl
        index = faiss.IndexIVFFlat(faiss.IndexFlatIP(ZAHLEN), ZAHLEN, listen,
                                   faiss.METRIC_INNER_PRODUCT)
        index.train(vektoren)
        index.add(vektoren)
        sekunden = time.perf_counter() - start
        print(f"IVF trainiert und gefüllt in {sekunden:.1f} s ({listen} Listen)")

    for wert in args.werte or ([16, 32, 64, 128, 256] if args.art == "hnsw"
                               else [1, 4, 16, 64, 256]):
        if args.art == "hnsw":
            index.hnsw.efSearch, name = wert, f"HNSW efSearch {wert}"
        else:
            index.nprobe, name = wert, f"IVF nprobe {wert}"
        _, gefunden = index.search(fragen, K)
        zeige(name, recall(gefunden, wahr), ms_je_frage(index, fragen[:200]))


if __name__ == "__main__":
    main()
