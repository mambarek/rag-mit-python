"""Der Assistent aus 6.3. Neu in 6.5: zwei Caches (cache.py), antworte und der Schalter
--cache. Neu in 6.6: merke, nach der Antwort: Personendaten erkennen, dann entscheidet
eine Regel, ob die Antwort in den Cache darf."""
import argparse
import json
import os
import re
import textwrap

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ValidationError

from hybrid import gewichtet
from indexieren import einbettungstext
from personendaten import erkenne
from rerank import neu_ordnen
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

    def finde(self, frage, spur=None):
        """Hybrid-Suche und Reranker wie in 4.5: die besten K Stücke."""
        spur = spur or Spur()  # ohne Trace: einer, den niemand speichert
        with spur.span("suche"):
            with spur.span("dicht"):
                dicht = self.suche.dicht(frage)
            with spur.span("woerter"):
                woerter = self.suche.woerter(frage)
            liste = gewichtet(dicht, woerter)
        with spur.span("reranker") as daten:
            besten = neu_ordnen(self.reranker, frage, liste, self.suche.stuecke)[:K]
            daten["gefunden"] = [self.suche.stuecke[i].herkunft for i in besten]
        return [self.suche.stuecke[i] for i in besten]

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
        parameter = self.parameter(frage, quellen)
        text = None
        if self.prompt_cache is not None:
            text = self.prompt_cache.hole(parameter)
        if text is None:
            antwort = self.client.chat.completions.create(**parameter)
            text = antwort.choices[0].message.content
            if self.prompt_cache is not None:
                self.prompt_cache.merke(parameter, text)
        try:
            return Antwort.model_validate_json(text)
        except ValidationError:
            return Antwort(belege=[], im_handbuch=False, antwort="")  # im Zweifel: nicht da

    def entscheide(self, frage, quellen, spur=None):
        """Der Code entscheidet, was der Nutzer sieht, nicht das Modell."""
        spur = spur or Spur()
        with spur.span("modell") as daten:
            a = self.frage_modell(frage, quellen)
            daten.update(im_handbuch=a.im_handbuch, belege=a.belege, antwort=a.antwort)
        with spur.span("pruefung") as daten:
            daten["belegt"] = belegt(a.belege, quellen)
        if a.im_handbuch and daten["belegt"]:
            return a.antwort, a
        return NICHT_DA, a

    def aus_cache(self, frage, spur):
        """Neu in 6.5: der Blick in den Antwort-Cache, als eigener Span im Trace."""
        if self.cache is None:
            return None
        with spur.span("cache") as daten:
            n = self.cache.suche(frage)
            daten.update(art=n.art, aehnlichkeit=n.aehnlichkeit,
                         kandidat=n.eintrag["frage"] if n.eintrag else None)
        if n.art == "gleich":  # Neu in 6.6: wortgleich mit einer geprüften Frage,
            spur.funde = []     # und im Cache liegen nur Fragen ohne Personendaten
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

    def merke(self, frage, text, belege, stuecke, spur):
        """Neu in 6.6: läuft nach der Antwort. Erkennt die Personendaten der Frage und
        speichert die Antwort nur, wenn die Regel es erlaubt. Gibt den Grund zurück."""
        if spur.funde is None:
            with spur.span("erkennen") as daten:
                try:
                    spur.funde = erkenne(frage, self.client)
                    daten["arten"] = sorted({f.art for f in spur.funde})  # nie die Texte
                except Exception as fehler:  # Modell weg oder Unsinn: nicht geprüft
                    daten["fehler"] = type(fehler).__name__
        if self.cache is None:
            return "ohne Cache"
        if stuecke is None:
            return "Treffer"  # die Antwort liegt schon im Cache
        from cache import darf_in_cache

        with spur.span("merken") as daten:
            erlaubt, grund = darf_in_cache(spur.funde, text, belege, stuecke)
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
        from cache import AntwortCache

        assistent.cache = AntwortCache(assistent)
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
