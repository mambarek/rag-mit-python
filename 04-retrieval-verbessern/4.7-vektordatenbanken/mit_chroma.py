"""Chroma: eine Datenbank im eigenen Python-Prozess, gespeichert in einem Ordner."""
import sys
from pathlib import Path

import chromadb
from chromadb.config import Settings

from daten import lade_daten, lade_modell
from messen import KOPF, exakt, plaetze, zeile

ORDNER = Path(__file__).with_name("chroma_daten")
NAME = "handbuch"
FRAGE = "Wie lange ist die Kündigungsfrist?"


def verbinde():
    # Telemetrie aus: ältere Versionen von Chroma schicken sonst anonyme Nutzungsdaten
    einstellungen = Settings(anonymized_telemetry=False)
    return chromadb.PersistentClient(path=str(ORDNER), settings=einstellungen)


def fuelle(client, daten):
    if NAME in [c.name for c in client.list_collections()]:
        client.delete_collection(NAME)  # frisch anfangen, sonst blieben alte Einträge
    sammlung = client.create_collection(
        NAME,
        embedding_function=None,  # eigene Vektoren; sonst bettet Chroma selbst ein
        configuration={"hnsw": {"space": "cosine"}},  # ohne Angabe rechnet Chroma mit l2
    )
    sammlung.add(
        ids=[str(i) for i in range(len(daten.stuecke))],  # IDs sind in Chroma Texte
        embeddings=daten.vektoren,
        documents=[s.text for s in daten.stuecke],
        metadatas=[{"quelle": s.quelle} for s in daten.stuecke],
    )
    return sammlung


def messen():
    daten = lade_daten()
    sammlung = fuelle(verbinde(), daten)
    print(f"Collection {NAME}: {sammlung.count()} Einträge im Ordner {ORDNER.name}")
    alle = len(daten.stuecke)
    antwort = sammlung.query(query_embeddings=daten.fragevektoren, n_results=alle)
    listen = [[int(i) for i in ids] for ids in antwort["ids"]]  # IDs zurück zu Positionen
    bezug = plaetze(exakt(daten), daten)
    print(KOPF)
    print(zeile("exakt (NumPy)", bezug))
    print(zeile("Chroma", plaetze(listen, daten), bezug))
    distanz = antwort["distances"][0][0]  # Frage 1, das erste Stück
    aehnlich = float(daten.fragevektoren[0] @ daten.vektoren[listen[0][0]])
    print(f"Frage 1, erstes Stück: Distanz {distanz:.4f} = 1 - Ähnlichkeit {aehnlich:.4f}")


def zeige(antwort):
    for distanz, meta, text in zip(antwort["distances"][0], antwort["metadatas"][0],
                                   antwort["documents"][0]):
        print(f"  {distanz:.3f}  {meta['quelle']:<12} {text[:52]}")


def filtern(ohne="personal.md"):
    frage = lade_modell().encode_query(FRAGE, normalize_embeddings=True)
    sammlung = verbinde().get_collection(NAME)
    print(FRAGE)
    print("ohne Filter")
    zeige(sammlung.query(query_embeddings=[frage], n_results=2))
    print(f"ohne Stücke aus {ohne}")
    zeige(sammlung.query(query_embeddings=[frage], n_results=2,
                         where={"quelle": {"$ne": ohne}}))  # $ne: nicht gleich


def main(argv=None):
    befehl = sys.argv[1:] if argv is None else argv
    if befehl[:1] == ["filter"]:
        filtern(*befehl[1:2])
    elif befehl in ([], ["messen"]):
        messen()
    else:
        sys.exit("Aufruf: uv run python mit_chroma.py messen | filter [quelle]")


if __name__ == "__main__":
    main()
