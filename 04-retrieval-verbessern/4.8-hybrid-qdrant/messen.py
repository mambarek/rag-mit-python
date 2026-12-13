"""Messen wie in 4.5, für Wortsuche und Fusion: Treffer@1, Treffer@3, MRR und Urteil.

Aufruf (nach indexieren.py): python messen.py bm25 [--bezug deutsch] | k | fusion
woerter braucht vorher zerlegen.py indexieren, m3 vorher m3_sparse.py indexieren.
"""
import sys

import numpy as np
from qdrant_client import models

from bm25 import BM25
from daten import einbettungstext, lade_daten, lade_modell, schluessel
from fusion import gewichtet, rangliste, rrf
from indexieren import SAMMLUNG, bm25_dokument, verbinde
from suchen import treffer
from zerlegen import mit_teilen, wortschatz

KNAPP = 0.005  # so nah an null liegt eine Grenze: das Urteil steht auf der Kippe
DARUEBER = "die Zeile darüber"  # Bezug, wenn Paare untereinander stehen


def platz(liste, stuecke, gold):
    """Platz des ersten Stücks aus einem richtigen Abschnitt; None, wenn keins kommt."""
    for rang, i in enumerate(liste, 1):
        if schluessel(stuecke[i]) in gold:
            return rang
    return None


def je_frage(plaetze, mass):
    """Je Frage eine Zahl: Treffer ja (1) oder nein (0), bei MRR 1 durch den Platz."""
    if mass == "MRR":
        return np.array([1 / p if p else 0.0 for p in plaetze])
    grenze = {"T@1": 1, "T@3": 3}[mass]
    return np.array([1.0 if p and p <= grenze else 0.0 for p in plaetze])


def kennzahlen(plaetze):
    """Treffer@1, Treffer@3 und MRR über alle Fragen."""
    return tuple(je_frage(plaetze, mass).mean() for mass in ("T@1", "T@3", "MRR"))


def bootstrap(alt, neu, mass, anzahl=10_000):
    """Wie in 4.5: Bereich des Unterschieds in 95 von 100 Ziehungen, jetzt für jedes Maß."""
    diff = je_frage(neu, mass) - je_frage(alt, mass)  # je Frage: besser, gleich, schlechter
    rng = np.random.default_rng(0)
    ziehungen = rng.integers(0, len(diff), size=(anzahl, len(diff)))  # mit Zurücklegen
    return np.percentile(diff[ziehungen].mean(axis=1), [2.5, 97.5])


def bewerte(unten, oben):
    """Das Wort zum Bereich: kein Unterschied, hält (vielleicht knapp) oder Zufall."""
    if unten == oben == 0:
        return "kein Unterschied"
    if unten > 0 or oben < 0:  # der ganze Bereich auf einer Seite der Null
        return "hält, knapp" if min(abs(unten), abs(oben)) < KNAPP else "hält"
    return "kann Zufall sein"


def urteil(alt, neu, mass):
    return bewerte(*bootstrap(alt, neu, mass))


def qdrant_liste(punkte, anzahl):
    """Qdrants Ergebnis als Rangliste. Qdrant legt bei gleichem Score keine Reihenfolge
    fest; wir nehmen dann die kleinere Nummer zuerst. Fehlende Stücke kommen hinten an."""
    geordnet = [p.id for p in sorted(punkte, key=lambda p: (-p.score, p.id))]
    return geordnet + [i for i in range(anzahl) if i not in geordnet]


def kopf(bezug):
    return f"{'':<22}{'T@1':>5}{'T@3':>5}{'MRR':>5}  Urteil T@3 und MRR gegen {bezug}"


def zeile(name, plaetze, bezug=None):
    """Eine Zeile der Tabelle; mit Bezug dazu die Urteile für Treffer@3 und MRR."""
    treffer1, treffer3, mrr = kennzahlen(plaetze)
    text = f"{name:<22}{treffer1:>5.2f}{treffer3:>5.2f}{mrr:>5.2f}"
    if bezug is None:
        return text
    return f"{text}  {urteil(bezug, plaetze, 'T@3'):<18}{urteil(bezug, plaetze, 'MRR')}"


class Scores:
    """Je Frage die Scores aller Stücke, auf jedem Weg; ohne Treffer ist der Score 0."""

    def __init__(self, client, daten, sammlung=SAMMLUNG, m3=None):
        self.client, self.sammlung, self.m3 = client, sammlung, m3
        self.anzahl = len(daten.stuecke)
        texte = [einbettungstext(s) for s in daten.stuecke]
        self.hand = BM25(texte)  # unser BM25 aus 4.3
        self.ws = wortschatz(texte)
        self.hand_teile = BM25([mit_teilen(t, self.ws) for t in texte])

    def aus_qdrant(self, query, using):
        werte = np.zeros(self.anzahl)
        punkte = self.client.query_points(self.sammlung, query=query, using=using,
                                          limit=self.anzahl).points
        for p in punkte:
            werte[p.id] = p.score
        return werte

    def dicht(self, frage, vektor):
        return self.aus_qdrant(vektor.tolist(), "dicht")

    def von_hand(self, frage, vektor):
        return self.hand.scores(frage)

    def deutsch(self, frage, vektor):
        return self.aus_qdrant(bm25_dokument(frage), "bm25")

    def standard(self, frage, vektor):
        return self.aus_qdrant(bm25_dokument(frage, None), "bm25_std")

    def nur_einspielen(self, frage, vektor):
        """Deutsch gespeichert, aber ohne Optionen gefragt: die Frage rechnet englisch."""
        return self.aus_qdrant(bm25_dokument(frage, None), "bm25")

    def volltext(self, frage, vektor):
        return self.aus_qdrant(models.TextQuery(text=frage), "text")

    def hand_mit_teilen(self, frage, vektor):
        return self.hand_teile.scores(mit_teilen(frage, self.ws))

    def deutsch_mit_teilen(self, frage, vektor):
        return self.aus_qdrant(bm25_dokument(mit_teilen(frage, self.ws)), "bm25_teile")

    def bge_m3(self, frage, vektor):
        from m3_sparse import als_vektor

        return self.aus_qdrant(als_vektor(self.m3.gewichte(frage)), "m3")

    def in_qdrant(self, art):
        """Qdrants eigene Fusion (rrf oder dbsf) als Rangliste, Gleichstand nach Nummer."""
        def liste(frage, vektor):
            punkte = treffer(self.client, art, frage, vektor.tolist(), self.sammlung,
                             anzahl=self.anzahl, vorab=self.anzahl)
            return qdrant_liste(punkte, self.anzahl)
        return liste


def nur(scores):
    """Rangliste aus einem Weg allein."""
    return lambda frage, vektor: rangliste(scores(frage, vektor))


def mit_rrf(s, woerter, k):
    return lambda frage, vektor: rrf(rangliste(s.dicht(frage, vektor)),
                                     rangliste(woerter(frage, vektor)), k=k)


def mit_gewicht(s, woerter):
    return lambda frage, vektor: gewichtet(s.dicht(frage, vektor), woerter(frage, vektor))


def tabellen(s):
    """Je Befehl: der Bezug für die Kopfzeile und die Zeilen (Name, Rangliste)."""
    return {
        "bm25": ("BM25 von Hand", [
            ("BM25 von Hand", nur(s.von_hand)), ("Qdrant deutsch", nur(s.deutsch)),
            ("Volltext deutsch", nur(s.volltext)), ("Standardwerte", nur(s.standard)),
            ("nur beim Einspielen", nur(s.nur_einspielen))]),
        "k": ("RRF k=60 (4.3)", [
            ("dicht", nur(s.dicht)), ("RRF k=60 (4.3)", mit_rrf(s, s.von_hand, 60)),
            ("RRF k=10", mit_rrf(s, s.von_hand, 10)),
            ("RRF k=1", mit_rrf(s, s.von_hand, 1)),
            ("RRF k=1, Qdrant-BM25", mit_rrf(s, s.deutsch, 1)),
            ("Qdrant-RRF (k=2)", s.in_qdrant("rrf"))]),
        "fusion": ("gewichtet 0,8 (4.3)", [
            ("gewichtet 0,8 (4.3)", mit_gewicht(s, s.von_hand)), ("dicht", nur(s.dicht)),
            ("RRF k=1", mit_rrf(s, s.von_hand, 1)),
            ("Qdrant-RRF (k=2)", s.in_qdrant("rrf")),
            ("Qdrant-DBSF", s.in_qdrant("dbsf"))]),
        "woerter": (DARUEBER, [
            ("BM25 von Hand", nur(s.von_hand)), ("  + Teile", nur(s.hand_mit_teilen)),
            ("Qdrant deutsch", nur(s.deutsch)), ("  + Teile", nur(s.deutsch_mit_teilen)),
            ("gewichtet 0,8 (4.3)", mit_gewicht(s, s.von_hand)),
            ("  + Teile", mit_gewicht(s, s.hand_mit_teilen))]),
        "m3": (DARUEBER, [
            ("BM25 von Hand", nur(s.von_hand)), ("  bge-m3 statt BM25", nur(s.bge_m3)),
            ("gewichtet 0,8 (4.3)", mit_gewicht(s, s.von_hand)),
            ("  mit bge-m3", mit_gewicht(s, s.bge_m3)),
            ("RRF k=1", mit_rrf(s, s.von_hand, 1)),
            ("  mit bge-m3", mit_rrf(s, s.bge_m3, 1))]),
    }


def tabelle(daten, bezug, eintraege):
    """Alle Fragen auf allen Zeilen; das Urteil gegen die Bezugszeile oder die Zeile darüber."""
    plaetze = []
    for _, rangliste_von in eintraege:
        plaetze.append([platz(rangliste_von(f["frage"], v), daten.stuecke,
                              set(f["quellen"]))
                        for f, v in zip(daten.fragen, daten.fragevektoren)])
    namen = [name for name, _ in eintraege]
    aus = [kopf(bezug)]
    for nr, name in enumerate(namen):
        if bezug == DARUEBER:
            gegen = plaetze[nr - 1] if name.startswith("  ") else None
        else:
            gegen = None if name == bezug else plaetze[namen.index(bezug)]
        aus.append(zeile(name, plaetze[nr], gegen))
    return aus


def messe(client, daten, befehl, sammlung=SAMMLUNG, bezug=None, m3=None):
    """Ein Befehl: alle Fragen auf allen Zeilen; zurück kommt der Text fürs Terminal."""
    standard_bezug, eintraege = tabellen(Scores(client, daten, sammlung, m3))[befehl]
    return tabelle(daten, bezug or standard_bezug, eintraege)


def main():
    befehl, *rest = sys.argv[1:] or ["bm25"]
    bezug = {"deutsch": "Qdrant deutsch"}.get(rest[1]) if rest[:1] == ["--bezug"] else None
    modell = lade_modell()
    m3 = None
    if befehl == "m3":
        from m3_sparse import M3

        m3 = M3(modell)
    for text in messe(verbinde(), lade_daten(modell), befehl, bezug=bezug, m3=m3):
        print(text)


if __name__ == "__main__":
    main()
