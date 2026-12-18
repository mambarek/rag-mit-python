"""Neu in 8.1: ein Gespräch mit der API im Terminal. Den Verlauf hält der Client.
Neu in 8.2: Kommt die Antwort aus einer Abfrage, zeigt der Chat SQL und erste Zeilen.
Neu in 10.2: Vor der ersten Frage zeigt der Chat den Hinweis der API, wie frage.py seit 6.6.

Erst die API starten (uv run uvicorn api:app --port 8080), dann: uv run python chat.py
Eine leere Eingabe oder Strg-D beendet das Gespräch.
"""
import argparse
import os
import textwrap

import httpx
from dotenv import load_dotenv

from frage import URL, ereignisse, hole_hinweis

NACHRICHTEN = 6  # mehr nimmt die API nicht an
LAENGE = 1000  # Zeichen je Nachricht, ebenso


def naechster_verlauf(verlauf, nachricht, antwort):
    """Nachricht und gezeigte Antwort dazu, davon nur die letzten sechs."""
    neu = [*verlauf, {"rolle": "nutzer", "text": nachricht[:LAENGE]},
           {"rolle": "assistent", "text": antwort[:LAENGE]}]  # sonst lehnt die API ab
    return neu[-NACHRICHTEN:]


def frage_stellen(client, nachricht, verlauf, kopf):
    """Schickt Nachricht und Verlauf, zeigt, was zurückkommt. Gibt Frage und Text zurück."""
    frage, text, quellen = nachricht, "", []
    anfrage = {"frage": nachricht, "verlauf": verlauf}
    with client.stream("POST", URL, json=anfrage, headers=kopf, timeout=60) as antwort:
        if antwort.status_code != 200:
            antwort.read()
            try:
                detail = antwort.json()["detail"]  # bei 422 eine Liste von Fehlern
            except ValueError:  # kein JSON, etwa nach einem Absturz des Servers
                detail = antwort.text
            if isinstance(detail, list):
                detail = "; ".join(f["msg"] for f in detail)
            raise RuntimeError(f"Fehler {antwort.status_code}: {detail}")
        for name, daten in ereignisse(antwort):
            if name == "frage":
                frage = daten
                if frage != nachricht:
                    print(f"Verstanden als: {frage}")
            elif name == "abfrage":  # neu in 8.2
                print(f"Abfrage: {daten['sql']}")
                for zeile in daten["zeilen"][:5]:
                    paare = zip(daten["spalten"], zeile)
                    print("  " + " | ".join(f"{s}={w}" for s, w in paare))
            elif name == "quellen":
                quellen = daten  # gezeigt nach der Antwort
            elif name == "text":
                if not text:
                    print("Assistent: ", end="")
                text += daten
                print(daten, end="", flush=True)
    print()
    for n, herkunft in enumerate(quellen, 1):
        print(f"  [{n}] {herkunft}")
    return frage, text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--schluessel", default="API_KEY_ALLE",
                        help="Name der Variable in .env")
    args = parser.parse_args()
    load_dotenv()
    kopf = {"X-API-Key": os.environ[args.schluessel]}
    verlauf = []
    with httpx.Client() as client:
        try:
            hinweis = hole_hinweis(client)  # Neu in 10.2: vor der ersten Frage
        except httpx.HTTPError as fehler:  # API nicht erreichbar: wie bei einer Frage
            hinweis = None
            print(f"Fehler: {fehler!r}")
        if hinweis:
            for absatz in hinweis.splitlines():
                print(textwrap.fill(absatz, 86))
            print()
        while True:
            try:
                nachricht = input("Du: ").strip()
            except EOFError:
                break
            if not nachricht:
                break
            try:
                _, text = frage_stellen(client, nachricht, verlauf, kopf)
            except RuntimeError as fehler:
                print(fehler)  # der Verlauf bleibt, wie er war
                continue
            except httpx.HTTPError as fehler:  # keine Verbindung oder Abbruch im Stream
                print(f"\nFehler: {fehler!r}")
                continue
            verlauf = naechster_verlauf(verlauf, nachricht, text)


if __name__ == "__main__":
    main()
