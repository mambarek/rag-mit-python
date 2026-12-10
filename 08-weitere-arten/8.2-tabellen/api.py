"""Die Web-API aus 6.3. Neu in 8.1: ein Verlauf in der Anfrage, Suche mit dem Graphen.
Neu in 8.2: Steht die Antwort nicht im Handbuch, entscheidet die Weiche über die Tabellen.

Start: uv run uvicorn api:app --port 8080
"""
import copy
import json
import os
import secrets
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.security import APIKeyHeader
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field
from pydantic_core import from_json

from assistent import REGELN, ROLLEN, Antwort, Assistent, belegt, nummeriert
from datenbank import verbinde
from gespraech import LAENGE, NACHRICHTEN, Nachricht, eigenstaendig
from graph import baue_graph, finde_im_graph
from hybrid import Suche
from kurse import SAMMLUNG
from spur import Spur
from weiche import beantworte, tabellenweg

assistenten = {}  # Rolle -> Assistent, gefüllt beim Start
graphen = {}  # Neu in 8.1: Rolle -> Graph aus 7.4 mit dem Assistenten dieser Rolle


@asynccontextmanager
async def lifespan(app):
    """Läuft einmal beim Start: Die Modelle werden geladen, nicht bei jeder Frage."""
    load_dotenv()
    namen = [f"API_KEY_{r.upper()}" for r in ROLLEN]  # API_KEY_ALLE, API_KEY_PERSONAL
    fehlt = [n for n in namen if not os.environ.get(n)]
    if fehlt:
        raise SystemExit(f"In .env fehlt: {', '.join(fehlt)}")
    verbinde().close()  # neu in 8.2: fehlt nordwind.db, bricht der Start mit Hinweis ab
    basis = Assistent()
    if not basis.suche.client.collection_exists(SAMMLUNG):
        raise SystemExit(f"Sammlung {SAMMLUNG} fehlt. "
                         "Erst: uv run python kurse.py --anlegen")
    for rolle, darf in ROLLEN.items():
        assistent = copy.copy(basis)  # eigene Suche, dieselben Modelle
        assistent.suche = Suche(basis.suche.client, basis.suche.modell, darf)
        assistenten[rolle] = assistent
        graphen[rolle] = baue_graph(assistent)  # sucht mit der Suche dieser Rolle
    yield


app = FastAPI(title="Nordwind-Assistent", lifespan=lifespan)
schluessel = APIKeyHeader(name="X-API-Key")


def rolle_aus(key: str = Depends(schluessel)):
    """Die Rolle bestimmt der Server anhand des Schlüssels, nicht der Nutzer."""
    for rolle in ROLLEN:
        if secrets.compare_digest(key, os.environ[f"API_KEY_{rolle.upper()}"]):
            return rolle
    raise HTTPException(status_code=401, detail="Unbekannter Schlüssel")


def spur_der_anfrage(response: Response):
    """Jede Anfrage bekommt einen Trace. Seine ID geht im Header zurück an den Aufrufer."""
    spur = Spur()
    response.headers["X-Trace-Id"] = spur.id
    try:
        yield spur  # hier läuft der Endpoint, bei /stream bis zum letzten Ereignis
    finally:
        spur.speichere()  # auch wenn unterwegs ein Fehler passiert


class Anfrage(BaseModel):
    frage: str = Field(min_length=1, max_length=LAENGE)  # neu in 8.1: nicht leer
    # Neu in 8.1: der Verlauf kommt vom Client, höchstens die letzten sechs Nachrichten
    verlauf: list[Nachricht] = Field(default=[], max_length=NACHRICHTEN)


class Ergebnis(BaseModel):
    frage: str  # Neu in 8.1: so hat der Server die Nachricht verstanden
    antwort: str
    belege: list[str]
    quellen: list[str]  # neu in 8.2: nur die Quellen der gezeigten Antwort
    ausgang: str  # neu in 8.2: handbuch, suchen, auswerten oder keine
    abfrage: dict | None  # neu in 8.2: SQL und die ersten Zeilen, nur nach dem Lesen


def verstanden(anfrage, rolle, spur):
    """Neu in 8.1: die eigenständige Frage. In die Spur kommt der Verlauf nur als Zahl."""
    spur.daten.update(nachricht=anfrage.frage, rolle=rolle, verlauf=len(anfrage.verlauf))
    frage = eigenstaendig(assistenten[rolle], anfrage.frage, anfrage.verlauf, spur)
    spur.daten["frage"] = frage
    return frage


def stuecke_finden(frage, rolle, spur):
    """Neu in 8.1: suchen wie in 7.4, mit dem Graphen der Rolle."""
    stuecke, weg = finde_im_graph(graphen[rolle], frage, spur)
    spur.daten["weg"] = weg
    return stuecke


@app.post("/antwort")
def antwort(anfrage: Anfrage, rolle: str = Depends(rolle_aus),
            spur: Spur = Depends(spur_der_anfrage)) -> Ergebnis:
    """Wie assistent.py: alles auf einmal, wenn es fertig ist."""
    frage = verstanden(anfrage, rolle, spur)
    e = beantworte(assistenten[rolle], graphen[rolle], frage, rolle, spur)  # neu in 8.2
    return Ergebnis(frage=frage, antwort=e.text, belege=e.belege, quellen=e.quellen,
                    ausgang=e.ausgang, abfrage=e.abfrage)


def stream(assistent, frage, quellen):
    """Wie frage_modell in assistent.py, aber mit stream=True: der wachsende Text."""
    schema = {"name": "antwort", "schema": Antwort.model_json_schema()}
    with assistent.client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": REGELN},
                  {"role": "user", "content": f"Quellen:\n\n{quellen}\n\nFrage: {frage}"}],
        temperature=0,
        response_format={"type": "json_schema", "json_schema": schema},
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
        stream=True,
    ) as teile:
        text = ""
        for teil in teile:
            if teil.choices and teil.choices[0].delta.content:
                text += teil.choices[0].delta.content
                yield text


@app.post("/stream", response_class=EventSourceResponse)
def stream_antwort(anfrage: Anfrage, rolle: str = Depends(rolle_aus),
                   spur: Spur = Depends(spur_der_anfrage)):
    """Erst die verstandene Frage, dann die Quellen, dann die geprüfte Antwort."""
    frage = verstanden(anfrage, rolle, spur)
    yield ServerSentEvent(event="frage", data=frage)  # neu in 8.1, vor der Suche
    stuecke = stuecke_finden(frage, rolle, spur)
    quellen = nummeriert(stuecke)
    gezeigt, teil = None, {}  # None heißt: noch nicht geprüft
    with spur.span("modell") as daten:  # Modell und Prüfung laufen hier ineinander
        for text in stream(assistenten[rolle], frage, quellen):
            teil = from_json(text, allow_partial="trailing-strings")
            if "antwort" not in teil:
                continue  # Belege und im_handbuch sind noch nicht fertig
            if gezeigt is None:  # genau einmal prüfen, bevor das erste Wort hinausgeht
                if not (teil.get("im_handbuch") and belegt(teil.get("belege"), quellen)):
                    break
                # neu in 8.2: die Quellen erst jetzt, erst jetzt steht fest, welche es sind
                yield ServerSentEvent(event="quellen", data=[s.herkunft for s in stuecke])
                gezeigt = ""
            neu = teil["antwort"][len(gezeigt):]
            if neu:
                yield ServerSentEvent(event="text", data=neu)
                gezeigt += neu
        daten.update(im_handbuch=teil.get("im_handbuch"), belege=teil.get("belege"))
    if gezeigt is not None:  # belegt: fertig wie in 8.1
        spur.daten.update(ausgang="handbuch", antwort=gezeigt)
        yield ServerSentEvent(event="belege", data=teil["belege"])
        return
    e = tabellenweg(assistenten[rolle], frage, rolle, spur)  # neu in 8.2
    spur.daten["antwort"] = e.text
    if e.abfrage:
        yield ServerSentEvent(event="abfrage", data=e.abfrage)
    yield ServerSentEvent(event="quellen", data=e.quellen)
    yield ServerSentEvent(event="text", data=e.text)
