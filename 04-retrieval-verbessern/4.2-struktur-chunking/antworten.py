"""Beantwortet eine Frage mit Quellenangabe: uv run python antworten.py "Frage" """
import json
import os
import re
import sys

from dotenv import load_dotenv
from openai import OpenAI

from indexieren import SAMMLUNG, verbinde

K = 3
REGELN = """Du beantwortest Fragen zum Handbuch der Nordwind GmbH.
Nutze nur die Quellen. Nenne hinter jeder Aussage die Quellennummer, zum Beispiel [1].
Steht die Antwort nicht in den Quellen, sage: Das steht nicht im Handbuch.
Antworte in höchstens zwei kurzen Sätzen."""


def main():
    from sentence_transformers import SentenceTransformer

    frage = sys.argv[1]
    load_dotenv()
    llm = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                 api_key=os.environ.get("LLM_API_KEY", "lokal"))
    modell = SentenceTransformer("BAAI/bge-m3")

    vektor = modell.encode(frage, normalize_embeddings=True).tolist()
    punkte = verbinde().query_points(SAMMLUNG, query=vektor, limit=K).points
    quellen = "\n\n".join(
        f"[{n}] {p.payload['herkunft']}\n{p.payload['text']}"
        for n, p in enumerate(punkte, 1)
    )

    antwort = llm.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": REGELN},
                  {"role": "user", "content": f"Quellen:\n\n{quellen}\n\nFrage: {frage}"}],
        temperature=0,
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
    )
    text = antwort.choices[0].message.content.strip()
    print(text)

    # nur die Quellen, die die Antwort wirklich nennt
    zitiert = sorted({int(n) for n in re.findall(r"\[(\d+)\]", text)})
    if zitiert:
        print("\nQuellen:")
    for n in zitiert:
        if 1 <= n <= len(punkte):
            p = punkte[n - 1].payload
            print(f"  [{n}] {p['herkunft']}  ({p['quelle']})")


if __name__ == "__main__":
    main()
