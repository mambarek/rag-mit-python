"""Die Qualitätsschranke aus 6.3. Neu in 6.5: Stichworte zählen nur als ganze Wörter.

Einmal:             uv run python schranke.py --referenz  speichert den Stand von heute
Bei jeder Änderung: uv run python schranke.py --schnell   nur die Suche, ohne Sprachmodell
Vor dem Ausliefern: uv run python schranke.py             Suche und Antworten, dauert länger
"""
import argparse
import json
import re
import sys
from pathlib import Path

from assistent import NICHT_DA, Assistent, nummeriert

HIER = Path(__file__).parent
TESTSET = HIER / "testset.jsonl"
REFERENZ = HIER / "referenz.json"  # dein Stand mit deinem Modell, darum nicht im Repository
PRUEFUNGEN = ("suche", "antwort")


def enthaelt(text, wort):
    """Neu in 6.5: Steht das Stichwort als ganzes Wort im Text? „IT“ steckt in
    „Zutrittskarte“, zählt dort aber nicht. Groß- und Kleinschreibung egal."""
    muster = rf"(?<!\w){re.escape(wort)}(?!\w)"  # davor und danach kein Buchstabe
    return re.search(muster, text, re.IGNORECASE) is not None


def pruefe(assistent, fall, gruendlich):
    """Ein Testfall. suche: Ist eine richtige Quelle unter den Stücken?
    antwort: Stehen alle Stichworte darin? Ohne Quelle: „Das steht nicht im Handbuch.“"""
    stuecke = assistent.finde(fall["frage"])
    gefunden = [f"{s.quelle}#{s.abschnitte[0]}" for s in stuecke]
    ergebnis = {"gefunden": gefunden}
    if fall["quellen"]:  # ohne Quelle gibt es nichts zu finden
        ergebnis["suche"] = bool(set(gefunden) & set(fall["quellen"]))
    if gruendlich:  # nur hier fragen wir das Sprachmodell
        text, _ = assistent.entscheide(fall["frage"], nummeriert(stuecke))
        if fall["quellen"]:
            ergebnis["antwort"] = all(enthaelt(text, w) for w in fall["stichworte"])
        else:
            ergebnis["antwort"] = text == NICHT_DA
        ergebnis["text"] = text
    return ergebnis


def schlechter(referenz, jetzt):
    """Was in der Referenz bestanden hat und jetzt nicht: Paare aus Frage und Prüfung."""
    verloren = []
    for frage, ergebnis in jetzt.items():
        vorher = referenz.get(frage, {})  # eine neue Frage steht noch nicht in der Referenz
        for pruefung in PRUEFUNGEN:
            if vorher.get(pruefung) and not ergebnis.get(pruefung, True):
                verloren.append((frage, pruefung))
    return verloren


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--schnell", action="store_true", help="nur die Suche prüfen")
    parser.add_argument("--referenz", action="store_true", help="als Referenz speichern")
    args = parser.parse_args()
    if not args.referenz and not REFERENZ.exists():
        raise SystemExit("Erst eine Referenz anlegen: uv run python schranke.py --referenz")
    gruendlich = args.referenz or not args.schnell  # die Referenz braucht beide Stufen
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    faelle = [json.loads(z) for z in zeilen if z.strip()]

    assistent = Assistent()
    jetzt = {}
    for n, fall in enumerate(faelle, 1):
        jetzt[fall["frage"]] = pruefe(assistent, fall, gruendlich)
        print(f"\r{n} von {len(faelle)} Fragen geprüft", end="", flush=True)
    print()
    for pruefung in PRUEFUNGEN:
        werte = [e[pruefung] for e in jetzt.values() if pruefung in e]
        if werte:
            print(f"{pruefung}: {sum(werte)} von {len(werte)} bestanden")

    if args.referenz:
        text = json.dumps(jetzt, ensure_ascii=False, indent=1)
        REFERENZ.write_text(text, encoding="utf-8")
        print(f"Als Referenz gespeichert: {REFERENZ.name}")
        return
    referenz = json.loads(REFERENZ.read_text(encoding="utf-8"))
    verloren = schlechter(referenz, jetzt)
    if not verloren:
        print("GRÜN: nichts ist schlechter als in der Referenz")
        return
    print(f"ROT: {len(verloren)} Prüfungen schlechter als in der Referenz")
    for frage, pruefung in verloren:
        feld = "text" if pruefung == "antwort" else "gefunden"
        print(f"{pruefung}: {frage}")
        print(f"  vorher: {referenz[frage][feld]}")
        print(f"  jetzt:  {jetzt[frage][feld]}")
    sys.exit(1)  # Exit-Code 1 heißt: nicht bestanden


if __name__ == "__main__":
    main()
