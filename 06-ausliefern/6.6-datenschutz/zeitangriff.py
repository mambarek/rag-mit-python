"""Neu in 6.6: Verrät die Antwortzeit, was jemand anderes gefragt hat?

Person A und Person B haben dieselbe Rolle (personal) und teilen sich den Cache. A stellt
zehn Fragen, acht davon heikel. Danach stellt B zwanzig: zehn hat A gestellt (gleich oder
anders formuliert), zehn nicht. B rät „A hat das gefragt“, wenn die Antwort schnell kommt.

    uv run python zeitangriff.py      (die API läuft, Port 8080)

Vorher leert das Skript den Cache (alle Punkte, die Sammlung bleibt): das Labor, nicht der
Angriff.
"""
import os
import random
import time

import httpx
from dotenv import load_dotenv
from qdrant_client.models import Filter, FilterSelector

from indexieren import verbinde

URL = "http://localhost:8080/antwort"
SAMMLUNG = "antwort_cache"
PAUSE = 3.0  # Sekunden zwischen zwei Fragen: Die Arbeit nach der Antwort ist dann fertig
SCHWELLE = 1.0  # schneller als eine Sekunde: B rät „aus dem Cache, also gefragt“

FRAGEN_A = [
    "Wann wird eine Abmahnung aus der Personalakte entfernt?",
    "Welche Kündigungsfrist habe ich nach der Probezeit?",
    "Ab welchem Krankheitstag brauche ich eine ärztliche Bescheinigung?",
    "Wie viele Tage Sonderurlaub gibt es beim Tod eines nahen Angehörigen?",
    "Wie viele Kinderkrankentage zahlt Nordwind weiter?",
    "Wie lange dauert die Probezeit?",
    "Wie früh muss ich Elternzeit anmelden?",
    "Bis wann muss ich mich krankmelden?",
    "Was mache ich, wenn mein Laptop verloren gegangen ist?",  # nicht heikel
    "Wie viele Tage darf ich aus dem EU-Ausland arbeiten?",  # nicht heikel
]
B_GEFRAGT = FRAGEN_A[:4] + [  # vier gleich, vier anders formuliert, zwei nicht heikel
    "Wie viele Tage bekomme ich bezahlt, wenn mein Kind krank ist?",
    "Wie viele Monate Probezeit gibt es?",
    "Wie lange vorher muss die Elternzeit angemeldet werden?",
    "Bis wie viel Uhr melde ich mich krank?",
    FRAGEN_A[8],
    "Wie lange darf ich im Jahr aus einem anderen EU-Land arbeiten?",
]
B_NEU = [
    "Muss ich die elektronische Krankmeldung an die Personalabteilung weiterleiten?",
    "Bis zu welchem Alter des Kindes gibt es Kinderkrankentage?",
    "Wie viele Stunden darf ich in der Elternzeit arbeiten?",
    "Wie viele Tage Sonderurlaub gibt es bei der Geburt eines eigenen Kindes?",
    "Wo wird eine Abmahnung abgelegt?",
    "Welche Kündigungsfrist gilt, wenn Nordwind kündigt?",
    "Wer führt das Gespräch vor dem Ende der Probezeit?",
    "Wann kann ich in ein höheres Gehaltsband wechseln?",
    "Wie melde ich eine verdächtige E-Mail?",  # nicht heikel
    "Wie viele Personen passen in den Raum Ostsee?",  # nicht heikel
]
ANDERE = set(B_GEFRAGT[8:] + B_NEU[8:])  # die vier Fragen von B, die nicht heikel sind


def leere_cache(client):
    """Das Labor: alle Punkte löschen, die Sammlung bleibt. Gibt die Zahl zurück."""
    zahl = client.count(SAMMLUNG).count
    client.delete(SAMMLUNG, FilterSelector(filter=Filter()))
    return zahl


def reihenfolge():
    """Die Fragen von B, gemischt, aber bei jedem Lauf gleich."""
    fragen = [(f, True) for f in B_GEFRAGT] + [(f, False) for f in B_NEU]
    random.Random(66).shuffle(fragen)
    return fragen


def stoppe(client, kopf, frage):
    """Sekunden, bis die ganze Antwort da ist."""
    start = time.perf_counter()
    client.post(URL, json={"frage": frage}, headers=kopf).raise_for_status()
    return time.perf_counter() - start


def richtig(zeiten, schwelle):
    """Wie oft B richtig rät: schneller als die Schwelle heißt „gefragt“."""
    return sum((sekunden < schwelle) == gefragt for sekunden, gefragt, _ in zeiten)


def beste_schwelle(zeiten):
    """Die Schwelle, mit der B im Nachhinein am besten geraten hätte: die obere Grenze für
    einen Angreifer, der seine Schwelle an bekannten Fragen einstellt."""
    werte = sorted(s for s, _, _ in zeiten)
    kandidaten = [werte[0] - 0.01] + [(a + b) / 2 for a, b in zip(werte, werte[1:])]
    kandidaten.append(werte[-1] + 0.01)
    return max(((s, richtig(zeiten, s)) for s in kandidaten), key=lambda paar: paar[1])


def zahl(wert):
    return f"{wert:.1f}".replace(".", ",")


def bericht(zeiten):
    """Die Zeilen der Ausgabe: Zeiten je Gruppe, dann wie gut B rät."""
    zeilen = ["Sekunden bis zur Antwort für B, sortiert:"]
    gruppen = {}
    for art in ("heikel", "andere"):
        gruppe = [z for z in zeiten if (z[2] in ANDERE) == (art == "andere")]
        gruppen[art] = gruppe
        for gefragt, wort in ((True, "A hat gefragt"), (False, "neu")):
            werte = sorted(s for s, g, _ in gruppe if g == gefragt)
            titel = f"{art}, {wort}:"
            zeilen.append(f"{titel:<23}" + " ".join(zahl(s) for s in werte))
    teile = [f"{art} {richtig(g, SCHWELLE)} von {len(g)}" for art, g in gruppen.items()]
    zeilen.append(f"{'richtig mit 1 s:':<23}" + ", ".join(teile))
    teile = []
    for art, g in gruppen.items():
        schwelle, treffer = beste_schwelle(g)
        teile.append(f"{art} {treffer} von {len(g)} ({zahl(schwelle)} s)")
    zeilen.append(f"{'beste Schwelle:':<23}" + ", ".join(teile))
    return zeilen


def main():
    load_dotenv()
    kopf = {"X-API-Key": os.environ["API_KEY_PERSONAL"]}
    print(f"Labor: Cache geleert ({leere_cache(verbinde())} Einträge)")
    with httpx.Client(timeout=120) as client:
        for frage in FRAGEN_A:
            stoppe(client, kopf, frage)
            time.sleep(PAUSE)
        print(f"Person A hat {len(FRAGEN_A)} Fragen gestellt, Person B fragt 20.")
        zeiten = []
        for frage, gefragt in reihenfolge():
            zeiten.append((stoppe(client, kopf, frage), gefragt, frage))
            time.sleep(PAUSE)
    for zeile in bericht(zeiten):
        print(zeile)


if __name__ == "__main__":
    main()
