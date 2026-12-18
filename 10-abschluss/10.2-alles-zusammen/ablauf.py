"""Neu in 10.2: eine Anfrage von der Nachricht bis zur Antwort, mit allen Stufen, die im
Kurs gewonnen haben. API und Messung benutzen denselben Ablauf.

Die Reihenfolge: die Nachricht verstehen (8.1), im Antwort-Cache nachsehen (6.5), suchen und
prüfen mit CRAG (7.4), antworten oder die Tabellen fragen (8.2). Nach der Antwort: erkennen
und vielleicht speichern (6.6). Die Regeln an den Stellen, wo sich die Stufen berühren:
- Schlüssel des Caches ist die eigenständige Frage, nie die rohe Nachricht.
- Ging das Umschreiben schief, wird weder nachgesehen noch gespeichert.
- In den Cache kommen nur Antworten aus dem Handbuch; Tabellenwerte ändern sich.
- Keine Personalnummer in den Cache, auch nicht in Nachricht oder Frage.
- Antworten aus den Personaltabellen stehen im Trace nur als Länge.
- Der Stand des Caches: Ändert sich etwas, wovon eine Antwort abhängt, gilt kein Eintrag.
"""
import copy
from dataclasses import dataclass

import weiche
from assistent import NICHT_DA, ROLLEN, Assistent, nummeriert
from cache import AntwortCache, fingerabdruck, stand_von
from crag import LOCKER, STRENG, UMFORMULIEREN
from gespraech import UMSCHREIBEN, eigenstaendig
from graph import MAX_SUCHLAEUFE, baue_graph, finde_im_graph
from hybrid import Suche
from rerank import KANDIDATEN
from spur import PERSONALNUMMER
from weiche import Ausgang, tabellenweg

SAMMLUNG = "antwort_cache_gesamt"  # eigene Sammlung, nie die aus 6.5 bis 6.7
NUR_LAENGE = "<{} Zeichen aus den Tabellen>"


def stand_gesamt(assistent):
    """Der Stand aus 6.6 und dazu alles, wovon eine Antwort im Ganzen abhängt."""
    return fingerabdruck(stand_von(assistent), UMSCHREIBEN, STRENG, LOCKER, UMFORMULIEREN,
                         MAX_SUCHLAEUFE, KANDIDATEN, weiche.KOPF, weiche.WEGE)[:16]


def paare(mit_cache, sammlung=SAMMLUNG):
    """Je Rolle ein Assistent mit eigener Suche und ein Graph, wie in 8.2; mit Cache dazu
    ein Antwort-Cache mit dem Stand des ganzen Ablaufs."""
    basis = Assistent()
    je_rolle = {}
    for rolle, darf in ROLLEN.items():
        assistent = copy.copy(basis)
        assistent.suche = Suche(basis.suche.client, basis.suche.modell, darf)
        if mit_cache:
            assistent.cache = AntwortCache(assistent, sammlung)
            assistent.cache.stand = stand_gesamt(assistent)
        je_rolle[rolle] = (assistent, baue_graph(assistent))
    return je_rolle


def verstanden(assistent, nachricht, verlauf, spur):
    """Die eigenständige Frage wie in 8.1; dazu, ob das Umschreiben gültig war."""
    spur.daten.update(nachricht=nachricht, verlauf=len(verlauf))  # Verlauf nur als Zahl
    frage = eigenstaendig(assistent, nachricht, verlauf, spur)
    spur.daten["frage"] = frage
    gueltig = not any(s["name"] == "umschreiben" and s["daten"].get("ungueltig")
                      for s in spur.spans)
    return frage, gueltig


@dataclass
class Durchlauf:
    ergebnis: Ausgang
    stuecke: list | None  # die Stücke im Prompt; None bei einem Treffer im Cache
    sperre: str | None    # warum die Antwort nicht in den Cache darf, sonst None


def handbuch_oder_tabellen(assistent, graph, frage, rolle, spur):
    """Wie beantworte in weiche.py (8.2), gibt dazu die Stücke der Handbuchsuche zurück."""
    stuecke, weg = finde_im_graph(graph, frage, spur)
    spur.daten["weg"] = weg
    text, a = assistent.entscheide(frage, nummeriert(stuecke), spur)
    if text != NICHT_DA:
        spur.daten["ausgang"] = "handbuch"
        quellen = [s.herkunft for s in stuecke]
        return Ausgang("handbuch", text, quellen, belege=a.belege), stuecke
    return tabellenweg(assistent, frage, rolle, spur), stuecke


def fuer_spur(ergebnis, rolle):
    """Was in den Trace kommt: der Text, aus den Personaltabellen nur seine Länge."""
    if rolle == "personal" and ergebnis.ausgang == "auswerten":
        return NUR_LAENGE.format(len(ergebnis.text))
    return ergebnis.text


def sperre_von(gueltig, ergebnis):
    """Warum eine Antwort nicht in den Cache darf, sonst None."""
    if not gueltig:
        return "nicht umgeschrieben"
    if ergebnis.ausgang != "handbuch":
        return f"Ausgang {ergebnis.ausgang}"  # Tabellenwerte ändern sich
    return None


def beantworte(paar, nachricht, verlauf, rolle, spur):
    """Eine Anfrage bis zur Antwort. Was danach kommt, macht nachher."""
    assistent, graph = paar
    spur.daten["rolle"] = rolle
    frage, gueltig = verstanden(assistent, nachricht, verlauf, spur)
    eintrag = assistent.aus_cache(frage, spur) if gueltig else None
    if eintrag:
        spur.daten["ausgang"] = "handbuch"
        ergebnis = Ausgang("handbuch", eintrag["antwort"], eintrag["quellen"],
                           belege=eintrag["belege"])
        durchlauf = Durchlauf(ergebnis, None, None)
    else:
        ergebnis, stuecke = handbuch_oder_tabellen(assistent, graph, frage, rolle, spur)
        durchlauf = Durchlauf(ergebnis, stuecke, sperre_von(gueltig, ergebnis))
    spur.daten["antwort"] = fuer_spur(ergebnis, rolle)
    return durchlauf


def mit_personalnummer(*texte):
    """Steht in einem der Texte eine Personalnummer? Der Erkenner aus 6.6 kennt diese
    Schreibweise nicht."""
    return any(PERSONALNUMMER.search(t or "") for t in texte)


def nachher(assistent, durchlauf, spur, sperre=None):
    """Nach der Antwort: erkennen in Nachricht und Frage, dann vielleicht speichern.
    sperre kommt von außen dazu, etwa „unvollständig“ beim Stream. Eine Personalnummer
    in Nachricht, Frage oder Antwort sperrt auch (wie im Trace: nie eine Personalnummer)."""
    e = durchlauf.ergebnis
    nummer = mit_personalnummer(spur.daten.get("nachricht"), spur.daten["frage"], e.text)
    sperre = sperre or durchlauf.sperre or ("Personalnummer" if nummer else None)
    return assistent.merke(spur.daten["frage"], e.text, e.belege, durchlauf.stuecke, spur,
                           nachricht=spur.daten.get("nachricht"), sperre=sperre)
