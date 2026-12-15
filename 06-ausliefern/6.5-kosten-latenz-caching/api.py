"""Die Web-API aus 6.3. Neu in 6.5: ein Antwort-Cache je Rolle, auch für /stream.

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
from pydantic import BaseModel, ValidationError
from pydantic_core import from_json

from assistent import NICHT_DA, REGELN, ROLLEN, Antwort, Assistent, belegt, nummeriert
from cache import AntwortCache, alte_eintraege
from hybrid import Suche
from spur import Spur

assistenten = {}  # Rolle -> Assistent, gefüllt beim Start


@asynccontextmanager
async def lifespan(app):
    """Läuft einmal beim Start: Die Modelle werden geladen, nicht bei jeder Frage."""
    load_dotenv()
    namen = [f"API_KEY_{r.upper()}" for r in ROLLEN]  # API_KEY_ALLE, API_KEY_PERSONAL
    fehlt = [n for n in namen if not os.environ.get(n)]
    if fehlt:
        raise SystemExit(f"In .env fehlt: {', '.join(fehlt)}")
    basis = Assistent()
    for rolle, darf in ROLLEN.items():
        assistent = copy.copy(basis)  # eigene Suche, dieselben Modelle
        assistent.suche = Suche(basis.suche.client, basis.suche.modell, darf)
        assistent.cache = AntwortCache(assistent)  # Neu in 6.5: eigener Stand je Rolle
        assistenten[rolle] = assistent
    staende = {a.cache.stand for a in assistenten.values()}
    weg = assistent.cache.aufraeumen(staende)  # andere Stände und Abgelaufenes löschen
    print(f"Antwort-Cache: {alte_eintraege(weg)} gelöscht")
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
    frage: str


class Ergebnis(BaseModel):
    antwort: str
    belege: list[str]
    quellen: list[str]


@app.post("/antwort")
def antwort(anfrage: Anfrage, rolle: str = Depends(rolle_aus),
            spur: Spur = Depends(spur_der_anfrage)) -> Ergebnis:
    """Wie assistent.py: alles auf einmal, wenn es fertig ist. Neu in 6.5: mit Cache."""
    assistent = assistenten[rolle]
    spur.daten.update(frage=anfrage.frage, rolle=rolle)
    text, belege, quellen = assistent.antworte(anfrage.frage, spur)
    spur.daten["antwort"] = text
    return Ergebnis(antwort=text, belege=belege, quellen=quellen)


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


def ganz(text):
    """Neu in 6.5: Kam der Stream bis zum Ende? Nur dann kommt die Antwort in den Cache."""
    try:
        Antwort.model_validate_json(text)
    except ValidationError:
        return False
    return True


@app.post("/stream", response_class=EventSourceResponse)
def stream_antwort(anfrage: Anfrage, rolle: str = Depends(rolle_aus),
                   spur: Spur = Depends(spur_der_anfrage)):
    """Quellen sofort, dann die Antwort Stück für Stück, aber erst nach der Prüfung."""
    assistent = assistenten[rolle]
    spur.daten.update(frage=anfrage.frage, rolle=rolle)
    eintrag = assistent.aus_cache(anfrage.frage, spur)
    if eintrag:  # Neu in 6.5: ein Treffer kommt auf einmal, es gibt nichts zu warten
        spur.daten["antwort"] = eintrag["antwort"]
        yield ServerSentEvent(event="quellen", data=eintrag["quellen"])
        yield ServerSentEvent(event="text", data=eintrag["antwort"])
        yield ServerSentEvent(event="belege", data=eintrag["belege"])
        return
    stuecke = assistent.finde(anfrage.frage, spur)
    herkunft = [s.herkunft for s in stuecke]
    yield ServerSentEvent(event="quellen", data=herkunft)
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
        if assistent.cache is not None and ganz(text):  # Neu in 6.5: nur ganze Antworten
            assistent.cache.speichere(anfrage.frage, gezeigt, teil["belege"], herkunft)
        yield ServerSentEvent(event="belege", data=teil["belege"])
