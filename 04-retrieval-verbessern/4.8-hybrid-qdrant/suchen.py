"""Suchen in handbuch_hybrid: BM25 auf zwei Wegen, mit Standardwerten, Fusion in Qdrant.

Aufruf: python suchen.py "Frage" weg [weg]
Wege: bm25 (deutsch), volltext, standard (Standardwerte), rrf und dbsf (dicht und bm25)
"""
import sys

from qdrant_client import models

from indexieren import SAMMLUNG, bm25_dokument, verbinde

ANZAHL = 3  # Treffer je Weg im Bild


def kurz(herkunft):
    """Nur der letzte Teil der Herkunft, damit die Zeile ins Bild passt."""
    return herkunft.split("›")[-1].strip()


def treffer(client, weg, frage, vektor=None, sammlung=SAMMLUNG, anzahl=ANZAHL, vorab=47):
    """Eine Abfrage an Qdrant; vektor braucht nur die Fusion (dicht und bm25)."""
    if weg == "volltext":
        abfrage = {"query": models.TextQuery(text=frage), "using": "text"}
    elif weg == "bm25":
        abfrage = {"query": bm25_dokument(frage), "using": "bm25"}
    elif weg == "standard":  # ohne Optionen: englisch, mittlere Länge 256
        abfrage = {"query": bm25_dokument(frage, None), "using": "bm25_std"}
    else:
        art = models.Fusion.RRF if weg == "rrf" else models.Fusion.DBSF
        vor = [models.Prefetch(query=vektor, using="dicht", limit=vorab),
               models.Prefetch(query=bm25_dokument(frage), using="bm25", limit=vorab)]
        abfrage = {"prefetch": vor, "query": models.FusionQuery(fusion=art)}
    return client.query_points(sammlung, limit=anzahl, with_payload=True, **abfrage).points


def zeilen(weg, punkte):
    """Je Treffer eine Zeile: Weg (nur in der ersten), Platz, Score, Herkunft und Datei."""
    aus = []
    for rang, p in enumerate(punkte, 1):
        vorn = weg if rang == 1 else ""
        herkunft = kurz(p.payload["herkunft"])
        zeile = f"{vorn:<10}{rang}. {p.score:>6.2f}  {herkunft} ({p.payload['quelle']})"
        aus.append(zeile[:86])  # höchstens 86 Zeichen im Terminal
    return aus


def main():
    frage, *wege = sys.argv[1:]
    client = verbinde()
    vektor = None
    if {"rrf", "dbsf"} & set(wege):
        from daten import lade_modell

        vektor = lade_modell().encode_query(frage, normalize_embeddings=True).tolist()
    print(f"Frage: {frage}")
    for weg in wege:
        for zeile in zeilen(weg, treffer(client, weg, frage, vektor)):
            print(zeile)


if __name__ == "__main__":
    main()
