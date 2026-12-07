"""Neu in 7.2: dieselben drei Werkzeuge wie in 7.1, jetzt mit @tool von LangChain."""
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from langchain.tools import ToolRuntime, tool
from pydantic import ValidationError

PORTAL = Path(__file__).with_name("personalportal.json")  # das erfundene Personalportal
ANTRAEGE = Path(__file__).with_name("antraege.jsonl")  # gestellte Anträge, einer pro Zeile
FRIST_TAGE = 14
FRIST_SATZ = "Anträge gehen mindestens zwei Wochen vorher an die Teamleitung."  # urlaub.md


# Die Regeln, ohne Framework und genau wie in 7.1

def arbeitstage(von, bis):
    """Montag bis Freitag von von bis bis, beide Tage mitgezählt."""
    tage = (von + timedelta(days=n) for n in range((bis - von).days + 1))
    return sum(tag.weekday() < 5 for tag in tage)  # weekday: Montag 0 bis Sonntag 6


def antraege_von(person, antraege=ANTRAEGE):
    """Alle gestellten Anträge einer Person."""
    if not antraege.exists():
        return []
    zeilen = antraege.read_text(encoding="utf-8").splitlines()
    return [antrag for antrag in map(json.loads, zeilen) if antrag["person"] == person]


def konto(person, portal=PORTAL, antraege=ANTRAEGE):
    """Das Urlaubskonto einer Person. Beantragte Tage zählen schon mit."""
    daten = json.loads(portal.read_text(encoding="utf-8"))["personen"][person]
    beantragt = sum(antrag["arbeitstage"] for antrag in antraege_von(person, antraege))
    rest = daten["anspruch"] - daten["genommen"] - beantragt
    return {"anspruch": daten["anspruch"], "genommen": daten["genommen"],
            "beantragt": beantragt, "rest": rest}


def als_text(ergebnis):
    """Werkzeug-Ergebnisse gehen als JSON-Text an das Modell zurück."""
    return json.dumps(ergebnis, ensure_ascii=False)


def pruefe_antrag(person, heute, von, bis, portal=PORTAL, antraege=ANTRAEGE):
    """Die Regeln aus 7.1 in derselben Reihenfolge. None heißt: Der Antrag geht durch."""
    if bis < von:
        return {"fehler": "Das Ende liegt vor dem Beginn."}
    fruehestens = heute + timedelta(days=FRIST_TAGE)
    if von < fruehestens:  # mit dem frühesten Tag kann das Modell weiterhelfen
        return {"fehler": FRIST_SATZ, "fruehester_beginn": fruehestens.isoformat()}
    tage = arbeitstage(von, bis)
    if tage == 0:
        return {"fehler": "Im Zeitraum liegt kein Arbeitstag."}
    for alt in antraege_von(person, antraege):
        anfang, ende = date.fromisoformat(alt["von"]), date.fromisoformat(alt["bis"])
        if von <= ende and anfang <= bis:  # die beiden Zeiträume überschneiden sich
            return {"fehler": "Für diesen Zeitraum gibt es schon einen Antrag."}
    rest = konto(person, portal, antraege)["rest"]
    if tage > rest:
        return {"fehler": f"Nur noch {rest} Tage Resturlaub, beantragt wären {tage}."}
    return None


def name_von(person, portal=PORTAL):
    """Der Name einer Person aus dem Personalportal, für die Rückfrage."""
    return json.loads(portal.read_text(encoding="utf-8"))["personen"][person]["name"]


def rueckfrage(name, von, bis):
    """Die Frage an die Person wie in 7.1, dazu für wen der Antrag gestellt würde."""
    tage = arbeitstage(von, bis)
    einheit = "Arbeitstag" if tage == 1 else "Arbeitstage"
    spanne = f"{von:%d.%m.%Y} bis {bis:%d.%m.%Y} ({tage} {einheit})"
    return f"Antrag für {name}: {spanne} stellen?"


# Was die Werkzeuge bei jedem Lauf brauchen. Das Modell sieht davon nichts.

@dataclass
class Kontext:
    person: str  # die angemeldete Person: Sie kommt aus der Anmeldung, nicht vom Modell
    heute: date
    suche: Callable[[str], tuple[str, list[str]]] | None = None  # die Suche aus 6.3
    portal: Path = PORTAL
    antraege: Path = ANTRAEGE
    quellen: list[str] = field(default_factory=list)  # zitierte Quellen aller Suchen


# Die Werkzeuge: Name und Schema baut @tool aus der Funktion. Die Beschreibung steht sonst
# im Docstring; hier geben wir den Text aus 7.1 wörtlich mit, denn er ist Teil des Prompts.

@tool(description="Sucht im Handbuch der Nordwind GmbH. Gibt eine geprüfte Antwort mit "
                  "Quellen zurück.")
def suche_im_handbuch(frage: str, runtime: ToolRuntime[Kontext]) -> str:
    kontext = runtime.context
    antwort, quellen = kontext.suche(frage)
    kontext.quellen += [q for q in quellen if q not in kontext.quellen]
    return als_text({"antwort": antwort, "quellen": quellen})


@tool(description="Gibt das Urlaubskonto der angemeldeten Person zurück: Anspruch, "
                  "genommen, beantragt und Rest.")
def resturlaub(runtime: ToolRuntime[Kontext]) -> str:
    kontext = runtime.context
    return als_text(konto(kontext.person, kontext.portal, kontext.antraege))


@tool(description="Beantragt Urlaub für die angemeldete Person im Personalportal. "
                  "Vorher wird die Person gefragt.")
def urlaub_beantragen(von: date, bis: date, runtime: ToolRuntime[Kontext]) -> str:
    kontext = runtime.context  # gefragt hat die Middleware schon, bevor das Werkzeug läuft
    fehler = pruefe_antrag(kontext.person, kontext.heute, von, bis, kontext.portal,
                           kontext.antraege)
    if fehler:  # die Sicherheit liegt im Werkzeug, nicht in der Middleware
        return als_text(fehler)
    tage = arbeitstage(von, bis)
    antrag = {"von": von.isoformat(), "bis": bis.isoformat(), "arbeitstage": tage}
    with kontext.antraege.open("a", encoding="utf-8") as datei:
        datei.write(json.dumps({"person": kontext.person, **antrag}) + "\n")
    rest = konto(kontext.person, kontext.portal, kontext.antraege)["rest"]
    return als_text({"beantragt": antrag, "rest": rest})


WERKZEUGE = [suche_im_handbuch, resturlaub, urlaub_beantragen]


def zeitraum(argumente):
    """von und bis, geprüft mit dem Schema des Werkzeugs. None, wenn es nicht passt."""
    try:
        antrag = urlaub_beantragen.tool_call_schema.model_validate(argumente)
    except ValidationError:
        return None
    return antrag.von, antrag.bis
