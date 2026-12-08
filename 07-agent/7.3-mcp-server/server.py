"""Neu in 7.3: die drei Werkzeuge aus 7.2 als MCP-Server."""
import argparse
import json
from datetime import date
from typing import Annotated

from dotenv import load_dotenv
from filelock import FileLock
from mcp.server import MCPServer
from mcp.server.mcpserver import AcceptedElicitation, Elicit, ElicitationResult, Resolve
from pydantic import BaseModel

from werkzeuge import (ANTRAEGE, PORTAL, als_text, arbeitstage, konto, name_von,
                       pruefe_antrag, rueckfrage, suche_mit)

NEIN = "Die Person hat Nein gesagt. Es wurde nichts beantragt."  # Ergebnis an das Modell


class Bestaetigung(BaseModel):
    """Was die Rückfrage vom Menschen wissen will: Ja oder Nein."""
    ja: bool


def beantrage(person, von, bis, portal=PORTAL, antraege=ANTRAEGE):
    """Schreibt den Antrag wie in 7.2 und gibt ihn mit dem neuen Rest zurück."""
    tage = arbeitstage(von, bis)
    antrag = {"von": von.isoformat(), "bis": bis.isoformat(), "arbeitstage": tage}
    with antraege.open("a", encoding="utf-8") as datei:
        datei.write(json.dumps({"person": person, **antrag}) + "\n")
    return {"beantragt": antrag, "rest": konto(person, portal, antraege)["rest"]}


def baue_server(person, suche, portal=PORTAL, antraege=ANTRAEGE):
    """Der Server mit den drei Werkzeugen. Wer angemeldet ist, bestimmt der Start."""
    mcp = MCPServer("Nordwind", log_level="WARNING")  # keine INFO-Zeilen beim Laden

    # Name und Schema baut @mcp.tool aus der Funktion, die Beschreibung ist die aus 7.2.

    @mcp.tool(description="Sucht im Handbuch der Nordwind GmbH. "
                          "Gibt eine geprüfte Antwort mit Quellen zurück.")
    def suche_im_handbuch(frage: str) -> str:
        antwort, quellen = suche(frage)
        return als_text({"antwort": antwort, "quellen": quellen})

    @mcp.tool(description="Gibt das Urlaubskonto der angemeldeten Person zurück: "
                          "Anspruch, genommen, beantragt und Rest.")
    def resturlaub() -> str:
        return als_text(konto(person, portal, antraege))

    async def frage_nach(von: date, bis: date) -> Bestaetigung | Elicit[Bestaetigung]:
        """Die Rückfrage an den Menschen. Nur ein gültiger Antrag kommt bis zur Frage."""
        if pruefe_antrag(person, date.today(), von, bis, portal, antraege) is not None:
            return Bestaetigung(ja=False)  # keine Frage, das Werkzeug meldet den Fehler
        return Elicit(rueckfrage(name_von(person, portal), von, bis), Bestaetigung)

    @mcp.tool(description="Beantragt Urlaub für die angemeldete Person im Personalportal. "
                          "Vorher wird die Person gefragt.")
    def urlaub_beantragen(
        von: date, bis: date,
        antwort: Annotated[ElicitationResult[Bestaetigung], Resolve(frage_nach)],
    ) -> str:
        # Zwei Programme heißen zwei Serverprozesse und eine Datei: Prüfen und Schreiben
        # stehen unter einer Sperre, sonst stellen beide denselben Antrag.
        with FileLock(f"{antraege}.lock"):
            fehler = pruefe_antrag(person, date.today(), von, bis, portal, antraege)
            if fehler:  # die Sicherheit liegt im Werkzeug, wie in 7.2
                return als_text(fehler)
            match antwort:
                case AcceptedElicitation(data=Bestaetigung(ja=True)):  # nur ein klares Ja
                    return als_text(beantrage(person, von, bis, portal, antraege))
                case _:  # Nein, Abbruch oder ja: false
                    return als_text({"abgelehnt": NEIN})

    return mcp


def main():
    parser = argparse.ArgumentParser()
    # Wer angemeldet ist, bestimmen wir beim Start, nicht das Modell.
    parser.add_argument("--person", default="alex")
    args = parser.parse_args()
    from assistent import Assistent  # lädt die Modelle und verbindet sich mit Qdrant

    load_dotenv()
    baue_server(args.person, suche_mit(Assistent("alle"))).run()


if __name__ == "__main__":
    main()
