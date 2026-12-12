# /// script
# requires-python = ">=3.12"
# dependencies = ["pypdf==7.3.1", "python-docx==1.2.0", "beautifulsoup4==4.15.0",
#                 "pandas==3.1.2", "httpx==0.29.0", "numpy==2.5.5"]
# ///
"""Musterlösung zur Übung 2.6: fast gleiche Abschnitte finden.

Aufruf in diesem Ordner: uv run loesung.py
"""
import itertools
from difflib import SequenceMatcher

from quellen import BEISPIELE, lade_alle, website


def aehnlichkeit(a, b):
    """0 bis 1: wie viel der beiden Texte übereinstimmt; Groß und klein zählen nicht."""
    # autojunk=False: sonst übergeht SequenceMatcher bei langen Texten häufige Zeichen
    return SequenceMatcher(None, a.lower(), b.lower(), autojunk=False).ratio()


def fast_gleich(a, b, schwelle):
    return aehnlichkeit(a, b) >= schwelle


def fast_doppelte(abschnitte, schwelle):
    """Alle Paare ab der Schwelle als (Ähnlichkeit, erster, zweiter), ähnlichste zuerst."""
    paare = [(aehnlichkeit(a.text, b.text), a, b)
             for a, b in itertools.combinations(abschnitte, 2)]
    return sorted((p for p in paare if p[0] >= schwelle), key=lambda p: -p[0])


if __name__ == "__main__":
    with website(BEISPIELE / "web") as basis:
        abschnitte = lade_alle(basis)
    for schwelle in (0.9, 0.85, 0.7):
        print(f"Schwelle {schwelle}:")
        for wert, a, b in fast_doppelte(abschnitte, schwelle):
            erste, zweite = a.quelle.rsplit("/", 1)[-1], b.quelle.rsplit("/", 1)[-1]
            print(f"   {wert:.2f}  {a.titel} ({erste}) · {b.titel} ({zweite})")
