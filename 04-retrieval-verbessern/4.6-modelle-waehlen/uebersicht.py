"""Die Läufe aus dem Protokoll als Tabelle, mit Modell, Reranker und Zeit je Frage."""
import json
import sys
from pathlib import Path

PROTOKOLL = Path(__file__).with_name("experimente.jsonl")


def lies_protokoll():
    """Alle Läufe, der älteste zuerst."""
    zeilen = PROTOKOLL.read_text(encoding="utf-8").splitlines()
    return [json.loads(z) for z in zeilen if z.strip()]


def auswahl(laeufe, namen):
    """Ohne Namen alle Läufe; sonst je Name der jüngste, in der angegebenen Reihenfolge."""
    if not namen:
        return laeufe
    juengste = {lauf["name"]: lauf for lauf in laeufe}  # spätere überschreiben frühere
    return [juengste[n] for n in namen if n in juengste]


def kopf():
    return (f"{'Name':<20}{'Modell':<12}{'Gewicht':>8}  {'Reranker':<9}{'Treffer@1':>9}"
            f"{'MRR':>6}{'ms':>6}  Testset")


def zeile(lauf):
    e = lauf["einstellungen"]
    reranker = f"{e['reranker']}@{e['kandidaten']}" if e["reranker"] else "-"
    name, modell = lauf["name"][:19], e["modell"][:11]  # lange Namen gekürzt
    return (f"{name:<20}{modell:<12}{e['gewicht']:>8.1f}  {reranker:<9}"
            f"{lauf['treffer1']:>9.2f}{lauf['mrr']:>6.2f}{lauf['ms_je_frage']:>6.0f}"
            f"  {lauf['testset']}")


def main():
    print(kopf())
    for lauf in auswahl(lies_protokoll(), sys.argv[1:]):
        print(zeile(lauf))


if __name__ == "__main__":
    main()
