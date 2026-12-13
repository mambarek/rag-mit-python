"""Ein Embedding-Modell hinter einer OpenAI-kompatiblen Schnittstelle messen."""
import os
import sys
import time

import numpy as np
from dotenv import load_dotenv

from dokument import lade
from experiment import messe, protokolliere
from hybrid import Suche
from indexieren import indexiere, verbinde


class ApiModell:
    """Sieht für unseren Code aus wie ein SentenceTransformer, fragt aber einen Server."""

    def __init__(self, client, modell, anweisung="", stapel=64):
        self.client, self.modell = client, modell
        self.anweisung, self.stapel = anweisung, stapel

    def _vektoren(self, texte):
        vektoren = []
        for i in range(0, len(texte), self.stapel):  # nicht alles in eine Anfrage
            antwort = self.client.embeddings.create(model=self.modell,
                                                    input=texte[i:i + self.stapel])
            vektoren += [d.embedding for d in antwort.data]
        v = np.array(vektoren)
        return v / np.linalg.norm(v, axis=1, keepdims=True)  # nicht jeder Server tut das

    def encode_document(self, texte, **_):
        return self._vektoren(list(texte))

    def encode_query(self, frage, **_):
        return self._vektoren([self.anweisung + frage])[0]  # Anweisung selbst davor


def einstellungen():
    """Adresse, Modell, Schlüssel und Anweisung; ohne Angaben bge-m3 bei Ollama."""
    load_dotenv()
    return (os.getenv("EMBED_BASE_URL", "http://localhost:11434/v1"),
            os.getenv("EMBED_MODEL", "bge-m3"),
            os.getenv("EMBED_API_KEY", "ollama"),
            os.getenv("EMBED_ANWEISUNG", ""))


def lauf_name():
    """Name des Laufs: als Argument beim Start, sonst api-<Modell>."""
    if len(sys.argv) > 1:
        return sys.argv[1]
    return f"api-{einstellungen()[1]}"


def main():
    from openai import OpenAI

    url, name, schluessel, anweisung = einstellungen()
    modell = ApiModell(OpenAI(base_url=url, api_key=schluessel), name, anweisung)
    client, ziel = verbinde(), "handbuch-api"
    indexiere(client, modell, lade(), ziel)
    suche = Suche(client, modell, ziel)
    messe(suche, None, 1.0, 0, anzahl=1)  # aufwärmen, zählt nicht
    start = time.perf_counter()
    plaetze = messe(suche, None, 1.0, 0)  # nur dicht: das Modell allein
    ms = (time.perf_counter() - start) * 1000 / len(plaetze)
    einst = {"modell": name, "gewicht": 1.0, "kandidaten": 0, "reranker": None}
    lauf = protokolliere(lauf_name(), einst, plaetze, ms)
    print(f"{lauf['name']}: Treffer@1 {lauf['treffer1']:.2f}  MRR {lauf['mrr']:.2f}  "
          f"{lauf['ms_je_frage']:.0f} ms je Frage")


if __name__ == "__main__":
    main()
