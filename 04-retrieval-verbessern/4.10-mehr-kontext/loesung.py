"""Lösung zur Übung 4.10: Hilft der Kontextsatz auch der Stichwortsuche (BM25 aus 4.3)?

Aufruf:
  uv run python loesung.py
"""
import dataclasses
import importlib.util
from pathlib import Path

import einheiten as E
import kontextsaetze as K
import vergleich as V

HIER = Path(__file__).resolve().parent


def lade_bm25():
    """Die Klasse BM25 aus 4.3, unverändert, über ihren Pfad geladen: kein zweiter Ordner in
    sys.path, also auch kein Streit um gleiche Modulnamen."""
    pfad = HIER.parent / "4.3-hybrid-suche" / "bm25.py"
    spec = importlib.util.spec_from_file_location("bm25_aus_4_3", pfad)
    modul = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modul)
    return modul.BM25


BM25 = lade_bm25()


def ranglisten_bm25(variante, fragen) -> list[list[int]]:
    """Je Frage alle Sucheinheiten, die mit dem höchsten BM25-Score zuerst; bei Gleichstand
    die kleinere Nummer (wie in Qdrant)."""
    bm25 = BM25([e.text for e in variante.einheiten])
    listen = []
    for f in fragen:
        scores = bm25.scores(f["frage"])
        listen.append(sorted(range(len(scores)), key=lambda i: (-scores[i], i)))
    return listen


# Variante aus vergleich.py → Name in der Tabelle
NAMEN = {"Struktur 512 ohne Kopf": "BM25 S512 ohne Kopf",
         "Struktur 512": "BM25 Struktur 512",
         "S512 +Kopf +Satz": "BM25 S512 +Kopf +Satz"}


def main():
    texte = E.lies_gesetze()
    fragen = V.mit_umfeld(texte, V.lies_testset(texte))
    kontexte = K.lies_kontexte(K.MITGELIEFERT, texte)
    erg = {}
    for name, anzeige in NAMEN.items():
        v, zusammenlegen = V.baue(name, texte, kontexte)
        v = dataclasses.replace(v, name=anzeige)
        erg[anzeige] = V.bewerte(v, ranglisten_bm25(v, fragen), fragen, zusammenlegen)
    ohne, kopf, satz = erg.values()
    zeilen = [V.KOPF] + [V.zeile(e) for e in erg.values()]
    zeilen += [V.urteilszeile("", ohne, kopf, "MRR"), V.urteilszeile("", kopf, satz, "MRR")]
    print("\n".join(zeilen))


if __name__ == "__main__":
    main()
