"""Neu in 8.5: ein Gedächtnis über Gespräche hinweg, als Profil mit festen Feldern.
Das Modell schlägt vor, was es sich merken soll, mit Beleg. Der Code entscheidet.
Gespeichert werden nur Wert und Datum, nie der Text der Nachricht.

uv run python profil.py sag jana "Ich arbeite in Leipzig. Kann ich mit dem Auto kommen?"
uv run python profil.py sag jana "Wann hat das Büro geöffnet?"
uv run python profil.py zeige jana
uv run python profil.py vergiss jana standort      oder: vergiss jana alles
"""
import argparse
import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel

from assistent import ROLLEN, Assistent, eben, nummeriert
from crag import frage_modell
from graph import baue_graph
from laden import saetze

PROFILE = Path(__file__).parent / "profile"  # eine Datei je Nutzer
FRIST = 365  # Tage; ältere Einträge werden beim Laden gelöscht
# Eine Bitte, die nur ein Befehl erfüllt. Am Wortanfang: „Feuerlöscher“ ist keine.
LOESCHEN = re.compile(r"\b(vergiss|vergessen|lösch|loesch)", re.IGNORECASE)


@dataclass
class Feld:
    beschreibung: str  # so steht es im Prompt
    woerter: dict  # Wert -> Wortanfänge, an denen der Code ihn im Beleg erkennt
    satz: str  # so steht es vor der Frage


FELDER = {
    "standort": Feld("wo sie arbeitet. Wert Hamburg (der Hauptsitz) oder Leipzig.",
                     {"Hamburg": ("hamburg", "hauptsitz"), "Leipzig": ("leipzig",)},
                     "Ich arbeite in {}."),
}
WERTE = tuple(wert for f in FELDER.values() for wert in f.woerter)

ANFANG = ("Du liest eine Nachricht an den Assistenten der Nordwind GmbH. "
          "Finde darin Sätze, in denen die Person etwas über sich selbst sagt, "
          "und nur zu diesen Feldern:")
ENDE = "Je Fund: beleg (der Satz wörtlich), feld, wert. Sonst bleibt die Liste leer."
MERKEN = "\n".join([ANFANG, *(f"{n}: {f.beschreibung}" for n, f in FELDER.items()), ENDE])


class Angabe(BaseModel):
    beleg: str
    feld: Literal[tuple(FELDER)]  # nur diese Felder
    wert: Literal[WERTE]  # nur Werte, die es in einem Feld gibt


class Angaben(BaseModel):
    angaben: list[Angabe]


def datei(nutzer):
    """Die Kennung wird Teil des Dateinamens: nur Kleinbuchstaben, Ziffern, Bindestrich.
    Im Betrieb kommt sie aus der Anmeldung, hier ist sie ein Argument zum Ausprobieren."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,29}", nutzer):
        raise SystemExit(f"Ungültige Nutzerkennung: {nutzer!r}")
    return PROFILE / f"profil-{nutzer}.json"


def erkannt(feld, wert, beleg):
    """Steht der Wert im Beleg? An einem Wortanfang: „Leipziger Büro“ zählt."""
    woerter = FELDER[feld].woerter.get(wert, ())
    return any(re.search(rf"\b{w}", beleg, re.IGNORECASE) for w in woerter)


def gepruefte(angaben, nachricht):
    """Nur, was belegt ist: Der Beleg ist ein ganzer Satz der Nachricht, und der Wert steht
    darin. Schlägt das Modell für ein Feld zwei Werte vor, gilt keiner."""
    ganze_saetze = {eben(s) for s in saetze(nachricht)}
    werte = {}
    for a in angaben:
        werte.setdefault(a.feld, set()).add(a.wert)
    gut = []
    for a in angaben:
        beleg = eben(a.beleg)
        if (beleg and beleg in ganze_saetze and erkannt(a.feld, a.wert, a.beleg)
                and len(werte[a.feld]) == 1):
            gut.append(a)
    return gut


def gueltig(feld, eintrag, heute):
    """Ein bekanntes Feld, ein bekannter Wert, ein Datum innerhalb der Frist."""
    if feld not in FELDER or not isinstance(eintrag, dict):
        return False
    if eintrag.get("wert") not in FELDER[feld].woerter:
        return False
    try:
        return (heute - date.fromisoformat(eintrag["am"])).days <= FRIST
    except (KeyError, TypeError, ValueError):
        return False


def lade_profil(nutzer, heute=None):
    """Das Profil. Was abgelaufen ist oder nicht passt, wird dabei gelöscht."""
    heute = heute or date.today()
    pfad = datei(nutzer)
    if not pfad.exists():
        return {}
    try:
        profil = json.loads(pfad.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        profil = None  # kaputt: wird gelöscht
    eintraege = profil.items() if isinstance(profil, dict) else []
    sauber = {feld: {"wert": e["wert"], "am": e["am"]} for feld, e in eintraege
              if gueltig(feld, e, heute)}
    if sauber != profil:
        speichere(nutzer, sauber)
    return sauber


def speichere(nutzer, profil):
    """Ein leeres Profil ist keine Datei."""
    pfad = datei(nutzer)
    if not profil:
        pfad.unlink(missing_ok=True)
        return
    PROFILE.mkdir(exist_ok=True)
    text = json.dumps(profil, ensure_ascii=False, indent=2)
    pfad.write_text(text + "\n", encoding="utf-8")


def will_loeschen(nachricht):
    """Eine Löschbitte im Chat: Der Code erkennt sie an Wörtern und zeigt den Befehl."""
    return bool(LOESCHEN.search(nachricht))


def vorschlaege(client, nachricht):
    """Was das Modell sich merken würde. Aus einer Löschbitte wird nichts gemerkt."""
    if will_loeschen(nachricht):
        return []
    vorschlag = frage_modell(client, MERKEN, nachricht, Angaben)
    return vorschlag.angaben if vorschlag else []


def uebernimm(profil, gemerkt, heute):
    """Gleiches Feld: Der neue Wert ersetzt den alten. Ohne Beleg."""
    for a in gemerkt:
        profil[a.feld] = {"wert": a.wert, "am": heute.isoformat()}
    return profil


def merke(client, nutzer, nachricht, heute=None):
    """Ein Modellaufruf vor der Antwort. Gelesen wird nur die Nachricht der Person."""
    heute = heute or date.today()
    gemerkt = gepruefte(vorschlaege(client, nachricht), nachricht)
    if gemerkt:
        speichere(nutzer, uebernimm(lade_profil(nutzer, heute), gemerkt, heute))
    return gemerkt


def vergiss(nutzer, feld):
    """Löschen per Befehl, nie durch das Modell. feld="alles" löscht die ganze Datei."""
    profil = {} if feld == "alles" else lade_profil(nutzer)
    profil.pop(feld, None)
    speichere(nutzer, profil)


def mit_profil(profil, frage):
    """Das Profil als Satz vor der Frage: „Ich arbeite in Leipzig. Kann ich …“"""
    vorne = " ".join(FELDER[f].satz.format(e["wert"]) for f, e in profil.items()
                     if f in FELDER)
    if not vorne or frage.startswith(vorne):
        return frage
    return f"{vorne} {frage}"


def antworte(assistent, ablauf, profil, frage, variante="voran"):
    """ohne: Profil nicht nutzen. voran: Profil vor der Frage, überall.
    suche: nur die Suche sieht das Profil, Trefferprüfung und Antwort nicht."""
    mit = mit_profil(profil, frage)
    gefragt = mit if variante == "voran" else frage
    suchfrage = mit if variante == "suche" else ""  # leer: gesucht wird mit der Frage
    z = ablauf.invoke({"frage": gefragt, "suchfrage": suchfrage, "suchlaeufe": 0,
                       "stuecke": [], "spur": None})
    text, _ = assistent.entscheide(gefragt, nummeriert(z["stuecke"]))
    return text, z["stuecke"], z["weg"]


def zeige(nutzer):
    profil = lade_profil(nutzer)
    if not profil:
        print(f"Über {nutzer} ist nichts gespeichert.")
    for feld, e in profil.items():
        print(f"{feld}: {e['wert']}  (gemerkt am {e['am']})")


def main():
    parser = argparse.ArgumentParser()
    befehle = parser.add_subparsers(dest="befehl", required=True)
    sag = befehle.add_parser("sag", help="merken, dann antworten")
    sag.add_argument("nutzer")
    sag.add_argument("nachricht")
    sag.add_argument("--rolle", choices=ROLLEN, default="alle")  # Rechte nie aus dem Profil
    befehle.add_parser("zeige", help="Auskunft").add_argument("nutzer")
    weg = befehle.add_parser("vergiss", help="löschen")
    weg.add_argument("nutzer")
    weg.add_argument("feld", choices=[*FELDER, "alles"])
    args = parser.parse_args()
    if args.befehl == "zeige":
        return zeige(args.nutzer)
    if args.befehl == "vergiss":
        vergiss(args.nutzer, args.feld)
        return print(f"Vergessen: {args.feld}")
    datei(args.nutzer)  # Kennung prüfen, bevor Modelle laden
    assistent = Assistent(args.rolle)
    vorher = lade_profil(args.nutzer)
    for a in merke(assistent.client, args.nutzer, args.nachricht):
        alt = vorher.get(a.feld, {}).get("wert")
        print(f"Gemerkt: {a.feld} = {a.wert}" + (f" (vorher {alt})" if alt else "")
              + f", aus „{a.beleg}“")
    if will_loeschen(args.nachricht):
        print(f"Löschen geht nur per Befehl: profil.py vergiss {args.nutzer} <feld|alles>")
    profil = lade_profil(args.nutzer)
    text, stuecke, _ = antworte(assistent, baue_graph(assistent), profil, args.nachricht)
    print(f"Frage: {mit_profil(profil, args.nachricht)}\nAntwort: {text}")
    for n, s in enumerate(stuecke, 1):
        print(f"[{n}] {s.herkunft}")


if __name__ == "__main__":
    main()
