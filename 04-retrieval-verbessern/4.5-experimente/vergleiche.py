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

    unten, oben = bootstrap(alt, neu)
    if unten == oben == 0:
        urteil = "kein Unterschied"
    elif unten > 0 or oben < 0:
        urteil = "hält"
    else:
        urteil = "kann Zufall sein"
    print(f"Treffer@1 {a['treffer1']:.2f} -> {b['treffer1']:.2f}: "
          f"95 % zwischen {unten:+.2f} und {oben:+.2f}, {urteil}")


if __name__ == "__main__":
    main()
