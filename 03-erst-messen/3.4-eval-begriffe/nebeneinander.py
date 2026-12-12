"""Lektion 3.4: unser Richter, ragas und deepeval nebeneinander, an denselben 74 Antworten.

Aufruf in diesem Ordner (Kursumgebung, nur Standardbibliothek):
  uv run python nebeneinander.py [antwort | suche | abweichungen | handnoten]
  uv run python nebeneinander.py veraendert alt.jsonl neu.jsonl
"""
import json
import statistics
import sys
import textwrap
from pathlib import Path

from faelle import HIER, lade

RAGAS = HIER / "beispiel" / "ragas.jsonl"
DEEPEVAL = HIER / "beispiel" / "deepeval.jsonl"
HANDNOTEN = HIER.parent / "3.3-antworten" / "loesung-handnoten.jsonl"


def lies(pfad):
    zeilen = Path(pfad).read_text(encoding="utf-8").splitlines()
    return {satz["nr"]: satz for satz in map(json.loads, zeilen)}


def treffer3(fall):
    """Wie in 3.2: 1, wenn eine richtige Quelle unter den ersten drei steht."""
    if not fall["quellen"]:
        return None
    return float(any(q in fall["quellen"] for q in fall["gefunden"][:3]))


def mittel(werte):
    da = [w for w in werte if w is not None]
    return sum(da) / len(da) if da else None


def gruppen(faelle, ohne_fehlt=False):
    """Die Fälle je Art, in der Reihenfolge des Testsets, und zum Schluss alle."""
    if ohne_fehlt:
        faelle = [f for f in faelle if f["art"] != "fehlt"]
    arten = list(dict.fromkeys(f["art"] for f in faelle))
    return [(art, [f for f in faelle if f["art"] == art]) for art in arten] + [
        ("gesamt", faelle)]


def je_werkzeug(gruppe, ragas, deepeval, schluessel):
    nummern = [f["nr"] for f in gruppe]
    return [mittel(lauf[nr][s] for nr in nummern)
            for s in schluessel for lauf in (ragas, deepeval)]


def antwort_zeilen(faelle, ragas, deepeval):
    return [(art, len(gruppe), mittel(f["korrekt"] for f in gruppe),
             *je_werkzeug(gruppe, ragas, deepeval, ("faithfulness", "answer_relevancy")))
            for art, gruppe in gruppen(faelle)]


def suche_zeilen(faelle, ragas, deepeval):
    return [(art, len(gruppe), mittel(treffer3(f) for f in gruppe),
             *je_werkzeug(gruppe, ragas, deepeval, ("context_recall", "context_precision")))
            for art, gruppe in gruppen(faelle, ohne_fehlt=True)]


def abweichungen(a, b, schluessel, grenze=0.5):
    """Fälle, in denen zwei Läufe um `grenze` oder mehr auseinanderliegen; Korrelation."""
    paare = [(nr, a[nr][schluessel], b[nr][schluessel]) for nr in sorted(a) if nr in b]
    paare = [(nr, x, y) for nr, x, y in paare if x is not None and y is not None]
    nummern = [nr for nr, x, y in paare if round(abs(x - y), 2) >= grenze]
    try:
        r = statistics.correlation([x for _, x, _ in paare], [y for _, _, y in paare])
    except statistics.StatisticsError:  # ein Lauf gibt überall denselben Wert
        r = None
    return nummern, r


def veraendert(alt, neu, schluessel):
    """Welche Fälle höher und welche niedriger liegen, auf zwei Stellen verglichen."""
    hoeher, niedriger = [], []
    for nr in sorted(alt):
        x, y = alt[nr][schluessel], neu.get(nr, {}).get(schluessel)
        if x is None or y is None or round(x, 2) == round(y, 2):
            continue
        (hoeher if y > x else niedriger).append(nr)
    return hoeher, niedriger


def handnoten_zeilen(faelle, ragas, deepeval, hand):
    """In Ordnung heißt: Note „korrekt“ ab 4, beim Werkzeug Faithfulness ab 0,7."""
    korrekt = {f["nr"]: f["korrekt"] for f in faelle}
    zeilen, gleich = [], {"Richter": 0, "ragas": 0, "deepeval": 0}
    for nr, note in sorted(hand.items()):
        r, d = ragas[nr]["faithfulness"], deepeval[nr]["faithfulness"]
        zeilen.append((nr, note, korrekt[nr], r, d))
        ok = note >= 4
        gleich["Richter"] += (korrekt[nr] >= 4) == ok
        gleich["ragas"] += r is not None and (r >= 0.7) == ok
        gleich["deepeval"] += d is not None and (d >= 0.7) == ok
    return zeilen, gleich


def zahl(wert, breite):
    return f"{'-':>{breite}}" if wert is None else f"{wert:>{breite}.2f}"


def drucke_ohne_zahl(nummern, ragas, deepeval, schluessel):
    fehlend = [f"{name} Fall {nr} ({s})" for name, lauf in (("ragas", ragas),
                                                            ("deepeval", deepeval))
               for nr in nummern for s in schluessel if lauf[nr][s] is None]
    print(textwrap.fill("ohne Zahl: " + (", ".join(fehlend) or "keine"), 80))


def drucke_antwort(faelle, ragas, deepeval):
    print(f"Die Antwort: alle {len(faelle)} Fragen (Richter 1 bis 5, Werkzeuge 0 bis 1)\n")
    print(f"{'':<17}{'Richter':>8}{'Faithfulness':>20}{'Answer Relevancy':>20}")
    print(f"{'Art':<13}{'n':>4}{'korrekt':>8}" + f"{'ragas':>10}{'deepeval':>10}" * 2)
    for art, anzahl, *werte in antwort_zeilen(faelle, ragas, deepeval):
        print(f"{art:<13}{anzahl:>4}" + zahl(werte[0], 8)
              + "".join(zahl(w, 10) for w in werte[1:]))
    drucke_ohne_zahl([f["nr"] for f in faelle], ragas, deepeval,
                     ("faithfulness", "answer_relevancy"))


def drucke_suche(faelle, ragas, deepeval):
    zeilen = suche_zeilen(faelle, ragas, deepeval)
    print(f"Die Suche: {zeilen[-1][1]} Fragen mit Quelle (ohne „fehlt“)\n")
    print(f"{'':<27}{'Context Recall':>20}{'Context Precision':>20}")
    print(f"{'Art':<13}{'n':>4}{'Treffer@3':>10}" + f"{'ragas':>10}{'deepeval':>10}" * 2)
    for art, anzahl, *werte in zeilen:
        print(f"{art:<13}{anzahl:>4}" + "".join(zahl(w, 10) for w in werte))
    nummern = [f["nr"] for f in faelle if f["art"] != "fehlt"]
    drucke_ohne_zahl(nummern, ragas, deepeval, ("context_recall", "context_precision"))


def drucke_abweichungen(ragas, deepeval):
    for schluessel, name in (("faithfulness", "Faithfulness"),
                             ("answer_relevancy", "Answer Relevancy")):
        nummern, r = abweichungen(ragas, deepeval, schluessel)
        print(f"{name}, ragas gegen deepeval: {len(nummern)} Fälle liegen um 0.5 "
              "oder mehr auseinander")
        print(textwrap.fill("Nr. " + " ".join(map(str, nummern)), 80))
        print("Korrelation: " + ("nicht berechenbar" if r is None else f"{r:.2f}") + "\n")


def drucke_handnoten(faelle, ragas, deepeval, hand):
    zeilen, gleich = handnoten_zeilen(faelle, ragas, deepeval, hand)
    print("Handnoten aus 3.3: in Ordnung heißt korrekt ab 4, beim Werkzeug ab 0.7\n")
    print(f"{'Nr':>3}{'Hand':>6}{'Richter':>9}{'ragas':>8}{'deepeval':>10}")
    for nr, note, richter, r, d in zeilen:
        print(f"{nr:>3}{note:>6}{richter:>9}" + zahl(r, 8) + zahl(d, 10))
    print("\ngleiches Urteil wie die Hand: "
          + ", ".join(f"{name} {wert} von {len(zeilen)}" for name, wert in gleich.items()))


def drucke_veraendert(alt, neu, schluessel="faithfulness"):
    hoeher, niedriger = veraendert(alt, neu, schluessel)
    vorher = mittel(alt[nr][schluessel] for nr in alt)
    nachher = mittel(neu[nr][schluessel] for nr in neu)
    print(f"{schluessel}: Mittel {zahl(vorher, 4)} -> {zahl(nachher, 4)}")
    print(f"höher: {len(hoeher)} (Nr. {' '.join(map(str, hoeher))})")
    print(f"niedriger: {len(niedriger)} (Nr. {' '.join(map(str, niedriger))})")
    print(f"gleich: {len(alt) - len(hoeher) - len(niedriger)}")


def main():
    befehl, *rest = sys.argv[1:] or ["alles"]
    if befehl == "veraendert" and len(rest) == 2:
        drucke_veraendert(lies(rest[0]), lies(rest[1]))
        return
    faelle, ragas, deepeval = lade(), lies(RAGAS), lies(DEEPEVAL)
    hand = {nr: satz["korrekt"] for nr, satz in lies(HANDNOTEN).items()}
    teile = {
        "antwort": lambda: drucke_antwort(faelle, ragas, deepeval),
        "suche": lambda: drucke_suche(faelle, ragas, deepeval),
        "abweichungen": lambda: drucke_abweichungen(ragas, deepeval),
        "handnoten": lambda: drucke_handnoten(faelle, ragas, deepeval, hand),
    }
    if befehl == "alles":
        for teil in teile.values():
            teil()
            print()
    elif befehl in teile:
        teile[befehl]()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
