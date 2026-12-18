"""Der Assistent aus 6.3. Neu in 6.5: zwei Caches (cache.py), antworte und der Schalter
--cache. Neu in 6.6: merke, nach der Antwort: Personendaten erkennen, dann entscheidet
eine Regel, ob die Antwort in den Cache darf. Neu in 6.7: ordne mit allen Rängen; der
Trace speichert die Kandidaten und die Tokens. Neu in 10.2: ordne und finde mit anzahl
(CRAG, 7.4); merke erkennt immer, auch die Nachricht; entscheide: leer heißt nicht da."""
import argparse
import json
import os
import re
import textwrap
from dataclasses import dataclass

import numpy as np

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ValidationError

from hybrid import gewichtet, rangliste, skaliere
from indexieren import einbettungstext, kennung
from personendaten import angaben_aus, erkenne
from rerank import KANDIDATEN, neu_ordnen_mit_werten
from spur import Spur

K = 3
ROLLEN = {"alle": ["alle"], "personal": ["alle", "personal"]}  # Rolle -> erlaubter Zugriff
NICHT_DA = "Das steht nicht im Handbuch."
REGELN = """Du beantwortest Fragen zum Handbuch der Nordwind GmbH.
belege: Kopiere die Sätze aus den Quellen, die die Frage beantworten, wörtlich.
Jeden Satz einzeln. Gibt es keinen, bleibt die Liste leer.
im_handbuch: true nur, wenn die Belege genau die gefragte Sache regeln,
nicht nur eine ähnliche.
antwort: höchstens zwei kurze Sätze aus den Quellen, mit Quellennummer wie [1].
Bei false bleibt sie leer."""


class Antwort(BaseModel):
    belege: list[str]
    im_handbuch: bool
    antwort: str


def eben(text):
    """Ohne Quellennummern wie [1], klein, mit einfachen Leerzeichen, ohne Punkt am Ende."""
    text = re.sub(r"\[\d+\]", "", text)
    return " ".join(text.split()).casefold().rstrip(".")


def belegt(belege, quellen):
    """Steht jeder Beleg wörtlich in den Quellen?"""
    return bool(belege) and all(eben(b) and eben(b) in eben(quellen) for b in belege)


@dataclass
class Ordnung:
    """Neu in 6.7: alles, was die Suche über die Stücke weiß (Indizes in suche.stuecke)."""
    dicht: np.ndarray       # Cosine-Ähnlichkeit je Stück
    woerter: np.ndarray     # BM25-Wert je Stück
    mischwerte: np.ndarray  # die Mischung aus beiden, wie gewichtet in hybrid.py
    mischung: list          # Indizes, beste zuerst
    reranker: dict          # Kandidat -> Wert, in der Reihenfolge des Rerankers
    auswahl: list           # die ersten K nach dem Reranker: Sie kommen in den Prompt
                            # (Neu in 10.2: oder so viele, wie gewünscht)


def schluessel(stueck):
    """Neu in 6.7: Quelle und Abschnitt, so wie das Testset sie schreibt."""
    return f"{stueck.quelle}#{stueck.abschnitte[0]}"


def rang(reihe, i):
    """Der Platz von i in einer Reihe, ab 1."""
    return list(reihe).index(i) + 1


def platz(o, i):
    """Neu in 6.7: Rang und Wert eines Stücks in jeder Spalte. None heißt: kommt dort
    nicht vor (kein gemeinsames Wort, kein Kandidat des Rerankers)."""
    w = o.woerter[i]
    return {
        "dicht": [rang(rangliste(o.dicht), i), round(float(o.dicht[i]), 3)],
        "woerter": [rang(rangliste(o.woerter), i) if w > 0 else None, round(float(w), 3)],
        "mischung": [rang(o.mischung, i), round(float(o.mischwerte[i]), 3)],
        "reranker": [rang(o.reranker, i), round(o.reranker[i], 3)] if i in o.reranker
        else [None, None],
    }


def kandidaten(o, stuecke):
    """Neu in 6.7: die Kandidaten des Rerankers für den Trace, mit allen Rängen."""
    return [{"stueck": schluessel(stuecke[i]), "kennung": kennung(stuecke[i])[:6],
             **platz(o, i)} for i in o.reranker]


def nummeriert(stuecke):
    """Die Quellen für den Prompt, nummeriert wie in 2.4."""
    return "\n\n".join(f"[{n}] {einbettungstext(s)}" for n, s in enumerate(stuecke, 1))


class Assistent:
    def __init__(self, rolle="alle"):
        from sentence_transformers import CrossEncoder, SentenceTransformer

        from hybrid import Suche
        from indexieren import verbinde
        from rerank import MODELL

        load_dotenv()
        self.suche = Suche(verbinde(), SentenceTransformer("BAAI/bge-m3"), ROLLEN[rolle])
        self.reranker = CrossEncoder(MODELL)
        self.client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                             api_key=os.environ.get("LLM_API_KEY", "lokal"))
        self.cache = None  # Neu in 6.5: AntwortCache aus cache.py, wenn gesetzt
        self.prompt_cache = None  # Neu in 6.5: PromptCache aus cache.py, wenn gesetzt

    def ordne(self, frage, spur=None, anzahl=K):
        """Neu in 6.7: Hybrid-Suche und Reranker wie in 4.5, aber mit allen Werten.
        Neu in 10.2: anzahl Stücke in der Auswahl, höchstens die Kandidaten des
        Rerankers."""
        spur = spur or Spur()  # ohne Trace: einer, den niemand speichert
        with spur.span("suche"):
            with spur.span("dicht"):
                dicht = self.suche.dicht(frage)
            with spur.span("woerter"):
                woerter = self.suche.woerter(frage)
            liste = gewichtet(dicht, woerter)
            mischwerte = 0.8 * skaliere(dicht) + 0.2 * skaliere(woerter)  # wie gewichtet
        with spur.span("reranker") as daten:
            neu, werte = neu_ordnen_mit_werten(self.reranker, frage, liste,
                                               self.suche.stuecke)
            reranker = {i: werte[i] for i in neu[:len(werte)]}
            auswahl = neu[:min(anzahl, KANDIDATEN)]
            o = Ordnung(dicht, woerter, mischwerte, liste, reranker, auswahl)
            daten["gefunden"] = [self.suche.stuecke[i].herkunft for i in o.auswahl]
            daten["kandidaten"] = kandidaten(o, self.suche.stuecke)
        return o

    def finde(self, frage, spur=None, anzahl=K):
        """Die besten K Stücke. Neu in 6.7: über ordne, der Trace kennt die Kandidaten.
        Neu in 10.2: oder anzahl Stücke, wie in 7.4 für CRAG."""
        return [self.suche.stuecke[i] for i in self.ordne(frage, spur, anzahl).auswahl]

    def parameter(self, frage, quellen):
        """Neu in 6.5: alle Werte des Aufrufs an einer Stelle (PromptCache, zeit.py)."""
        schema = {"name": "antwort", "schema": Antwort.model_json_schema()}
        nachricht = f"Quellen:\n\n{quellen}\n\nFrage: {frage}"
        return dict(
            model=os.environ["LLM_MODEL"],
            messages=[{"role": "system", "content": REGELN},
                      {"role": "user", "content": nachricht}],
            temperature=0,
            response_format={"type": "json_schema", "json_schema": schema},
            extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
        )

    def frage_modell(self, frage, quellen):
        """Neu in 6.7: gibt dazu die Tokens des Aufrufs zurück, None = unbekannt. Nicht am
        Objekt: In der API teilen sich alle Anfragen einer Rolle einen Assistenten."""
        parameter = self.parameter(frage, quellen)
        text, verbrauch = None, None
        if self.prompt_cache is not None:
            text = self.prompt_cache.hole(parameter)
        if text is None:
            antwort = self.client.chat.completions.create(**parameter)
            text = antwort.choices[0].message.content
            if getattr(antwort, "usage", None):  # Neu in 6.7: was der Aufruf kostet
                verbrauch = {"prompt_tokens": antwort.usage.prompt_tokens,
                             "completion_tokens": antwort.usage.completion_tokens}
            if self.prompt_cache is not None:
                self.prompt_cache.merke(parameter, text)
        try:
            return Antwort.model_validate_json(text), verbrauch
        except ValidationError:  # im Zweifel: nicht da
            return Antwort(belege=[], im_handbuch=False, antwort=""), verbrauch

    def entscheide(self, frage, quellen, spur=None):
        """Der Code entscheidet, was der Nutzer sieht, nicht das Modell."""
        spur = spur or Spur()
        with spur.span("modell") as daten:
            a, verbrauch = self.frage_modell(frage, quellen)
            daten.update(im_handbuch=a.im_handbuch, belege=a.belege, antwort=a.antwort)
            v = verbrauch or {}  # Neu in 6.7: aus dem Prompt-Cache gibt es keine
            daten.update(prompt_tokens=v.get("prompt_tokens"),
                         completion_tokens=v.get("completion_tokens"))
        with spur.span("pruefung") as daten:
            daten["belegt"] = belegt(a.belege, quellen)
        if a.im_handbuch and daten["belegt"] and a.antwort.strip():  # Neu in 10.2: nie leer
            return a.antwort, a
        return NICHT_DA, a

    def aus_cache(self, frage, spur):
        """Neu in 6.5: der Blick in den Antwort-Cache, als eigener Span im Trace.
        Neu in 10.2: Auch bei „gleich“ wird danach erkannt: Die Nachricht kann Personendaten
        enthalten, auch wenn die Frage wortgleich im Cache liegt."""
        if self.cache is None:
            return None
        with spur.span("cache") as daten:
            n = self.cache.suche(frage)
            daten.update(art=n.art, aehnlichkeit=n.aehnlichkeit,
                         kandidat=n.eintrag["frage"] if n.eintrag else None)
        return n.eintrag if n.treffer else None

    def antworte(self, frage, spur=None):
        """Neu in 6.5: erst der Cache, dann Suche und Modell. Neu in 6.6: speichert nicht
        mehr selbst (das macht merke) und gibt auch die Stücke zurück, bei einem Treffer
        None."""
        spur = spur or Spur()
        eintrag = self.aus_cache(frage, spur)
        if eintrag:
            return eintrag["antwort"], eintrag["belege"], eintrag["quellen"], None
        stuecke = self.finde(frage, spur)
        text, a = self.entscheide(frage, nummeriert(stuecke), spur)
        belege = a.belege if text != NICHT_DA else []
        return text, belege, [s.herkunft for s in stuecke], stuecke

    def merke(self, frage, text, belege, stuecke, spur, nachricht=None, sperre=None):
        """Neu in 6.6: läuft nach der Antwort. Erkennt die Personendaten der Frage und
        speichert die Antwort nur, wenn die Regel es erlaubt. Gibt den Grund zurück.
        Neu in 10.2: erkennt auch in der Nachricht, wie sie der Nutzer geschrieben hat; eine
        sperre (etwa „Ausgang auswerten“) verbietet das Speichern, mit Grund im Trace."""
        if spur.angaben is None:
            texte = list(dict.fromkeys([nachricht or frage, frage]))  # jeder Text einmal
            with spur.span("erkennen") as daten:
                try:
                    angaben, arten = [], set()
                    for t in texte:
                        funde = erkenne(t, self.client)
                        angaben += angaben_aus(t, funde)
                        arten |= {f.art for f in funde}
                    spur.angaben = list(dict.fromkeys(angaben))
                    daten["arten"] = sorted(arten)  # nie die Texte
                except Exception as fehler:  # Modell weg oder Unsinn: nicht geprüft
                    daten["fehler"] = type(fehler).__name__
        if self.cache is None:
            return "ohne Cache"
        if sperre:
            with spur.span("merken") as daten:
                daten["grund"] = sperre
            return sperre
        if stuecke is None:
            return "Treffer"  # die Antwort liegt schon im Cache
        from cache import darf_in_cache

        with spur.span("merken") as daten:
            erlaubt, grund = darf_in_cache(spur.angaben, text, belege, stuecke)
            if erlaubt:
                self.cache.speichere(frage, text, belege, [s.herkunft for s in stuecke])
            daten["grund"] = grund
        return grund


def komma(zahl):
    return f"{zahl:.2f}".replace(".", ",")


def cache_zeile(daten):
    """Neu in 6.5: eine Zeile für das Terminal, was der Cache gefunden hat."""
    art, kandidat = daten["art"], daten["kandidat"]
    if art == "gleich":
        return f"Cache:   gleich wie „{kandidat}“"
    if art in ("geprueft", "abgelehnt"):
        wort = "geprüft" if art == "geprueft" else "abgelehnt"
        wert = komma(daten["aehnlichkeit"])
        return f"Cache:   {wort}, Ähnlichkeit {wert} zu „{kandidat}“"
    if daten["aehnlichkeit"] is None:
        return "Cache:   kein Kandidat (kein gültiger Eintrag)"
    return f"Cache:   kein Kandidat (beste Ähnlichkeit {komma(daten['aehnlichkeit'])})"


def umbrochen(text, breite=86):
    """Neu in 6.5: lange Zeilen fürs Terminal umbrechen, eingerückt wie der Text."""
    return textwrap.fill(text, breite, subsequent_indent=" " * 9)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="*")
    parser.add_argument("--rolle", choices=ROLLEN, default="alle")
    parser.add_argument("--cache", action="store_true", help="mit Antwort-Cache")
    args = parser.parse_args()
    frage = " ".join(args.frage) or "Wie viele Urlaubstage habe ich im Jahr?"
    assistent = Assistent(args.rolle)
    if args.cache:
        from ablauf import SAMMLUNG  # Neu in 10.2: die eigene, nie die aus 6.5
        from cache import AntwortCache

        assistent.cache = AntwortCache(assistent, SAMMLUNG)
    spur = Spur()
    text, belege, quellen, stuecke = assistent.antworte(frage, spur)
    for span in spur.spans:
        if span["name"] == "cache":
            print(umbrochen(cache_zeile(span["daten"])))
    print(umbrochen(f"Antwort: {text}"))
    for b in belege:
        print(umbrochen(f"Beleg:   „{b}“"))
    for n, herkunft in enumerate(quellen, 1):
        print(f"[{n}] {herkunft}")
    spur.fertig()
    if args.cache:  # Neu in 6.6: erst nach der Antwort
        grund = assistent.merke(frage, text, belege, stuecke, spur)
        if grund == "ok":
            print("Cache:   gespeichert")
        elif grund != "Treffer":
            print(f"Cache:   nicht gespeichert ({grund})")


if __name__ == "__main__":
    main()
