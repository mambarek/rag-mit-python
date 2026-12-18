"""Neu in 7.4: derselbe Ablauf wie in crag.py, als Graph mit LangGraph."""
import argparse
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from assistent import K, NICHT_DA, ROLLEN, nummeriert
from crag import melde, pruefe, umformuliere
from rerank import KANDIDATEN
from spur import Spur

MAX_SUCHLAEUFE = 2  # die erste Suche und höchstens eine mit der neuen Frage


class Zustand(TypedDict):
    """Was die Knoten sich weitergeben: ein Dictionary mit festen Schlüsseln.

    Kein Pydantic, keine Prüfung zur Laufzeit; die Namen helfen beim Lesen.
    """
    frage: str
    suchfrage: str  # leer, bis umformuliert wurde
    liste: list  # die ersten zehn der letzten Suche
    erste: list  # die ersten drei der ersten Suche, für den Rückfall
    stuecke: list  # was am Ende an entscheide geht
    weg: str
    suchlaeufe: int
    spur: Spur | None


def nach_pruefen(z):
    """Passt einer, sind wir fertig. Sonst breiter, nach der zweiten Suche Rückfall."""
    if z["stuecke"]:
        return END
    return "breiter" if z["suchlaeufe"] < MAX_SUCHLAEUFE else "rueckfall"


def nach_breiter(z):
    """Passt einer der ersten zehn, sind wir fertig. Sonst die Frage umformulieren."""
    return END if z["stuecke"] else "umformulieren"


def nach_umformulieren(z):
    """Mit der neuen Frage noch einmal suchen. Gibt es keine, Rückfall."""
    return "suchen" if z["suchfrage"] else "rueckfall"


def baue_graph(assistent):
    """Fünf Knoten, drei Wegfunktionen. Die Knoten sehen den assistent."""

    def suchen(z):
        liste = assistent.finde(z["suchfrage"] or z["frage"], z["spur"], anzahl=KANDIDATEN)
        neu = {"liste": liste, "suchlaeufe": z["suchlaeufe"] + 1}
        if z["suchlaeufe"] == 0:
            neu["erste"] = liste[:K]
        return neu

    def pruefen(z):
        erste = z["liste"][:K]
        if pruefe(assistent, z["frage"], erste, streng=True, spur=z["spur"]):
            return {"stuecke": erste, "weg": "erste" if z["suchlaeufe"] == 1 else "neu"}
        return {"stuecke": []}

    def breiter(z):
        passend = pruefe(assistent, z["frage"], z["liste"], streng=False, spur=z["spur"])
        if passend:
            return {"stuecke": [z["liste"][n] for n in passend], "weg": "breiter"}
        return {"stuecke": []}

    def umformulieren(z):
        return {"suchfrage": umformuliere(assistent, z["frage"], z["spur"]) or ""}

    def rueckfall(z):
        melde("Rückfall: die ersten drei Treffer")
        return {"stuecke": z["erste"], "weg": "rückfall"}

    g = StateGraph(Zustand)
    g.add_node("suchen", suchen)
    g.add_node("pruefen", pruefen)
    g.add_node("breiter", breiter)
    g.add_node("umformulieren", umformulieren)
    g.add_node("rueckfall", rueckfall)
    g.add_edge(START, "suchen")
    g.add_edge("suchen", "pruefen")
    g.add_conditional_edges("pruefen", nach_pruefen, ["breiter", "rueckfall", END])
    g.add_conditional_edges("breiter", nach_breiter, ["umformulieren", END])
    g.add_conditional_edges("umformulieren", nach_umformulieren, ["suchen", "rueckfall"])
    g.add_edge("rueckfall", END)
    return g.compile()


def finde_im_graph(graph, frage, spur=None):
    """Wie finde_geprueft in crag.py: Stücke und Weg."""
    z = graph.invoke({"frage": frage, "suchfrage": "", "suchlaeufe": 0, "stuecke": [],
                      "spur": spur})
    return z["stuecke"], z["weg"]


def zeichne(graph):
    """Der Graph als Mermaid-Text, ohne Webdienst."""
    return graph.get_graph().draw_mermaid()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="*")
    parser.add_argument("--rolle", choices=ROLLEN, default="alle")
    parser.add_argument("--mermaid", action="store_true", help="nur den Graphen zeigen")
    args = parser.parse_args()
    if args.mermaid:
        print(zeichne(baue_graph(None)))  # ohne Modelle
        return
    from assistent import Assistent

    frage = " ".join(args.frage) or "Gibt es ein Jobticket?"
    assistent = Assistent(args.rolle)
    stuecke, weg = finde_im_graph(baue_graph(assistent), frage)
    text, a = assistent.entscheide(frage, nummeriert(stuecke))
    print(f"Antwort: {text}")
    if text != NICHT_DA:
        for b in a.belege:
            print(f"Beleg:   „{b}“")
    for n, s in enumerate(stuecke, 1):
        print(f"[{n}] {s.herkunft}")
    print(f"Weg: {weg}")


if __name__ == "__main__":
    main()
