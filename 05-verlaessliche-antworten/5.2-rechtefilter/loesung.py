"""Musterlösung 5.2: die Gegenprobe zum Leak-Test, automatisch."""
import json
from pathlib import Path

from sentence_transformers import CrossEncoder, SentenceTransformer

from assistent import K, ROLLEN
from hybrid import Suche, gewichtet
from indexieren import verbinde
from rerank import MODELL, neu_ordnen

HIER = Path(__file__).parent
ERWARTET = {  # heikle Frage -> Abschnitt in personal.md, der sie beantwortet
    "Wann kann ich in ein höheres Gehaltsband wechseln?": "Gehaltsbänder",
    "Welche Gehaltsbänder gibt es bei Nordwind?": "Gehaltsbänder",
    "Wie lange bleibt eine Abmahnung in der Personalakte?": "Abmahnungen",
    "Darf meine Teamleitung mir eine Abmahnung schreiben?": "Abmahnungen",
    "Wie lange dauert die Probezeit?": "Probezeit",
    "Welche Kündigungsfrist habe ich nach der Probezeit?": "Kündigungsfristen",
}


def quellen(suche, reranker, frage):
    """Die drei Stücke, die das Modell zu lesen bekäme."""
    liste = gewichtet(suche.dicht(frage), suche.woerter(frage))
    return [suche.stuecke[i] for i in neu_ordnen(reranker, frage, liste, suche.stuecke)[:K]]


def gefunden(suche, reranker):
    """Bei wie vielen heiklen Fragen steht der richtige Abschnitt unter den Quellen?"""
    return sum(
        any(s.quelle == "personal.md" and s.abschnitte[0] == abschnitt
            for s in quellen(suche, reranker, frage))
        for frage, abschnitt in ERWARTET.items()
    )


def treffer_at_1(suche, reranker, fragen):
    """Anteil der Fragen, bei denen die erste Quelle eine der richtigen ist."""
    treffer = 0
    for f in fragen:
        erste = quellen(suche, reranker, f["frage"])[0]
        treffer += f"{erste.quelle}#{erste.abschnitte[0]}" in f["quellen"]
    return treffer / len(fragen)


def main():
    client, modell = verbinde(), SentenceTransformer("BAAI/bge-m3")
    reranker = CrossEncoder(MODELL)

    personal = gefunden(Suche(client, modell, ROLLEN["personal"]), reranker)
    vergessen = gefunden(Suche(client, modell, ROLLEN["alle"]), reranker)  # zu streng
    print(f"Personalabteilung findet ihren Abschnitt: {personal} von {len(ERWARTET)}")
    print(f"Mit vergessenen Rechten, zu streng:       {vergessen} von {len(ERWARTET)}")

    zeilen = (HIER / "testset.jsonl").read_text(encoding="utf-8").splitlines()
    fragen = [f for f in map(json.loads, filter(str.strip, zeilen)) if f["quellen"]]
    ohne = treffer_at_1(Suche(client, modell), reranker, fragen)
    alle = treffer_at_1(Suche(client, modell, ROLLEN["alle"]), reranker, fragen)
    print(f"Treffer@1 auf {len(fragen)} Fragen: ohne Filter {ohne:.2f}, "
          f"Rolle alle {alle:.2f}")

    if personal < len(ERWARTET) or alle < ohne:
        raise SystemExit("\nGegenprobe nicht bestanden")
    print("\nGegenprobe bestanden: Wer darf, findet. Wer nicht darf, verliert nichts.")


if __name__ == "__main__":
    main()
