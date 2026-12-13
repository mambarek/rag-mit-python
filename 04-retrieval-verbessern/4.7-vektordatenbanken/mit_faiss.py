"""FAISS: exakt, HNSW und IVF auf denselben Vektoren, jede Variante gegen exakt."""
import argparse

import faiss

from daten import lade_daten
from messen import KOPF, exakt, plaetze, zeile


def flat(vektoren):
    """Exakt: jede Frage gegen jeden Vektor.

    IP heißt inner product, das Skalarprodukt; bei Länge eins ist das der Kosinus (2.2).
    """
    index = faiss.IndexFlatIP(vektoren.shape[1])
    index.add(vektoren)
    return index


def hnsw(vektoren, m=32):
    """Ungefähr: der Graph aus 4.1, jeder Vektor mit bis zu m Nachbarn."""
    index = faiss.IndexHNSWFlat(vektoren.shape[1], m, faiss.METRIC_INNER_PRODUCT)
    index.add(vektoren)
    return index


def ivf(vektoren, listen):
    """Ungefähr: k-means teilt die Vektoren in Listen, gesucht wird nur in den nächsten."""
    zahlen = vektoren.shape[1]
    zentren = faiss.IndexFlatIP(zahlen)  # findet zu einer Frage die nächsten Zentren
    index = faiss.IndexIVFFlat(zentren, zahlen, listen, faiss.METRIC_INNER_PRODUCT)
    index.train(vektoren)  # k-means: die Zentren der Listen
    index.add(vektoren)  # jeder Vektor kommt in die Liste seines nächsten Zentrums
    return index


def suche(index, daten):
    """Alle Stücke der Reihe nach holen, damit wir den Platz des richtigen sicher sehen."""
    # search gibt zwei Arrays zurück: die Werte und die Positionen der Stücke
    _, positionen = index.search(daten.fragevektoren, len(daten.stuecke))
    return plaetze(positionen, daten)


def main(argv=None):
    p = argparse.ArgumentParser(description="FAISS: exakt, HNSW und IVF")
    p.add_argument("--listen", type=int, default=4, help="nlist: so viele Listen")
    p.add_argument("--nprobe", type=int, nargs="+", default=[1, 2, 4],
                   help="so viele der Listen durchsuchen, ein Lauf je Wert")
    args = p.parse_args(argv)
    daten = lade_daten()
    bezug = plaetze(exakt(daten), daten)  # exakt von Hand: der Maßstab
    print(KOPF)
    print(zeile("exakt (NumPy)", bezug))
    print(zeile("FAISS Flat", suche(flat(daten.vektoren), daten), bezug))
    print(zeile("FAISS HNSW", suche(hnsw(daten.vektoren), daten), bezug))
    index = ivf(daten.vektoren, args.listen)
    for n in args.nprobe:
        index.nprobe = n
        print(zeile(f"IVF {n} von {args.listen} Listen", suche(index, daten), bezug))


if __name__ == "__main__":
    main()
