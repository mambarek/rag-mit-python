"""Musterlösung 4.2: Welche Höchstlänge passt zum Struktur-Chunking?"""
import vergleichen
from dokument import nach_struktur

vergleichen.VARIANTEN = [
    (f"Struktur {n}", nach_struktur, n) for n in (100, 150, 200, 300, 500)
] + [("Struktur ganze Abschnitte", nach_struktur, 10_000)]

if __name__ == "__main__":
    vergleichen.main()
