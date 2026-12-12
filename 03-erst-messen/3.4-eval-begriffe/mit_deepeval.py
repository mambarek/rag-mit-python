# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "deepeval==4.3.7",
#     "python-dotenv==1.2.4",
# ]
# ///
"""Lektion 3.4, Teil 4: deepeval prüft die gespeicherten Antworten aus 3.3 wie Tests.

Aufruf in diesem Ordner:
  uv run mit_deepeval.py test             vier Fälle als pytest-Tests (etwa 1 Minute)
  uv run mit_deepeval.py messen [Nr ...]  fünf Metriken, ohne Nummern alle 74 (etwa 55 min)
"""
import json
import os
import sys
import time
from pathlib import Path

# Vor dem Import setzen, sonst schickt deepeval Nutzungsdaten.
os.environ["DEEPEVAL_TELEMETRY_OPT_OUT"] = "1"

import pytest
from deepeval import assert_test
from deepeval.metrics import (
    AnswerRelevancyMetric,
    ContextualPrecisionMetric,
    ContextualRecallMetric,
    ContextualRelevancyMetric,
    FaithfulnessMetric,
)
from deepeval.models import LocalModel
from deepeval.test_case import LLMTestCase
from dotenv import load_dotenv

from faelle import auswahl, lade, ohne_zitate, stuecke

HIER = Path(__file__).parent
AUSGABE = HIER / "deepeval.jsonl"
TESTFAELLE = [1, 30, 39, 64]
SCHWELLE = 0.7
KURZ = {"faithfulness": "Faithf.", "answer_relevancy": "Relev.",
        "context_precision": "Prec.", "context_recall": "Recall",
        "context_relevancy": "C-Relev."}


def richter():
    """Dasselbe Modell wie unser Richter in 3.3, OpenAI-kompatibel und im JSON-Modus."""
    extra = json.loads(os.environ.get("LLM_EXTRA_BODY", "{}"))
    return LocalModel(
        model=os.environ["LLM_MODEL"],
        base_url=os.environ["LLM_BASE_URL"],
        api_key=os.environ.get("LLM_API_KEY", "lokal"),
        temperature=0,
        generation_kwargs={"extra_body": extra,
                           "response_format": {"type": "json_object"}},
    )


def als_testfall(fall):
    """Dieselben vier Karten wie bei ragas, nur mit anderen Namen."""
    return LLMTestCase(
        input=fall["frage"],
        actual_output=ohne_zitate(fall["antwort"]),
        expected_output=fall["musterantwort"],
        retrieval_context=stuecke(fall["kontext"]),
    )


def metriken(modell):
    art = dict(model=modell, include_reason=True, async_mode=False)
    return {
        "faithfulness": FaithfulnessMetric(**art),
        "answer_relevancy": AnswerRelevancyMetric(**art),
        "context_precision": ContextualPrecisionMetric(**art),
        "context_recall": ContextualRecallMetric(**art),
        "context_relevancy": ContextualRelevancyMetric(**art),
    }


def bewerte(metriken, fall):
    werte, gruende = {}, {}
    for name, metrik in metriken.items():
        try:
            metrik.measure(als_testfall(fall))
            werte[name], gruende[name] = round(metrik.score, 2), metrik.reason
        except Exception as fehler:  # das kleine Modell liefert ab und zu kaputtes JSON
            print(f"   {name}: {type(fehler).__name__}")
            werte[name], gruende[name] = None, None
    return werte, gruende


def zeile(fall, werte, sekunden):
    teile = [f"{KURZ[n]} {'   -' if w is None else f'{w:.2f}'}" for n, w in werte.items()]
    return f"{fall['nr']:>2} {fall['art']:<12} " + " ".join(teile) + f" {sekunden:.0f} s"


def messen(metriken, faelle, pfad):
    with open(pfad, "w", encoding="utf-8") as aus:
        for fall in faelle:
            start = time.perf_counter()
            werte, gruende = bewerte(metriken, fall)
            sekunden = round(time.perf_counter() - start, 1)
            print(zeile(fall, werte, sekunden), flush=True)
            satz = {"nr": fall["nr"], "art": fall["art"], **werte,
                    "sekunden": sekunden, "gruende": gruende}
            aus.write(json.dumps(satz, ensure_ascii=False) + "\n")


@pytest.mark.parametrize("nr", TESTFAELLE)
def test_antwort(nr):
    fall = lade()[nr - 1]
    modell = richter()
    assert_test(als_testfall(fall), [
        FaithfulnessMetric(threshold=SCHWELLE, model=modell, async_mode=False),
        AnswerRelevancyMetric(threshold=SCHWELLE, model=modell, async_mode=False),
        ContextualRecallMetric(threshold=SCHWELLE, model=modell, async_mode=False),
    ])


def main():
    load_dotenv()
    befehl, *rest = sys.argv[1:] or ["hilfe"]
    if befehl == "test":
        # je Fall eine Zeile, am Ende die Begründungen; ohne Plugin, Warnungen und Cache
        ruhig = ["-vv", "--no-header", "--tb=no", "-rf", "-p", "no:deepeval",
                 "-p", "no:warnings", "-p", "no:cacheprovider"]
        sys.exit(pytest.main([__file__, *ruhig]))
    elif befehl == "messen":
        faelle = auswahl(lade(), rest)
        messen(metriken(richter()), faelle, AUSGABE)
        print(f"gespeichert in {AUSGABE.name}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
