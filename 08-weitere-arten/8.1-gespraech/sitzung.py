"""Neu in 8.1, zum Vergleich: Der Verlauf liegt auf dem Server, je Gespräch eine thread_id.

Wie beim Agenten in 7.2 speichert ein Checkpointer den Zustand des Graphen. InMemorySaver
hält ihn nur im Speicher; im Betrieb käme eine Datenbank dazu, mit Löschfrist, und jede
thread_id gehört zu genau einem angemeldeten Nutzer.
"""
import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from assistent import Assistent, nummeriert
from gespraech import LAENGE, NACHRICHTEN, Nachricht, eigenstaendig
from graph import baue_graph, finde_im_graph


class Gespraech(TypedDict):
    nachricht: str  # die neue Nachricht
    frage: str  # wie sie verstanden wurde
    verlauf: Annotated[list, operator.add]  # neue Einträge kommen hinten dazu


def baue_sitzung(assistent, graph, checkpointer):
    """Ein Knoten wie die API: umschreiben, suchen, antworten, den Verlauf verlängern."""

    def antworten(z):
        verlauf = [Nachricht(rolle=n["rolle"], text=n["text"][:LAENGE])  # gespeichert ganz
                   for n in z["verlauf"][-NACHRICHTEN:]]
        frage = eigenstaendig(assistent, z["nachricht"], verlauf)
        stuecke, _ = finde_im_graph(graph, frage)
        text, _ = assistent.entscheide(frage, nummeriert(stuecke))
        return {"frage": frage, "verlauf": [{"rolle": "nutzer", "text": z["nachricht"]},
                                            {"rolle": "assistent", "text": text}]}

    g = StateGraph(Gespraech)
    g.add_node("antworten", antworten)
    g.add_edge(START, "antworten")
    g.add_edge("antworten", END)
    return g.compile(checkpointer=checkpointer)


def sage(sitzung, thread_id, nachricht):
    """Eine Nachricht in einem Gespräch. Den Verlauf holt der Checkpointer selbst."""
    z = sitzung.invoke({"nachricht": nachricht}, {"configurable": {"thread_id": thread_id}})
    return z["frage"], z["verlauf"][-1]["text"], len(z["verlauf"])


def main():
    assistent = Assistent()
    sitzung = baue_sitzung(assistent, baue_graph(assistent), InMemorySaver())
    for thread_id, nachricht in [("1", "Was erstattet Nordwind für ein Hotel?"),
                                 ("1", "Und in Hamburg?"), ("2", "Und in Hamburg?")]:
        frage, text, anzahl = sage(sitzung, thread_id, nachricht)
        print(f"thread_id {thread_id}, Du: {nachricht}")
        if frage != nachricht:
            print(f"Verstanden als: {frage}")
        print(f"Assistent: {text}")
        print(f"Im Gespräch {thread_id} gespeichert: {anzahl} Nachrichten\n")


if __name__ == "__main__":
    main()
