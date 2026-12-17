"""Die Qualitätsschranke aus 6.3. Neu in 6.5: Stichworte zählen nur als ganze Wörter.

Einmal:             uv run python schranke.py --referenz  speichert den Stand von heute
Bei jeder Änderung: uv run python schranke.py --schnell   nur die Suche, ohne Sprachmodell
Vor dem Ausliefern: uv run python schranke.py             Suche und Antworten, dauert länger

Neu in 6.7: --lauf lauf.json speichert alles je Frage für fehlersuche.py; --vergleiche
alt.json neu.json zählt, welche Prüfungen besser, schlechter oder gleich sind (ohne Modell);
--referenz --lauf lauf.json speichert beides aus einem Durchgang.
"""
import argparse
import json
import re
import sys
import time
from pathlib import Path

from assistent import NICHT_DA, Assistent, belegt, nummeriert, platz, schluessel
from assistent import kandidaten
from spur import Spur

HIER = Path(__file__).parent
TESTSET = HIER / "testset.jsonl"
REFERENZ = HIER / "referenz.json"  # dein Stand mit deinem Modell, darum nicht im Repository
PRUEFUNGEN = ("suche", "antwort")
NICHT_IM_BILD = {64}  # Neu in 6.7: diese Frage zeigen wir im Video nur als Nummer


def enthaelt(text, wort):
    """Neu in 6.5: Steht das Stichwort als ganzes Wort im Text? „IT“ steckt in
    „Zutrittskarte“, zählt dort aber nicht. Groß- und Kleinschreibung egal."""
    muster = rf"(?<!\w){re.escape(wort)}(?!\w)"  # davor und danach kein Buchstabe
    return re.search(muster, text, re.IGNORECASE) is not None


def pruefe(assistent, fall, gruendlich, voll=False):
    """Ein Testfall. suche: Ist eine richtige Quelle unter den Stücken?
    antwort: Stehen alle Stichworte darin? Ohne Quelle: „Das steht nicht im Handbuch.“
    Neu in 6.7: voll speichert dazu, was die Fehlersuche braucht (nur mit gruendlich)."""
    start = time.perf_counter()
    o = assistent.ordne(fall["frage"])
    stuecke = [assistent.suche.stuecke[i] for i in o.auswahl]
    gefunden = [schluessel(s) for s in stuecke]
    ergebnis = {"gefunden": gefunden}
    if fall["quellen"]:  # ohne Quelle gibt es nichts zu finden
        ergebnis["suche"] = bool(set(gefunden) & set(fall["quellen"]))
    if gruendlich:  # nur hier fragen wir das Sprachmodell
        quellen = nummeriert(stuecke)
        spur = Spur()  # Neu in 6.7: die Tokens stehen im Trace dieses Aufrufs
        text, a = assistent.entscheide(fall["frage"], quellen, spur)
        if fall["quellen"]:
            ergebnis["antwort"] = all(enthaelt(text, w) for w in fall["stichworte"])
        else:
            ergebnis["antwort"] = text == NICHT_DA
        ergebnis["text"] = text
        if voll:
            alle = assistent.suche.stuecke
            modell = next(s["daten"] for s in spur.spans if s["name"] == "modell")
            ergebnis.update(
                belege=a.belege, im_handbuch=a.im_handbuch,
                belegt=belegt(a.belege, quellen),
                verbrauch=None if modell["prompt_tokens"] is None else {
                    "prompt_tokens": modell["prompt_tokens"],
                    "completion_tokens": modell["completion_tokens"]},
                prompt_zeichen=sum(len(m["content"]) for m in  # Ollama kürzt still
                                   assistent.parameter(fall["frage"], quellen)["messages"]),
                dauer_s=round(time.perf_counter() - start, 2),
                kandidaten=kandidaten(o, alle),
                quellen_plaetze={q: [platz(o, i) for i, s in enumerate(alle)
                                     if schluessel(s) == q] for q in fall["quellen"]})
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


def vergleiche_laeufe(alt, neu):
    """Neu in 6.7: je Frage und Prüfung, die in beiden Läufen stehen: besser, schlechter
    oder gleich. So sieht man, was eine Änderung bringt und was sie kostet."""
    ergebnis = {"besser": [], "schlechter": [], "gleich": 0}
    for frage in alt.keys() & neu.keys():
        for pruefung in PRUEFUNGEN:
            if pruefung not in alt[frage] or pruefung not in neu[frage]:
                continue
            vorher, jetzt = alt[frage][pruefung], neu[frage][pruefung]
            if vorher == jetzt:
                ergebnis["gleich"] += 1
            else:
                ergebnis["besser" if jetzt else "schlechter"].append((frage, pruefung))
    for liste in ("besser", "schlechter"):
        ergebnis[liste].sort()
    return ergebnis


def lade_faelle():
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    return [json.loads(z) for z in zeilen if z.strip()]


def anzeige(frage, faelle):
    """Neu in 6.7: die Frage, wie sie im Terminal erscheint (manche nur als Nummer)."""
    nummern = {f["frage"]: n for n, f in enumerate(faelle, 1)}
    n = nummern.get(frage)
    return f"Frage {n}" if n in NICHT_IM_BILD else frage


def kuerze(zeile, breite=86):
    """Neu in 6.7: eine Zeile höchstens 86 Zeichen breit, sonst gekürzt mit „…“."""
    return zeile if len(zeile) <= breite else zeile[:breite - 1] + "…"


def zeige_vergleich(alt, neu, faelle):
    """Neu in 6.7: zwei gespeicherte Läufe vergleichen, ohne Modell."""
    lies = lambda pfad: json.loads(Path(pfad).read_text(encoding="utf-8"))  # noqa: E731
    v = vergleiche_laeufe(lies(alt), lies(neu))
    print(f"besser {len(v['besser'])} · schlechter {len(v['schlechter'])} · "
          f"gleich {v['gleich']}")
    nummern = {f["frage"]: n for n, f in enumerate(faelle, 1)}
    for liste in ("besser", "schlechter"):
        for pruefung in PRUEFUNGEN:  # je Prüfung eine Überschrift, darunter die Nummern
            fragen = sorted((nummern.get(f, 0), f) for f, p in v[liste] if p == pruefung)
            if fragen:
                print(f"{liste} ({pruefung}):")
            for n, frage in fragen:
                print(kuerze(f"  {n:>3}  {anzeige(frage, faelle)}"))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--schnell", action="store_true", help="nur die Suche prüfen")
    parser.add_argument("--referenz", action="store_true", help="als Referenz speichern")
    parser.add_argument("--lauf", metavar="DATEI", help="alles je Frage speichern")
    parser.add_argument("--vergleiche", nargs=2, metavar=("ALT", "NEU"),
                        help="zwei Läufe je Frage vergleichen")
    args = parser.parse_args()
    faelle = lade_faelle()
    if args.vergleiche:  # Neu in 6.7: ohne Modell
        zeige_vergleich(*args.vergleiche, faelle)
        return
    if not (args.referenz or args.lauf) and not REFERENZ.exists():
        raise SystemExit("Erst eine Referenz anlegen: uv run python schranke.py --referenz")
    gruendlich = args.referenz or args.lauf or not args.schnell  # beide Stufen

    assistent = Assistent()
    jetzt = {}
    for n, fall in enumerate(faelle, 1):
        jetzt[fall["frage"]] = pruefe(assistent, fall, gruendlich, voll=bool(args.lauf))
        print(f"\r{n} von {len(faelle)} Fragen geprüft", end="", flush=True)
    print()
    for pruefung in PRUEFUNGEN:
        werte = [e[pruefung] for e in jetzt.values() if pruefung in e]
        if werte:
            print(f"{pruefung}: {sum(werte)} von {len(werte)} bestanden")

    if args.lauf:  # Neu in 6.7: für fehlersuche.py und --vergleiche
        text = json.dumps(jetzt, ensure_ascii=False, indent=1)
        Path(args.lauf).write_text(text, encoding="utf-8")
        print(f"Lauf gespeichert: {args.lauf}")
        if not args.referenz:  # mit --referenz beides aus einem Durchgang
            return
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
        print(f"{pruefung}: {anzeige(frage, faelle)}")
        print(f"  vorher: {referenz[frage][feld]}")
        print(f"  jetzt:  {jetzt[frage][feld]}")
    sys.exit(1)  # Exit-Code 1 heißt: nicht bestanden


if __name__ == "__main__":
    main()
