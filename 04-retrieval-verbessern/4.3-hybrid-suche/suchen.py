"""Zeigt die drei besten Stücke dicht und hybrid: uv run python suchen.py "Frage" """
import sys

from hybrid import Suche, gewichtet, rangliste
from indexieren import verbinde


def main():
    from sentence_transformers import SentenceTransformer

    frage = sys.argv[1]
    suche = Suche(verbinde(), SentenceTransformer("BAAI/bge-m3"))
    dicht, woerter = suche.dicht(frage), suche.woerter(frage)
    for name, liste in [("dicht", rangliste(dicht)), ("hybrid", gewichtet(dicht, woerter))]:
        print(f"{name}:")
        for i in liste[:3]:
            print(f"  {suche.stuecke[i].herkunft}")


if __name__ == "__main__":
    main()
