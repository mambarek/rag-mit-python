"""Neu in 7.5: die Messung von vier Varianten, mehrere Läufe je Variante.

uv run python messen.py lauf einmal --laeufe 3       Graph aus 7.4, wie bisher
uv run python messen.py lauf mehrstufig --laeufe 3   immer die Schleife
uv run python messen.py lauf router --laeufe 3       der Router entscheidet
uv run python messen.py lauf ohne_index --laeufe 3   der Agent ohne Index
uv run python messen.py vergleich einmal router      Frage für Frage, dazu ein Bootstrap
"""
import argparse
import collections
import hashlib
import io
import json
import os
import sys
import time
from contextlib import redirect_stderr
from pathlib import Path

import numpy as np

from assistent import NICHT_DA
from mehrstufig import HINWEIS
from spur import Spur

HIER = Path(__file__).parent
TESTSET = HIER / "testset.jsonl"
MESSUNG = HIER / "messung"  # dein Stand mit deinem Modell, darum nicht im Repository
PRUEFUNGEN = ("suche", "beide", "antwort")
MODELLAUFRUFE = ("einordnen", "prüfen", "breiter", "umformulieren", "nachfassen", "modell")
WEGE = ("keine", "einfach", "mehrstufig")
ECHO = "Was muss noch im Handbuch nachgeschlagen werden"  # der Prompt als Folgefrage
VARIANTEN = ("einmal", "mehrstufig", "router", "ohne_index")
GRAPH = ["assistent.py", "crag.py", "graph.py", "mehrstufig.py", "messen.py"]
CODE = {"einmal": GRAPH, "mehrstufig": GRAPH, "router": GRAPH,  # was je Variante läuft
        "ohne_index": ["assistent.py", "dokument.py", "indexieren.py", "ohne_index.py",
                       "messen.py"]}


def lies_jsonl(pfad=TESTSET):
    """Testset oder Lauf: eine Zeile, ein Dictionary. Leere Zeilen zählen nicht."""
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    return [json.loads(z) for z in zeilen if z.strip()]


def pruefe_fall(fall, beantworte):
    """Ein Testfall: suche, beide, antwort, dazu Weg, Schritte, Modellaufrufe und Zeit."""
    spur, fehler = Spur(), None
    beginn = time.perf_counter()
    with redirect_stderr(io.StringIO()) as meldungen:  # Meldungen kommen ins Ergebnis
        try:
            text, stuecke, info = beantworte(fall["frage"], spur)
        except Exception as e:  # ein Fehler zählt als nicht bestanden, der Lauf geht weiter
            text, stuecke, info, fehler = "", [], {}, repr(e)
    sekunden = time.perf_counter() - beginn
    gefunden = [f"{s.quelle}#{s.abschnitte[0]}" for s in stuecke]
    e = {"frage": fall["frage"], "art": fall["art"], "bekannt": fall.get("bekannt", False),
         "aus_probe": fall.get("aus_probe"), "gefunden": gefunden}
    if fall["quellen"]:
        e["suche"] = bool(set(gefunden) & set(fall["quellen"]))
        if len(fall["quellen"]) > 1:  # alle Quellen gefunden, meist sind es zwei
            e["beide"] = set(fall["quellen"]) <= set(gefunden)
        e["antwort"] = all(w.casefold() in text.casefold() for w in fall["stichworte"])
    else:
        e["antwort"] = text in (NICHT_DA, HINWEIS)
    schritte = info.get("schritte", [])
    folgefragen = [frage for frage, _ in schritte[1:]]
    aufrufe = sum(s["name"] in MODELLAUFRUFE for s in spur.spans) + info.get("aufrufe", 0)
    e.update(text=text, laenge=len(text), weg=info.get("weg", ""), schritte=len(schritte),
             teilantworten=info.get("teilantworten", 0), folgefragen=folgefragen,
             echo=sum(f.startswith(ECHO) for f in folgefragen), aufrufe=aufrufe,
             gelesen=info.get("gelesen"), sekunden=round(sekunden, 2),
             ungueltig=sum(bool(s["daten"].get("ungueltig")) for s in spur.spans),
             fehler=fehler, meldungen=meldungen.getvalue().splitlines())
    return e


def mehrheit(werte):
    return 2 * sum(werte) > len(werte)


def urteil(alt, neu):
    """Die Regel je Frage: besser oder schlechter nur, wenn die Mehrheit kippt."""
    vorher, nachher = mehrheit(alt), mehrheit(neu)
    if vorher and not nachher:
        return "schlechter"
    if nachher and not vorher:
        return "besser"
    return "wackelt" if len(set(alt) | set(neu)) > 1 else "gleich"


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


def werte(laeufe, schluessel):
    """Je Frage die Werte aller Läufe, nur wo es sie gibt."""
    je_frage = {}
    for lauf in laeufe:
        for e in lauf:
            if schluessel in e:
                je_frage.setdefault(e["frage"], []).append(e[schluessel])
    return je_frage


def gruppen(lauf):
    """Die Zeilen der Tabelle: je Art, die neuen Arten getrennt nach Probe und neu,
    dazu die bekannten Fehltreffer aus 7.4."""
    g = {}
    for e in lauf:
        g.setdefault(e["art"], []).append(e["frage"])
    for e in lauf:
        if e["aus_probe"] is not None:
            name = f"{e['art']} ({'Probe' if e['aus_probe'] else 'neu'})"
            g.setdefault(name, []).append(e["frage"])
    g["bekannte Fehltreffer"] = [e["frage"] for e in lauf if e["bekannt"]]
    return g


def teilmengen(lauf):
    """Für die Kriterien: alle, die bisherigen aus 7.4, die Ketten, die neuen Ketten."""
    return {"alle": [e["frage"] for e in lauf],
            "bisher (aus 7.4)": [e["frage"] for e in lauf if e["aus_probe"] is None],
            "kette": [e["frage"] for e in lauf if e["art"] == "kette"],
            "kette (neu)": [e["frage"] for e in lauf
                            if e["art"] == "kette" and e["aus_probe"] is False]}


def urteile(alt, neu, pruefung, fragen):
    """Die Regel je Frage und der Bootstrap, nur über diese Fragen."""
    vorher, nachher = werte(alt, pruefung), werte(neu, pruefung)
    fragen = [f for f in fragen if f in vorher and f in nachher]
    if not fragen:
        return f"{pruefung}: –"
    je_frage = {f: urteil(vorher[f], nachher[f]) for f in fragen}
    anzahl = {u: list(je_frage.values()).count(u)
              for u in ("besser", "schlechter", "wackelt", "gleich")}
    zeilen = [f"{pruefung}: " + "  ".join(f"{u} {n}" for u, n in anzahl.items())]
    zeilen += [f"  {u}: {f}" for f, u in je_frage.items() if u != "gleich"]
    a = np.array([mehrheit(vorher[f]) for f in fragen], dtype=float)
    b = np.array([mehrheit(nachher[f]) for f in fragen], dtype=float)
    unten, oben = bootstrap(a, b)
    zeilen.append(f"  nach Mehrheit {a.mean():.2f} -> {b.mean():.2f}: 95 % zwischen "
                  f"{unten:+.2f} und {oben:+.2f}, {bootstrap_urteil(unten, oben)}\n")
    return "\n".join(zeilen)


def bestanden(laeufe, pruefung, fragen):
    """Wie viele Fragen nach Mehrheit bestehen, als „3/5“; ohne Prüfung „–“."""
    je_frage = werte(laeufe, pruefung)
    mit = [mehrheit(je_frage[f]) for f in fragen if f in je_frage]
    return f"{sum(mit)}/{len(mit)}" if mit else "–"


def mittel(laeufe, schluessel, fragen):
    zahlen = [e[schluessel] for lauf in laeufe for e in lauf if e["frage"] in fragen]
    return f"{np.mean(zahlen):.1f}" if zahlen else "–"


def tabelle(a_laeufe, b_laeufe):
    spalten = ("Suche", "Beide", "Antwort", "Sekunden", "Aufrufe")
    zeilen = [f"{'Gruppe':<24}{'Anzahl':>6}  " + "  ".join(f"{s:<13}" for s in spalten)]
    for name, fragen in gruppen(b_laeufe[0]).items():
        paare = [f"{bestanden(a_laeufe, p, fragen)} → {bestanden(b_laeufe, p, fragen)}"
                 for p in PRUEFUNGEN]
        paare += [f"{mittel(a_laeufe, s, fragen)} → {mittel(b_laeufe, s, fragen)}"
                  for s in ("sekunden", "aufrufe")]
        zellen = "  ".join(f"{w:<13}" for w in paare)
        zeilen.append(f"{name:<24}{len(fragen):>6}  {zellen}")
    return "\n".join(zeilen)


def kosten(laeufe):
    """Was die Variante kostet und was die Stichwortprüfung nicht sieht."""
    alle = [e for lauf in laeufe for e in lauf]
    zeilen = []
    for name in ("sekunden", "aufrufe", "schritte", "teilantworten", "laenge"):
        zahlen = [e[name] for e in alle]
        zeilen.append(f"{name:<14} Mittel {np.mean(zahlen):6.1f}, höchstens {max(zahlen)}")
    echo = sum(e["echo"] for e in alle)
    zeilen.append(f"{'echo':<14} {echo} Folgefragen waren der Prompt")
    ungueltig = sum(e["ungueltig"] for e in alle)
    fehler = sum(e["fehler"] is not None for e in alle)
    zeilen.append(f"{'ungültig':<14} {ungueltig} Modellantworten ohne gültiges JSON")
    zeilen.append(f"{'fehler':<14} {fehler} Fragen mit Fehler (zählen als nicht bestanden)")
    gelesen = [e["gelesen"] for e in alle if e["gelesen"] is not None]
    if gelesen:
        zeilen.append(f"{'gelesen':<14} Mittel {np.mean(gelesen):6.1f}, höchstens "
                      f"{max(gelesen)}, nichts gelesen {gelesen.count(0)} mal")
    return "\n".join(zeilen)


def bei_keine(laeufe):
    """Fragen mit Handbuchbezug, die der Router auf keine schickt: nach Mehrheit und in
    irgendeinem Lauf."""
    arten = {e["frage"]: e["art"] for e in laeufe[0]}
    je_frage = werte(laeufe, "weg")
    mit = [f for f in je_frage if arten[f] != "ohne Handbuch"]
    nach_mehrheit = [f for f in mit if mehrheit([w == "keine" for w in je_frage[f]])]
    return nach_mehrheit, [f for f in mit if "keine" in je_frage[f]]


def router_tabelle(laeufe):
    """Art × Weg: wohin der Router die Fragen schickt, je Frage der häufigste Weg."""
    je_frage = werte(laeufe, "weg")
    zaehler = collections.defaultdict(collections.Counter)
    for e in laeufe[0]:
        haeufigster = collections.Counter(je_frage[e["frage"]]).most_common(1)[0][0]
        zaehler[e["art"]][haeufigster] += 1
    zeilen = [f"{'Art':<16}" + "".join(f"{w:>12}" for w in WEGE)]
    for art, z in zaehler.items():
        zeilen.append(f"{art:<16}" + "".join(f"{z[w]:>12}" for w in WEGE))
    return "\n".join(zeilen)


def beantworter(variante):
    """beantworte(frage, spur) -> (text, stuecke, info) für jede Variante."""
    if variante == "ohne_index":
        from ohne_index import OhneIndex, beantworte

        assistent = OhneIndex()  # lädt keinen Index
        return lambda frage, spur: beantworte(assistent, frage, spur)
    from assistent import Assistent
    from mehrstufig import baue_graph, beantworte

    graph = baue_graph(Assistent(), router=variante == "router")
    weg = {"einmal": "einfach", "mehrstufig": "mehrstufig", "router": ""}[variante]
    return lambda frage, spur: beantworte(graph, frage, spur, weg)


def pruefsumme(pfad=TESTSET):
    return hashlib.md5(pfad.read_bytes()).hexdigest()


def fingerabdruck(variante):
    """Prüfsumme über den Code der Variante: Läufe mit anderem Code mischen sich nicht."""
    md5 = hashlib.md5()
    for name in CODE[variante]:
        md5.update((HIER / name).read_bytes())
    return md5.hexdigest()


def lauf(variante, anzahl):
    beantworte = beantworter(variante)
    faelle, summe, code = lies_jsonl(), pruefsumme(), fingerabdruck(variante)
    MESSUNG.mkdir(exist_ok=True)
    for _ in range(anzahl):
        n = 1
        while (MESSUNG / f"{variante}-{n}.jsonl").exists():  # die nächste freie Nummer
            n += 1
        ergebnisse = []
        for i, fall in enumerate(faelle, 1):
            print(f"\r{variante}-{n}: {i} von {len(faelle)} Fragen", end="", flush=True)
            e = pruefe_fall(fall, beantworte)
            ergebnisse.append({**e, "variante": variante, "testset": summe, "code": code,
                               "modell": os.environ.get("LLM_MODEL")})
        text = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in ergebnisse)
        (MESSUNG / f"{variante}-{n}.jsonl").write_text(text, encoding="utf-8")
        print()


def lies_laeufe(variante):
    pfade = sorted(MESSUNG.glob(f"{variante}-*.jsonl"))
    if not pfade:
        sys.exit(f"Keine Läufe für {variante} in {MESSUNG.name}/")
    return [lies_jsonl(p) for p in pfade]


def vergleich(a, b):
    alt, neu = lies_laeufe(a), lies_laeufe(b)
    if len({e["testset"] for lauf in alt + neu for e in lauf}) > 1:
        sys.exit("Verschiedene Testsets: diese Läufe sind nicht vergleichbar")
    if len({e.get("modell") for lauf in alt + neu for e in lauf}) > 1:
        sys.exit("Verschiedene Modelle: diese Läufe sind nicht vergleichbar")
    for name, laeufe in ((a, alt), (b, neu)):
        if len({e.get("code") for lauf in laeufe for e in lauf}) > 1:
            sys.exit(f"Verschiedene Code-Stände in den Läufen von {name}: "
                     "alte Läufe in einen Unterordner verschieben")
    print(f"{a}: {len(alt)} Läufe, {b}: {len(neu)} Läufe\n")
    print(tabelle(alt, neu), "\n")
    for name, laeufe in ((a, alt), (b, neu)):
        print(f"Kosten {name}:\n{kosten(laeufe)}\n")
    if b == "router":
        print(f"Router, Art × Weg:\n{router_tabelle(neu)}\n")
        nach_mehrheit, irgendeiner = bei_keine(neu)
        print(f"Fragen mit Handbuchbezug bei „keine“: {len(nach_mehrheit)} nach Mehrheit, "
              f"{len(irgendeiner)} in irgendeinem Lauf")
        for f in irgendeiner:
            print(f"  {'Mehrheit' if f in nach_mehrheit else 'einmal  '}: {f}")
        print()
    for name, fragen in teilmengen(neu[0]).items():
        print(f"== {name} ({len(fragen)} Fragen)")
        for pruefung in PRUEFUNGEN:
            print(urteile(alt, neu, pruefung, fragen))


def main():
    parser = argparse.ArgumentParser()
    befehle = parser.add_subparsers(dest="befehl", required=True)
    p = befehle.add_parser("lauf")
    p.add_argument("variante", choices=VARIANTEN)
    p.add_argument("--laeufe", type=int, default=1)
    p = befehle.add_parser("vergleich")
    p.add_argument("varianten", nargs=2, choices=VARIANTEN)
    args = parser.parse_args()
    if args.befehl == "lauf":
        lauf(args.variante, args.laeufe)
    else:
        vergleich(*args.varianten)


if __name__ == "__main__":
    main()
