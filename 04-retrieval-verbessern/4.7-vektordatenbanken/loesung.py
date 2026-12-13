"""Lösung zu Aufgabe 3: nur Stücke aus erlaubten Quellen, in Postgres und in Chroma.

Vorher einmal: uv run python mit_pgvector.py messen und uv run python mit_chroma.py messen.
Aufruf: uv run python loesung.py urlaub.md arbeit.md
"""
import sys

import mit_chroma
import mit_pgvector
from daten import lade_modell

FRAGE = "Wie lange ist die Kündigungsfrist?"


def in_postgres(con, frage, quellen, k=3):
    """= ANY: die Quelle steht in der Liste; psycopg macht aus der Python-Liste ein Array."""
    sql = ("SELECT quelle, 1 - (embedding <=> %(frage)s) FROM stuecke "
           "WHERE quelle = ANY(%(quellen)s) ORDER BY embedding <=> %(frage)s LIMIT %(k)s")
    return con.execute(sql, {"frage": frage, "quellen": quellen, "k": k}).fetchall()


def in_chroma(sammlung, frage, quellen, k=3):
    """$in: die Quelle steht in der Liste; Chroma gibt Distanzen zurück, 1 - Distanz."""
    antwort = sammlung.query(query_embeddings=[frage], n_results=k,
                             where={"quelle": {"$in": quellen}})
    metas, distanzen = antwort["metadatas"][0], antwort["distances"][0]
    return [(m["quelle"], 1 - d) for m, d in zip(metas, distanzen)]


def main(argv=None):
    quellen = (sys.argv[1:] if argv is None else argv) or ["urlaub.md", "arbeit.md"]
    frage = lade_modell().encode_query(FRAGE, normalize_embeddings=True)
    with mit_pgvector.verbinde() as con:
        pg = in_postgres(con, frage, quellen)
    ch = in_chroma(mit_chroma.verbinde().get_collection(mit_chroma.NAME), frage, quellen)
    print(f"{FRAGE} (erlaubt: {', '.join(quellen)})")
    print(f"  {'Postgres':<27}  Chroma")
    for (q1, a1), (q2, a2) in zip(pg, ch):
        print(f"  {a1:.3f}  {q1:<20}  {a2:.3f}  {q2}")


if __name__ == "__main__":
    main()
