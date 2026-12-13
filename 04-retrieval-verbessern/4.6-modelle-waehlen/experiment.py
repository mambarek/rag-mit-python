"""Ein Experiment: Modell und Einstellungen wählen, messen, ins Protokoll schreiben."""
import argparse
import hashlib
import json
import time
from datetime import datetime
from pathlib import Path

from hybrid import Suche, gewichtet
from indexieren import verbinde
from modelle import EMBEDDING, RERANKER, lade_embedding, sammlung
from rerank import neu_ordnen

HIER = Path(__file__).parent
TESTSET = HIER / "testset.jsonl"  # dasselbe wie seit 3.2
PROTOKOLL = HIER / "experimente.jsonl"  # eine Zeile je Lauf, nichts wird überschrieben


def einstellungen():
    """Name und Stellschrauben aus der Kommandozeile."""
    parser = argparse.ArgumentParser(description="Ein Experiment mit der Suche")
    parser.add_argument("name", help="kurzer Name des Laufs, zum Beispiel hybrid-rerank")
    parser.add_argument("--modell", default="bge-m3", choices=EMBEDDING)
    parser.add_argument("--gewicht", type=float, default=0.8, help="1.0 = nur dicht")
    parser.add_argument("--kandidaten", type=int, default=0, help="0 = ohne Reranker")
    parser.add_argument("--reranker", default="bge", choices=RERANKER)
    return parser.parse_args()


def gewaehlt(e):
    """Die Einstellungen fürs Protokoll; ohne Kandidaten gibt es keinen Reranker."""
    reranker = e.reranker if e.kandidaten else None
    return {"modell": e.modell, "gewicht": e.gewicht, "kandidaten": e.kandidaten,
            "reranker": reranker}


def lies_testset():
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]
    return [f for f in fragen if f["quellen"]]


def platz(liste, stuecke, gold):
    """Platz des ersten Stücks aus einem richtigen Abschnitt."""
    for rang, i in enumerate(liste, 1):
        if f"{stuecke[i].quelle}#{stuecke[i].abschnitte[0]}" in gold:
            return rang


def messe(suche, reranker, gewicht, kandidaten, anzahl=None):
    """Für jede Testfrage (oder die ersten anzahl) der Platz des richtigen Abschnitts."""
    plaetze = []
    for f in lies_testset()[:anzahl]:
        frage = f["frage"]
        liste = gewichtet(suche.dicht(frage), suche.woerter(frage), gewicht)
        if kandidaten:
            liste = neu_ordnen(reranker, frage, liste, suche.stuecke, kandidaten)
        plaetze.append(platz(liste, suche.stuecke, set(f["quellen"])))
    return plaetze


def protokolliere(name, einstellungen, plaetze, ms_je_frage):
    """Ein Lauf als eine Zeile JSON, hinten an das Protokoll angehängt."""
    lauf = {
        "name": name,
        "zeit": datetime.now().isoformat(timespec="minutes"),
        "einstellungen": einstellungen,
        "testset": hashlib.sha256(TESTSET.read_bytes()).hexdigest()[:8],  # Fingerabdruck
        "treffer1": sum(p == 1 for p in plaetze) / len(plaetze),
        "mrr": sum(1 / p for p in plaetze) / len(plaetze),
        "ms_je_frage": round(ms_je_frage, 1),  # ganze Suche: Frage einbetten bis Rangliste
        "plaetze": plaetze,  # je Frage, in der Reihenfolge des Testsets
    }
    with PROTOKOLL.open("a", encoding="utf-8") as datei:  # "a": anhängen
        datei.write(json.dumps(lauf, ensure_ascii=False) + "\n")
    return lauf


def main():
    e = einstellungen()  # vor dem langsamen Import, so antwortet --help sofort
    from sentence_transformers import CrossEncoder

    modell = lade_embedding(e.modell)
    suche = Suche(verbinde(), modell, sammlung(e.modell))
    reranker = CrossEncoder(RERANKER[e.reranker]) if e.kandidaten else None
    messe(suche, reranker, e.gewicht, e.kandidaten, anzahl=1)  # aufwärmen, zählt nicht
    start = time.perf_counter()
    plaetze = messe(suche, reranker, e.gewicht, e.kandidaten)
    ms = (time.perf_counter() - start) * 1000 / len(plaetze)
    lauf = protokolliere(e.name, gewaehlt(e), plaetze, ms)
    print(f"{e.name}: Treffer@1 {lauf['treffer1']:.2f}  MRR {lauf['mrr']:.2f}  "
          f"{lauf['ms_je_frage']:.0f} ms je Frage")
    print(f"({len(plaetze)} Fragen, gespeichert in {PROTOKOLL.name})")


if __name__ == "__main__":
    main()
