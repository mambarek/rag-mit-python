"""Fusion zweier Ranglisten, unverändert aus 4.3 (hybrid.py): RRF und gewichtet."""
import numpy as np


def rangliste(werte):
    """Stücknummern, bester zuerst."""
    return list(np.argsort(-werte))


def rrf(*ranglisten, k=60):
    """Reciprocal Rank Fusion: nur die Plätze zählen, nicht die Scores."""
    summe = np.zeros(len(ranglisten[0]))
    for liste in ranglisten:
        for platz, i in enumerate(liste, 1):
            summe[i] += 1 / (k + platz)
    return rangliste(summe)


def skaliere(werte):
    """Auf 0 bis 1 bringen, damit beide Scores vergleichbar sind."""
    spanne = werte.max() - werte.min()
    return (werte - werte.min()) / spanne if spanne else np.zeros_like(werte)


def gewichtet(dicht, woerter, gewicht=0.8):
    """80 Prozent Bedeutung, 20 Prozent Stichwort."""
    return rangliste(gewicht * skaliere(dicht) + (1 - gewicht) * skaliere(woerter))
