"""Bewertet die gespeicherten Antworten: Sprachmodell als Richter, dazu die Stichworte."""
import json
import os
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field, ValidationError

HIER = Path(__file__).parent
AUFTRAG = """Du bewertest die Antwort eines Assistenten zum Firmenhandbuch.
Du bekommst die Frage, die Quellen des Assistenten, eine Musterantwort und die Antwort.
korrekt: Stimmt jede Aussage der Antwort mit den Quellen überein?
5 = alles richtig, 1 = die Kernaussage ist falsch oder erfunden.
Stehen die nötigen Angaben nicht in den Quellen, ist „Das steht nicht im Handbuch“ korrekt.
Prüfe auch Ja und Nein: Passt der Anfang der Antwort zum Rest?
vollstaendig: Enthält die Antwort alles Wichtige aus der Musterantwort?
5 = alles drin, 1 = das Wichtigste fehlt.
Schreibe zuerst eine kurze Begründung, dann die Noten.
Die Noten müssen zur Begründung passen."""


class Urteil(BaseModel):
    begruendung: str
    korrekt: int = Field(ge=1, le=5)
    vollstaendig: int = Field(ge=1, le=5)


def bewerte(client, e, versuche=2):
    nachricht = (f"Frage: {e['frage']}\n\nQuellen:\n{e['kontext']}\n\n"
                 f"Musterantwort: {e['musterantwort']}\n\nAntwort: {e['antwort']}")
    schema = {"name": "urteil", "schema": Urteil.model_json_schema()}
    for _ in range(versuche):
        text = client.chat.completions.create(
            model=os.environ["LLM_MODEL"],
            messages=[{"role": "system", "content": AUFTRAG},
                      {"role": "user", "content": nachricht}],
            temperature=0,
            response_format={"type": "json_schema", "json_schema": schema},
            extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
        ).choices[0].message.content
        try:
            return Urteil.model_validate_json(text)
        except ValidationError as fehler:
            print("  ungültiges Urteil, noch einmal:", fehler.errors()[0]["msg"])
    raise RuntimeError("Der Richter liefert kein gültiges Urteil")


def stichworte(e):
    """Anteil der Stichworte, die wörtlich in der Antwort stehen (ohne Modell)."""
    antwort = e["antwort"].casefold()
    if not e["stichworte"]:
        return float("steht nicht im handbuch" in antwort)
    return sum(s.casefold() in antwort for s in e["stichworte"]) / len(e["stichworte"])


def main():
    load_dotenv()
    client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                    api_key=os.environ.get("LLM_API_KEY", "lokal"))
    ziel = HIER / (sys.argv[1] if len(sys.argv) > 1 else "urteile.jsonl")
    zeilen = (HIER / "antworten.jsonl").read_text(encoding="utf-8").splitlines()
    eintraege = [json.loads(z) for z in zeilen]

    je_art = defaultdict(list)
    with ziel.open("w", encoding="utf-8") as datei:
        for n, e in enumerate(eintraege, 1):
            u = bewerte(client, e)
            werte = (u.korrekt, u.vollstaendig, stichworte(e))
            je_art[e["art"]].append(werte)
            je_art["gesamt"].append(werte)
            urteil = e | u.model_dump() | {"stichworte_anteil": werte[2]}
            datei.write(json.dumps(urteil, ensure_ascii=False) + "\n")
            print(f"[{n}/{len(eintraege)}] {u.korrekt} {u.vollstaendig}  {e['frage'][:60]}")

    print(f"\n{'Art':<13} {'Fragen':>6} {'korrekt':>8} {'vollst.':>8} {'Stichworte':>11}")
    for art in ["direkt", "umformuliert", "kennung", "mehrere", "fehlt", "alltag", "gesamt"]:
        if je_art[art]:
            w = np.array(je_art[art])
            print(f"{art:<13} {len(w):>6} {w[:, 0].mean():>8.2f} "
                  f"{w[:, 1].mean():>8.2f} {w[:, 2].mean():>11.2f}")


if __name__ == "__main__":
    main()
