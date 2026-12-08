"""Neu in 7.4: Die Messung ohne und mit CRAG, mehrere Läufe je Variante.

uv run python messen.py lauf ohne --laeufe 3    wie die Schranke aus 6.3
uv run python messen.py lauf hand --laeufe 3    mit crag.py
uv run python messen.py lauf graph              mit graph.py
uv run python messen.py vergleich ohne hand     Frage für Frage, dazu ein Bootstrap
"""
import argparse
import hashlib
import io
import json
import sys
import time
from contextlib import redirect_stderr
from pathlib import Path

import numpy as np

from assistent import NICHT_DA, nummeriert
from spur import Spur

HIER = Path(__file__).parent
TESTSET = HIER / "testset.jsonl"
MESSUNG = HIER / "messung"  # dein Stand mit deinem Modell, darum nicht im Repository
PRUEFUNGEN = ("suche", "antwort")
SCHRITTE = ("prüfen", "breiter", "umformulieren")  # je Span ein Modellaufruf
WEGE = ("ohne", "erste", "breiter", "neu", "rückfall")
NEUE_ART = "andere Wörter"
CODE = {"ohne": ["assistent.py"], "hand": ["assistent.py", "crag.py"],  # sucht und prüft
        "graph": ["assistent.py", "crag.py", "graph.py"]}


def lies_jsonl(pfad=TESTSET):
    """Testset oder Lauf: eine Zeile, ein Dictionary. Leere Zeilen zählen nicht."""
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    return [json.loads(z) for z in zeilen if z.strip()]


def pruefe_fall(assistent, fall, finde):
    """Ein Testfall wie in der Schranke aus 6.3, dazu Weg, Modellaufrufe und Zeit."""
    spur = Spur()
    beginn = time.perf_counter()
    with redirect_stderr(io.StringIO()) as meldungen:  # Meldungen kommen ins Ergebnis
        stuecke, weg = finde(fall["frage"], spur)
        text, _ = assistent.entscheide(fall["frage"], nummeriert(stuecke), spur)
    sekunden = time.perf_counter() - beginn
    gefunden = [f"{s.quelle}#{s.abschnitte[0]}" for s in stuecke]
    e = {"frage": fall["frage"], "art": fall["art"], "bekannt": fall.get("bekannt", False),
         "gefunden": gefunden}
    if fall["quellen"]:
        e["suche"] = bool(set(gefunden) & set(fall["quellen"]))
        e["antwort"] = all(w.casefold() in text.casefold() for w in fall["stichworte"])
    else:
        e["antwort"] = text == NICHT_DA
    e.update(text=text, weg=weg, aufrufe=sum(s["name"] in SCHRITTE for s in spur.spans),
             sekunden=round(sekunden, 2), meldungen=meldungen.getvalue().splitlines())
    return e


def mehrheit(werte):
    return 2 * sum(werte) > len(werte)


def urteil(ohne, mit):
    """Die Regel je Frage: besser oder schlechter nur, wenn die Mehrheit kippt."""
    vorher, nachher = mehrheit(ohne), mehrheit(mit)
    if vorher and not nachher:
        return "schlechter"
    if nachher and not vorher:
        return "besser"
    return "wackelt" if len(set(ohne) | set(mit)) > 1 else "gleich"


def bootstrap(alt, neu, anzahl=10_000):
    """Wie in 4.5, auf 0 und 1: der Bereich des Unterschieds in 95 von 100 Ziehungen."""
    diff = np.asarray(neu, dtype=float) - np.asarray(alt, dtype=float)
    rng = np.random.default_rng(0)
    ziehungen = rng.integers(0, len(diff), size=(anzahl, len(diff)))  # mit Zurücklegen
    unten, oben = np.percentile(diff[ziehungen].mean(axis=1), [2.5, 97.5])
    return float(unten), float(oben)


def bootstrap_urteil(unten, oben):
    if unten == oben == 0:
        return "kein Unterschied"
    return "hält" if unten > 0 or oben < 0 else "kann Zufall sein"


def werte(laeufe, pruefung):
    """Je Frage die Ergebnisse aller Läufe für eine Prüfung, nur wo es sie gibt."""
    je_frage = {}
    for lauf in laeufe:
        for e in lauf:
            if pruefung in e:
                je_frage.setdefault(e["frage"], []).append(e[pruefung])
    return je_frage


def gruppen(lauf):
    """Die Zeilen der Tabelle: je Art, dazu bekannte Fehltreffer und neue Fragen."""
    g = {}
    for e in lauf:
        g.setdefault(e["art"], []).append(e["frage"])
    g["bekannte Fehltreffer"] = [e["frage"] for e in lauf if e["bekannt"]]
    g["neue Fragen"] = [e["frage"] for e in lauf
                        if e["art"] == NEUE_ART and not e["bekannt"]]
    return g


def bestanden(laeufe, pruefung, fragen):
    """Wie viele Fragen nach Mehrheit bestehen, als „3/5“; ohne Prüfung „–“."""
    je_frage = werte(laeufe, pruefung)
    mit = [mehrheit(je_frage[f]) for f in fragen if f in je_frage]
    return f"{sum(mit)}/{len(mit)}" if mit else "–"


def sekunden(laeufe, fragen):
    zeiten = [e["sekunden"] for lauf in laeufe for e in lauf if e["frage"] in fragen]
    return f"{np.mean(zeiten):.1f}" if zeiten else "–"


def tabelle(ohne_laeufe, mit_laeufe):
    zeilen = [f"{'Gruppe':<22}{'Anzahl':>6}  {'Suche ohne → mit':<17}  "
              f"{'Antwort ohne → mit':<19}  Sekunden ohne → mit"]
    for name, fragen in gruppen(mit_laeufe[0]).items():
        spalten = [f"{bestanden(ohne_laeufe, p, fragen)} → "
                   f"{bestanden(mit_laeufe, p, fragen)}" for p in PRUEFUNGEN]
        zeit = f"{sekunden(ohne_laeufe, fragen)} → {sekunden(mit_laeufe, fragen)}"
        zeilen.append(f"{name:<22}{len(fragen):>6}  {spalten[0]:<17}  {spalten[1]:<19}  "
                      f"{zeit}")
    return "\n".join(zeilen)


def wege(laeufe):
    """Wie oft jeder Weg vorkam und wie oft die Suche danach bestand."""
    alle = [e for lauf in laeufe for e in lauf]
    zeilen = []
    for weg in WEGE:
        faelle = [e for e in alle if e["weg"] == weg]
        if faelle:
            suche = [e["suche"] for e in faelle if "suche" in e]
            zeilen.append(f"{weg:<10}{len(faelle):>4} mal, Suche danach bestanden "
                          f"{sum(suche)} von {len(suche)}")
    aufrufe, zeiten = [e["aufrufe"] for e in alle], [e["sekunden"] for e in alle]
    zeilen.append(f"Modellaufrufe zum Prüfen je Frage: Mittel {np.mean(aufrufe):.1f}, "
                  f"höchstens {max(aufrufe)}")
    zeilen.append(f"Sekunden je Frage: Mittel {np.mean(zeiten):.1f}, "
                  f"höchstens {max(zeiten):.1f}")
    return "\n".join(zeilen)


def finde_fuer(variante, assistent):
    """finde(frage, spur) -> (stuecke, weg) für jede Variante."""
    if variante == "ohne":
        return lambda frage, spur: (assistent.finde(frage, spur), "ohne")
    if variante == "hand":
        from crag import finde_geprueft

        return lambda frage, spur: finde_geprueft(assistent, frage, spur)
    from graph import baue_graph, finde_im_graph

    graph = baue_graph(assistent)
    return lambda frage, spur: finde_im_graph(graph, frage, spur)


def pruefsumme(pfad=TESTSET):
    return hashlib.md5(pfad.read_bytes()).hexdigest()


def fingerabdruck(variante):
    """Prüfsumme über den Code der Variante: Läufe mit anderem Code mischen sich nicht."""
    md5 = hashlib.md5()
    for name in CODE[variante]:
        md5.update((HIER / name).read_bytes())
    return md5.hexdigest()


def lauf(variante, anzahl):
    from assistent import Assistent

    assistent = Assistent()
    finde = finde_fuer(variante, assistent)
    faelle, summe, code = lies_jsonl(), pruefsumme(), fingerabdruck(variante)
    MESSUNG.mkdir(exist_ok=True)
    for _ in range(anzahl):
        n = 1
        while (MESSUNG / f"{variante}-{n}.jsonl").exists():  # die nächste freie Nummer
            n += 1
        ergebnisse = []
        for i, fall in enumerate(faelle, 1):
            print(f"\r{variante}-{n}: {i} von {len(faelle)} Fragen", end="", flush=True)
            e = pruefe_fall(assistent, fall, finde)
            ergebnisse.append({**e, "variante": variante, "testset": summe, "code": code})
        text = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in ergebnisse)
        (MESSUNG / f"{variante}-{n}.jsonl").write_text(text, encoding="utf-8")
        print()


def lies_laeufe(variante):
    pfade = sorted(MESSUNG.glob(f"{variante}-*.jsonl"))
    if not pfade:
        sys.exit(f"Keine Läufe für {variante} in {MESSUNG.name}/")
    return [lies_jsonl(p) for p in pfade]


def vergleich(a, b):
    ohne, mit = lies_laeufe(a), lies_laeufe(b)
    if len({e["testset"] for lauf in ohne + mit for e in lauf}) > 1:
        sys.exit("Verschiedene Testsets: diese Läufe sind nicht vergleichbar")
    for name, laeufe in ((a, ohne), (b, mit)):
        if len({e.get("code") for lauf in laeufe for e in lauf}) > 1:
            sys.exit(f"Verschiedene Code-Stände in den Läufen von {name}: "
                     "alte Läufe in einen Unterordner verschieben")
    print(f"{a}: {len(ohne)} Läufe, {b}: {len(mit)} Läufe\n")
    print(tabelle(ohne, mit), "\n")
    print(f"Wege mit {b}:\n{wege(mit)}\n")
    for pruefung in PRUEFUNGEN:
        vorher, nachher = werte(ohne, pruefung), werte(mit, pruefung)
        fragen = [f for f in vorher if f in nachher]
        urteile = {f: urteil(vorher[f], nachher[f]) for f in fragen}
        anzahl = {u: list(urteile.values()).count(u)
                  for u in ("besser", "schlechter", "wackelt", "gleich")}
        print(f"{pruefung}: " + "  ".join(f"{u} {n}" for u, n in anzahl.items()))
        for f, u in urteile.items():
            if u in ("schlechter", "wackelt"):
                print(f"  {u}: {f}")
        alt = np.array([mehrheit(vorher[f]) for f in fragen], dtype=float)
        neu = np.array([mehrheit(nachher[f]) for f in fragen], dtype=float)
        unten, oben = bootstrap(alt, neu)
        print(f"  nach Mehrheit {alt.mean():.2f} -> {neu.mean():.2f}: 95 % zwischen "
              f"{unten:+.2f} und {oben:+.2f}, {bootstrap_urteil(unten, oben)}\n")


def main():
    parser = argparse.ArgumentParser()
    befehle = parser.add_subparsers(dest="befehl", required=True)
    p = befehle.add_parser("lauf")
    p.add_argument("variante", choices=["ohne", "hand", "graph"])
    p.add_argument("--laeufe", type=int, default=1)
    p = befehle.add_parser("vergleich")
    p.add_argument("varianten", nargs=2)
    args = parser.parse_args()
    if args.befehl == "lauf":
        lauf(args.variante, args.laeufe)
    else:
        vergleich(*args.varianten)


if __name__ == "__main__":
    main()
