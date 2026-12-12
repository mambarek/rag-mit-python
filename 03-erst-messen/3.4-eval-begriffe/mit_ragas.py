# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "openai==3.68.0",
#     "python-dotenv==1.2.4",
#     "ragas==0.4.4",
#     "sentence-transformers==6.3.0",
# ]
# ///
"""Lektion 3.4, Teil 2 und 3: ragas misst die gespeicherten Antworten aus Lektion 3.3.

Aufruf in diesem Ordner:
  uv run mit_ragas.py messen [Nr ...] [--mit-nummern]  ohne Nr. alle 74 (etwa 21 Minuten)
  uv run mit_ragas.py aussagen Nr [--mit-nummern]      so rechnet Faithfulness
"""
import asyncio
import json
import math
import os
import sys
import textwrap
import time
from pathlib import Path

# Vor dem Import setzen, sonst schickt ragas Nutzungsdaten. Es zählt nur „true“.
os.environ["RAGAS_DO_NOT_TRACK"] = "true"

from dotenv import load_dotenv
from openai import AsyncOpenAI
from ragas.embeddings import HuggingFaceEmbeddings
from ragas.llms import llm_factory
from ragas.metrics.collections import (
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall,
    Faithfulness,
)
from ragas.metrics.collections.faithfulness.util import (
    NLIStatementInput,
    NLIStatementOutput,
    NLIStatementPrompt,
    StatementGeneratorInput,
    StatementGeneratorOutput,
    StatementGeneratorPrompt,
)

from faelle import auswahl, lade, ohne_zitate, stuecke

HIER = Path(__file__).parent
AUSGABE = HIER / "ragas.jsonl"
KURZ = {"faithfulness": "Faithfulness", "answer_relevancy": "Relevancy",
        "context_precision": "Precision", "context_recall": "Recall"}


def richter():
    """Dasselbe Modell wie unser Richter in 3.3, OpenAI-kompatibel angesprochen."""
    client = AsyncOpenAI(base_url=os.environ["LLM_BASE_URL"],
                         api_key=os.environ.get("LLM_API_KEY", "lokal"))
    extra = json.loads(os.environ.get("LLM_EXTRA_BODY", "{}"))
    return llm_factory(os.environ["LLM_MODEL"], client=client,
                       temperature=0, extra_body=extra)


def metriken(llm, embeddings):
    return {
        "faithfulness": Faithfulness(llm=llm),
        "answer_relevancy": AnswerRelevancy(llm=llm, embeddings=embeddings),
        "context_precision": ContextPrecision(llm=llm),
        "context_recall": ContextRecall(llm=llm),
    }


async def bewerte(metriken, fall, mit_nummern=False):
    frage, muster = fall["frage"], fall["musterantwort"]
    antwort = fall["antwort"] if mit_nummern else ohne_zitate(fall["antwort"])
    kontext = stuecke(fall["kontext"])
    eingaben = {
        "faithfulness": dict(user_input=frage, response=antwort,
                             retrieved_contexts=kontext),
        "answer_relevancy": dict(user_input=frage, response=antwort),
        "context_precision": dict(user_input=frage, reference=muster,
                                  retrieved_contexts=kontext),
        "context_recall": dict(user_input=frage, retrieved_contexts=kontext,
                               reference=muster),
    }
    werte = {}
    for name, metrik in metriken.items():
        try:
            wert = (await metrik.ascore(**eingaben[name])).value
        except Exception as fehler:  # das kleine Modell liefert ab und zu kaputtes JSON
            print(f"   {name}: {type(fehler).__name__}")
            wert = None
        werte[name] = None if wert is None or math.isnan(wert) else round(wert, 2)
    return werte


def zeile(fall, werte, sekunden):
    teile = [f"{KURZ[n]} {'   -' if w is None else f'{w:.2f}'}" for n, w in werte.items()]
    return f"{fall['nr']:>2} {fall['art']:<12}  " + "  ".join(teile) + f"  {sekunden:.0f} s"


async def messen(metriken, faelle, pfad, mit_nummern=False):
    with open(pfad, "w", encoding="utf-8") as aus:
        for fall in faelle:
            start = time.perf_counter()
            werte = await bewerte(metriken, fall, mit_nummern)
            sekunden = round(time.perf_counter() - start, 1)
            print(zeile(fall, werte, sekunden), flush=True)
            satz = {"nr": fall["nr"], "art": fall["art"], **werte, "sekunden": sekunden}
            aus.write(json.dumps(satz, ensure_ascii=False) + "\n")


def drucke(text, einzug="", folge=None):
    folge = einzug if folge is None else folge
    print(textwrap.fill(text, width=80, initial_indent=einzug, subsequent_indent=folge))


async def aussagen(llm, fall, mit_nummern=False):
    """Die zwei Schritte von Faithfulness einzeln: zerlegen, dann jede Aussage prüfen."""
    antwort = fall["antwort"] if mit_nummern else ohne_zitate(fall["antwort"])
    schritt1 = StatementGeneratorPrompt().to_string(
        StatementGeneratorInput(question=fall["frage"], answer=antwort))
    zerlegt = await llm.agenerate(schritt1, StatementGeneratorOutput)

    schritt2 = NLIStatementPrompt().to_string(NLIStatementInput(
        context="\n".join(stuecke(fall["kontext"])), statements=zerlegt.statements))
    urteile = (await llm.agenerate(schritt2, NLIStatementOutput)).statements

    drucke(f"Frage: {fall['frage']}")
    drucke(f"Antwort: {antwort}")
    print()
    for urteil in urteile:
        drucke(f"{'ja' if urteil.verdict else 'nein':<6}{urteil.statement}", folge=" " * 6)
        drucke(urteil.reason, einzug=" " * 6)
    gedeckt = sum(1 for urteil in urteile if urteil.verdict)
    anteil = gedeckt / len(urteile) if urteile else math.nan
    print(f"\nFaithfulness: {gedeckt} von {len(urteile)} Aussagen gedeckt = {anteil:.2f}")
    return anteil


def main():
    load_dotenv()
    befehl, *rest = sys.argv[1:] or ["hilfe"]
    mit_nummern = "--mit-nummern" in rest
    nummern = [n for n in rest if n != "--mit-nummern"]
    if befehl == "messen":
        faelle = auswahl(lade(), nummern)
        embeddings = HuggingFaceEmbeddings(model="BAAI/bge-m3")
        werkzeug = metriken(richter(), embeddings)
        asyncio.run(messen(werkzeug, faelle, AUSGABE, mit_nummern))
        print(f"gespeichert in {AUSGABE.name}")
    elif befehl == "aussagen" and nummern:
        fall = auswahl(lade(), nummern[:1])[0]
        asyncio.run(aussagen(richter(), fall, mit_nummern))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
