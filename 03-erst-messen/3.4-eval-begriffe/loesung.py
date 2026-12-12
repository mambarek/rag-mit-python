# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#     "openai==3.68.0",
#     "python-dotenv==1.2.4",
#     "ragas==0.4.4",
#     "sentence-transformers==6.3.0",
# ]
# ///
"""Musterlösung 3.4: Faithfulness mit deutschen Beispielen, Fall für Fall verglichen.

Aufruf in diesem Ordner: uv run loesung.py   (etwa 8 Minuten)
"""
import asyncio
import math

from dotenv import load_dotenv
from ragas.metrics.collections import Faithfulness

from faelle import lade, ohne_zitate, stuecke
from mit_ragas import richter  # setzt beim Import auch die Telemetrie aus
from nebeneinander import RAGAS, drucke_veraendert, lies


async def auf_deutsch(metrik, llm):
    """Übersetzt die Beispiele beider Prompts; die Anweisung selbst bleibt englisch."""
    metrik.statement_generator_prompt = await metrik.statement_generator_prompt.adapt(
        target_language="german", llm=llm)
    metrik.nli_statement_prompt = await metrik.nli_statement_prompt.adapt(
        target_language="german", llm=llm)


async def faithfulness(metrik, faelle):
    werte = {}
    for fall in faelle:
        try:
            ergebnis = await metrik.ascore(user_input=fall["frage"],
                                           response=ohne_zitate(fall["antwort"]),
                                           retrieved_contexts=stuecke(fall["kontext"]))
            wert = None if math.isnan(ergebnis.value) else round(ergebnis.value, 2)
        except Exception as fehler:  # das kleine Modell liefert ab und zu kaputtes JSON
            print(f"   Fall {fall['nr']}: {type(fehler).__name__}")
            wert = None
        werte[fall["nr"]] = {"faithfulness": wert}
        print(f"{fall['nr']:>2} {fall['art']:<12} {wert}", flush=True)
    return werte


def beispiel_zeile(text, breite=86):
    """Der Anfang des übersetzten Beispiels in einer Zeile, an einer Wortgrenze gekürzt."""
    zeile = f"Beispiel jetzt: {text}"
    if len(zeile) <= breite:
        return zeile
    return zeile[: breite - 3].rsplit(" ", 1)[0] + " ..."


async def main():
    load_dotenv()
    llm = richter()
    metrik = Faithfulness(llm=llm)
    await auf_deutsch(metrik, llm)
    eingabe, ausgabe = metrik.statement_generator_prompt.examples[0]
    print(beispiel_zeile(eingabe.answer) + "\n")
    neu = await faithfulness(metrik, lade())
    print("\nBeispiellauf (englische Beispiele) gegen deutsche Beispiele:")
    drucke_veraendert(lies(RAGAS), neu)


if __name__ == "__main__":
    asyncio.run(main())
