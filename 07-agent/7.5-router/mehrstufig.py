"""Neu in 7.5: ein Router vorweg und mehrstufig suchen (Multi-Hop), als Graph."""
import argparse
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel

from assistent import NICHT_DA, ROLLEN, nummeriert
from crag import frage_modell, melde
from graph import baue_graph as baue_crag
from graph import finde_im_graph, zeichne
from spur import Spur

MAX_SCHRITTE = 3  # höchstens drei Suchen; nach der dritten wird nicht mehr nachgefasst
HINWEIS = "Ich beantworte Fragen zum Handbuch der Nordwind GmbH."
BEISPIEL = ("Ich habe auf einen Link in einer verdächtigen Mail geklickt. "
            "Welche Nummer rufe ich an?")

# Wie in 7.4 zählt jedes Zeichen, auch jeder Zeilenumbruch. Ein \ am Zeilenende setzt die
# Zeile im Code fort, ohne Umbruch im Text.
EINORDNEN = """Du sortierst Nachrichten an den Assistenten für das Handbuch der Nordwind \
GmbH.
weg: "einfach" für eine Frage nach genau einer Sache, "mehrstufig" für eine Frage mit \
mehreren Teilen,
"keine" nur für Grüße, Dank und Bitten ohne Bezug zur Arbeit, etwa Gedichte, Wetter oder \
Rechenaufgaben."""

NACHFASSEN = """Du hilfst, eine Frage zum Handbuch der Nordwind GmbH vollständig zu \
beantworten.
Du bekommst die Frage und die Teilantworten, die schon gefunden sind.
folgefrage: Was muss noch im Handbuch nachgeschlagen werden, damit die Frage ganz \
beantwortet ist?
Eine kurze Frage zu genau einer fehlenden Sache. Frag nicht nach Dingen, nach denen die \
Frage nicht fragt,
und nimm nichts an, was nicht in den Teilantworten steht. Ist schon alles beantwortet, \
bleibt sie leer."""


class Einordnung(BaseModel):
    # Neu in 7.5: Literal erlaubt nur diese drei Werte, Pydantic macht daraus ein enum
    weg: Literal["einfach", "mehrstufig", "keine"]


class Stand(BaseModel):
    folgefrage: str  # leer heißt: alles beantwortet


def ordne_ein(assistent, frage, spur=None):
    """Der Router: einfach, mehrstufig oder keine. Kein JSON gibt einfach, also suchen."""
    spur = spur or Spur()
    with spur.span("einordnen") as daten:
        e = frage_modell(assistent.client, EINORDNEN, frage, Einordnung)
        weg = e.weg if e else "einfach"
        daten.update(weg=weg, ungueltig=e is None)
    melde(f"Router: {weg}")
    return weg


def fasse_nach(assistent, frage, antworten, spur=None):
    """Was fehlt noch? Eine Folgefrage oder leer. Kein JSON gibt leer, also fertig."""
    bisher = "\n".join(f"- {t}" for t in antworten) or "- (noch keine)"
    spur = spur or Spur()
    with spur.span("nachfassen") as daten:
        s = frage_modell(assistent.client, NACHFASSEN,
                         f"Frage: {frage}\n\nTeilantworten:\n{bisher}", Stand)
        folgefrage = s.folgefrage.strip() if s else ""
        daten.update(folgefrage=folgefrage, ungueltig=s is None)
    melde(f"nachfassen: {folgefrage}" if folgefrage else "nachfassen: fertig")
    return folgefrage


class Zustand(TypedDict):
    frage: str
    weg: str  # einfach, mehrstufig oder keine
    schrittfrage: str  # wonach der nächste Schritt sucht; leer: kein Schritt mehr
    gefragt: list  # alle Fragen, nach denen schon gesucht wurde
    stuecke: list  # alle Stücke aller Schritte, in der Reihenfolge ihrer Nummern
    antworten: list  # die Teilantworten
    schritte: list  # je Schritt die Frage und der Text von entscheide
    spur: Spur | None


def nach_weg(z):
    """Die Kante des Routers: welcher Knoten zum Weg gehört."""
    return {"keine": "keine", "einfach": "einmal", "mehrstufig": "schritt"}[z["weg"]]


def nach_schritt(z):
    """Nach dem dritten Schritt ist Schluss, sonst fragen wir, was noch fehlt."""
    return END if len(z["schritte"]) >= MAX_SCHRITTE else "nachfassen"


def nach_nachfassen(z):
    """Eine neue Folgefrage: noch ein Schritt. Sonst fertig."""
    return "schritt" if z["schrittfrage"] else END


def baue_graph(assistent, router=True):
    """Ohne Router beginnt der Graph auf dem Weg, der im Anfangszustand steht."""
    crag = baue_crag(assistent)  # der Graph aus 7.4, einmal gebaut, für jeden Schritt

    def einordnen(z):
        return {"weg": ordne_ein(assistent, z["frage"], z["spur"])}

    def keine(z):
        return {"weg": "keine"}  # keine Suche, kein Modellaufruf

    def einmal(z):
        stuecke, _ = finde_im_graph(crag, z["frage"], z["spur"])  # genau wie 7.4
        text, _ = assistent.entscheide(z["frage"], nummeriert(stuecke), z["spur"])
        return {"stuecke": stuecke, "schritte": [(z["frage"], text)],
                "antworten": [text] if text and text != NICHT_DA else []}

    def schritt(z):
        frage, spur = z["schrittfrage"], z["spur"] or Spur()
        melde(f"Schritt {len(z['schritte']) + 1}: {frage}")
        with spur.span("schritt") as daten:
            daten["frage"] = frage
            neu, _ = finde_im_graph(crag, frage, spur)
            # neue Stücke hinten an, so behalten die alten ihre Nummern [1], [2] ...
            stuecke = z["stuecke"] + [s for s in neu if s not in z["stuecke"]]
            text, _ = assistent.entscheide(frage, nummeriert(stuecke), spur)
        antworten = z["antworten"]
        if text and text != NICHT_DA and text not in antworten:
            antworten = antworten + [text]
        return {"stuecke": stuecke, "antworten": antworten,
                "schritte": z["schritte"] + [(frage, text)]}

    def nachfassen(z):
        folgefrage = fasse_nach(assistent, z["frage"], z["antworten"], z["spur"])
        if folgefrage in z["gefragt"]:
            return {"schrittfrage": ""}  # schon gefragt: fertig
        return {"schrittfrage": folgefrage, "gefragt": z["gefragt"] + [folgefrage]}

    g = StateGraph(Zustand)
    for name, knoten in (("keine", keine), ("einmal", einmal), ("schritt", schritt),
                         ("nachfassen", nachfassen)):
        g.add_node(name, knoten)
    wege = ["keine", "einmal", "schritt"]
    if router:
        g.add_node("einordnen", einordnen)
        g.add_edge(START, "einordnen")
        g.add_conditional_edges("einordnen", nach_weg, wege)
    else:  # Neu in 7.5: eine bedingte Kante gleich ab START, der Weg steht im Zustand
        g.add_conditional_edges(START, nach_weg, wege)
    g.add_edge("keine", END)
    g.add_edge("einmal", END)
    g.add_conditional_edges("schritt", nach_schritt, ["nachfassen", END])
    g.add_conditional_edges("nachfassen", nach_nachfassen, ["schritt", END])
    return g.compile()


def beantworte(graph, frage, spur=None, weg=""):
    """Text, Stücke und was unterwegs geschah. Ohne Router gibt weg den Weg vor."""
    z = graph.invoke({"frage": frage, "weg": weg, "schrittfrage": frage, "gefragt": [frage],
                      "stuecke": [], "antworten": [], "schritte": [], "spur": spur})
    if z["weg"] == "keine":
        text = HINWEIS
    else:
        text = " ".join(z["antworten"]) or NICHT_DA
    info = {"weg": z["weg"], "schritte": z["schritte"],
            "teilantworten": len(z["antworten"])}
    return text, z["stuecke"], info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="*")
    parser.add_argument("--weg", choices=["einfach", "mehrstufig"], help="ohne Router")
    parser.add_argument("--rolle", choices=ROLLEN, default="alle")
    parser.add_argument("--mermaid", action="store_true", help="nur den Graphen zeigen")
    args = parser.parse_args()
    if args.mermaid:
        print(zeichne(baue_graph(None, router=not args.weg)))  # ohne Modelle
        return
    from assistent import Assistent

    frage = " ".join(args.frage) or BEISPIEL
    assistent = Assistent(args.rolle)
    graph = baue_graph(assistent, router=not args.weg)
    text, stuecke, info = beantworte(graph, frage, weg=args.weg or "")
    print(f"Antwort: {text}")
    for n, s in enumerate(stuecke, 1):
        print(f"[{n}] {s.herkunft}")
    print(f"Weg: {info['weg']}, Schritte: {len(info['schritte'])}")


if __name__ == "__main__":
    main()
