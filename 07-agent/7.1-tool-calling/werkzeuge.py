"""Neu in 7.1: Werkzeuge für den Agenten. Das Modell bittet darum, wir führen sie aus."""
import json
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

PORTAL = Path(__file__).with_name("personalportal.json")  # das erfundene Personalportal
ANTRAEGE = Path(__file__).with_name("antraege.jsonl")  # gestellte Anträge, einer pro Zeile
FRIST_TAGE = 14
FRIST_SATZ = "Anträge gehen mindestens zwei Wochen vorher an die Teamleitung."  # urlaub.md


class SucheArgumente(BaseModel):
    model_config = ConfigDict(extra="forbid")  # unbekannte Argumente sind ein Fehler
    frage: str


class KeineArgumente(BaseModel):
    model_config = ConfigDict(extra="forbid")  # auch keine Person: Wer fragt, wissen wir


class AntragArgumente(BaseModel):
    model_config = ConfigDict(extra="forbid")
    von: date
    bis: date


def beschreibe(name, text, argumente):
    """Ein Werkzeug, wie es die Schnittstelle erwartet: Name, Beschreibung, Schema."""
    return {"type": "function", "function": {
        "name": name, "description": text, "parameters": argumente.model_json_schema()}}


WERKZEUGE = [
    beschreibe("suche_im_handbuch", "Sucht im Handbuch der Nordwind GmbH. Gibt eine "
               "geprüfte Antwort mit Quellen zurück.", SucheArgumente),
    beschreibe("resturlaub", "Gibt das Urlaubskonto der angemeldeten Person zurück: "
               "Anspruch, genommen, beantragt und Rest.", KeineArgumente),
    beschreibe("urlaub_beantragen", "Beantragt Urlaub für die angemeldete Person im "
               "Personalportal. Vorher wird die Person gefragt.", AntragArgumente),
]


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


class Werkzeugkasten:
    """Führt aus, worum das Modell bittet, für genau eine angemeldete Person."""

    def __init__(self, person, heute, bestaetige, suche=None, portal=PORTAL,
                 antraege=ANTRAEGE):
        self.person, self.heute, self.bestaetige = person, heute, bestaetige
        self.suche, self.portal, self.antraege = suche, portal, antraege
        self.quellen = []  # geprüfte Quellen aus allen Suchen, für die Ausgabe am Ende

    def aufrufen(self, name, argumente):
        """Ein Wunsch des Modells: Name und Argumente als JSON-Text, zurück JSON-Text."""
        werkzeuge = {"suche_im_handbuch": (self.suche_im_handbuch, SucheArgumente),
                     "resturlaub": (self.resturlaub, KeineArgumente),
                     "urlaub_beantragen": (self.urlaub_beantragen, AntragArgumente)}
        if name not in werkzeuge:
            return als_text({"fehler": f"Unbekanntes Werkzeug: {name}"})
        funktion, modell = werkzeuge[name]
        try:
            args = modell.model_validate_json(argumente or "{}")
        except ValidationError as fehler:
            gruende = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}"
                                for e in fehler.errors())
            hinweis = " Datum im Format JJJJ-MM-TT." if modell is AntragArgumente else ""
            return als_text({"fehler": f"Ungültige Argumente ({gruende}).{hinweis}"})
        return als_text(funktion(**args.model_dump()))

    def suche_im_handbuch(self, frage):
        antwort, quellen = self.suche(frage)
        self.quellen += [q for q in quellen if q not in self.quellen]
        return {"antwort": antwort, "quellen": quellen}

    def resturlaub(self):
        return konto(self.person, self.portal, self.antraege)

    def urlaub_beantragen(self, von, bis):
        """Erst die Regeln, dann die Rückfrage. Geschrieben wird nur nach einem Ja."""
        if bis < von:
            return {"fehler": "Das Ende liegt vor dem Beginn."}
        fruehestens = self.heute + timedelta(days=FRIST_TAGE)
        if von < fruehestens:  # mit dem frühesten Tag kann das Modell weiterhelfen
            return {"fehler": FRIST_SATZ, "fruehester_beginn": fruehestens.isoformat()}
        tage = arbeitstage(von, bis)
        if tage == 0:
            return {"fehler": "Im Zeitraum liegt kein Arbeitstag."}
        for alt in antraege_von(self.person, self.antraege):
            anfang, ende = date.fromisoformat(alt["von"]), date.fromisoformat(alt["bis"])
            if von <= ende and anfang <= bis:  # die beiden Zeiträume überschneiden sich
                return {"fehler": "Für diesen Zeitraum gibt es schon einen Antrag."}
        rest = konto(self.person, self.portal, self.antraege)["rest"]
        if tage > rest:
            return {"fehler": f"Nur noch {rest} Tage Resturlaub, beantragt wären {tage}."}
        einheit = "Arbeitstag" if tage == 1 else "Arbeitstage"
        frage = f"Antrag {von:%d.%m.%Y} bis {bis:%d.%m.%Y} ({tage} {einheit}) stellen?"
        if not self.bestaetige(frage):
            return {"abgelehnt": "Nicht bestätigt, es wurde nichts beantragt."}
        antrag = {"von": von.isoformat(), "bis": bis.isoformat(), "arbeitstage": tage}
        with self.antraege.open("a", encoding="utf-8") as datei:
            datei.write(json.dumps({"person": self.person, **antrag}) + "\n")
        return {"beantragt": antrag, "rest": rest - tage}
