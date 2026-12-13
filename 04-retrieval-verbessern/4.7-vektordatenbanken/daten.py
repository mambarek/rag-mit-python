"""Stücke und Testfragen, einmal mit bge-m3 eingebettet: dieselben Vektoren für alle."""
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from dokument import lade

TESTSET = Path(__file__).with_name("testset.jsonl")
MODELL = "BAAI/bge-m3"  # unser Modell seit 2.2: 1024 Zahlen je Vektor


@dataclass
class Daten:
    stuecke: list               # die 47 Stücke aus dokument.py, wie seit 4.2
    vektoren: np.ndarray        # je Stück ein Vektor, auf Länge eins gebracht
    fragen: list                # die Testfragen mit Quelle
    fragevektoren: np.ndarray   # je Frage ein Vektor, gleiche Reihenfolge wie fragen


def schluessel(stueck):
    """Datei und Abschnitt, so wie das Testset die richtige Quelle angibt."""
    return f"{stueck.quelle}#{stueck.abschnitte[0]}"


def einbettungstext(stueck):
    """Die Herkunftszeile steht über dem Text, wenn es eine gibt (wie seit 4.2)."""
    if stueck.herkunft:
        return f"{stueck.herkunft}\n{stueck.text}"
    return stueck.text


def lies_testset():
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]
    return [f for f in fragen if f["quellen"]]


def lade_modell():
    from sentence_transformers import SentenceTransformer  # Import dauert, darum erst hier

    return SentenceTransformer(MODELL)


def lade_daten(modell=None):
    modell = modell or lade_modell()
    stuecke, fragen = lade(), lies_testset()
    texte = [einbettungstext(s) for s in stuecke]
    vektoren = modell.encode_document(texte, normalize_embeddings=True)
    fragetexte = [f["frage"] for f in fragen]
    fragevektoren = modell.encode_query(fragetexte, normalize_embeddings=True)
    # float32: so will FAISS die Zahlen haben, 4 Byte je Zahl wie in 4.6
    vektoren, fragevektoren = vektoren.astype(np.float32), fragevektoren.astype(np.float32)
    return Daten(stuecke, vektoren, fragen, fragevektoren)
