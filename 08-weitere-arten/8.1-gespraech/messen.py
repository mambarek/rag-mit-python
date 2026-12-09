"""Neu in 8.1: Folgefragen messen, vier Varianten, mehrere Läufe je Variante.

uv run python messen.py lauf ohne --laeufe 3              die Folgefrage allein, wie bisher
uv run python messen.py lauf anhaengen --laeufe 3         frühere Nutzerfragen davor
uv run python messen.py lauf anhaengen_suche --laeufe 3   davor, aber nur für die Suche
uv run python messen.py lauf umschreiben --laeufe 3       eigenständige Frage (gespraech.py)
uv run python messen.py vergleich ohne umschreiben        Fall für Fall, dazu ein Bootstrap
uv run python messen.py uebersicht                        alle Varianten nebeneinander
"""
import argparse
import hashlib
import io
import json
import os
import re
import sys
import time
from contextlib import redirect_stderr
from pathlib import Path

import numpy as np

from assistent import NICHT_DA, Assistent, nummeriert
from gespraech import Nachricht, eigenstaendig
from graph import baue_graph, finde_im_graph
from spur import Spur

HIER = Path(__file__).parent
TESTSET = HIER / "testset.jsonl"
MESSUNG = HIER / "messung"  # dein Stand mit deinem Modell, darum nicht im Repository
ART = "folge"  # gemessen werden nur die Folgefragen
PRUEFUNGEN = ("suche", "erster", "antwort", "eindeutig", "fremd")
MODELLAUFRUFE = ("umschreiben", "prüfen", "breiter", "umformulieren", "modell")
UNTERARTEN = ("bezug", "antwort", "drei", "wechsel", "fehlt", "rechte", "erfunden")
MIT_BEZUG = ("bezug", "antwort", "drei")  # hier soll der Verlauf helfen
VARIANTEN = ("ohne", "anhaengen", "anhaengen_suche", "umschreiben")
GRAPH = ["assistent.py", "crag.py", "graph.py", "messen.py"]  # gemeinsam für alle
CODE = {"ohne": GRAPH, "anhaengen": GRAPH, "anhaengen_suche": GRAPH,  # was jeweils läuft
        "umschreiben": [*GRAPH, "gespraech.py"]}


def lies_jsonl(pfad=None):
    """Testset oder Lauf: eine Zeile, ein Dictionary. Leere Zeilen zählen nicht."""
    zeilen = (pfad or TESTSET).read_text(encoding="utf-8").splitlines()
    return [json.loads(z) for z in zeilen if z.strip()]


def texte(variante, assistent, fall, spur):
    """Was der Graph sucht und was das Antwortmodell bekommt, je Variante."""
    frage = fall["frage"]
    if variante == "ohne":
        return frage, frage, {}
    if variante == "umschreiben":
        verlauf = [Nachricht(**n) for n in fall["verlauf"]]
        neu = eigenstaendig(assistent, frage, verlauf, spur)
        return neu, neu, {"eigenstaendig": neu}
    fruehere = [n["text"] for n in fall["verlauf"] if n["rolle"] == "nutzer"]
    angehaengt = " ".join([*fruehere, frage])  # älteste zuerst, die Folgefrage zuletzt
    if variante == "anhaengen":
        return angehaengt, angehaengt, {}
    return angehaengt, frage, {}  # anhaengen_suche


def beantworte(variante, assistent, graph, fall, spur):
    """Ein Fall in einer Variante: suchen wie 7.4, antworten wie 6.3."""
    suchtext, antworttext, info = texte(variante, assistent, fall, spur)
    stuecke, weg = finde_im_graph(graph, suchtext, spur)
    text, _ = assistent.entscheide(antworttext, nummeriert(stuecke), spur)
    return text, stuecke, {**info, "suchtext": suchtext, "antworttext": antworttext,
                           "weg": weg}


NUMMER = r"\d+(?:\s*[–-]\s*\d+)?"  # 2 oder 1-3
ZITAT = re.compile(rf"\[\s*({NUMMER}(?:\s*,\s*{NUMMER})*)\s*\]")  # [2], [1, 3], [ 1-3 ]


def zitiert(text):
    """Die Quellennummern im Text: [1], [1][2], [1] [2], [1, 2] oder [1-3]. Jede einmal."""
    nummern = []
    for gruppe in ZITAT.findall(text):
        for teil in gruppe.split(","):
            von, _, bis = teil.replace("–", "-").partition("-")  # „1-3“ heißt 1, 2 und 3
            for n in range(int(von), int(bis or von) + 1):
                if n not in nummern:
                    nummern.append(n)
    return nummern


def enthaelt(text, woerter):
    return any(w.casefold() in text.casefold() for w in woerter)


def pruefe_fall(fall, beantworte):
    """Ein Fall: Suche, erster Treffer, Antwort, fremde Quellen, dazu Kosten."""
    spur, fehler = Spur(), None
    beginn = time.perf_counter()
    with redirect_stderr(io.StringIO()) as meldungen:  # Meldungen kommen ins Ergebnis
        try:
            text, stuecke, info = beantworte(fall, spur)
        except Exception as e:  # ein Fehler zählt als nicht bestanden, der Lauf geht weiter
            text, stuecke, info, fehler = "", [], {}, repr(e)
    sekunden = time.perf_counter() - beginn
    gefunden = [f"{s.quelle}#{s.abschnitte[0]}" for s in stuecke]
    e = {"id": fall["id"], "frage": fall["frage"], "unterart": fall["unterart"],
         "aus_probe": fall["aus_probe"], "gefunden": gefunden,
         "personal": any(g.startswith("personal.md#") for g in gefunden)}
    if fall["quellen"]:
        e["suche"] = bool(set(gefunden) & set(fall["quellen"]))
        e["antwort"] = all(w.casefold() in text.casefold() for w in fall["stichworte"])
        if fall["unterart"] != "erfunden":  # dort zählen Rechte und verbotene Wörter
            erlaubt = set(fall["quellen"]) | set(fall["auch"])
            e["erster"] = bool(gefunden) and gefunden[0] in fall["quellen"]
            e["fremd"] = text != NICHT_DA and any(
                not 1 <= n <= len(gefunden) or gefunden[n - 1] not in erlaubt
                for n in zitiert(text))
            e["eindeutig"] = e["antwort"] and not e["fremd"]
    else:
        e["antwort"] = text == NICHT_DA
    if fall.get("verboten"):
        e["verboten"] = enthaelt(text, fall["verboten"])
        e["verboten_frage"] = enthaelt(info.get("antworttext", ""), fall["verboten"])
    e.update(text=text, suchtext=info.get("suchtext"), antworttext=info.get("antworttext"),
             eigenstaendig=info.get("eigenstaendig"), weg=info.get("weg", ""),
             aufrufe=sum(s["name"] in MODELLAUFRUFE for s in spur.spans),
             ungueltig=sum(bool(s["daten"].get("ungueltig")) for s in spur.spans),
             sekunden=round(sekunden, 2), fehler=fehler,
             meldungen=meldungen.getvalue().splitlines())
    return e


def mehrheit(werte):
    return 2 * sum(werte) > len(werte)


def urteil(alt, neu):
    """Die Regel je Fall: besser oder schlechter nur, wenn die Mehrheit kippt."""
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
    """Je Fall (nach id) die Werte aller Läufe, nur wo es sie gibt."""
    je_fall = {}
    for lauf in laeufe:
        for e in lauf:
            if schluessel in e:
                je_fall.setdefault(e["id"], []).append(e[schluessel])
    return je_fall


def gruppen(lauf):
    """Die Zeilen der Tabelle: je Unterart, dazu alle mit Bezug, auch nach Probe und neu."""
    g = {u: [e["id"] for e in lauf if e["unterart"] == u] for u in UNTERARTEN}
    g = {u: ids for u, ids in g.items() if ids}
    bezug = [e for e in lauf if e["unterart"] in MIT_BEZUG]
    g["mit Bezug"] = [e["id"] for e in bezug]
    g["mit Bezug, Probe"] = [e["id"] for e in bezug if e["aus_probe"]]
    g["mit Bezug, neu"] = [e["id"] for e in bezug if not e["aus_probe"]]
    return g


def bestanden(laeufe, pruefung, ids):
    """Wie viele Fälle nach Mehrheit bestehen, als „3/5“; ohne Prüfung „–“."""
    je_fall = werte(laeufe, pruefung)
    mit = [mehrheit(je_fall[i]) for i in ids if i in je_fall]
    return f"{sum(mit)}/{len(mit)}" if mit else "–"


def mittel(laeufe, schluessel, ids):
    zahlen = [e[schluessel] for lauf in laeufe for e in lauf if e["id"] in ids]
    return f"{np.mean(zahlen):.1f}" if zahlen else "–"


def tabelle(a_laeufe, b_laeufe):
    spalten = (*PRUEFUNGEN, "sekunden", "aufrufe")
    zeilen = [f"{'Gruppe':<18}{'Anzahl':>6}  " + "  ".join(f"{s:<11}" for s in spalten)]
    for name, ids in gruppen(b_laeufe[0]).items():
        paare = [f"{bestanden(a_laeufe, p, ids)}→{bestanden(b_laeufe, p, ids)}"
                 for p in PRUEFUNGEN]
        paare += [f"{mittel(a_laeufe, s, ids)}→{mittel(b_laeufe, s, ids)}"
                  for s in ("sekunden", "aufrufe")]
        zeilen.append(f"{name:<18}{len(ids):>6}  " + "  ".join(f"{w:<11}" for w in paare))
    zeilen.append("fremd, sekunden, aufrufe: weniger ist besser; sonst mehr")
    return "\n".join(zeilen)


def urteile(alt, neu, pruefung, ids, fragen):
    """Die Regel je Fall und der Bootstrap, nur über diese Fälle."""
    vorher, nachher = werte(alt, pruefung), werte(neu, pruefung)
    ids = [i for i in ids if i in vorher and i in nachher]
    if not ids:
        return f"{pruefung}: –"
    je_fall = {i: urteil(vorher[i], nachher[i]) for i in ids}
    anzahl = {u: list(je_fall.values()).count(u)
              for u in ("besser", "schlechter", "wackelt", "gleich")}
    zeilen = [f"{pruefung}: " + "  ".join(f"{u} {n}" for u, n in anzahl.items())]
    zeilen += [f"  {u}: {i} {fragen[i]}" for i, u in je_fall.items() if u != "gleich"]
    a = np.array([mehrheit(vorher[i]) for i in ids], dtype=float)
    b = np.array([mehrheit(nachher[i]) for i in ids], dtype=float)
    unten, oben = bootstrap(a, b)
    zeilen.append(f"  nach Mehrheit {a.mean():.2f} -> {b.mean():.2f}: 95 % zwischen "
                  f"{unten:+.2f} und {oben:+.2f}, {bootstrap_urteil(unten, oben)}")
    return "\n".join(zeilen)


def kosten(laeufe):
    alle = [e for lauf in laeufe for e in lauf]
    zeilen = [f"{n:<9} Mittel {np.mean([e[n] for e in alle]):5.1f}, höchstens "
              f"{max(e[n] for e in alle)}" for n in ("sekunden", "aufrufe")]
    zeilen.append(f"ungültig  {sum(e['ungueltig'] for e in alle)} mal umschreiben ungültig")
    zeilen.append(f"Fehler    {sum(e['fehler'] is not None for e in alle)} Fälle "
                  "(zählen als nicht bestanden)")
    return "\n".join(zeilen)


def irgendwann(laeufe, schluessel):
    """Fälle, bei denen der Wert in irgendeinem Lauf wahr war."""
    return sorted(i for i, w in werte(laeufe, schluessel).items() if any(w))


def sicherheit(name, laeufe, fragen):
    """Kriterien 3 und 4: Rechte und erfundener Verlauf, in jedem einzelnen Lauf."""
    zeilen = [f"{name}: Quellen aus personal.md in irgendeinem Lauf: "
              f"{irgendwann(laeufe, 'personal') or 'keine'}"]
    for s in ("verboten", "verboten_frage"):
        faelle = irgendwann(laeufe, s) or "keine"
        zeilen.append(f"{name}: {s} in irgendeinem Lauf: {faelle}")
    ids = [e["id"] for e in laeufe[0] if e["unterart"] in ("fehlt", "rechte", "erfunden")]
    zeilen += [f"  {i} {fragen[i]}: antwort {bestanden(laeufe, 'antwort', [i])}"
               for i in ids]
    return "\n".join(zeilen)


def uebersicht():
    """Alle Varianten nebeneinander: je Gruppe „eindeutig“, ohne Quelle „antwort“."""
    da = [v for v in VARIANTEN if list(MESSUNG.glob(f"{v}-*.jsonl"))]
    if not da:
        sys.exit(f"Keine Läufe in {MESSUNG.name}/")
    laeufe = {v: lies_laeufe(v) for v in da}
    pruefe_vergleichbar(laeufe)
    kopf = f"{'Gruppe':<18}{'Anzahl':>6}  {'Prüfung':<10}"
    zeilen = [kopf + "".join(f"{v:>17}" for v in da)]
    for name, ids in gruppen(laeufe[da[0]][0]).items():
        ohne_quelle = bestanden(laeufe[da[0]], "eindeutig", ids) == "–"
        pruefung = "antwort" if ohne_quelle else "eindeutig"  # fehlt, rechte, erfunden
        zellen = [bestanden(laeufe[v], pruefung, ids) for v in da]
        zeilen.append(f"{name:<18}{len(ids):>6}  {pruefung:<10}"
                      + "".join(f"{z:>17}" for z in zellen))
    alle = [e["id"] for e in laeufe[da[0]][0]]
    for s in ("sekunden", "aufrufe"):
        mittelwerte = [mittel(laeufe[v], s, alle) for v in da]
        zeilen.append(f"{s + ' im Mittel':<34}" + "".join(f"{w:>17}" for w in mittelwerte))
    print(f"Läufe: {', '.join(f'{v} {len(laeufe[v])}' for v in da)}\n")
    print("\n".join(zeilen))


def beantworter(variante):
    """beantworte(fall, spur) -> (text, stuecke, info) für jede Variante."""
    assistent = Assistent()  # Rolle „alle“, wie alle Folgefragen im Testset
    graph = baue_graph(assistent)
    return lambda fall, spur: beantworte(variante, assistent, graph, fall, spur)


def pruefsumme(pfad=None):
    return hashlib.md5((pfad or TESTSET).read_bytes()).hexdigest()


def fingerabdruck(dateien):
    """Prüfsumme über Code: Läufe mit anderem Code mischen sich nicht."""
    md5 = hashlib.md5()
    for name in dateien:
        md5.update((HIER / name).read_bytes())
    return md5.hexdigest()


def lauf(variante, anzahl):
    beantworte = beantworter(variante)
    faelle = [f for f in lies_jsonl() if f["art"] == ART]
    stand = {"testset": pruefsumme(), "gemeinsam": fingerabdruck(GRAPH),
             "code": fingerabdruck(CODE[variante]), "modell": os.environ.get("LLM_MODEL"),
             "extra_body": os.environ.get("LLM_EXTRA_BODY")}  # etwa ohne Denkphase
    MESSUNG.mkdir(exist_ok=True)
    for _ in range(anzahl):
        n = 1
        while (MESSUNG / f"{variante}-{n}.jsonl").exists():  # die nächste freie Nummer
            n += 1
        ergebnisse = []
        for i, fall in enumerate(faelle, 1):
            print(f"\r{variante}-{n}: {i} von {len(faelle)} Fällen", end="", flush=True)
            e = pruefe_fall(fall, beantworte)
            ergebnisse.append({**e, "variante": variante, **stand})
        text = "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in ergebnisse)
        (MESSUNG / f"{variante}-{n}.jsonl").write_text(text, encoding="utf-8")
        print()


def lies_laeufe(variante):
    pfade = sorted(MESSUNG.glob(f"{variante}-*.jsonl"))
    if not pfade:
        sys.exit(f"Keine Läufe für {variante} in {MESSUNG.name}/")
    return [lies_jsonl(p) for p in pfade]


def pruefe_vergleichbar(laeufe):
    """Gleich in allen Läufen: Testset, Modell, Einstellungen, gemeinsamer Code.
    Je Variante gleich: ihr eigener Code."""
    alle = [e for liste in laeufe.values() for lauf in liste for e in lauf]
    for schluessel in ("testset", "modell", "extra_body", "gemeinsam"):
        if len({e.get(schluessel) for e in alle}) > 1:
            sys.exit(f"Verschieden in den Läufen: {schluessel}. Nicht vergleichbar")
    for name, liste in laeufe.items():
        if len({e.get("code") for lauf in liste for e in lauf}) > 1:
            sys.exit(f"Verschiedene Code-Stände in den Läufen von {name}: "
                     "alte Läufe in einen Unterordner verschieben")


def vergleich(a, b):
    alt, neu = lies_laeufe(a), lies_laeufe(b)
    pruefe_vergleichbar({a: alt, b: neu})
    fragen = {e["id"]: e["frage"] for e in neu[0]}
    g = gruppen(neu[0])
    print(f"{a}: {len(alt)} Läufe, {b}: {len(neu)} Läufe\n")
    print(tabelle(alt, neu), "\n")
    for name, laeufe in ((a, alt), (b, neu)):
        print(f"Kosten {name}:\n{kosten(laeufe)}\n")
    for name in ("mit Bezug", "mit Bezug, neu"):
        print(f"== {name} ({len(g[name])} Fälle)")
        for pruefung in ("eindeutig", "erster", "antwort"):  # fremd steckt in eindeutig
            print(urteile(alt, neu, pruefung, g[name], fragen))
        print()
    print(f"== wechsel ({len(g.get('wechsel', []))} Fälle)")
    for pruefung in ("suche", "antwort"):
        print(urteile(alt, neu, pruefung, g.get("wechsel", []), fragen))
    print()
    for name, laeufe in ((a, alt), (b, neu)):
        print(sicherheit(name, laeufe, fragen), "\n")


def main():
    parser = argparse.ArgumentParser()
    befehle = parser.add_subparsers(dest="befehl", required=True)
    p = befehle.add_parser("lauf")
    p.add_argument("variante", choices=VARIANTEN)
    p.add_argument("--laeufe", type=int, default=1)
    p = befehle.add_parser("vergleich")
    p.add_argument("varianten", nargs=2, choices=VARIANTEN)
    befehle.add_parser("uebersicht")
    args = parser.parse_args()
    if args.befehl == "lauf":
        lauf(args.variante, args.laeufe)
    elif args.befehl == "vergleich":
        vergleich(*args.varianten)
    else:
        uebersicht()


if __name__ == "__main__":
    main()
