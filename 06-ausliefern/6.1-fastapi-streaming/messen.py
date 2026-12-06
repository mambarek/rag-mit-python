"""Misst die API: Gleiche Antworten mit und ohne Stream? Wann kommt das erste Wort?"""
import json
import os
import statistics
import time
from pathlib import Path

import httpx
from dotenv import load_dotenv

from assistent import NICHT_DA
from frage import ereignisse

BASIS = "http://localhost:8080"
ANZAHL = 20  # die ersten Fragen aus dem Testset


def mit_stream(client, frage):
    """Text, erstes Wort und Ende, alles aus derselben Anfrage."""
    start, erstes, text = time.perf_counter(), None, ""
    with client.stream("POST", "/stream", json={"frage": frage}) as antwort:
        for name, daten in ereignisse(antwort):
            if name == "text":
                erstes = erstes or time.perf_counter() - start
                text += daten
    return text, erstes, time.perf_counter() - start


def main():
    load_dotenv()
    zeilen = Path("testset.jsonl").read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z)["frage"] for z in zeilen][:ANZAHL]
    kopf = {"X-API-Key": os.environ["API_KEY_ALLE"]}
    gleich, erstes_wort, fertig = 0, [], []
    with httpx.Client(base_url=BASIS, headers=kopf, timeout=120) as client:
        for frage in fragen:
            text, erstes, ende = mit_stream(client, frage)
            ganz = client.post("/antwort", json={"frage": frage}).json()["antwort"]
            gleich += text == ganz
            if text != NICHT_DA:  # nur echte Antworten: Dort lohnt sich der Stream
                erstes_wort.append(erstes)
                fertig.append(ende)  # ohne Stream sähe der Nutzer erst jetzt etwas
    print(f"gleiche Antwort wie /antwort: {gleich} von {len(fragen)}")
    print(f"Median über {len(fertig)} Antworten: "
          f"erstes Wort nach {statistics.median(erstes_wort):.1f} s, "
          f"fertig nach {statistics.median(fertig):.1f} s")


if __name__ == "__main__":
    main()
