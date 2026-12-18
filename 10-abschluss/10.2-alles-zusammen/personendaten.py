"""Neu in 6.6: Personendaten in einer Frage finden und maskieren.

Zwei Wege: Regeln (reguläre Ausdrücke) für feste Formate und ein Sprachmodell für Namen
und Gesundheit. Beide liefern Funde: Anfang, Ende und Art im Text.
"""
import json
import os
import re
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel, ValidationError

ARTEN = ("NAME", "EMAIL", "TELEFON", "IBAN", "GEBURTSDATUM", "ADRESSE", "PERSONALNUMMER",
         "GESUNDHEIT")
MONATE = ("Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November"
          "|Dezember")
STRASSE = r"(?:straße|str\.|weg|allee|chaussee|platz|gasse|ring|damm)"

MUSTER = {  # gebaut am Entwicklungssatz, gemessen am Prüfset
    "EMAIL": r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+",
    "TELEFON": r"(?:\+49[ /]?|\b0)\d{2,4}[ /]?\d{3,5}[ ]?\d{2,5}\b",
    "IBAN": r"\bDE\d{2}(?: ?\d{4}){4} ?\d{2}\b",
    "GEBURTSDATUM": rf"\b\d{{1,2}}\.\d{{1,2}}\.\d{{4}}\b"
                    rf"|\b\d{{1,2}}\. (?:{MONATE}) \d{{4}}\b",
    "PERSONALNUMMER": r"(?<=Personalnummer )\d{6}\b",  # nur nach dem Kennwort
    "ADRESSE": rf"\b[A-ZÄÖÜ][\wäöüß-]*{STRASSE} \d+[a-z]?, \d{{5}} [A-ZÄÖÜ][\wäöüß-]+",
}

PROMPT = """Finde alle personenbezogenen Angaben im Text: Angaben, die sich auf eine
bestimmte natürliche Person beziehen. Arten:
NAME: Vor- oder Nachname einer Person (auch nur einer von beiden).
EMAIL, TELEFON, IBAN, ADRESSE (Straße, Hausnummer, Postleitzahl, Ort einer Person).
GEBURTSDATUM: Geburtsdatum einer Person.
PERSONALNUMMER: Nummer eines Beschäftigten.
GESUNDHEIT: Krankheit, Behinderung, Schwangerschaft oder Behandlung einer Person.
Gib jede Angabe wörtlich so zurück, wie sie im Text steht, ohne etwas zu ändern.
Firmen, Orte ohne Person und Termine sind keine Angaben.
Gibt es keine, gib eine leere Liste zurück."""

UNGEPRUEFT = "<NICHT GEPRÜFT>"
RAND = " \t\n,.;:!?\"'„“‚‘()"  # was das Modell manchmal um eine Angabe herum mitliefert


@dataclass(frozen=True)
class Fund:
    """Eine Stelle im Text: text[anfang:ende] ist eine Angabe dieser Art."""
    anfang: int
    ende: int
    art: str


class Angabe(BaseModel):
    art: Literal[ARTEN]
    text: str


class Angaben(BaseModel):
    angaben: list[Angabe]


def iban_gueltig(iban):
    """Prüfziffern der IBAN: Länderkennung und Prüfziffern ans Ende, jedes Zeichen als
    Zahl (A = 10 … Z = 35), die ganze Zahl geteilt durch 97 muss Rest 1 lassen."""
    zeichen = iban.replace(" ", "")
    zeichen = zeichen[4:] + zeichen[:4]
    return int("".join(str(int(z, 36)) for z in zeichen)) % 97 == 1


def per_regeln(text):
    """Alle Treffer aller Muster; eine IBAN nur, wenn die Prüfziffern stimmen."""
    funde = []
    for art, muster in MUSTER.items():
        for treffer in re.finditer(muster, text):
            if art == "IBAN" and not iban_gueltig(treffer.group()):
                continue
            funde.append(Fund(treffer.start(), treffer.end(), art))
    return sorted(funde, key=lambda f: (f.anfang, f.ende))


def per_modell(text, client):
    """Das Sprachmodell nennt Angaben; der Code sucht jede im Text, wie die Belege in 5.1,
    ohne Groß und klein. Steht eine nicht im Text, wissen wir nicht, wo sie steht: Dann
    gilt die Frage als nicht geprüft (ValueError)."""
    schema = {"name": "angaben", "schema": Angaben.model_json_schema()}
    inhalt = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": PROMPT},
                  {"role": "user", "content": text}],
        temperature=0,
        response_format={"type": "json_schema", "json_schema": schema},
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
    ).choices[0].message.content
    try:
        gefunden = Angaben.model_validate_json(inhalt).angaben
    except ValidationError as fehler:
        raise ValueError("Antwort des Erkenners ungültig") from fehler
    funde = []
    for angabe in gefunden:
        woerter = angabe.text.strip(RAND).split()
        if not woerter:
            continue
        muster = r"\s+".join(re.escape(w) for w in woerter)  # Leerzeichen beliebig viele
        treffer = [Fund(t.start(), t.end(), angabe.art)
                   for t in re.finditer(muster, text, re.IGNORECASE)]  # alle Stellen
        if not treffer:
            raise ValueError("Eine Angabe des Erkenners steht nicht im Text")
        funde += treffer
    return funde


def erkenne(text, client):
    """Regeln und Modell zusammen: sortiert, jeder Fund einmal."""
    return sorted(set(per_regeln(text)) | set(per_modell(text, client)),
                  key=lambda f: (f.anfang, f.ende, f.art))


def maskiere(text, funde):
    """Ersetzt jeden Fund durch <ART>. Überlappende Funde werden ein Bereich; er bekommt die
    Art des längsten Funds darin."""
    bereiche = []  # [anfang, ende, längster Fund]
    for f in sorted(funde, key=lambda f: (f.anfang, -f.ende)):
        if bereiche and f.anfang < bereiche[-1][1]:
            bereich = bereiche[-1]
            bereich[1] = max(bereich[1], f.ende)
            if f.ende - f.anfang > bereich[2].ende - bereich[2].anfang:
                bereich[2] = f
        else:
            bereiche.append([f.anfang, f.ende, f])
    for anfang, ende, laengster in reversed(bereiche):  # von hinten, die Stellen bleiben
        text = text[:anfang] + f"<{laengster.art}>" + text[ende:]
    return text


def angaben_aus(text, funde):
    """Was gefunden wurde, als (Art, Wortlaut), jedes einmal."""
    return list(dict.fromkeys((f.art, text[f.anfang:f.ende]) for f in funde))


def finde_wieder(text, angaben):
    """Findet bekannte Angaben in einem anderen Text, ohne Groß und klein. Von einem Namen
    auch jeden Teil als ganzes Wort, etwa „Frau Kowalski“, auch mit Genitiv-s."""
    funde = []
    for art, wortlaut in angaben:
        if not wortlaut.strip():
            continue  # ein leeres Muster träfe jede Stelle
        muster = [re.escape(wortlaut)]
        if art == "NAME":
            muster += [rf"(?<!\w){re.escape(teil)}s?(?!\w)"
                       for teil in wortlaut.split() if len(teil) >= 3]
        for m in muster:
            funde += [Fund(t.start(), t.end(), art)
                      for t in re.finditer(m, text, re.IGNORECASE)]
    return funde


def maskiere_alles(wert, angaben):
    """Maskiert jeden Text in Listen und Dictionaries, so tief sie verschachtelt sind."""
    if isinstance(wert, str):
        return maskiere(wert, finde_wieder(wert, angaben))
    if isinstance(wert, list):
        return [maskiere_alles(w, angaben) for w in wert]
    if isinstance(wert, dict):
        return {k: maskiere_alles(w, angaben) for k, w in wert.items()}
    return wert


def ungeprueft(wert, ersetzen=False):
    """Ohne Prüfung bleibt von Frage, Antwort und Belegen nichts im Klartext: Jeder Text
    darunter wird ersetzt, so tief er auch steht."""
    if isinstance(wert, str):
        return UNGEPRUEFT if ersetzen else wert
    if isinstance(wert, list):
        return [ungeprueft(w, ersetzen) for w in wert]
    if isinstance(wert, dict):
        return {k: ungeprueft(w, ersetzen or k in ("frage", "antwort", "belege"))
                for k, w in wert.items()}
    return wert
