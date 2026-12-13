"""Zwei Läufe aus dem Protokoll vergleichen: Frage für Frage, dazu ein Bootstrap."""
import sys

import numpy as np

from experiment import lies_testset
from uebersicht import lies_protokoll


def finde(name):
    """Der jüngste Lauf mit diesem Namen."""
    treffer = [lauf for lauf in lies_protokoll() if lauf["name"] == name]
    if not treffer:
        sys.exit(f"Kein Lauf mit dem Namen {name} im Protokoll")
    return treffer[-1]


def bootstrap(alt, neu, anzahl=10_000):
    """Bereich, in dem der Unterschied bei Treffer@1 in 95 von 100 Ziehungen liegt."""
    diff = (neu == 1).astype(float) - (alt == 1)  # je Frage: +1, 0 oder -1
    rng = np.random.default_rng(0)
    ziehungen = rng.integers(0, len(diff), size=(anzahl, len(diff)))  # mit Zurücklegen
    mittel = diff[ziehungen].mean(axis=1)  # ein Unterschied je Ziehung
    return np.percentile(mittel, [2.5, 97.5])


def urteil(alt, neu):
    """Bereich aus dem Bootstrap und das Urteil: hält der Unterschied, oder Zufall?"""
    unten, oben = bootstrap(np.array(alt), np.array(neu))
    if unten == oben == 0:
        return unten, oben, "kein Unterschied"
    if unten > 0 or oben < 0:  # der ganze Bereich auf einer Seite der Null
        return unten, oben, "hält"
    return unten, oben, "kann Zufall sein"


def main():
    a, b = finde(sys.argv[1]), finde(sys.argv[2])
    if a["testset"] != b["testset"]:
        sys.exit("Verschiedene Testsets: diese Läufe sind nicht vergleichbar")
    alt, neu = np.array(a["plaetze"]), np.array(b["plaetze"])

    if "-v" in sys.argv:  # die Einzelfälle
        fragen = lies_testset()
        for i in np.flatnonzero(alt != neu):
            print(f"Platz {alt[i]:>2} -> {neu[i]:<2} {fragen[i]['frage']}")
    print(f"besser {(neu < alt).sum()}  schlechter {(neu > alt).sum()}  "
          f"gleich {(neu == alt).sum()}")

    unten, oben, text = urteil(alt, neu)
    print(f"Treffer@1 {a['treffer1']:.2f} -> {b['treffer1']:.2f}: "
          f"95 % zwischen {unten:+.2f} und {oben:+.2f}, {text}")


if __name__ == "__main__":
    main()
