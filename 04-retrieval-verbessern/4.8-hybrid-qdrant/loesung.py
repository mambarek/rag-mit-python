"""Lösung zur Übung 4.8: k-Reihe, Standardwert-Falle, RRF mit Gewichten, Reisekosten.

Aufruf (nach indexieren.py; reisekosten nach zerlegen.py und m3_sparse.py indexieren):
  python loesung.py k | falle | gewichte | reisekosten
"""
import sys

from qdrant_client import models

from daten import einbettungstext, lade_daten, lade_modell
from indexieren import OPTIONEN, SAMMLUNG, bm25_dokument, verbinde
from messen import Scores, mit_gewicht, mit_rrf, nur, qdrant_liste, tabelle
from suchen import treffer, zeilen
from zerlegen import mit_teilen

FALLEN = {  # je eine Einstellung englisch, der Rest bleibt deutsch
    "nur Stemmer englisch": {**OPTIONEN,
                             "stemmer": {"type": "snowball", "language": "english"}},
    "nur Stoppwörter engl.": {**OPTIONEN, "stopwords": "english"},
    "nur avg_len 256": {**OPTIONEN, "avg_len": 256},
}
REISE = "Wie reiche ich meine Reisekostenabrechnung ein?"


def k_reihe(client, daten, sammlung=SAMMLUNG):
    """Aufgabe 1: unser rrf mit verschiedenen k, BM25 von Hand wie in 4.3."""
    s = Scores(client, daten, sammlung)
    eintraege = [(f"RRF k={k}", mit_rrf(s, s.von_hand, k)) for k in (1, 2, 5, 10, 30, 60)]
    return tabelle(daten, "RRF k=60", eintraege)


def falle(client, daten, sammlung=SAMMLUNG):
    """Aufgabe 2: je eine Einstellung englisch, als Sparse-Vektor nachträglich angelegt."""
    s = Scores(client, daten, sammlung)
    texte = [einbettungstext(st) for st in daten.stuecke]
    eintraege = [("Qdrant deutsch", nur(s.deutsch)), ("Standardwerte", nur(s.standard))]
    namen = []
    for nr, (name, optionen) in enumerate(FALLEN.items()):
        vektor = f"falle_{nr}"
        art = models.SparseVectorNameConfig(
            sparse=models.SparseVectorConfig(modifier=models.Modifier.IDF))
        client.create_vector_name(sammlung, vector_name=vektor, vector_name_config=art)
        client.update_vectors(sammlung, points=[
            models.PointVectors(id=i, vector={vektor: bm25_dokument(t, optionen)})
            for i, t in enumerate(texte)], wait=True)
        namen.append(vektor)

        def scores(frage, v, vektor=vektor, optionen=optionen):  # dieselben Optionen fragen
            return s.aus_qdrant(bm25_dokument(frage, optionen), vektor)
        eintraege.append((name, nur(scores)))
    try:
        return tabelle(daten, "Qdrant deutsch", eintraege)
    finally:
        for vektor in namen:
            client.delete_vector_name(sammlung, vektor)


def rrf_mit_gewichten(s, gewichte):
    """Qdrants RRF, die dichte Liste zählt mehr; Gleichstand wieder nach Nummer."""
    def liste(frage, vektor):
        vor = [models.Prefetch(query=vektor.tolist(), using="dicht", limit=s.anzahl),
               models.Prefetch(query=bm25_dokument(frage), using="bm25", limit=s.anzahl)]
        abfrage = models.RrfQuery(rrf=models.Rrf(weights=gewichte))
        punkte = s.client.query_points(s.sammlung, prefetch=vor, query=abfrage,
                                       limit=s.anzahl).points
        return qdrant_liste(punkte, s.anzahl)
    return liste


def rrf_gewichte(client, daten, sammlung=SAMMLUNG):
    """Aufgabe 3: kommt RRF mit Gewichten an die gewichtete Fusion aus 4.3 heran?"""
    s = Scores(client, daten, sammlung)
    eintraege = [("gewichtet 0,8 (4.3)", mit_gewicht(s, s.von_hand)),
                 ("Qdrant-RRF (k=2)", s.in_qdrant("rrf")),
                 ("RRF Gewichte 0,8/0,2", rrf_mit_gewichten(s, [0.8, 0.2])),
                 ("RRF Gewichte 4/1", rrf_mit_gewichten(s, [4.0, 1.0]))]
    return tabelle(daten, "gewichtet 0,8 (4.3)", eintraege)


def reisekosten(client, m3, sammlung=SAMMLUNG):
    """Aufgabe 4: je zwei Treffer mit BM25, mit zerlegtem Text und mit bge-m3 sparse."""
    from dokument import lade
    from m3_sparse import suchen
    from zerlegen import wortschatz

    ws = wortschatz([einbettungstext(st) for st in lade()])
    teile = client.query_points(sammlung, query=bm25_dokument(mit_teilen(REISE, ws)),
                                using="bm25_teile", limit=2, with_payload=True).points
    aus = [f"Frage: {REISE}"]
    aus += zeilen("bm25", treffer(client, "bm25", REISE, sammlung=sammlung, anzahl=2))
    aus += zeilen("+ Teile", teile)
    aus += zeilen("m3", suchen(client, m3, REISE, sammlung, anzahl=2))
    return aus


def main():
    befehl = (sys.argv[1:] or ["k"])[0]
    client = verbinde()
    if befehl == "reisekosten":
        from m3_sparse import M3

        ausgabe = reisekosten(client, M3())
    else:
        funktion = {"k": k_reihe, "falle": falle, "gewichte": rrf_gewichte}[befehl]
        ausgabe = funktion(client, lade_daten(lade_modell()))
    for text in ausgabe:
        print(text)


if __name__ == "__main__":
    main()
