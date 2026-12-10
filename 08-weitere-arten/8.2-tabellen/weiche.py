"""Neu in 8.2: erst das Handbuch wie in 8.1. Nur wenn es die Frage nicht beantwortet,
entscheidet eine Weiche: Kurse suchen, Tabellen auswerten oder keine Antwort."""
from dataclasses import dataclass, field
from typing import Literal

from pydantic import BaseModel

from abfrage import fuer_client, werte_aus
from assistent import NICHT_DA, nummeriert
from crag import frage_modell
from datenbank import TABELLEN
from graph import finde_im_graph
from kurse import quelle, suche_kurse

# Was das Modell über jede Tabelle erfährt; welche es sieht, hängt an der Rolle
BESCHREIBUNG = {
    "kurse": "den Kurskatalog (Titel, Thema, Ort, Beginn, Tage, Preis, Beschreibung)",
    "urlaub": ("die Urlaubskonten der Beschäftigten "
               "(Team, Standort, Anspruch, genommene Tage)"),
}
KOPF = """Das Handbuch der Nordwind GmbH hat die Frage nicht beantwortet. \
Entscheide, ob die Tabellen helfen."""
WEGE = """quelle: suchen, wenn jemand passende Weiterbildungskurse finden will.
auswerten, wenn die Frage Einträge der Tabellen zählt, summiert, mittelt, vergleicht oder \
einen Wert nachschlägt.
keine, wenn die Antwort nicht in diesen Tabellen stehen kann."""


class Weiche(BaseModel):
    quelle: Literal["suchen", "auswerten", "keine"]


@dataclass
class Ausgang:
    ausgang: str  # handbuch, suchen, auswerten oder keine
    text: str
    quellen: list[str]
    abfrage: dict | None = None  # was der Client von der Abfrage sieht
    kurse: list[int] = field(default_factory=list)  # Nummern der gezeigten Kurse
    belege: list[str] = field(default_factory=list)  # nur beim Handbuch


def weiche_prompt(rolle):
    """Die Weiche nennt nur die Tabellen, die die Rolle lesen darf."""
    teile = [BESCHREIBUNG[t] for t in TABELLEN[rolle]]
    if len(teile) == 1:
        tabellen = f"Es gibt eine Tabelle: {teile[0]}."
    else:
        tabellen = f"Es gibt zwei Tabellen: {teile[0]} und {teile[1]}."
    return f"{KOPF}\n{tabellen}\n{WEGE}"


def entscheide_weg(assistent, frage, rolle, spur):
    with spur.span("weiche") as s:
        weiche = frage_modell(assistent.client, weiche_prompt(rolle), f"Frage: {frage}",
                              Weiche)
        s["quelle"] = weiche.quelle if weiche else "keine"  # im Zweifel keine
        s["ungueltig"] = weiche is None
    return s["quelle"]


def tabellenweg(assistent, frage, rolle, spur, ausgang=None, mit_filter=True):
    """Der Weg hinter dem Handbuch. ausgang ersetzt die Weiche (für die Messung)."""
    ausgang = ausgang or entscheide_weg(assistent, frage, rolle, spur)
    spur.daten["ausgang"] = ausgang
    if ausgang == "suchen":
        text, kurse = suche_kurse(assistent, frage, spur, mit_filter)
        return Ausgang("suchen", text, [quelle(k) for k in kurse],
                       kurse=[k["nr"] for k in kurse])
    if ausgang == "auswerten":
        ausgewertet = werte_aus(assistent, frage, rolle, spur)
        return Ausgang("auswerten", ausgewertet.text, [], abfrage=fuer_client(ausgewertet))
    return Ausgang("keine", NICHT_DA, [])


def beantworte(assistent, graph, frage, rolle, spur, ausgang=None, mit_filter=True):
    """Wie /antwort in 8.1: Handbuch mit dem Graphen. Nicht belegt: der Tabellenweg."""
    stuecke, weg = finde_im_graph(graph, frage, spur)
    spur.daten["weg"] = weg
    text, a = assistent.entscheide(frage, nummeriert(stuecke), spur)
    if text != NICHT_DA:
        spur.daten["ausgang"] = "handbuch"
        ergebnis = Ausgang("handbuch", text, [s.herkunft for s in stuecke], belege=a.belege)
    else:
        ergebnis = tabellenweg(assistent, frage, rolle, spur, ausgang, mit_filter)
    spur.daten["antwort"] = ergebnis.text
    return ergebnis
