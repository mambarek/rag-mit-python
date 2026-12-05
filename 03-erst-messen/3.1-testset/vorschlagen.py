# /// script
# requires-python = ">=3.12"
# dependencies = ["openai==3.62.2", "python-dotenv==1.2.4"]
# ///
"""Lässt das Sprachmodell zu jedem Abschnitt Testfragen vorschlagen. Ein Mensch sortiert danach aus."""
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI

from laden import ganze_abschnitte

AUFTRAG = """Du hilfst beim Bau eines Testsets für einen Assistenten,
der Fragen zum Firmenhandbuch beantwortet.
Schreibe zu dem Abschnitt zwei Fragen, wie Beschäftigte sie im Alltag stellen würden.
Benutze eigene Worte, nicht die Formulierungen aus dem Text.
Jede Frage muss sich allein mit diesem Abschnitt beantworten lassen.
Stichworte sind ein bis drei Wörter oder Zahlen, die wörtlich im Abschnitt stehen
und in jeder richtigen Antwort vorkommen müssen.
Antworte nur mit JSON in dieser Form:
{"fragen": [{"frage": "...", "musterantwort": "...", "stichworte": ["..."]}]}"""


def vorschlaege(client, kennung, text):
    antwort = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": AUFTRAG},
                  {"role": "user", "content": f"Abschnitt {kennung}:\n{text}"}],
        temperature=0.7,
        response_format={"type": "json_object"},
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
    )
    daten = json.loads(antwort.choices[0].message.content)
    for f in daten["fragen"]:
        yield {"frage": f["frage"], "quellen": [kennung], "stichworte": f["stichworte"],
               "musterantwort": f["musterantwort"], "art": "umformuliert", "herkunft": "modell"}


def main():
    load_dotenv()
    client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                    api_key=os.environ.get("LLM_API_KEY", "lokal"))
    nur = sys.argv[1] if len(sys.argv) > 1 else ""  # z. B. urlaub.md
    abschnitte = {k: t for k, t in ganze_abschnitte().items() if k.startswith(nur)}

    ziel = Path(__file__).with_name("vorschlaege.jsonl")
    with ziel.open("w", encoding="utf-8") as datei:
        for n, (kennung, text) in enumerate(abschnitte.items(), 1):
            print(f"[{n}/{len(abschnitte)}] {kennung}", flush=True)
            for eintrag in vorschlaege(client, kennung, text):
                datei.write(json.dumps(eintrag, ensure_ascii=False) + "\n")
    print(f"Fertig: {ziel.name}")


if __name__ == "__main__":
    main()
