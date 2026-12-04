# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "sentence-transformers==6.3.0"]
# ///
"""Wie ähnlich sind sich zwei Sätze?"""
from sentence_transformers import SentenceTransformer

FRAGE = "Wie viele freie Tage stehen mir zu?"
SAETZE = [
    "Alle Beschäftigten haben 30 Urlaubstage.",
    "Die Kernzeit liegt zwischen 10 und 15 Uhr.",
    "Passwörter gehören in den Passwortmanager.",
]

modell = SentenceTransformer("BAAI/bge-m3")
vektoren = modell.encode([FRAGE, *SAETZE], normalize_embeddings=True)

print(f"Zahlen je Vektor: {vektoren.shape[1]}")
print(f"Länge des ersten Vektors: {(vektoren[0] ** 2).sum() ** 0.5:.2f}")
for satz, vektor in zip(SAETZE, vektoren[1:]):
    print(f"{vektoren[0] @ vektor:.3f}  {satz}")
