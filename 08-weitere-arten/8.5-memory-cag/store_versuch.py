"""Neu in 8.5: das Praxiswerkzeug. Der Store von LangGraph als Sammlung freier
Erinnerungen, mit semantischer Suche und einem Namensraum je Nutzer. Nur zum Ansehen.

uv run python store_versuch.py "Kann ich mit dem Auto kommen?"
"""
import argparse

from langgraph.store.memory import InMemoryStore

ERINNERUNGEN = {
    "nutzer-1": ["Arbeitet in Leipzig.", "Fährt mit dem Fahrrad zur Arbeit.",
                 "Hat eine Tochter, sie ist drei Jahre alt.",
                 "Will sich in Python weiterbilden."],
    "nutzer-2": ["Arbeitet am Hauptsitz in Hamburg."],
}


def baue_store(einbetten, dims=1024):
    """Ein Store im Speicher. index: Mit dieser Funktion bettet er Fragen und das Feld
    „text“ jedes Werts ein. Ohne fields wäre es das ganze Dictionary als JSON."""
    store = InMemoryStore(index={"embed": einbetten, "dims": dims, "fields": ["text"]})
    for nutzer, texte in ERINNERUNGEN.items():
        for n, text in enumerate(texte, 1):
            # Namensraum, Schlüssel, Wert
            store.put((nutzer, "erinnerungen"), f"e{n}", {"text": text})
    return store


def suche(store, nutzer, frage, anzahl=2):
    """Die ähnlichsten Erinnerungen, nur im Namensraum dieses Nutzers."""
    treffer = store.search((nutzer, "erinnerungen"), query=frage, limit=anzahl)
    return [(t.value["text"], t.score) for t in treffer]


def main():
    from sentence_transformers import SentenceTransformer

    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="?", default="Kann ich mit dem Auto kommen?")
    args = parser.parse_args()
    modell = SentenceTransformer("BAAI/bge-m3")  # wie bei der Suche im Handbuch

    def einbetten(texte):
        return modell.encode(list(texte), normalize_embeddings=True).tolist()

    store = baue_store(einbetten)
    print(f"Frage: {args.frage}")
    for text, wert in suche(store, "nutzer-1", args.frage):
        print(f"  {wert:.3f}  {text}")
    print(f"Namensräume: {store.list_namespaces()}")
    store.delete(("nutzer-1", "erinnerungen"), "e1")
    print(f"Nach delete: {store.get(('nutzer-1', 'erinnerungen'), 'e1')}")
    try:  # Speicherfrist in Minuten; geht nur mit einem Store in einer Datenbank
        store.put(("nutzer-1", "erinnerungen"), "e5", {"text": "Neu."}, ttl=60 * 24 * 365)
    except NotImplementedError as fehler:
        print(f"ttl: {fehler}")


if __name__ == "__main__":
    main()
