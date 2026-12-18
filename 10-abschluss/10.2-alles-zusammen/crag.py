"""Neu in 7.4: Corrective RAG von Hand. Treffer prüfen, sonst breiter oder neu suchen."""
import argparse
import json
import os
import sys

from pydantic import BaseModel, ValidationError

from assistent import K, NICHT_DA, ROLLEN, Assistent, nummeriert
from rerank import KANDIDATEN
from spur import Spur

# Bei Prompts zählt jedes Zeichen, auch jeder Zeilenumbruch: Beim Bau dieser Lektion hat
# schon ein anderer Umbruch ein Urteil des Modells gekippt. Ein \ am Zeilenende setzt die
# Zeile im Code fort, ohne Umbruch im Text.
STRENG = """Du prüfst Suchtreffer im Handbuch der Nordwind GmbH, bevor jemand damit \
eine Frage beantwortet.
relevant: die Nummern der Quellen, die die gefragte Sache behandeln. Quellen, die nur \
ähnliche Wörter
enthalten, aber etwas anderes regeln, zählen nicht. Passt keine, bleibt die Liste leer."""

LOCKER = """Du prüfst Suchtreffer im Handbuch der Nordwind GmbH, bevor jemand damit \
eine Frage beantwortet.
Die Frage kann Umgangssprache enthalten. relevant: die Nummern der Quellen, die zum \
Thema der Frage passen und
beim Antworten helfen. Passt keine, bleibt die Liste leer."""

UMFORMULIEREN = """Die Suche im Handbuch der Nordwind GmbH hat zu einer Frage nichts \
Passendes gefunden.
Schreib die Frage neu, so wie ein Handbuch für Beschäftigte die Sache nennen würde: \
sachliche Wörter
statt Umgangssprache, Abkürzungen ausgeschrieben. Erfinde nichts dazu.
suchfrage: die neue Frage, ein Satz."""


class Bewertung(BaseModel):
    relevant: list[int]  # Nummern wie im Prompt, ab 1


class Neu(BaseModel):
    suchfrage: str


def melde(text):
    """Meldungen nach stderr: stdout gehört im MCP-Server dem Protokoll."""
    print(text, file=sys.stderr, flush=True)


def frage_modell(client, system, nachricht, klasse):
    """Ein Aufruf mit JSON-Schema wie in 6.3. Ungültiges JSON gibt None."""
    schema = {"name": klasse.__name__.lower(), "schema": klasse.model_json_schema()}
    text = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": nachricht}],
        temperature=0,
        response_format={"type": "json_schema", "json_schema": schema},
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
    ).choices[0].message.content
    try:
        return klasse.model_validate_json(text)
    except ValidationError:
        return None


def pruefe(assistent, frage, stuecke, streng=True, spur=None):
    """Welche Stücke passen? Höchstens K, Nummern ab 0, in der Reihenfolge der Suche."""
    passend = []
    if stuecke:  # auf einer leeren Liste fragen wir das Modell nicht
        spur = spur or Spur()
        with spur.span("prüfen" if streng else "breiter") as daten:
            nachricht = f"Quellen:\n\n{nummeriert(stuecke)}\n\nFrage: {frage}"
            b = frage_modell(assistent.client, STRENG if streng else LOCKER, nachricht,
                             Bewertung)
            nummern = b.relevant if b else []  # kein JSON: keine passt
            passend = sorted({n - 1 for n in nummern if 1 <= n <= len(stuecke)})
            daten["relevant"] = [n + 1 for n in passend]  # ab 1, wie im Prompt
    passend = passend[:K]  # mehr als drei Stücke geben wir nicht weiter
    if streng:
        melde("prüfen: passt" if passend else "prüfen: keiner der drei passt")
    elif passend:
        melde("breiter: passt auf Platz " + ", ".join(str(n + 1) for n in passend))
    else:
        melde("breiter: keiner der ersten zehn passt")
    return passend


def umformuliere(assistent, frage, spur=None):
    """Die Frage in den Wörtern eines Handbuchs. Leer oder kein JSON gibt None."""
    spur = spur or Spur()
    with spur.span("umformulieren") as daten:
        neu = frage_modell(assistent.client, UMFORMULIEREN, f"Frage: {frage}", Neu)
        suchfrage = neu.suchfrage.strip() if neu else ""
        daten["suchfrage"] = suchfrage
    if not suchfrage:
        melde("umformulieren: keine neue Frage")
        return None
    melde(f"umformuliert: {suchfrage}")
    return suchfrage


def finde_geprueft(assistent, frage, spur=None):
    """Suchen, prüfen, sonst breiter schauen, sonst neu suchen, sonst Rückfall."""
    liste = assistent.finde(frage, spur, anzahl=KANDIDATEN)
    erste = liste[:K]
    if pruefe(assistent, frage, erste, streng=True, spur=spur):
        return erste, "erste"
    passend = pruefe(assistent, frage, liste, streng=False, spur=spur)
    if passend:
        return [liste[n] for n in passend], "breiter"
    neu = umformuliere(assistent, frage, spur)
    if neu:
        zweite = assistent.finde(neu, spur)
        # geprüft gegen die ursprüngliche Frage, nicht gegen die neue
        if pruefe(assistent, frage, zweite, streng=True, spur=spur):
            return zweite, "neu"
    melde("Rückfall: die ersten drei Treffer")
    return erste, "rückfall"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="*")
    parser.add_argument("--rolle", choices=ROLLEN, default="alle")
    args = parser.parse_args()
    frage = " ".join(args.frage) or "Gibt es ein Jobticket?"
    assistent = Assistent(args.rolle)
    stuecke, weg = finde_geprueft(assistent, frage)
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
