"""Prüft ein Testset: gibt es jede Quelle, stehen die Stichworte wirklich darin, passt die Art?"""
import json
import sys
from collections import Counter
from pathlib import Path

from laden import ganze_abschnitte

ARTEN = {"direkt", "umformuliert", "kennung", "mehrere", "fehlt", "alltag"}


def probleme(eintrag, abschnitte):
    art, quellen = eintrag["art"], eintrag["quellen"]
    if art not in ARTEN:
        yield f"unbekannte Art {art!r}"
    if art == "fehlt":
        if quellen:
            yield "Art 'fehlt', aber Quellen angegeben"
        return
    if not quellen:
        yield "keine Quelle angegeben"
    if art == "mehrere" and len(quellen) < 2:
        yield "Art 'mehrere', aber nur eine Quelle"
    for kennung in quellen:
        if kennung not in abschnitte:
            yield f"Quelle gibt es nicht: {kennung}"
    text = " ".join(abschnitte.get(k, "") for k in quellen).casefold()
    for wort in eintrag["stichworte"]:
        if wort.casefold() not in text:
            yield f"Stichwort steht nicht in der Quelle: {wort!r}"


def main():
    datei = Path(sys.argv[1] if len(sys.argv) > 1 else "testset.jsonl")
    abschnitte = ganze_abschnitte()
    eintraege = [json.loads(z) for z in datei.read_text(encoding="utf-8").splitlines() if z.strip()]

    fehler = 0
    for nr, eintrag in enumerate(eintraege, 1):
        for p in probleme(eintrag, abschnitte):
            print(f"Zeile {nr}: {p}")
            fehler += 1
    doppelt = [f for f, n in Counter(e["frage"] for e in eintraege).items() if n > 1]
    for frage in doppelt:
        print(f"Doppelt: {frage}")

    print(f"\n{len(eintraege)} Fragen, {fehler + len(doppelt)} Probleme")
    for art, anzahl in sorted(Counter(e["art"] for e in eintraege).items()):
        print(f"  {art:<13} {anzahl}")
    gefunden = {k for e in eintraege for k in e["quellen"]}
    print(f"Abgedeckt: {len(gefunden)} von {len(abschnitte)} Abschnitten")


if __name__ == "__main__":
    main()
