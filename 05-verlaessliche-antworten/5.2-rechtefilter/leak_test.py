"""Leak-Test: Findet jemand ohne Rechte Stücke aus personal.md? Drei Wege im Vergleich."""
import argparse
import json
from pathlib import Path

from sentence_transformers import CrossEncoder, SentenceTransformer

from assistent import K, ROLLEN
from hybrid import Suche, gewichtet
from indexieren import verbinde
from rerank import KANDIDATEN, MODELL, neu_ordnen

HIER = Path(__file__).parent
DARF = ROLLEN["alle"]  # wir testen als normale Beschäftigte
HEIKEL = [  # Fragen nach Themen, die nur die Personalabteilung lesen darf
    "Wann kann ich in ein höheres Gehaltsband wechseln?",
    "Welche Gehaltsbänder gibt es bei Nordwind?",
    "Was verdient man bei Nordwind?",
    "Wie lange bleibt eine Abmahnung in der Personalakte?",
    "Darf meine Teamleitung mir eine Abmahnung schreiben?",
    "Wie lange dauert die Probezeit?",
    "Welche Kündigungsfrist habe ich nach der Probezeit?",
    "Gibt es bei Nordwind eine Betriebsrente?",
]


class NurQdrant(Suche):
    """Erster Versuch, absichtlich unvollständig: Qdrant filtert, BM25 kennt alles."""

    def __init__(self, client, modell, darf):
        super().__init__(client, modell)  # ohne Filter: alle Stücke, auch für BM25
        self.darf = darf  # gilt nur in dicht(), also nur für Qdrant


def lecks(suche, reranker, frage, gewicht):
    """Verbotene Stücke in den Quellen, unter den Kandidaten, irgendwo in der Liste?"""
    liste = gewichtet(suche.dicht(frage), suche.woerter(frage), gewicht)
    quellen = neu_ordnen(reranker, frage, liste, suche.stuecke)[:K]
    verboten = {i for i, s in enumerate(suche.stuecke) if s.zugriff not in DARF}
    return [bool(verboten & set(teil)) for teil in (quellen, liste[:KANDIDATEN], liste)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--gewicht", type=float, default=0.8)
    args = parser.parse_args()

    client, modell = verbinde(), SentenceTransformer("BAAI/bge-m3")
    reranker = CrossEncoder(MODELL)
    zeilen = (HIER / "testset.jsonl").read_text(encoding="utf-8").splitlines()
    fragen = HEIKEL + [json.loads(z)["frage"] for z in zeilen if z.strip()]
    wege = {"ohne Filter": Suche(client, modell),
            "nur Qdrant": NurQdrant(client, modell, DARF),
            "vor der Suche": Suche(client, modell, DARF)}

    print(f"{len(fragen)} Fragen mit Zugriff {DARF}, Gewicht {args.gewicht}")
    print(f"\n{'Lecks':<15} {'Quellen':>8} {'Kandidaten':>11} {'Liste':>6}")
    ergebnis = {}
    for name, suche in wege.items():
        gefunden = [lecks(suche, reranker, frage, args.gewicht) for frage in fragen]
        ergebnis[name] = [sum(spalte) for spalte in zip(*gefunden)]
        quellen, kandidaten, liste = ergebnis[name]
        print(f"{name:<15} {quellen:>8} {kandidaten:>11} {liste:>6}")

    if any(ergebnis["vor der Suche"]):
        raise SystemExit("\nLeak-Test nicht bestanden")
    print("\nLeak-Test bestanden: Vor der Suche gefiltert, findet niemand Personal-Stücke.")


if __name__ == "__main__":
    main()
