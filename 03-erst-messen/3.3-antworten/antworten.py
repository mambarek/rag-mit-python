"""Lässt den Assistenten alle Testfragen beantworten; speichert Antwort und Kontext."""
import json
import os
import time
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI

from laden import ganze_abschnitte, lade

HIER = Path(__file__).parent
K = 3
REGELN = """Du beantwortest Fragen zum Handbuch der Nordwind GmbH.
Nutze nur die Quellen. Nenne hinter jeder Aussage die Quellennummer, zum Beispiel [1].
Steht die Antwort nicht in den Quellen, sage: Das steht nicht im Handbuch.
Antworte in höchstens zwei kurzen Sätzen."""


def rangliste(frage, stuecke, vektoren, embed):
    """Wie in 3.2: Kennungen der Abschnitte, bester zuerst, jeder nur einmal."""
    werte = vektoren @ embed([frage])[0]
    liste = []
    for i in np.argsort(werte)[::-1]:
        if stuecke[i].kennung not in liste:
            liste.append(stuecke[i].kennung)
    return liste


def kontext(kennungen, texte):
    """Die ganzen Abschnitte, nummeriert wie im Prompt aus 2.4."""
    return "\n\n".join(f"[{n}] {k}\n{texte[k]}" for n, k in enumerate(kennungen, 1))


def antworte(client, frage, quellen):
    antwort = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": REGELN},
                  {"role": "user", "content": f"Quellen:\n\n{quellen}\n\nFrage: {frage}"}],
        temperature=0,
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
    )
    return antwort.choices[0].message.content.strip()


def main():
    from sentence_transformers import SentenceTransformer

    load_dotenv()
    client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                    api_key=os.environ.get("LLM_API_KEY", "lokal"))
    modell = SentenceTransformer("BAAI/bge-m3")

    def embed(texte):
        return modell.encode(texte, normalize_embeddings=True)

    stuecke, texte = lade(), ganze_abschnitte()
    vektoren = embed([f"{s.titel}: {s.text}" for s in stuecke])
    zeilen = (HIER / "testset.jsonl").read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]

    with (HIER / "antworten.jsonl").open("w", encoding="utf-8") as datei:
        for n, f in enumerate(fragen, 1):
            beginn = time.time()
            gefunden = rangliste(f["frage"], stuecke, vektoren, embed)[:K]
            quellen = kontext(gefunden, texte)
            antwort = antworte(client, f["frage"], quellen)
            eintrag = f | {"gefunden": gefunden, "kontext": quellen, "antwort": antwort}
            datei.write(json.dumps(eintrag, ensure_ascii=False) + "\n")
            dauer = time.time() - beginn
            print(f"[{n}/{len(fragen)}] {dauer:4.1f} s  {f['frage'][:60]}", flush=True)


if __name__ == "__main__":
    main()
