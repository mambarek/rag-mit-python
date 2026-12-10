"""Neu in 8.1: Die Folgefrage wird mit dem Verlauf zu einer eigenständigen Frage."""
import argparse
from typing import Literal

from pydantic import BaseModel, Field

from assistent import ROLLEN, Assistent, nummeriert
from crag import frage_modell, melde
from graph import baue_graph, finde_im_graph
from spur import Spur

LAENGE = 1000  # Zeichen je Nachricht, die API lehnt längere ab
NACHRICHTEN = 6  # die letzten drei Wechsel

# Wörtlich wie in der Probe gewählt: erst das Thema, dann die Frage mit diesem Thema.
UMSCHREIBEN = """Du bekommst den Verlauf eines Gesprächs über das Handbuch der Nordwind \
GmbH und eine neue Nachricht.
thema: worum es in der neuen Nachricht geht, in wenigen Wörtern. Fehlt es in der \
Nachricht, nimm es aus dem Verlauf.
frage: die neue Nachricht als vollständige Frage mit diesem Thema, die man ohne den \
Verlauf versteht. Beantworte sie nicht."""


class Nachricht(BaseModel):
    """Eine Nachricht im Verlauf. Andere Rollen als diese beiden gibt es nicht."""
    rolle: Literal["nutzer", "assistent"]
    text: str = Field(max_length=LAENGE)


class Umgeschrieben(BaseModel):
    thema: str  # zuerst: das Modell legt sich fest, worum es geht
    frage: str


def verlauf_text(verlauf):
    """Je Nachricht eine Zeile, so wie ein Mensch den Verlauf liest."""
    namen = {"nutzer": "Nutzer", "assistent": "Assistent"}
    return "\n".join(f"{namen[n.rolle]}: {n.text}" for n in verlauf)


def eigenstaendig(assistent, nachricht, verlauf, spur=None):
    """Die Nachricht als Frage, die man ohne Verlauf versteht. Ohne Verlauf: sie selbst."""
    if not verlauf:
        return nachricht  # die erste Nachricht läuft wie bisher, ohne Modellaufruf
    spur = spur or Spur()
    with spur.span("umschreiben") as daten:
        text = f"Verlauf:\n{verlauf_text(verlauf)}\n\nNeue Nachricht: {nachricht}"
        neu = frage_modell(assistent.client, UMSCHREIBEN, text, Umgeschrieben)
        frage = neu.frage.strip() if neu else ""
        if len(frage) > LAENGE:  # länger als eine Nachricht: wohl der Verlauf abgeschrieben
            frage = ""
        daten.update(nachricht=nachricht, thema=neu.thema if neu else None,
                     frage=frage or nachricht, nachrichten=len(verlauf),
                     ungueltig=not frage)
    if not frage:
        melde("umschreiben: ungültig, es gilt die Nachricht")
        return nachricht
    return frage


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("nachrichten", nargs="+", help="ein Gespräch, der Reihe nach")
    parser.add_argument("--rolle", choices=ROLLEN, default="alle")
    parser.add_argument("--ohne", action="store_true", help="jede Nachricht für sich")
    args = parser.parse_args()
    assistent = Assistent(args.rolle)
    graph = baue_graph(assistent)
    verlauf = []
    for nachricht in args.nachrichten:
        print(f"Du: {nachricht}")
        frage = nachricht if args.ohne else eigenstaendig(assistent, nachricht, verlauf)
        if frage != nachricht:
            print(f"Verstanden als: {frage}")
        stuecke, _ = finde_im_graph(graph, frage)
        text, _ = assistent.entscheide(frage, nummeriert(stuecke))
        print(f"Antwort: {text}")
        for n, s in enumerate(stuecke, 1):
            print(f"[{n}] {s.herkunft}")
        print()
        verlauf = [*verlauf, Nachricht(rolle="nutzer", text=nachricht[:LAENGE]),
                   Nachricht(rolle="assistent", text=text[:LAENGE])][-NACHRICHTEN:]


if __name__ == "__main__":
    main()
