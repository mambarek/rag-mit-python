# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "sentence-transformers==6.3.0", "openai==3.62.2", "python-dotenv==1.2.4"]
# ///
"""Der erste Wissensassistent: suchen, Prompt bauen, antworten, Quellen zeigen."""
import json
import os
import sys
import textwrap
from pathlib import Path

import numpy as np

from laden import lade

REGELN = """Du beantwortest Fragen zum Handbuch der Nordwind GmbH.
Nutze nur die Quellen. Nenne hinter jeder Aussage die Quellennummer, zum Beispiel [1].
Steht die Antwort nicht in den Quellen, sage: Das steht nicht im Handbuch.
Antworte in höchstens zwei kurzen Sätzen."""


def suche(frage, abschnitte, embed, k=3):
    vektoren = embed([f"{a.titel}: {a.text}" for a in abschnitte])
    werte = vektoren @ embed([frage])[0]
    return [(float(werte[i]), abschnitte[i]) for i in np.argsort(werte)[::-1][:k]]


def baue_prompt(frage, treffer):
    quellen = "\n\n".join(
        f"[{n}] {a.quelle} – {a.titel}\n{a.text}" for n, (_, a) in enumerate(treffer, 1)
    )
    return f"Quellen:\n\n{quellen}\n\nFrage: {frage}"


def antworte(prompt):
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()  # Variablen aus .env (Lektion 1.2)
    client = OpenAI(
        base_url=os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1"),
        api_key=os.environ.get("LLM_API_KEY", "lokal"),
    )
    antwort = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": REGELN},
                  {"role": "user", "content": prompt}],
        temperature=0,
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
    )
    return antwort.choices[0].message.content.strip()


def main():
    if len(sys.argv) != 2:
        sys.exit('Aufruf: uv run rag.py "Deine Frage"')
    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")

    def embed(texte):
        return modell.encode(texte, normalize_embeddings=True)

    treffer = suche(sys.argv[1], lade(Path(__file__).with_name("handbuch")), embed)
    print(textwrap.fill(antworte(baue_prompt(sys.argv[1], treffer)), 90))
    print("\nQuellen:")
    for n, (wert, a) in enumerate(treffer, 1):
        print(f"[{n}] {a.quelle} – {a.titel} ({wert:.3f})")


if __name__ == "__main__":
    main()
