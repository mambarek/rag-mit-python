"""Zusammengesetzte Wörter zerlegen, nur mit Wörtern, die im Handbuch selbst vorkommen.

Aufruf: python zerlegen.py zeigen       (Beispiele, wie viele Wörter sich zerlegen lassen)
        python zerlegen.py indexieren   (neuer Sparse-Vektor bm25_teile, nach indexieren.py)
"""
import re
import sys

from qdrant_client import models

from bm25 import STOPPWOERTER
from daten import einbettungstext
from dokument import lade
from indexieren import SAMMLUNG, bm25_dokument, verbinde

FUGEN = ("", "s", "es", "n", "en")  # Fugen wie in Weiterbildung-s-budget
MINDESTENS = 4  # kürzere Teile wären oft Zufall, etwa „rat“ in „Ratgeber“
LANG = 10       # erst ab dieser Länge suchen wir nach Teilen
BEISPIELE = ["Weiterbildungsbudget", "Konferenzticket", "Reisekostenabrechnung"]


def wortschatz(texte):
    """Alle Wörter des Handbuchs ab vier Buchstaben, ohne Stoppwörter."""
    return {w for t in texte for w in re.findall(r"\w+", t.lower())
            if len(w) >= MINDESTENS and w not in STOPPWOERTER}


def teile(wort, wortschatz):
    """Die erste Trennung, bei der beide Teile im Wortschatz stehen; sonst nichts."""
    for i in range(MINDESTENS, len(wort) - MINDESTENS + 1):
        links, rechts = wort[:i], wort[i:]
        for fuge in FUGEN:
            if links.endswith(fuge):
                stamm = links[:len(links) - len(fuge)]  # die Fuge abschneiden
                if stamm in wortschatz and rechts in wortschatz:
                    return [stamm, rechts]
    return []


def mit_teilen(text, wortschatz):
    """Text mit angehängten Teilen: „Weiterbildungsbudget“ wird zu
    „weiterbildungsbudget weiterbildung budget“."""
    aus = []
    for wort in re.findall(r"\w+(?:-\w+)*", text.lower()):
        aus.append(wort)
        if len(wort) >= LANG:
            aus += teile(wort, wortschatz)
    return " ".join(aus)


def indexieren(client, texte, sammlung=SAMMLUNG):
    """Neuer Sparse-Vektor bm25_teile in der bestehenden Sammlung, aus zerlegtem Text."""
    vorhanden = client.get_collection(sammlung).config.params.sparse_vectors or {}
    if "bm25_teile" in vorhanden:
        client.delete_vector_name(sammlung, "bm25_teile")
    art = models.SparseVectorNameConfig(
        sparse=models.SparseVectorConfig(modifier=models.Modifier.IDF))  # wie bm25
    client.create_vector_name(sammlung, vector_name="bm25_teile", vector_name_config=art)
    ws = wortschatz(texte)
    neu = [models.PointVectors(id=i,
                               vector={"bm25_teile": bm25_dokument(mit_teilen(t, ws))})
           for i, t in enumerate(texte)]
    client.update_vectors(sammlung, points=neu, wait=True)


def zeigen(texte):
    ws = wortschatz(texte)
    zerlegbar = [w for w in ws if len(w) >= LANG and teile(w, ws)]
    print(f"Wortschatz: {len(ws)} Wörter, davon {len(zerlegbar)} zerlegbar")
    for wort in BEISPIELE:
        gefunden = teile(wort.lower(), ws)
        print(f"{wort:<22} -> {' + '.join(gefunden) if gefunden else 'bleibt ganz'}")


def main():
    texte = [einbettungstext(s) for s in lade()]
    if sys.argv[1:] == ["indexieren"]:
        indexieren(verbinde(), texte)
        print("bm25_teile angelegt:", len(texte), "Stücke")
    else:
        zeigen(texte)


if __name__ == "__main__":
    main()
