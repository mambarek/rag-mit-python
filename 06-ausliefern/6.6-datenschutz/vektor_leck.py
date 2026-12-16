"""Neu in 6.6: Verraten die Vektoren im Cache, um wen es in einer Frage ging?

Der Angreifer hat nur die Vektoren (ohne Text), das öffentliche Modell und eine Liste
möglicher Namen, etwa das Telefonbuch der Firma. Er bettet jeden Namen ein und sucht je
Vektor die ähnlichsten.

    uv run python vektor_leck.py            die Vektoren im Antwort-Cache
    uv run python vektor_leck.py --messen   an allen Testfragen mit vollem Namen
"""
import argparse
import json
import re
import statistics
from pathlib import Path

import numpy as np

HIER = Path(__file__).parent
SAETZE = [HIER / "personendaten_entwicklung.jsonl", HIER / "personendaten_pruefset.jsonl"]
SAMMLUNG = "antwort_cache"
BUCHSTABEN = r"[A-ZÄÖÜŞÇ][\wäöüßşçıćńśźż]+"
VOLL = re.compile(rf"^{BUCHSTABEN} {BUCHSTABEN}$")  # Vorname und Nachname


def fragen_mit_namen(pfade):
    """Fragen mit mindestens einem vollen Namen, dazu die Namen."""
    fragen = []
    for pfad in pfade:
        for zeile in Path(pfad).read_text(encoding="utf-8").splitlines():
            z = json.loads(zeile)
            namen = [a["text"] for a in z["angaben"]
                     if a["art"] == "NAME" and VOLL.match(a["text"])]
            if namen:
                fragen.append((z["frage"], namen))
    return fragen


def namensliste(fragen):
    """Das „Telefonbuch“: jeder Vorname mit jedem Nachnamen aus den Testsätzen."""
    paare = [n.split() for _, namen in fragen for n in namen]
    vornamen = {v for v, _ in paare}
    nachnamen = {n for _, n in paare}
    return sorted(f"{v} {n}" for v in vornamen for n in nachnamen)


def aehnlichste(vektor, namen, matrix, n=3):
    """Die n Namen mit der größten Kosinus-Ähnlichkeit (alle Vektoren normiert)."""
    werte = matrix @ vektor
    return [(namen[i], float(werte[i])) for i in np.argsort(-werte)[:n]]


def vektoren_aus_cache(client):
    """Nur die Vektoren, ohne Nutzdaten: so, als hätte jemand nur sie bekommen."""
    vektoren, weiter = [], None
    while True:
        punkte, weiter = client.scroll(SAMMLUNG, limit=256, offset=weiter,
                                       with_payload=False, with_vectors=True)
        vektoren += [p.vector for p in punkte]
        if weiter is None:
            return vektoren


def messe(modell, fragen, namen, ohne_namen):
    matrix = modell.encode(namen, normalize_embeddings=True)
    leck = modell.encode([f for f, _ in fragen], normalize_embeddings=True)
    platz1 = top5 = nachname_vorn = 0
    beste_mit = []
    for vektor, (_, wahre) in zip(leck, fragen):
        oben = [n for n, _ in aehnlichste(vektor, namen, matrix, n=len(namen))]
        beste_mit.append(float(max(matrix @ vektor)))
        platz1 += oben[0] in wahre
        top5 += any(n in oben[:5] for n in wahre)
        ohne = [n for n in oben if n not in wahre]  # der wahre Name fehlt in der Liste
        nachname_vorn += ohne[0].split()[-1] in {n.split()[-1] for n in wahre}
    andere = modell.encode(ohne_namen, normalize_embeddings=True)
    beste_ohne = [float(max(matrix @ v)) for v in andere]
    return {"platz1": platz1, "top5": top5, "nachname_vorn": nachname_vorn,
            "median_mit": statistics.median(beste_mit),
            "median_ohne": statistics.median(beste_ohne)}


def komma(wert):
    return f"{wert:.2f}".replace(".", ",")


def main():
    from sentence_transformers import SentenceTransformer

    parser = argparse.ArgumentParser()
    parser.add_argument("--messen", action="store_true")
    args = parser.parse_args()
    fragen = fragen_mit_namen(SAETZE)
    namen = namensliste(fragen)
    modell = SentenceTransformer("BAAI/bge-m3")
    if args.messen:
        testset = (HIER / "testset.jsonl").read_text(encoding="utf-8").splitlines()
        ohne = [json.loads(z)["frage"] for z in testset]
        e = messe(modell, fragen, namen, ohne)
        n = len(fragen)
        liste = f"{len(namen):,}".replace(",", ".")
        print(f"{n} Fragen mit vollem Namen, Liste mit {liste} Namen")
        print(f"Name auf Platz 1:                 {e['platz1']} von {n}")
        print(f"unter den ersten 5:               {e['top5']} von {n}")
        print(f"ohne wahren Namen, Nachname vorn: {e['nachname_vorn']} von {n}")
        print(f"beste Ähnlichkeit, Median:        mit Namen {komma(e['median_mit'])}, "
              f"ohne Namen {komma(e['median_ohne'])}")
        return
    from indexieren import verbinde

    matrix = modell.encode(namen, normalize_embeddings=True)
    vektoren = vektoren_aus_cache(verbinde())
    liste = f"{len(namen):,}".replace(",", ".")
    print(f"{len(vektoren)} Vektoren im Cache, Liste mit {liste} Namen")
    for i, vektor in enumerate(vektoren, 1):
        oben = aehnlichste(np.array(vektor), namen, matrix)
        print(f"Vektor {i}: " + ", ".join(f"{n} {komma(w)}" for n, w in oben))


if __name__ == "__main__":
    main()
