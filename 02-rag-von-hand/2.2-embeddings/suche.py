# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "sentence-transformers==6.3.0"]
# ///
"""Ähnlichkeitssuche: Welche Absätze im Handbuch passen zur Frage?"""
import sys
from pathlib import Path

import numpy as np


def search(question, passages, embed, k=3):
    """Liefert die k ähnlichsten Absätze als (Ähnlichkeit, Text)."""
    vektoren = embed(passages)
    frage = embed([question])[0]
    werte = vektoren @ frage  # normierte Vektoren: Skalarprodukt = Kosinus
    beste = np.argsort(werte)[::-1][:k]
    return [(float(werte[i]), passages[i]) for i in beste]


def main():
    if len(sys.argv) != 2:
        sys.exit('Aufruf: uv run suche.py "Deine Frage"')
    from sentence_transformers import SentenceTransformer

    handbuch = Path(__file__).with_name("handbuch.md").read_text(encoding="utf-8")
    bloecke = [b for b in handbuch.split("\n\n") if not b.startswith("#")]
    absaetze = [" ".join(b.split()) for b in bloecke]
    modell = SentenceTransformer("BAAI/bge-m3")

    def embed(texte):
        return modell.encode(texte, normalize_embeddings=True)

    for wert, text in search(sys.argv[1], absaetze, embed):
        print(f"{wert:.3f}  {text[:60]}…")


if __name__ == "__main__":
    main()
