"""Musterlösung 3.1: warnen, wenn eine umformulierte Frage zu viele Wörter aus ihrer Quelle übernimmt."""
import json
import re
import sys
from pathlib import Path

from laden import ganze_abschnitte

GRENZE = 0.6  # Anteil übernommener Wörter, ab dem gewarnt wird


def woerter(text):
    """Wörter ab vier Buchstaben, klein geschrieben; kurze Wörter wie „ich“ oder „den“ zählen nicht."""
    return {w.casefold() for w in re.findall(r"\w{4,}", text)}


def uebernommen(frage, quelltext):
    """Anteil der Wörter der Frage, die auch in der Quelle stehen (0 bis 1)."""
    in_frage = woerter(frage)
    if not in_frage:
        return 0.0
    return len(in_frage & woerter(quelltext)) / len(in_frage)


def warnung(eintrag, abschnitte):
    if eintrag["art"] != "umformuliert":
        return None
    text = " ".join(abschnitte.get(k, "") for k in eintrag["quellen"])
    anteil = uebernommen(eintrag["frage"], text)
    if anteil > GRENZE:
        return f"umformuliert, aber {anteil:.0%} der Wörter stehen so in der Quelle"
    return None


def main():
    datei = Path(sys.argv[1] if len(sys.argv) > 1 else "testset.jsonl")
    abschnitte = ganze_abschnitte()
    eintraege = [json.loads(z) for z in datei.read_text(encoding="utf-8").splitlines() if z.strip()]
    for nr, eintrag in enumerate(eintraege, 1):
        if text := warnung(eintrag, abschnitte):
            print(f"Zeile {nr}: {text}\n  {eintrag['frage']}")


if __name__ == "__main__":
    main()
