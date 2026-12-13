"""Gelernte Gewichte für Wörter: bge-m3 sparse, ohne Zusatzpaket.

bge-m3 hat neben dem dichten Vektor eine kleine Schicht, die jedem Token ein Gewicht gibt.
Ihre Gewichte stehen in sparse_linear.pt im offiziellen Modell-Repo (3,5 KB, einmal laden).

Aufruf: python m3_sparse.py zeigen
        python m3_sparse.py indexieren      (neuer Sparse-Vektor m3, nach indexieren.py)
        python m3_sparse.py suchen "Text"
"""
import sys

import torch
from huggingface_hub import hf_hub_download
from qdrant_client import models

from daten import MODELL, einbettungstext, lade_modell
from dokument import lade
from indexieren import SAMMLUNG, verbinde
from suchen import zeilen

# der Stand des Modell-Repos, mit dem wir gemessen haben
REVISION = "5617a9f61b028005a4858fdac845db406aefb181"
BEISPIEL = "Wie hoch ist das Weiterbildungsbudget?"


def lade_linear():
    """Die Schicht 1024 -> 1 mit ihren Gewichten aus sparse_linear.pt."""
    try:
        pfad = hf_hub_download(MODELL, "sparse_linear.pt", revision=REVISION)
    except Exception as fehler:  # ohne Netz und ohne die Datei im Cache
        raise SystemExit("sparse_linear.pt fehlt im Modell-Cache. Einmal mit Netz laden, "
                         "siehe README (Lektion 4.8).") from fehler
    linear = torch.nn.Linear(1024, 1)
    # weights_only: nur Zahlen laden, keinen Python-Code aus der Datei
    linear.load_state_dict(torch.load(pfad, map_location="cpu", weights_only=True))
    return linear


def sparse_aus(ids, gewichte, spezial):
    """Je Token-Nummer das größte Gewicht; Spezial-Token und Nullen fallen weg."""
    aus = {}
    for i, g in zip(ids, gewichte):
        if i not in spezial and g > 0:
            aus[i] = max(aus.get(i, 0.0), g)
    return aus


def als_vektor(gewichte):
    """Für Qdrant: Nummern und Gewichte als Sparse-Vektor."""
    return models.SparseVector(indices=list(gewichte), values=list(gewichte.values()))


class M3:
    def __init__(self, modell=None):
        self.modell = modell or lade_modell()
        self.tokenizer = self.modell.tokenizer
        self.netz = self.modell[0].auto_model.eval()  # das Netz selbst, ohne Pooling
        self.linear = lade_linear().to(self.netz.device)
        self.spezial = set(self.tokenizer.all_special_ids)

    @torch.no_grad()  # nur rechnen, nichts lernen
    def gewichte(self, text):
        ein = self.tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
        ein = {name: t.to(self.netz.device) for name, t in ein.items()}
        zustaende = self.netz(**ein).last_hidden_state[0]  # je Token 1024 Zahlen
        g = torch.relu(self.linear(zustaende)).squeeze(-1).cpu()  # je Token ein Gewicht
        return sparse_aus(ein["input_ids"][0].tolist(), g.tolist(), self.spezial)

    def tokens(self, gewichte):
        """Dieselben Gewichte, mit den Token statt der Nummern."""
        return {self.tokenizer.convert_ids_to_tokens(i): g for i, g in gewichte.items()}


def indexieren(client, m3, texte, sammlung=SAMMLUNG):
    """Neuer Sparse-Vektor m3, ohne IDF: die Gewichte hat das Modell gelernt."""
    vorhanden = client.get_collection(sammlung).config.params.sparse_vectors or {}
    if "m3" in vorhanden:
        client.delete_vector_name(sammlung, "m3")
    art = models.SparseVectorNameConfig(sparse=models.SparseVectorConfig())  # ohne Modifier
    client.create_vector_name(sammlung, vector_name="m3", vector_name_config=art)
    neu = [models.PointVectors(id=i, vector={"m3": als_vektor(m3.gewichte(t))})
           for i, t in enumerate(texte)]
    client.update_vectors(sammlung, points=neu, wait=True)


def suchen(client, m3, text, sammlung=SAMMLUNG, anzahl=3):
    return client.query_points(sammlung, query=als_vektor(m3.gewichte(text)), using="m3",
                               limit=anzahl, with_payload=True).points


def main():
    befehl, *rest = sys.argv[1:] or ["zeigen"]
    m3 = M3()
    if befehl == "indexieren":
        texte = [einbettungstext(s) for s in lade()]
        indexieren(verbinde(), m3, texte)
        print("m3 angelegt:", len(texte), "Stücke")
    elif befehl == "suchen":
        print(f"Frage: {rest[0]}")
        for zeile in zeilen("m3", suchen(verbinde(), m3, rest[0])):
            print(zeile)
    else:
        tokens = m3.tokens(m3.gewichte(BEISPIEL))
        print(BEISPIEL)
        for token, g in sorted(tokens.items(), key=lambda paar: -paar[1])[:6]:
            print(f"  {token:<16}{g:.2f}")
        print("Budget allein:", " ".join(m3.tokens(m3.gewichte("Budget"))))


if __name__ == "__main__":
    main()
