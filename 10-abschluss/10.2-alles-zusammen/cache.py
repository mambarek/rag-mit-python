"""Neu in 6.5: zwei Caches für den Assistenten.

PromptCache:  gleicher Prompt, gleiche Antwort. Spart das Sprachmodell,
              die Suche läuft weiter.
AntwortCache: ähnliche Frage, gespeicherte Antwort, mit Prüfschritt.
              Spart auch die Suche.

Neu in 6.6: darf_in_cache, die Regel, welche Antwort für alle gespeichert wird.
"""
import hashlib
import json
import os
import re
import time
import uuid
from dataclasses import dataclass

from pydantic import BaseModel, ValidationError
from qdrant_client.models import (Distance, FieldCondition, Filter, FilterSelector,
                                  MatchAny, MatchValue, PayloadSchemaType, PointIdsList,
                                  PointStruct, Range, VectorParams)

from assistent import K, NICHT_DA, REGELN, eben
from indexieren import einbettungstext
from rerank import MODELL as RERANKER

SAMMLUNG = "antwort_cache"  # eigene Sammlung in Qdrant, neben handbuch
GRAUZONE = 0.80  # ab dieser Ähnlichkeit prüft das Sprachmodell, ob die Antwort passt
FRIST = 24 * 3600  # Ablaufzeit eines Eintrags in Sekunden: 24 Stunden
PRUEFREGEL = """Ein Cache hat zu einer früheren Frage eine Antwort gespeichert.
Jetzt kommt eine neue Frage.
passt: true nur, wenn die gespeicherte Antwort alles beantwortet,
was die neue Frage fragt, weil beide Fragen dasselbe meinen.
Fragt die neue Frage nach mehr oder nach einem anderen Detail
(Zahl, Ort, Person, Richtung), heißt das false."""

# Neu in 6.6: Abschnitte, bei denen schon die Frage meist etwas über die Person verrät:
# Gesundheit, Familie, Konflikt mit dem Arbeitgeber, Ende des Arbeitsverhältnisses, Gehalt.
HEIKEL = frozenset({"Krankmeldung", "Kind krank", "Elternzeit", "Sonderurlaub", "Probezeit",
                    "Abmahnungen", "Kündigungsfristen", "Gehaltsbänder"})
REGEL = ("ohne Personendaten", sorted(HEIKEL))  # Teil des Stands, siehe stand_von


def normal(frage):
    """Klein, einfache Leerzeichen, ohne Satzzeichen am Ende."""
    return " ".join(frage.casefold().split()).rstrip("?.! ")


def fingerabdruck(*teile):
    """SHA-256 über alle Teile, wie die IDs aus dem Inhalt in 6.2."""
    text = json.dumps(teile, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stand_von(assistent):
    """Der Stand: alles, wovon eine Antwort abhängt. Ändert sich etwas davon,
    gilt kein Eintrag mehr. Die IDs der Stücke, die die Rolle sieht,
    decken Handbuch, Rechte und Quarantäne ab. Neu in 6.6: auch die Regel,
    was in den Cache darf; Einträge nach einer alten Regel gelten nicht mehr."""
    modell = os.environ["LLM_MODEL"]
    extra = os.environ.get("LLM_EXTRA_BODY", "")
    ids = sorted(assistent.suche.ids)
    return fingerabdruck(modell, REGELN, extra, K, RERANKER, ids, REGEL)[:16]


def zitiert(antwort, belege, stuecke):
    """Neu in 6.6: die Stücke, auf die sich die Antwort stützt: per Nummer wie [2]
    oder weil ein Beleg wörtlich darin steht."""
    nummern = {int(n) for gruppe in re.findall(r"\[([\d,\s]+)\]", antwort)
               for n in re.findall(r"\d+", gruppe)}
    return [s for n, s in enumerate(stuecke, 1)
            if n in nummern or any(eben(b) and eben(b) in eben(einbettungstext(s))
                                   for b in belege)]


def darf_in_cache(funde, antwort, belege, stuecke):
    """Neu in 6.6: Darf diese Antwort für alle mit derselben Rolle gespeichert werden?
    Gibt (ja oder nein, Grund) zurück. Im Zweifel nein."""
    if funde is None:
        return False, "nicht geprüft"  # der Erkenner ist ausgefallen
    if funde:
        return False, "Personendaten"
    if antwort == NICHT_DA or not antwort.strip():
        return False, "Absage"
    quellen = zitiert(antwort, belege, stuecke)
    if not quellen:
        return False, "ohne Zitat"  # dann wissen wir nicht, ob ein Abschnitt heikel ist
    heikel = sorted({titel for s in quellen for titel in s.abschnitte} & HEIKEL)
    if heikel:
        return False, "heikel: " + ", ".join(heikel)
    return True, "ok"


def alte_eintraege(zahl):
    return "1 alter Eintrag" if zahl == 1 else f"{zahl} alte Einträge"


class PromptCache:
    """Der einfachste Cache: Schlüssel ist der Fingerabdruck aller Parameter des Aufrufs."""

    def __init__(self):
        self.texte = {}  # Schlüssel -> Text, den das Modell geschrieben hat

    def schluessel(self, parameter):
        return fingerabdruck(parameter)

    def hole(self, parameter):
        return self.texte.get(self.schluessel(parameter))

    def merke(self, parameter, text):
        self.texte[self.schluessel(parameter)] = text


class Urteil(BaseModel):
    passt: bool


@dataclass
class Nachschlag:
    """Was der Blick in den Cache ergab.
    art: gleich, geprueft, abgelehnt oder kein Kandidat."""
    art: str
    aehnlichkeit: float | None = None
    eintrag: dict | None = None

    @property
    def treffer(self):
        return self.art in ("gleich", "geprueft")


class AntwortCache:
    """Gespeicherte Antworten in Qdrant, je Stand. Nur der beste Kandidat zählt."""

    def __init__(self, assistent, sammlung=SAMMLUNG):
        self.qdrant = assistent.suche.client
        self.modell = assistent.suche.modell
        self.llm = assistent.client
        self.sammlung = sammlung
        self.stand = stand_von(assistent)
        if not self.qdrant.collection_exists(sammlung):
            self.anlegen()

    def anlegen(self):
        groesse = len(self.vektor("Probe"))
        vektoren = VectorParams(size=groesse, distance=Distance.COSINE)
        self.qdrant.create_collection(self.sammlung, vectors_config=vektoren)
        self.qdrant.create_payload_index(self.sammlung, "stand", PayloadSchemaType.KEYWORD)
        self.qdrant.create_payload_index(self.sammlung, "zeit", PayloadSchemaType.FLOAT)

    def vektor(self, text):
        return self.modell.encode(text, normalize_embeddings=True).tolist()

    def punkt_id(self, frage):
        """Gleicher Stand und gleiche Frage: gleiche ID. Speichern überschreibt dann."""
        return str(uuid.uuid5(uuid.NAMESPACE_URL, self.stand + normal(frage)))

    def passt(self, alte_frage, antwort, neue_frage):
        """Der Prüfschritt: Beantwortet die gespeicherte Antwort die neue Frage ganz?"""
        schema = {"name": "urteil", "schema": Urteil.model_json_schema()}
        nachricht = (f"Gespeicherte Frage: {alte_frage}\n"
                     f"Gespeicherte Antwort: {antwort}\n"
                     f"Neue Frage: {neue_frage}")
        text = self.llm.chat.completions.create(
            model=os.environ["LLM_MODEL"],
            messages=[{"role": "system", "content": PRUEFREGEL},
                      {"role": "user", "content": nachricht}],
            temperature=0,
            response_format={"type": "json_schema", "json_schema": schema},
            extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
        ).choices[0].message.content
        try:
            return Urteil.model_validate_json(text).passt
        except ValidationError:
            return False  # im Zweifel: kein Treffer, der Assistent fragt neu

    def suche(self, frage, jetzt=None):
        jetzt = time.time() if jetzt is None else jetzt
        gueltig = Filter(must=[
            FieldCondition(key="stand", match=MatchValue(value=self.stand)),
            FieldCondition(key="zeit", range=Range(gte=jetzt - FRIST))])
        punkte = self.qdrant.query_points(self.sammlung, query=self.vektor(frage),
                                          query_filter=gueltig, limit=1).points
        if not punkte:
            return Nachschlag("kein Kandidat")
        bester, eintrag = punkte[0], punkte[0].payload
        if normal(eintrag["frage"]) == normal(frage):
            return Nachschlag("gleich", 1.0, eintrag)
        if bester.score < GRAUZONE:
            return Nachschlag("kein Kandidat", bester.score)
        if self.passt(eintrag["frage"], eintrag["antwort"], frage):
            return Nachschlag("geprueft", bester.score, eintrag)
        return Nachschlag("abgelehnt", bester.score, eintrag)

    def speichere(self, frage, antwort, belege, quellen, jetzt=None):
        if antwort == NICHT_DA or not antwort.strip():
            return False  # keine Absage speichern: das Handbuch kann wachsen
        eintrag = {"frage": frage, "antwort": antwort, "belege": belege, "quellen": quellen,
                   "stand": self.stand, "zeit": time.time() if jetzt is None else jetzt}
        self.qdrant.upsert(self.sammlung, [PointStruct(id=self.punkt_id(frage),
                                                       vector=self.vektor(frage),
                                                       payload=eintrag)])
        return True

    def vergiss(self, frage):
        """Löscht den Eintrag zur Frage. True, wenn es einen gab."""
        punkt = self.punkt_id(frage)
        da = bool(self.qdrant.retrieve(self.sammlung, [punkt]))
        self.qdrant.delete(self.sammlung, PointIdsList(points=[punkt]))
        return da

    def leeren(self):
        self.qdrant.delete_collection(self.sammlung)
        self.anlegen()

    def aufraeumen(self, gueltig, jetzt=None):
        """Löscht Einträge mit fremdem Stand und abgelaufene. Gibt die Zahl zurück."""
        jetzt = time.time() if jetzt is None else jetzt
        bekannt = FieldCondition(key="stand", match=MatchAny(any=list(gueltig)))
        weg = Filter(should=[Filter(must_not=[bekannt]),
                             FieldCondition(key="zeit", range=Range(lt=jetzt - FRIST))])
        zahl = self.qdrant.count(self.sammlung, count_filter=weg, exact=True).count
        if zahl:
            self.qdrant.delete(self.sammlung, FilterSelector(filter=weg))
        return zahl
