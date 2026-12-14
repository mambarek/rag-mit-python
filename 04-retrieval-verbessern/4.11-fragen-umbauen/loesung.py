"""Lösung zur Übung 4.11: Kaskade. Erst mit BM25 ohne Umbau suchen; ist der beste Score
niedrig, ist die Suche unsicher, und nur dann suchen wir noch einmal mit HyDE und Frage.

Die Schwellen sind Anteile der Fragen: unter dem Viertel, der Hälfte, drei Vierteln der
besten Scores. Sie sind an denselben Fragen gewählt, an denen wir messen; das Ergebnis ist
darum eher zu günstig. Im Projekt wählt man die Schwelle an anderen Fragen.

Aufruf (ohne Sprachmodell: die HyDE-Absätze kommen aus umbauten.jsonl):
  uv run python loesung.py
"""
import dataclasses

import numpy as np

import vergleich as V


def kaskade(ohne: list[list[int]], mit: list[list[int]], unsicher: list[bool]):
    """Je Frage die Rangliste mit Umbau, wo die Suche unsicher ist, sonst die ohne."""
    return [m if u else o for o, m, u in zip(ohne, mit, unsicher)]


def bester_score(s) -> np.ndarray:
    """Je Frage der höchste BM25-Score ohne Umbau: niedrig heißt unsicher."""
    return np.array([s.woerter(x["frage"]).max() for x in s.suchtexte])


def schwellen(werte) -> dict[str, float]:
    """Unter dieser Schwelle liegt ein Viertel, die Hälfte, drei Viertel der Fragen."""
    return {f"{q:.0%}".replace("%", " %"): float(np.quantile(werte, q))
            for q in (0.25, 0.5, 0.75)}


def gewinn_je_viertel(ohne, mit, werte) -> list[float]:
    """Mittlerer Gewinn (mit − ohne) je Viertel der Fragen, das unsicherste zuerst; die
    Viertel liegen zwischen den Schwellen aus schwellen()."""
    viertel = np.digitize(werte, list(schwellen(werte).values()))
    d = np.asarray(mit) - np.asarray(ohne)
    return [float(d[viertel == v].mean()) if (viertel == v).any() else float("nan")
            for v in range(4)]


def zeilen(s) -> list[str]:
    ohne = [V.WEGE["BM25"][2](s, x) for x in s.suchtexte]
    mit = [V.WEGE["BM25 HyDE"][2](s, x) for x in s.suchtexte]
    werte = bester_score(s)

    def miss(name, listen):
        e = V.V10.bewerte(s.variante, listen, s.fragen, s.zusammenlegen)
        return dataclasses.replace(e, name=name)

    wege = [("BM25 ohne Umbau", [False] * len(werte))]
    wege += [(f"Kaskade {n}", list(werte < x)) for n, x in schwellen(werte).items()]
    wege += [("HyDE immer", [True] * len(werte))]
    erg = [(name, sum(u), miss(name, kaskade(ohne, mit, u))) for name, u in wege]
    basis, immer = erg[0][2], erg[-1][2]

    def gegen(alt, neu):
        if alt is neu:
            return ""
        v = V.V10.vergleiche(alt, neu, "MRR")
        return f"{V.unterschied(v.unterschied)} {v.wort}"

    aus = [f"{'Weg':<18}{'Aufrufe':>8}{'MRR':>6}  {'gegen ohne':<23}{'gegen immer'}"]
    for name, aufrufe, e in erg:
        aus.append(f"{name:<18}{aufrufe:>8}{V.je_frage(e, 'MRR').mean():>6.2f}  "
                   f"{gegen(basis, e):<23}{gegen(immer, e)}".rstrip())
    gewinn = gewinn_je_viertel(V.je_frage(basis, "MRR"), V.je_frage(immer, "MRR"), werte)
    aus.append("MRR-Gewinn durch HyDE je Viertel, unsicherstes zuerst: "
               + " ".join(f"{g:+.2f}" for g in gewinn))
    return aus


if __name__ == "__main__":
    print("\n".join(zeilen(V.Suche())))
