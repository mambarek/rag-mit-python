"""Die Web-API aus 6.3. Neu in 6.4: Jeder Trace geht zusätzlich an Langfuse.

Einmal: uv sync --extra langfuse, dann Langfuse einrichten und starten (docker-compose.yml)
Start:  uv run uvicorn api:app --port 8080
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
from pydantic import BaseModel
from pydantic_core import from_json

from assistent import NICHT_DA, REGELN, ROLLEN, Antwort, Assistent, belegt, nummeriert
from hybrid import Suche
from langfuse_spur import LangfuseSpur
from spur import Spur

assistenten = {}  # Rolle -> Assistent, gefüllt beim Start


@asynccontextmanager
async def lifespan(app):
    """Läuft einmal beim Start: Die Modelle werden geladen, nicht bei jeder Frage."""
    load_dotenv()
    namen = [f"API_KEY_{r.upper()}" for r in ROLLEN]  # API_KEY_ALLE, API_KEY_PERSONAL
    namen += ["LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY", "LANGFUSE_BASE_URL"]  # neu
    fehlt = [n for n in namen if not os.environ.get(n)]
    if fehlt:
        raise SystemExit(f"In .env fehlt: {', '.join(fehlt)}")
    basis = Assistent()
    for rolle, darf in ROLLEN.items():
        assistent = copy.copy(basis)  # eigene Suche, dieselben Modelle
        assistent.suche = Suche(basis.suche.client, basis.suche.modell, darf)
        assistenten[rolle] = assistent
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
    spur = LangfuseSpur()  # neu in 6.4, sonst wie Spur()
    response.headers["X-Trace-Id"] = spur.id
    try:
        yield spur  # hier läuft der Endpoint, bei /stream bis zum letzten Ereignis
    finally:
        spur.speichere()  # auch wenn unterwegs ein Fehler passiert


class Anfrage(BaseModel):
    frage: str


class Ergebnis(BaseModel):
    antwort: str
    belege: list[str]
    quellen: list[str]


@app.post("/antwort")
def antwort(anfrage: Anfrage, rolle: str = Depends(rolle_aus),
            spur: Spur = Depends(spur_der_anfrage)) -> Ergebnis:
    """Wie assistent.py: alles auf einmal, wenn es fertig ist."""
    assistent = assistenten[rolle]
    spur.daten.update(frage=anfrage.frage, rolle=rolle)
    stuecke = assistent.finde(anfrage.frage, spur)
    text, a = assistent.entscheide(anfrage.frage, nummeriert(stuecke), spur)
    spur.daten["antwort"] = text
    return Ergebnis(antwort=text, belege=a.belege if text != NICHT_DA else [],
                    quellen=[s.herkunft for s in stuecke])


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
    """Quellen sofort, dann die Antwort Stück für Stück, aber erst nach der Prüfung."""
    assistent = assistenten[rolle]
    spur.daten.update(frage=anfrage.frage, rolle=rolle)
    stuecke = assistent.finde(anfrage.frage, spur)
    yield ServerSentEvent(event="quellen", data=[s.herkunft for s in stuecke])
    quellen = nummeriert(stuecke)
    gezeigt, teil = None, {}  # None heißt: noch nicht geprüft
    with spur.span("modell") as daten:  # Modell und Prüfung laufen hier ineinander
        for text in stream(assistent, anfrage.frage, quellen):
            teil = from_json(text, allow_partial="trailing-strings")
            if "antwort" not in teil:
                continue  # Belege und im_handbuch sind noch nicht fertig
            if gezeigt is None:  # genau einmal prüfen, bevor das erste Wort hinausgeht
                if not (teil.get("im_handbuch") and belegt(teil.get("belege"), quellen)):
                    break
                gezeigt = ""
            neu = teil["antwort"][len(gezeigt):]
            if neu:
                yield ServerSentEvent(event="text", data=neu)
                gezeigt += neu
        daten.update(im_handbuch=teil.get("im_handbuch"), belege=teil.get("belege"))
    spur.daten["antwort"] = NICHT_DA if gezeigt is None else gezeigt
    if gezeigt is None:  # nicht belegt: im Zweifel nicht da, wie in 5.1
        yield ServerSentEvent(event="text", data=NICHT_DA)
    else:
        yield ServerSentEvent(event="belege", data=teil["belege"])
