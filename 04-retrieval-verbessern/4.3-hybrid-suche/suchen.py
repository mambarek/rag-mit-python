"""Zeigt die drei besten Stücke dicht und hybrid: uv run python suchen.py "Frage" """
import sys

from hybrid import Suche, gewichtet, rangliste
from indexieren import verbinde


def main():
    from sentence_transformers import SentenceTransformer

    frage = sys.argv[1]
    suche = Suche(verbinde(), SentenceTransformer("BAAI/bge-m3"))
    dicht, woerter = suche.dicht(frage), suche.woerter(frage)
    links, rechts = rangliste(dicht)[:3], gewichtet(dicht, woerter)[:3]
    print(f"{'':3}{'dicht':49}hybrid")  # nebeneinander: passt ins Terminal
    for platz, (a, b) in enumerate(zip(links, rechts), 1):
        print(f"{platz:<3}{suche.stuecke[a].herkunft:49}{suche.stuecke[b].herkunft}")


if __name__ == "__main__":
    main()
