# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "sentence-transformers==6.3.0", "openai==3.62.2",
#                 "python-dotenv==1.2.4"]
# ///
"""Die Bausteine eines RAG-Systems: Indexing einmal, Query je Frage (Lektion 1.4).

Aufruf: uv run 01-setup/bausteine.py pipelines   (auch mit eigenen Fragen in "…")
        uv run 01-setup/bausteine.py modelle     (beim ersten Mal: --laden, rund 570 MB)
"""
import json
import os
import re
import sys
import textwrap
import time
from pathlib import Path

import numpy as np

ORDNER = Path(__file__).parent.parent / "handbuch"
AUSGENOMMEN = {"einkauf.md"}  # enthält einen eingeschleusten Text, Thema von Lektion 5.3
MODELL = "BAAI/bge-m3"
KLEIN_DE = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
KLEIN_EN = "sentence-transformers/all-MiniLM-L6-v2"
FRAGEN = ["Wie viele Urlaubstage habe ich?", "Wie bekomme ich einen neuen Laptop?"]
REGELN = """Du beantwortest Fragen zum Handbuch der Nordwind GmbH.
Nutze nur die Quellen. Nenne hinter jeder Aussage die Quellennummer, zum Beispiel [1].
Steht die Antwort nicht in den Quellen, sage: Das steht nicht im Handbuch.
Antworte in höchstens zwei kurzen Sätzen."""
AUFRUF = 'Aufruf: uv run 01-setup/bausteine.py pipelines ["Frage" ...] | modelle [--laden]'


class FalschesModell(Exception):
    """Index und Frage stammen aus verschiedenen Embedding-Modellen."""


def lade_modell(name):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(name)


def verbinden():
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()  # liest .env, falls vorhanden; schon gesetzte Variablen gelten weiter
    return OpenAI(base_url=os.environ["LLM_BASE_URL"],
                  api_key=os.environ.get("LLM_API_KEY", "lokal"))


def kurz(name):
    return name.split("/")[-1]


def lade_stuecke(ordner):
    """Datenquelle und Aufbereitung: ein Stück je Überschrift, mit Datei und Titel."""
    stuecke = []
    for datei in sorted(Path(ordner).glob("*.md")):
        if datei.name in AUSGENOMMEN:
            continue
        text = datei.read_text(encoding="utf-8")
        for block in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
            titel, _, inhalt = block.partition("\n")
            if inhalt.strip():
                stuecke.append((datei.name, titel.strip(), " ".join(inhalt.split())))
    return stuecke


def einbetten(modell, texte):
    """Embedding-Modell: macht aus jedem Text eine Liste von Zahlen, einen Vektor."""
    return modell.encode(texte, normalize_embeddings=True)


def baue_index(modell, stuecke, name):
    """Vektordatenbank im Kleinen: Vektoren, Texte und Angaben, dazu das Modell."""
    # die Überschrift wird mit eingebettet, sie sagt oft am meisten über das Stück
    texte = [f"{titel}: {inhalt}" for _, titel, inhalt in stuecke]
    return {
        "vektoren": einbetten(modell, texte),
        "quellen": [quelle for quelle, _, _ in stuecke],
        "titel": [titel for _, titel, _ in stuecke],
        "texte": [inhalt for _, _, inhalt in stuecke],
        "modell": name,  # das Modell gehört zum Index
    }


def pruefe(index, name):
    """Hält an, wenn die Frage aus einem anderen Modell käme als der Index."""
    if index["modell"] != name:
        raise FalschesModell(f"Der Index ist mit {kurz(index['modell'])} gebaut, "
                             f"die Frage käme aus {kurz(name)}. "
                             "Bitte den Index mit demselben Modell neu bauen.")


def suche(index, frage_vektor, k=3):
    """Retriever: die k Stücke, deren Vektor dem der Frage am ähnlichsten ist."""
    werte = index["vektoren"] @ frage_vektor
    besten = np.argsort(werte)[::-1][:k]
    return [(float(werte[i]), index["quellen"][i], index["titel"][i], index["texte"][i])
            for i in besten]


def baue_prompt(frage, treffer):
    """Prompt-Anreicherung: die gefundenen Stücke als nummerierte Quellen vor die Frage."""
    quellen = "\n\n".join(f"[{n}] {quelle} – {titel}\n{text}"
                          for n, (_, quelle, titel, text) in enumerate(treffer, 1))
    return f"Quellen:\n\n{quellen}\n\nFrage: {frage}"


def antworte(client, prompt):
    """LLM: schreibt die Antwort aus Regeln und Prompt, dazu die Zahl der Tokens."""
    antwort = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": REGELN},
                  {"role": "user", "content": prompt}],
        temperature=0,
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
    )
    tokens = antwort.usage.completion_tokens if antwort.usage else 0
    return (antwort.choices[0].message.content or "").strip(), tokens


def gemessen(zeiten, stufe, funktion, *argumente):
    """Ruft die Funktion auf und merkt sich, wie lange sie gebraucht hat."""
    start = time.perf_counter()
    ergebnis = funktion(*argumente)
    zeiten[stufe] = time.perf_counter() - start
    return ergebnis


def dauer(sekunden):
    """Deutsch geschrieben: unter einer Sekunde in Millisekunden."""
    if sekunden < 0.001:
        text = f"{sekunden * 1000:.2f} ms"
    elif sekunden < 1:
        text = f"{sekunden * 1000:.1f} ms"
    else:
        text = f"{sekunden:.1f} s"
    return text.replace(".", ",")


def komma(wert):
    """Ähnlichkeitswert mit drei Stellen und deutschem Komma."""
    return f"{wert:.3f}".replace(".", ",")


def eingerueckt(text):
    return textwrap.fill(text, 88, initial_indent="  ", subsequent_indent="  ")


def pipelines(fragen, client, lade=lade_modell, ordner=ORDNER, name=MODELL):
    """Erst einmal die Indexing-Pipeline, dann für jede Frage die Query-Pipeline."""
    zeiten = {}
    modell = gemessen(zeiten, "Start", lade, name)
    start = dauer(zeiten["Start"])
    print(f"Start (Pakete und Modell laden, kein Teil der Pipelines): {start}")

    stuecke = gemessen(zeiten, "laden", lade_stuecke, ordner)
    if not stuecke:
        sys.exit(f"Keine Stücke gefunden in {ordner}")
    index = gemessen(zeiten, "einbetten", baue_index, modell, stuecke, name)
    dateien, zahlen = len(set(index["quellen"])), index["vektoren"].shape[1]
    je_sekunde = round(len(stuecke) / zeiten["einbetten"])
    print(f"\nIndexing, einmal: {dateien} Dateien, {len(stuecke)} Stücke, "
          f"je {zahlen} Zahlen")
    print(f"  geladen und zerlegt in {dauer(zeiten['laden'])}")
    print(f"  eingebettet in {dauer(zeiten['einbetten'])}, "
          f"rund {je_sekunde} Stücke je Sekunde")
    print(f"  Index im Speicher, gebaut mit {kurz(name)}")

    print("\nQuery, je Frage:")
    for n, text in enumerate(fragen, 1):
        if n > 1:
            print()  # Leerzeile zwischen den Fragen
        zeiten = {}
        pruefe(index, name)
        frage_vektor = gemessen(zeiten, "Frage einbetten", einbetten, modell, [text])[0]
        treffer = gemessen(zeiten, "suchen", suche, index, frage_vektor)
        prompt = gemessen(zeiten, "Prompt bauen", baue_prompt, text, treffer)
        antwort, tokens = gemessen(zeiten, "antworten", antworte, client, prompt)
        print(f"Frage {n}: {text}")
        print(eingerueckt(antwort))
        for nr, (wert, quelle, titel, _) in enumerate(treffer, 1):
            print(f"  [{nr}] {quelle} – {titel} ({komma(wert)})")
        for stufe, sekunden in zeiten.items():  # Namen links, Zeiten rechtsbündig
            ende = f" ({tokens} Tokens)" if stufe == "antworten" else ""
            print(f"  {stufe:<16}{dauer(sekunden):>9}{ende}")


def im_cache(name):
    from huggingface_hub import try_to_load_from_cache

    return isinstance(try_to_load_from_cache(name, "config.json"), str)


def zeige(treffer):
    for wert, quelle, titel, _ in treffer:
        print(f"    {komma(wert)}  {quelle} – {titel}")


def modelle(lade=lade_modell, ordner=ORDNER, laden=False, im_cache=im_cache):
    """Was passiert, wenn Stücke und Frage aus verschiedenen Embedding-Modellen kommen."""
    fehlen = [kurz(n) for n in (KLEIN_DE, KLEIN_EN) if not im_cache(n)]
    if fehlen and not laden:
        sys.exit("Dafür lädt das Skript zwei kleine Modelle, zusammen rund 570 MB "
                 f"(fehlt: {', '.join(fehlen)}).\n"
                 "Starte es mit: uv run 01-setup/bausteine.py modelle --laden")
    stuecke = lade_stuecke(ordner)
    gross, englisch = lade(MODELL), lade(KLEIN_EN)
    index = baue_index(gross, stuecke, MODELL)
    frage_vektor = einbetten(englisch, [FRAGEN[0]])[0]
    print(f"Fall 1: Stücke aus {kurz(MODELL)} ({index['vektoren'].shape[1]} Zahlen), "
          f"Frage aus {kurz(KLEIN_EN)} ({len(frage_vektor)} Zahlen)")
    try:
        suche(index, frage_vektor)
    except ValueError as fehler:
        print("  numpy bricht ab:")
        print(eingerueckt(str(fehler)))

    mehrsprachig = lade(KLEIN_DE)
    index = baue_index(mehrsprachig, stuecke, KLEIN_DE)
    print(f"\nFall 2: Stücke aus {kurz(KLEIN_DE)} ({index['vektoren'].shape[1]} Zahlen)")
    print(f"  Frage: {FRAGEN[0]}")
    print("  gleiches Modell:")
    zeige(suche(index, einbetten(mehrsprachig, [FRAGEN[0]])[0]))
    print(f"  anderes Modell, {kurz(KLEIN_EN)} ({len(frage_vektor)} Zahlen):")
    zeige(suche(index, frage_vektor))

    print("\nFall 3: mit Prüfung vor der Suche")
    try:
        pruefe(index, KLEIN_EN)
    except FalschesModell as fehler:
        print(eingerueckt(f"Stopp: {fehler}"))


def main(argumente):
    befehl = argumente[0] if argumente else ""
    if befehl == "pipelines":
        from openai import APIConnectionError

        try:
            pipelines(argumente[1:] or FRAGEN, verbinden())
        except APIConnectionError:
            sys.exit(f"Kein Sprachmodell erreichbar unter {os.environ['LLM_BASE_URL']}. "
                     "Läuft Ollama? (Lektion 1.2)")
    elif befehl == "modelle" and argumente[1:] in ([], ["--laden"]):
        modelle(laden=argumente[1:] == ["--laden"])
    else:
        print(AUFRUF, file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main(sys.argv[1:])
