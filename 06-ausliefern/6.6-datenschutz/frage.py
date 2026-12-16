"""Fragt die API aus api.py, zeigt die Antwort, während sie entsteht, und die Trace-ID.

Neu in 6.6: zeigt vorher den Hinweis der API (ohne ihn: --ohne-hinweis)."""
import argparse
import json
import os
import textwrap
import time

import httpx
from dotenv import load_dotenv

URL = "http://localhost:8080/stream"
HINWEIS = "http://localhost:8080/hinweis"  # Neu in 6.6


def http_client():
    """Neu in 6.6: eine Verbindung für Hinweis und Frage."""
    return httpx.Client(timeout=60)


def hole_hinweis(client):
    """Neu in 6.6: der Hinweis, wie ihn jede Oberfläche vor der ersten Frage zeigt. Eine
    API ohne Hinweis, etwa die aus 6.5, antwortet mit 404: dann None, wie bei jedem
    Fehler."""
    antwort = client.get(HINWEIS)
    if antwort.status_code != 200:
        return None
    return antwort.json()["hinweis"]


def ereignisse(antwort):
    """Server-Sent Events: Zeilen „event:“ und „data:“, eine Leerzeile schließt ab."""
    name = daten = None
    for zeile in antwort.iter_lines():
        if zeile.startswith("event: "):
            name = zeile.removeprefix("event: ")
        elif zeile.startswith("data: "):
            daten = json.loads(zeile.removeprefix("data: "))
        elif zeile == "" and name:
            yield name, daten
            name = daten = None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="*")
    parser.add_argument("--schluessel", default="API_KEY_ALLE",
                        help="Name der Variable in .env")
    parser.add_argument("--ohne-hinweis", action="store_true")
    args = parser.parse_args()
    load_dotenv()
    frage = " ".join(args.frage) or "Wie viele Urlaubstage habe ich im Jahr?"
    kopf = {"X-API-Key": os.environ[args.schluessel]}
    client = http_client()
    hinweis = None if args.ohne_hinweis else hole_hinweis(client)
    if hinweis:
        for absatz in hinweis.splitlines():
            print(textwrap.fill(absatz, 86))
        print()
    start, erstes = time.perf_counter(), None
    with client.stream("POST", URL, json={"frage": frage}, headers=kopf) as antwort:
        if antwort.status_code != 200:
            antwort.read()
            raise SystemExit(f"Fehler {antwort.status_code}: {antwort.json()['detail']}")
        for name, daten in ereignisse(antwort):
            if name == "quellen":
                print(f"Quellen nach {time.perf_counter() - start:.1f} s:")
                for n, herkunft in enumerate(daten, 1):
                    print(f"[{n}] {herkunft}")
                print("Antwort: ", end="", flush=True)
            elif name == "text":
                erstes = erstes or time.perf_counter() - start
                print(daten, end="", flush=True)
            elif name == "belege":
                for beleg in daten:
                    print(f"\nBeleg:   „{beleg}“", end="")
    ende = time.perf_counter() - start
    print(f"\nerstes Wort nach {erstes:.1f} s, fertig nach {ende:.1f} s")
    print(f"Trace-ID: {antwort.headers['X-Trace-Id']}")  # neu in 6.3


if __name__ == "__main__":
    main()
