"""Die Regeln aus 7.2, ohne Framework. Jetzt benutzt sie der Server."""
import json
from datetime import date, timedelta
from pathlib import Path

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


# Die Suche aus 6.3. In 7.2 stand sie im Agenten, jetzt braucht sie der Server.

def zitiert(text, herkuenfte):
    """Nur die Quellen, die der Text mit [1], [2] … zitiert, und jede nur einmal."""
    quellen = []
    for nummer, herkunft in enumerate(herkuenfte, 1):
        if f"[{nummer}]" in text and herkunft not in quellen:
            quellen.append(herkunft)
    return quellen


def suche_mit(assistent):
    """Die Suche aus 6.3 für das Werkzeug: geprüfte Antwort und zitierte Quellen."""
    from assistent import nummeriert
    from graph import baue_graph, finde_im_graph

    # Neu in 7.4: Die Suche prüft ihre Treffer (CRAG), als Graph.
    graph = baue_graph(assistent)

    def suche(frage):
        stuecke, _ = finde_im_graph(graph, frage)
        text, _ = assistent.entscheide(frage, nummeriert(stuecke))
        return text, zitiert(text, [s.herkunft for s in stuecke])
    return suche
