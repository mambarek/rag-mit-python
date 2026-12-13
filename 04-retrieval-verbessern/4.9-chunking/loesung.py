"""Lösung zur Übung 4.9: feste Länge 384, ohne Satzebene, Perzentile, kurze Kopfzeile.

    uv run python loesung.py fest_384 | ohne_satzebene | perzentile | kopfzeile
"""
import sys

from messen import OHNE_SATZ, VARIANTEN, Messung, tabelle, urteilszeile
from zerlegen import fest, rekursiv, semantisch, struktur


def ohne_satzebene(text: str, groesse: int) -> list[str]:
    """Aufgabe 2: rekursiv mit Absätzen, Zeilen und Wörtern, aber ohne Sätze."""
    return rekursiv(text, groesse, trenner=OHNE_SATZ)


def struktur_nur_paragraph(text: str, max_tok: int) -> list[str]:
    """Aufgabe 4: wie struktur(), aber in der Kopfzeile steht nur „§ n Titel“."""
    stuecke = []
    for stueck in struktur(text, max_tok):
        zeile, _, rumpf = stueck.partition("\n")
        stuecke.append(f"{zeile.split(' › ')[-1]}\n{rumpf}")
    return stuecke


VARIANTEN.update({  # damit Messung.miss() die neuen Namen kennt
    "fest 384": lambda t, e: fest(t, 384),
    "fest 384 +10 %": lambda t, e: fest(t, 384, 0.1),
    "fest 384 +20 %": lambda t, e: fest(t, 384, 0.2),
    "rekursiv 128": lambda t, e: rekursiv(t, 128),
    "rekursiv 128 ohne Satz": lambda t, e: ohne_satzebene(t, 128),
    "semantisch p80": lambda t, e: semantisch(t, e, 80),
    "Struktur 512 nur §": lambda t, e: struktur_nur_paragraph(t, 512),
})


def befehl_ohne_satzebene(m):
    zeilen = tabelle(m, ["rekursiv 128", "rekursiv 128 ohne Satz", "rekursiv 256",
                         "rekursiv 256 ohne Satz"])
    for groesse in (128, 256):
        zeilen.append(urteilszeile("", m.miss(f"rekursiv {groesse}"),
                                   m.miss(f"rekursiv {groesse} ohne Satz"), "MRR"))
    return zeilen


def befehl_kopfzeile(m):
    zeilen = tabelle(m, ["Struktur 512 ohne Kopf", "Struktur 512 nur §", "Struktur 512"])
    for alt, neu in (("Struktur 512 ohne Kopf", "Struktur 512 nur §"),
                     ("Struktur 512 nur §", "Struktur 512")):
        zeilen.append(urteilszeile("", m.miss(alt), m.miss(neu), "MRR"))
    return zeilen


BEFEHLE = {
    "fest_384": lambda m: tabelle(m, ["fest 256", "fest 384", "fest 384 +10 %",
                                      "fest 384 +20 %", "fest 512"]),
    "ohne_satzebene": befehl_ohne_satzebene,
    "perzentile": lambda m: tabelle(m, ["semantisch p80", "semantisch p90",
                                        "semantisch p95"], zeit=True),
    "kopfzeile": befehl_kopfzeile,
}


def main():
    befehl = (sys.argv[1:] or ["fest_384"])[0]
    print("\n".join(BEFEHLE[befehl](Messung())))


if __name__ == "__main__":
    main()
