"""pgvector: Vektoren als Spalte in Postgres, gesucht mit SQL.

Reihenfolge: erst messen (füllt die Tabelle), dann index und filter.
"""
import os
import sys

import psycopg
from dotenv import load_dotenv
from pgvector.psycopg import register_vector

from daten import lade_daten, lade_modell
from messen import KOPF, exakt, plaetze, zeile

FRAGE = "Wie lange ist die Kündigungsfrist?"
SUCHE = "SELECT id FROM stuecke ORDER BY embedding <=> %s LIMIT %s"  # <=>: Kosinus-Distanz
AEHNLICHSTE = ("SELECT quelle, text, 1 - (embedding <=> %(frage)s) FROM stuecke {wo} "
               "ORDER BY embedding <=> %(frage)s LIMIT 2")  # 1 - Distanz = Ähnlichkeit


def verbinde(*einstellungen):
    """Eine neue Verbindung; Einstellungen wie SET gelten nur für sie.

    Wir setzen sie gleich am Anfang: psycopg bereitet eine Abfrage ab der sechsten
    Ausführung auf dem Server vor, ein späteres SET wirkte darauf in der Probe nicht mehr.
    """
    load_dotenv()
    url = os.getenv("PG_URL", "postgresql://kurs:kurs@localhost:5433/kurs")
    con = psycopg.connect(url, autocommit=True)  # jeder Befehl gilt sofort, ohne commit
    con.execute("CREATE EXTENSION IF NOT EXISTS vector")  # pgvector einschalten
    register_vector(con)  # psycopg lernt den Typ vector kennen
    for befehl in einstellungen:
        con.execute(befehl)
    return con


def fuelle(con, daten):
    con.execute("DROP TABLE IF EXISTS stuecke")  # frisch anfangen, wie in 4.1
    zahlen = daten.vektoren.shape[1]  # bei bge-m3 1024
    con.execute("CREATE TABLE stuecke (id integer PRIMARY KEY, quelle text, text text, "
                f"embedding vector({zahlen}))")
    paare = zip(daten.stuecke, daten.vektoren)
    zeilen = [(i, s.quelle, s.text, v) for i, (s, v) in enumerate(paare)]  # id = Position
    with con.cursor() as cur:
        cur.executemany("INSERT INTO stuecke VALUES (%s, %s, %s, %s)", zeilen)


def suche(con, daten):
    """Je Frage alle Stücke, das nächste zuerst; die id ist die Position des Stücks."""
    listen = []
    for frage in daten.fragevektoren:
        zeilen = con.execute(SUCHE, (frage, len(daten.stuecke))).fetchall()
        listen.append([z[0] for z in zeilen])
    return plaetze(listen, daten)


def scan(con, frage):
    """Aus dem Plan von EXPLAIN die Zeile, die sagt, wie Postgres die Tabelle liest."""
    plan = [z[0] for z in con.execute("EXPLAIN " + SUCHE, (frage, 10))]
    return next(z for z in plan if "Scan" in z).split("(")[0].strip(" ->")


def messen():
    daten = lade_daten()
    con = verbinde()
    fuelle(con, daten)
    anzahl = con.execute("SELECT count(*) FROM stuecke").fetchone()[0]
    print(f"Tabelle stuecke: {anzahl} Zeilen mit je {daten.vektoren.shape[1]} Zahlen")
    bezug = plaetze(exakt(daten), daten)
    print(KOPF)
    print(zeile("exakt (NumPy)", bezug))
    print(zeile("pgvector exakt", suche(con, daten), bezug))


def index():
    daten = lade_daten()
    con = verbinde()
    con.execute("CREATE INDEX IF NOT EXISTS stuecke_hnsw ON stuecke "
                "USING hnsw (embedding vector_cosine_ops)")  # HNSW für die Kosinus-Distanz
    print(f"Planer frei:       {scan(con, daten.fragevektoren[0])}")
    gezwungen = verbinde("SET enable_seqscan = off")  # zur Probe: Durchrechnen verboten
    print(f"Planer gezwungen:  {scan(gezwungen, daten.fragevektoren[0])}")
    bezug = plaetze(exakt(daten), daten)
    print(KOPF)
    print(zeile("exakt (NumPy)", bezug))
    print(zeile("pgvector HNSW", suche(gezwungen, daten), bezug))


def zeige(zeilen):
    for quelle, text, aehnlich in zeilen:
        print(f"  {aehnlich:.3f}  {quelle:<12} {text[:52]}")


def filtern(ohne="personal.md"):
    frage = lade_modell().encode_query(FRAGE, normalize_embeddings=True)
    con = verbinde()
    werte = {"frage": frage, "ohne": ohne}
    print(FRAGE)
    print("ohne Filter")
    zeige(con.execute(AEHNLICHSTE.format(wo=""), werte))
    print(f"ohne Stücke aus {ohne}")
    zeige(con.execute(AEHNLICHSTE.format(wo="WHERE quelle <> %(ohne)s"), werte))


def main(argv=None):
    befehl = sys.argv[1:] if argv is None else argv
    if befehl[:1] == ["filter"]:
        filtern(*befehl[1:2])
    elif befehl == ["index"]:
        index()
    elif befehl in ([], ["messen"]):
        messen()
    else:
        sys.exit("Aufruf: uv run python mit_pgvector.py messen | index | filter [quelle]")


if __name__ == "__main__":
    main()
