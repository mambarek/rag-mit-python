"""BM25: klassische Stichwortsuche, von Hand gebaut."""
import math
import re
from collections import Counter

import numpy as np

STOPPWOERTER = set("""
der die das den dem des ein eine einen einem einer eines und oder aber
ich du er sie es wir ihr mich mir dich dir mein meine meinen meinem dein deine
ist sind bin bist war hat habe hast haben wird werden kann kannst muss musst darf soll will
wie was wer wo wann warum wofür im in an auf aus bei mit nach von vor zu zum zur für über
unter um ob dass nicht nur noch schon auch so da dann wenn als
""".split())


def woerter(text):
    """Kleingeschrieben, ohne Stoppwörter; F-24 bleibt ein Wort."""
    alle = re.findall(r"\w+(?:-\w+)*", text.lower())
    return [w for w in alle if w not in STOPPWOERTER]


class BM25:
    def __init__(self, texte, k1=1.2, b=0.75):
        self.k1, self.b = k1, b
        self.zaehler = [Counter(woerter(t)) for t in texte]
        self.laengen = [sum(z.values()) for z in self.zaehler]
        self.mittel = np.mean(self.laengen)
        anzahl = len(texte)
        vorkommen = Counter(w for z in self.zaehler for w in z)  # in wie vielen Stücken?
        self.idf = {
            w: math.log(1 + (anzahl - n + 0.5) / (n + 0.5)) for w, n in vorkommen.items()
        }

    def scores(self, frage):
        """Ein Score je Stück: seltene Wörter zählen viel, häufige wenig."""
        ergebnis = np.zeros(len(self.zaehler))
        for i, zaehler in enumerate(self.zaehler):
            norm = 1 - self.b + self.b * self.laengen[i] / self.mittel
            for w in woerter(frage):
                tf = zaehler[w]
                if tf:
                    ergebnis[i] += self.idf[w] * tf * (self.k1 + 1) / (tf + self.k1 * norm)
        return ergebnis


if __name__ == "__main__":
    from dokument import lade
    from indexieren import einbettungstext

    stuecke = lade()
    bm25 = BM25([einbettungstext(s) for s in stuecke])
    frage = "Wofür brauche ich das Formular F-24?"
    print(f"Frage:  {frage}\nWörter: {woerter(frage)}\n")
    werte = bm25.scores(frage)
    for i in np.argsort(-werte)[:3]:
        print(f"{werte[i]:5.2f}  {stuecke[i].herkunft}")
