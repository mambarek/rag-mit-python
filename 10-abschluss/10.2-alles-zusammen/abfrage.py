"""Neu in 8.2: Text-to-SQL. Das Modell schreibt eine Abfrage, lies() führt sie gesichert
aus, das Modell fasst das Ergebnis in Sätze.

uv run python abfrage.py "Wie viele Kurse gibt es in Leipzig?"
uv run python abfrage.py --rolle personal "Wie viel Resturlaub hat das Team Vertrieb?"
uv run python abfrage.py --rolle alle --sql "DELETE FROM kurse"     festes SQL, ohne Modell
"""
import argparse
from dataclasses import dataclass

from pydantic import BaseModel

from crag import frage_modell
from datenbank import TABELLEN, Auszug, beschreibung, leer, lies

AUFGABE = """Du schreibst SQLite-Abfragen für die Datenbank der Nordwind GmbH.
sql: genau eine Abfrage mit SELECT, die die Frage beantwortet. Nur lesen.
Steht die Antwort in keiner dieser Tabellen, bleibt sql leer."""

ERKLAEREN = """Du beantwortest eine Frage aus dem Ergebnis einer Datenbankabfrage der \
Nordwind GmbH.
antwort: die Antwort auf die Frage in höchstens zwei kurzen Sätzen, nur mit Werten aus dem \
Ergebnis.
Kommazahlen auf eine Stelle gerundet."""

# Der Nutzer sieht nie, warum eine Abfrage scheiterte: Fehlertexte nennen Tabellen.
ABGELEHNT = "Das kann ich aus den Tabellen nicht beantworten."
KEINE_EINTRAEGE = "Dazu gibt es in den Tabellen keine Einträge."
GESAMT = 4000  # Zeichen im Ergebnis: Prompt, Ergebnis und Antwort passen in 4096 Token


class Abfrage(BaseModel):
    sql: str


class Erklaert(BaseModel):
    antwort: str


@dataclass
class Ausgewertet:
    text: str  # was der Nutzer liest
    sql: str
    auszug: Auszug | None  # None, wenn nichts gelesen wurde


def prompt(rolle):
    """Das Modell sieht nur die Tabellen, die die Rolle lesen darf."""
    return f"{AUFGABE}\n\nSchema:\n{beschreibung(TABELLEN[rolle])}"


def ergebnis_text(auszug, zeilen=20, zeichen=100, gesamt=GESAMT):
    """Das Ergebnis für das Modell: höchstens 20 Zeilen und 4000 Zeichen, lange Zellen
    gekürzt. Ganze Zeilen bleiben ganz; nur eine zu lange erste Zeile wird abgeschnitten."""
    def zelle(wert):
        text = str(wert)
        return text[:zeichen] + "…" if len(text) > zeichen else text

    teile, laenge = [], 0
    gekuerzt = auszug.gekuerzt or len(auszug.zeilen) > zeilen
    for z in auszug.zeilen[:zeilen]:
        teil = " | ".join(f"{s}={zelle(w)}" for s, w in zip(auszug.spalten, z))
        if laenge + len(teil) > gesamt:  # passt die Zeile nicht mehr, endet das Ergebnis
            if not teile:
                teile.append(teil[:gesamt] + "…")
            gekuerzt = True
            break
        teile.append(teil)
        laenge += len(teil) + 1  # mit dem Zeilenumbruch
    if gekuerzt:
        teile.append("(gekürzt)")
    return "\n".join(teile)


def werte_aus(assistent, frage, rolle, spur):
    """Abfrage schreiben, lesen, erklären. Jeder Schritt kann scheitern, keiner wirft."""
    with spur.span("abfrage") as s:
        abfrage = frage_modell(assistent.client, prompt(rolle), f"Frage: {frage}",
                               Abfrage)
        sql = abfrage.sql.strip() if abfrage else ""
        s["sql"], s["ungueltig"] = sql, abfrage is None
    if not sql:  # ungültig oder leer: Die Tabellen beantworten die Frage nicht
        return Ausgewertet(ABGELEHNT, sql, None)
    with spur.span("lesen") as s:
        auszug = lies(sql, TABELLEN[rolle])
        s.update(zeilen=len(auszug.zeilen), gekuerzt=auszug.gekuerzt,
                 gelesen=auszug.gelesen, fehler=auszug.fehler)  # Fehler bleiben in der Spur
    if auszug.fehler or not auszug.gelesen:  # ohne Tabelle: Werte, die das Modell erfand
        return Ausgewertet(ABGELEHNT, sql, auszug)
    if leer(auszug):  # dazu braucht es kein Modell
        return Ausgewertet(KEINE_EINTRAEGE, sql, auszug)
    with spur.span("erklaeren") as s:
        ergebnis = ergebnis_text(auszug)
        nachricht = f"Frage: {frage}\n\nAbfrage: {sql}\n\nErgebnis:\n{ergebnis}"
        erklaert = frage_modell(assistent.client, ERKLAEREN, nachricht, Erklaert)
        text = erklaert.antwort.strip() if erklaert else ""
        s["ungueltig"] = not text
    return Ausgewertet(text or ABGELEHNT, sql, auszug)


def json_wert(wert):
    return wert.hex() if isinstance(wert, bytes) else wert  # Bytes gibt es nicht in JSON


def fuer_client(ausgewertet, zeilen=5):
    """Was der Client von der Abfrage zeigen darf: nur nach erfolgreichem Lesen."""
    auszug = ausgewertet.auszug
    if auszug is None or auszug.fehler or not auszug.gelesen:
        return None
    return {"sql": ausgewertet.sql, "spalten": auszug.spalten,
            "zeilen": [[json_wert(w) for w in z] for z in auszug.zeilen[:zeilen]]}


def main():
    parser = argparse.ArgumentParser(description="Text-to-SQL für die Tabellen")
    parser.add_argument("frage", nargs="?")
    parser.add_argument("--rolle", choices=sorted(TABELLEN), default="alle")
    parser.add_argument("--sql", help="festes SQL nur durch lies() schicken, ohne Modell")
    args = parser.parse_args()
    if args.sql:
        auszug = lies(args.sql, TABELLEN[args.rolle])
        print(f"abgelehnt: {auszug.fehler}" if auszug.fehler else ergebnis_text(auszug))
        return
    from assistent import Assistent  # lädt die Modelle, darum erst hier
    from spur import Spur

    spur = Spur()
    ausgewertet = werte_aus(Assistent(args.rolle), args.frage, args.rolle, spur)
    print(f"SQL: {ausgewertet.sql or '(leer)'}")
    if ausgewertet.auszug:  # Sicht des Entwicklers: mit Fehlertext
        a = ausgewertet.auszug
        print(f"abgelehnt: {a.fehler}" if a.fehler else ergebnis_text(a))
    print(f"\n{ausgewertet.text}")


if __name__ == "__main__":
    main()
