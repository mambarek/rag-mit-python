"""Messen wie in 4.5, nur die dichte Suche: Plätze, Kennzahlen, Urteil."""
import numpy as np

from daten import schluessel

KOPF = f"{'Suche':<18}{'Treffer@1':>9}{'MRR':>6}{'ohne':>6}  gleich  Urteil zu Treffer@1"


def exakt(daten, k=None):
    """Von Hand wie in 2.2: Skalarprodukt mit jedem Stück, das ähnlichste zuerst."""
    werte = daten.fragevektoren @ daten.vektoren.T  # Zeile je Frage, Spalte je Stück
    return np.argsort(-werte, axis=1)[:, :k]  # minus: absteigend; None: alle


def plaetze(listen, daten):
    """Je Frage der Platz des ersten richtigen Stücks; None, wenn keins kommt."""
    ergebnis = []
    for liste, frage in zip(listen, daten.fragen):
        gold = set(frage["quellen"])
        # -1: damit füllt FAISS auf, wenn es weniger Stücke gefunden hat als verlangt
        treffer = [rang for rang, i in enumerate(liste, 1)
                   if i >= 0 and schluessel(daten.stuecke[i]) in gold]
        ergebnis.append(treffer[0] if treffer else None)
    return ergebnis


def kennzahlen(plaetze):
    """Treffer@1, MRR und wie oft das richtige Stück gar nicht in der Rangliste steht."""
    treffer1 = sum(p == 1 for p in plaetze) / len(plaetze)
    mrr = sum(1 / p for p in plaetze if p) / len(plaetze)  # fehlt es, zählt es null
    ohne = sum(p is None for p in plaetze)
    return treffer1, mrr, ohne


def bootstrap(alt, neu, anzahl=10_000):
    """Wie in 4.5: Bereich des Unterschieds bei Treffer@1 in 95 von 100 Ziehungen."""
    diff = (neu == 1).astype(float) - (alt == 1)  # je Frage: +1, 0 oder -1
    rng = np.random.default_rng(0)
    ziehungen = rng.integers(0, len(diff), size=(anzahl, len(diff)))  # mit Zurücklegen
    mittel = diff[ziehungen].mean(axis=1)
    return np.percentile(mittel, [2.5, 97.5])


def urteil(alt, neu):
    """Wie in 4.5: hält der Unterschied, oder kann er Zufall sein?"""
    unten, oben = bootstrap(np.array(alt), np.array(neu))
    if unten == oben == 0:
        return unten, oben, "kein Unterschied"
    if unten > 0 or oben < 0:  # der ganze Bereich auf einer Seite der Null
        return unten, oben, "hält"
    return unten, oben, "kann Zufall sein"


def zeile(name, neu, bezug=None):
    """Eine Zeile der Tabelle; mit Bezug dazu: wie viele Plätze gleich, und das Urteil."""
    treffer1, mrr, ohne = kennzahlen(neu)
    text = f"{name:<18}{treffer1:>9.2f}{mrr:>6.2f}{ohne:>6}"
    if bezug is None:
        return text
    gleich = sum(a == b for a, b in zip(bezug, neu))
    unten, oben, wort = urteil(bezug, neu)
    bereich = "" if wort == "kein Unterschied" else f"{unten:+.2f} bis {oben:+.2f} "
    return f"{text}{gleich:>5}/{len(neu)}  {bereich}{wort}"
