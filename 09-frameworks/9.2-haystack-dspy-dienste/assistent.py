"""Der Assistent aus 6.3. Neu in 7.4: finde kann mehr als K Stücke liefern.
Neu in 8.5: ohne Suche starten (für CAG) und den Verbrauch des letzten Aufrufs merken."""
import argparse
import json
import os
import re

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ValidationError

from hybrid import gewichtet
from indexieren import einbettungstext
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
    def __init__(self, rolle="alle", mit_suche=True):
        load_dotenv()
        self.client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                             api_key=os.environ.get("LLM_API_KEY", "lokal"))
        self.verbrauch = None  # Neu in 8.5: usage des letzten Aufrufs
        if not mit_suche:  # Neu in 8.5: CAG sucht nicht, braucht also kein Qdrant
            return
        from sentence_transformers import CrossEncoder, SentenceTransformer

        from hybrid import Suche
        from indexieren import verbinde
        from rerank import MODELL

        self.suche = Suche(verbinde(), SentenceTransformer("BAAI/bge-m3"), ROLLEN[rolle])
        self.reranker = CrossEncoder(MODELL)

    # Neu in 7.4: anzahl, für den breiten Blick auf die ersten zehn
    def finde(self, frage, spur=None, anzahl=K):
        """Hybrid-Suche und Reranker wie in 4.5: die besten Stücke, so viele wie anzahl."""
        spur = spur or Spur()  # ohne Trace: einer, den niemand speichert
        with spur.span("suche"):
            with spur.span("dicht"):
                dicht = self.suche.dicht(frage)
            with spur.span("woerter"):
                woerter = self.suche.woerter(frage)
            liste = gewichtet(dicht, woerter)
        with spur.span("reranker") as daten:
            besten = neu_ordnen(self.reranker, frage, liste, self.suche.stuecke)[:anzahl]
            daten["gefunden"] = [self.suche.stuecke[i].herkunft for i in besten]
        return [self.suche.stuecke[i] for i in besten]

    def frage_modell(self, frage, quellen):
        schema = {"name": "antwort", "schema": Antwort.model_json_schema()}
        nachricht = f"Quellen:\n\n{quellen}\n\nFrage: {frage}"
        antwort = self.client.chat.completions.create(
            model=os.environ["LLM_MODEL"],
            messages=[{"role": "system", "content": REGELN},
                      {"role": "user", "content": nachricht}],
            temperature=0,
            response_format={"type": "json_schema", "json_schema": schema},
            extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
        )
        self.verbrauch = antwort.usage  # Neu in 8.5: Tokens im Prompt, davon aus dem Cache
        text = antwort.choices[0].message.content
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


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="*")
    parser.add_argument("--rolle", choices=ROLLEN, default="alle")
    args = parser.parse_args()
    frage = " ".join(args.frage) or "Wie viele Urlaubstage habe ich im Jahr?"
    assistent = Assistent(args.rolle)
    stuecke = assistent.finde(frage)
    text, a = assistent.entscheide(frage, nummeriert(stuecke))
    print(f"Antwort: {text}")
    if text != NICHT_DA:
        for b in a.belege:
            print(f"Beleg:   „{b}“")
    for n, s in enumerate(stuecke, 1):
        print(f"[{n}] {s.herkunft}")


if __name__ == "__main__":
    main()
