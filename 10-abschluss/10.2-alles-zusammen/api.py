"""Die Web-API aus 6.3, zusammengesetzt aus 6.7 und 8.2.

Neu in 10.2: Die Reihenfolge einer Anfrage steht in ablauf.py, für /antwort und die
Messung dieselbe. Hier steht nur, was zur API gehört: Schlüssel, Trace, Hinweis, Aufräumen
und der Stream, der die Antwort zeigt, während sie entsteht.

Start: uv run uvicorn api:app --port 8080
"""
import asyncio
import json
import os
import secrets
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Response
from fastapi.security import APIKeyHeader
from fastapi.sse import EventSourceResponse, ServerSentEvent
from pydantic import BaseModel, Field, ValidationError
from pydantic_core import from_json

from ablauf import (Durchlauf, beantworte, fuer_spur, nachher, paare, sperre_von,
                    verstanden)
from assistent import REGELN, ROLLEN, Antwort, belegt, nummeriert
from cache import FRIST, alte_eintraege
from datenbank import verbinde
from gespraech import LAENGE, NACHRICHTEN, Nachricht
from graph import finde_im_graph
from kurse import SAMMLUNG as KURSE
from spur import FRIST_TAGE, Spur, traces
from spur import aufraeumen as spuren_aufraeumen
from weiche import Ausgang, tabellenweg

je_rolle = {}  # Rolle -> (Assistent, Graph), gefüllt beim Start
STUNDE = 3600  # so oft räumt die API auf, in Sekunden (6.6)


def raeume_auf():
    """Wie in 6.6: abgelaufene Einträge und solche nach einer alten Regel aus dem Cache,
    Traces nach der Frist. Neu in 10.2: nur in der eigenen Sammlung, mit den Ständen des
    ganzen Ablaufs."""
    spuren = spuren_aufraeumen()
    staende = {a.cache.stand for a, _ in je_rolle.values()}
    cache = next(iter(je_rolle.values()))[0].cache  # eine Sammlung für alle Rollen
    return cache.aufraeumen(staende), spuren


async def regelmaessig():
    """Wie in 6.6: ruft raeume_auf jede Stunde, in einem Thread: Die API bleibt frei."""
    while True:
        await asyncio.sleep(STUNDE)
        try:
            await asyncio.to_thread(raeume_auf)
        except Exception as fehler:  # etwa Qdrant kurz weg: in einer Stunde wieder
            print(f"Aufräumen fehlgeschlagen: {type(fehler).__name__}")


@asynccontextmanager
async def lifespan(app):
    """Läuft einmal beim Start: Die Modelle werden geladen, nicht bei jeder Frage."""
    load_dotenv()
    namen = [f"API_KEY_{r.upper()}" for r in ROLLEN]  # API_KEY_ALLE, API_KEY_PERSONAL
    fehlt = [n for n in namen if not os.environ.get(n)]
    if fehlt:
        raise SystemExit(f"In .env fehlt: {', '.join(fehlt)}")
    verbinde().close()  # wie 8.2: fehlt nordwind.db, bricht der Start mit Hinweis ab
    je_rolle.update(paare(mit_cache=True))  # Neu in 10.2: Assistent, Graph und Cache
    if not je_rolle["alle"][0].suche.client.collection_exists(KURSE):
        raise SystemExit(f"Sammlung {KURSE} fehlt. Erst: uv run python kurse.py --anlegen")
    weg, spuren = raeume_auf()
    print(f"Antwort-Cache: {alte_eintraege(weg)} gelöscht")
    print(f"Spuren: {traces(spuren)} älter als {FRIST_TAGE} Tage gelöscht")
    aufgabe = asyncio.create_task(regelmaessig())
    yield
    aufgabe.cancel()  # die API endet, die Schleife auch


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
    frage: str = Field(min_length=1, max_length=LAENGE)
    verlauf: list[Nachricht] = Field(default=[], max_length=NACHRICHTEN)  # wie 8.1


class Ergebnis(BaseModel):
    frage: str  # so hat der Server die Nachricht verstanden (8.1)
    antwort: str
    belege: list[str]
    quellen: list[str]
    ausgang: str  # handbuch, suchen, auswerten oder keine (8.2)
    abfrage: dict | None


def hinweis():
    """Was die Nutzer wissen müssen, wie in 6.6. Neu in 10.2: zwei Sätze zum Verlauf und
    zu den Personaltabellen."""
    return "\n".join([
        "Du schreibst mit einem KI-Assistenten. Antworten können falsch sein.",
        f"Für die Fehlersuche speichern wir Frage und Antwort {FRIST_TAGE} Tage lang. "
        "Namen und andere Personendaten ersetzen wir dabei automatisch; das gelingt nicht "
        "immer.",
        "Fragen und Antworten ohne Personendaten und ohne heikle Themen nutzen wir bis zu "
        f"{FRIST // 3600} Stunden für alle mit deiner Rolle und löschen sie danach beim "
        "stündlichen Aufräumen.",
        "Den Verlauf des Gesprächs schickt dein Programm mit jeder Nachricht; wir "
        "speichern davon nur, wie viele Nachrichten es waren.",
        "Antworten aus den Personaltabellen speichern wir nur als Länge: nicht im Klartext "
        "und nicht im Cache für andere.",
        "Mehr dazu in der Datenschutzinformation deines Unternehmens."])


@app.get("/hinweis")
def hinweis_lesen():
    """Ohne Schlüssel, damit jede Oberfläche ihn vor der ersten Frage zeigt (6.6)."""
    return {"hinweis": hinweis()}


@app.post("/antwort")
def antwort(anfrage: Anfrage, hintergrund: BackgroundTasks,
            rolle: str = Depends(rolle_aus),
            spur: Spur = Depends(spur_der_anfrage)) -> Ergebnis:
    """Alles auf einmal, wenn es fertig ist. Erkennen und Speichern laufen danach."""
    paar = je_rolle[rolle]
    durchlauf = beantworte(paar, anfrage.frage, anfrage.verlauf, rolle, spur)
    spur.fertig()
    hintergrund.add_task(nachher, paar[0], durchlauf, spur)
    e = durchlauf.ergebnis
    return Ergebnis(frage=spur.daten["frage"], antwort=e.text, belege=e.belege,
                    quellen=e.quellen, ausgang=e.ausgang, abfrage=e.abfrage)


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
    """Kam der Stream bis zum Ende? Nur dann darf die Antwort in den Cache (6.5)."""
    try:
        Antwort.model_validate_json(text)
    except ValidationError:
        return False
    return True


def textstueck(spur, text):
    """Ein Stück Antwort. Neu in 10.2: Beim ersten merkt sich der Trace die Zeit."""
    spur.daten.setdefault("erstes_wort_ms", spur.ms())
    return ServerSentEvent(event="text", data=text)


@app.post("/stream", response_class=EventSourceResponse)
def stream_antwort(anfrage: Anfrage, hintergrund: BackgroundTasks,
                   rolle: str = Depends(rolle_aus),
                   spur: Spur = Depends(spur_der_anfrage)):
    """Erst die verstandene Frage. Ein Treffer kommt auf einmal. Sonst die Quellen erst nach
    der Prüfung, dann die Antwort Stück für Stück; nicht belegt: die Tabellen (8.2).
    Erkennen und Speichern werden vor dem letzten Ereignis angemeldet (6.6)."""
    assistent, graph = je_rolle[rolle]
    spur.daten["rolle"] = rolle
    frage, gueltig = verstanden(assistent, anfrage.frage, anfrage.verlauf, spur)
    yield ServerSentEvent(event="frage", data=frage)
    eintrag = assistent.aus_cache(frage, spur) if gueltig else None
    if eintrag:  # ein Treffer kommt auf einmal, es gibt nichts zu warten
        e = Ausgang("handbuch", eintrag["antwort"], eintrag["quellen"],
                    belege=eintrag["belege"])
        spur.daten.update(ausgang="handbuch", antwort=e.text)
        yield ServerSentEvent(event="quellen", data=e.quellen)
        yield textstueck(spur, e.text)
        spur.fertig()
        hintergrund.add_task(nachher, assistent, Durchlauf(e, None, None), spur)
        yield ServerSentEvent(event="belege", data=e.belege)
        return
    stuecke, weg = finde_im_graph(graph, frage, spur)  # CRAG wie in 7.4
    spur.daten["weg"] = weg
    quellen = nummeriert(stuecke)
    gezeigt, teil, text = None, {}, ""  # None heißt: noch nicht geprüft
    with spur.span("modell") as daten:  # Modell und Prüfung laufen hier ineinander
        for text in stream(assistent, frage, quellen):
            teil = from_json(text, allow_partial="trailing-strings")
            if not (teil.get("antwort") or "").strip():  # Neu in 10.2: nie leer
                continue  # noch kein Wort; davor stehen Belege und im_handbuch
            if gezeigt is None:  # genau einmal prüfen, bevor das erste Wort hinausgeht
                if not (teil.get("im_handbuch") and belegt(teil.get("belege"), quellen)):
                    break
                yield ServerSentEvent(event="quellen", data=[s.herkunft for s in stuecke])
                gezeigt = ""
            neu = teil["antwort"][len(gezeigt):]
            if neu:
                yield textstueck(spur, neu)
                gezeigt += neu
        daten.update(im_handbuch=teil.get("im_handbuch"), belege=teil.get("belege"))
    if gezeigt is not None:  # belegt: aus dem Handbuch
        e = Ausgang("handbuch", gezeigt, [s.herkunft for s in stuecke],
                    belege=teil["belege"])
        spur.daten.update(ausgang="handbuch", antwort=gezeigt)
        spur.fertig()
        durchlauf = Durchlauf(e, stuecke, sperre_von(gueltig, e))
        abgebrochen = None if ganz(text) else "unvollständig"  # nur ganze Antworten
        hintergrund.add_task(nachher, assistent, durchlauf, spur, abgebrochen)
        yield ServerSentEvent(event="belege", data=e.belege)
        return
    e = tabellenweg(assistent, frage, rolle, spur)  # nicht belegt: die Weiche aus 8.2
    spur.daten["antwort"] = fuer_spur(e, rolle)
    if e.abfrage:
        yield ServerSentEvent(event="abfrage", data=e.abfrage)
    yield ServerSentEvent(event="quellen", data=e.quellen)
    spur.fertig()
    hintergrund.add_task(nachher, assistent,
                         Durchlauf(e, stuecke, sperre_von(gueltig, e)), spur)
    yield textstueck(spur, e.text)
