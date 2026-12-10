"""Neu in 8.2: Self-Query für den Kurskatalog. Das Modell füllt ein Formular, der Code baut
daraus einen Filter für Qdrant. Das Modell wählt aus den Treffern aus, die Antwort schreibt
der Code.

uv run python kurse.py --anlegen                      Sammlung kurse anlegen
uv run python kurse.py "Führungskurse in Hamburg?"    eine Frage, Schritt für Schritt
uv run python kurse.py --ohne-filter "..."            dieselbe Frage ohne Filter
"""
import argparse
import calendar
import sqlite3
from datetime import date
from typing import Literal

from pydantic import BaseModel
from qdrant_client.models import (DatetimeRange, Distance, FieldCondition, Filter,
                                  MatchValue, PayloadSchemaType, PointStruct, Range,
                                  VectorParams)

from crag import Bewertung, frage_modell
from datenbank import verbinde

SAMMLUNG = "kurse"
ANZAHL = 5  # so viele Kandidaten bekommt das Modell zur Auswahl
KEIN_KURS = "Dazu habe ich keinen passenden Kurs gefunden."
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember"]

KOPF = "Du bekommst eine Frage zum Weiterbildungskatalog der Nordwind GmbH."
FELDER = """suchtext: worum es inhaltlich geht, ohne Ort, Preis und Zeitraum.
ort: Hamburg, Leipzig oder online, nur wenn die Frage einen Ort nennt, sonst null.
preis_bis: der höchste erlaubte Preis in Euro, nur wenn die Frage eine Grenze nennt, \
sonst null.
beginn_ab, beginn_bis: Zeitraum für den ersten Kurstag als JJJJ-MM-TT, nur wenn die Frage \
einen nennt, sonst null."""

AUSWAHL = """Du prüfst Kurse aus dem Weiterbildungskatalog der Nordwind GmbH, \
bevor jemand sie empfiehlt.
relevant: die Nummern der Kurse, die zur Frage passen. Passt keiner, bleibt die Liste \
leer."""


class Wunsch(BaseModel):
    """Das Formular: Was die Frage sucht, und die Bedingungen, die sie nennt."""
    suchtext: str
    ort: Literal["Hamburg", "Leipzig", "online"] | None  # die drei Orte der Tabelle
    preis_bis: int | None
    beginn_ab: str | None  # als Text: das Modell schreibt auch mal "0000-00-00"
    beginn_bis: str | None


def zeitraum():
    """Erster und letzter Monat des Katalogs, aus der Tabelle gelesen."""
    con = verbinde()
    try:
        abfrage = "SELECT MIN(beginn), MAX(beginn) FROM kurse"
        erster, letzter = con.execute(abfrage).fetchone()
    finally:
        con.close()
    von, bis = date.fromisoformat(erster), date.fromisoformat(letzter)
    letzter_tag = calendar.monthrange(bis.year, bis.month)[1]
    return date(von.year, von.month, 1), date(bis.year, bis.month, letzter_tag)


def formular_prompt():
    von, bis = zeitraum()
    jahr = "" if von.year == bis.year else f" {von.year}"
    katalog = (f"Der Katalog gilt für {MONATE[von.month - 1]}{jahr} "
               f"bis {MONATE[bis.month - 1]} {bis.year}.")
    return f"{KOPF} {katalog}\n{FELDER}"


def datum(text, zeitraum):
    """Ein gültiges Datum in den Jahren des Katalogs, sonst None."""
    try:
        d = date.fromisoformat(text or "")
    except ValueError:
        return None
    return d if zeitraum[0].year <= d.year <= zeitraum[1].year else None


def bedingungen(wunsch, zeitraum):
    """Bereinigt das Formular: Was keine Bedingung sein kann, gilt als keine."""
    ab, bis = datum(wunsch.beginn_ab, zeitraum), datum(wunsch.beginn_bis, zeitraum)
    if ab and bis and ab <= zeitraum[0] and bis >= zeitraum[1]:
        ab = bis = None  # der ganze Katalog: keine Bedingung
    preis = wunsch.preis_bis if wunsch.preis_bis and wunsch.preis_bis > 0 else None
    return {"ort": wunsch.ort, "preis_bis": preis, "beginn_ab": ab, "beginn_bis": bis}


def filter_aus(b):
    """Aus den Bedingungen ein Filter für Qdrant; ohne Bedingung None."""
    teile = []
    if b["ort"]:
        teile.append(FieldCondition(key="ort", match=MatchValue(value=b["ort"])))
    if b["preis_bis"]:
        teile.append(FieldCondition(key="preis", range=Range(lte=b["preis_bis"])))
    if b["beginn_ab"] or b["beginn_bis"]:
        ab = f"{b['beginn_ab']}T00:00:00Z" if b["beginn_ab"] else None  # RFC 3339
        bis = f"{b['beginn_bis']}T23:59:59Z" if b["beginn_bis"] else None
        teile.append(FieldCondition(key="beginn", range=DatetimeRange(gte=ab, lte=bis)))
    return Filter(must=teile) if teile else None


def lies_kurse(nummern=None):
    """Kurse als Dictionaries, in der Reihenfolge von nummern. Festes SQL im Code."""
    con = verbinde()
    con.row_factory = sqlite3.Row  # Zeilen mit Spaltennamen
    try:
        alle = {z["nr"]: dict(z) for z in con.execute("SELECT * FROM kurse ORDER BY nr")}
    finally:
        con.close()
    if nummern is None:
        return list(alle.values())
    return [alle[n] for n in nummern if n in alle]


def satz(kurs):
    """Ein Kurs als Satz zum Einbetten und für die Auswahl."""
    wo = "online" if kurs["ort"] == "online" else f"in {kurs['ort']}"
    return (f"{kurs['titel']} ({kurs['thema']}), {wo}, ab {kurs['beginn']}, "
            f"{kurs['tage']} Tage, {kurs['preis']} Euro: {kurs['beschreibung']}")


def lege_an(client, modell):
    """Baut die Sammlung neu: erst die Indizes für die Filterfelder, dann die Punkte."""
    kurse = lies_kurse()
    vektoren = modell.encode([satz(k) for k in kurse], normalize_embeddings=True)
    if client.collection_exists(SAMMLUNG):
        client.delete_collection(SAMMLUNG)
    client.create_collection(SAMMLUNG, vectors_config=VectorParams(
        size=len(vektoren[0]), distance=Distance.COSINE))
    for feld, art in (("ort", PayloadSchemaType.KEYWORD),
                      ("preis", PayloadSchemaType.INTEGER),
                      ("beginn", PayloadSchemaType.DATETIME)):
        client.create_payload_index(SAMMLUNG, feld, field_schema=art)
    punkte = [PointStruct(id=k["nr"], vector=v.tolist(), payload={
        "nr": k["nr"], "ort": k["ort"], "preis": k["preis"],
        "beginn": f"{k['beginn']}T00:00:00Z"}) for k, v in zip(kurse, vektoren)]
    client.upsert(SAMMLUNG, points=punkte)
    return len(punkte)


def antwort(kurse):
    """Die Antwort schreibt der Code aus den Zeilen der Tabelle: Nichts ist erfunden."""
    if not kurse:
        return KEIN_KURS
    teile = []
    for k in kurse:
        tage = "1 Tag" if k["tage"] == 1 else f"{k['tage']} Tage"
        beginn = date.fromisoformat(k["beginn"]).strftime("%d.%m.%Y")
        teile.append(f"{k['titel']}, {k['ort']}, ab {beginn}, {tage}, {k['preis']} Euro.")
    return "Passende Kurse: " + " ".join(teile)


def quelle(kurs):
    return f"Kurskatalog Nr. {kurs['nr']}: {kurs['titel']}"


def text_der_bedingungen(b):
    """Für die Spur: Daten als Text, damit sie in JSON passen."""
    return {k: str(v) if isinstance(v, date) else v for k, v in b.items()}


def suche_kurse(assistent, frage, spur, mit_filter=True):
    """Formular, Filter, Suche, Auswahl. Gibt die Antwort und die gewählten Kurse zurück."""
    with spur.span("wunsch") as s:
        wunsch = frage_modell(assistent.client, formular_prompt(), f"Frage: {frage}",
                              Wunsch)
        s["roh"] = wunsch.model_dump() if wunsch else None
        s["ungueltig"] = wunsch is None
        b = bedingungen(wunsch, zeitraum()) if wunsch else None
        s["bereinigt"] = text_der_bedingungen(b) if b else None
    with spur.span("kurssuche") as s:
        suchtext = wunsch.suchtext.strip() if wunsch else ""
        suchtext = suchtext or frage  # ohne Formular oder ohne Suchtext: die Frage selbst
        flt = filter_aus(b) if b and mit_filter else None
        s["suchtext"] = suchtext
        s["filter"] = text_der_bedingungen(b) if flt else None
        vektor = assistent.suche.modell.encode(suchtext, normalize_embeddings=True).tolist()
        treffer = assistent.suche.client.query_points(
            SAMMLUNG, query=vektor, query_filter=flt, limit=ANZAHL).points
        nummern = [p.id for p in treffer]
        s["kandidaten"] = nummern
    kandidaten = lies_kurse(nummern)
    if not kandidaten:
        return KEIN_KURS, []
    liste = "\n\n".join(f"[{n}] {satz(k)}" for n, k in enumerate(kandidaten, 1))
    with spur.span("auswahl") as s:
        nachricht = f"Kurse:\n\n{liste}\n\nFrage: {frage}"
        bewertung = frage_modell(assistent.client, AUSWAHL, nachricht, Bewertung)
        s["ungueltig"] = bewertung is None
        nummern = dict.fromkeys(bewertung.relevant if bewertung else [])  # jede nur einmal
        gewaehlt = [kandidaten[n - 1] for n in nummern if 1 <= n <= len(kandidaten)]
        s["gewaehlt"] = [k["nr"] for k in gewaehlt]
    return antwort(gewaehlt), gewaehlt


def main():
    parser = argparse.ArgumentParser(description="Self-Query für den Kurskatalog")
    parser.add_argument("frage", nargs="?")
    parser.add_argument("--anlegen", action="store_true", help="Sammlung kurse neu anlegen")
    parser.add_argument("--ohne-filter", action="store_true",
                        help="nur der Suchtext, kein Filter")
    args = parser.parse_args()
    from assistent import Assistent  # lädt die Modelle, darum erst hier
    from spur import Spur

    assistent = Assistent()
    if args.anlegen:
        n = lege_an(assistent.suche.client, assistent.suche.modell)
        print(f"Sammlung {SAMMLUNG}: {n} Kurse")
        return
    spur = Spur()
    text, _ = suche_kurse(assistent, args.frage, spur, mit_filter=not args.ohne_filter)
    for span in spur.spans:
        print(f"{span['name']}: {span['daten']}")
    print(f"\n{text}")


if __name__ == "__main__":
    main()
