"""Neu in 6.5: kleinere Modelle durch die Schranke aus 6.3. Die Stücke werden einmal gesucht
und für alle Modelle gleich verwendet. Nach jedem Modell wird es entladen.

uv run python modelle.py qwen3:8b qwen3:4b-instruct-2507-q4_K_M qwen3:1.7b
uv run python modelle.py --roh qwen3:4b-instruct-2507-q4_K_M 12   eine Rohantwort lesen
"""
import argparse
import json
import os
import statistics
import time
from pathlib import Path

import httpx
from pydantic import ValidationError

from assistent import NICHT_DA, Antwort, Assistent, belegt, nummeriert
from cache_messen import TESTSET, bestanden, fortschritt, kuerze, lade_jsonl, lade_referenz
from schranke import enthaelt
from zeit import dezimal, frage_nativ, ollama_url

MESSUNG = Path(__file__).with_name("modelle.jsonl")  # je Modell und Frage eine Zeile
KOPF = (f"{'':30}{'bestanden':>9}  {'Form':>6}  {'ms je':>6}  {'Median':>7}  "
        f"{'gegen die Referenz':>18}",
        f"{'':30}{'':9}  {'falsch':>6}  {'Token':>6}  {'':7}  "
        f"{'besser':>7} {'schlechter':>10}")


def bewerte(fall, roh, quellen):
    """Wie die Schranke, dazu: Stimmt der Inhalt, auch wenn die Form nicht passt?"""
    ist_belegt = belegt(roh.belege, quellen)
    text = roh.antwort if roh.im_handbuch and ist_belegt else NICHT_DA
    inhalt = (bool(fall["quellen"]) and roh.im_handbuch
              and all(enthaelt(roh.antwort, w) for w in fall["stichworte"]))
    return {"belegt": ist_belegt, "text": text, "bestanden": bestanden(fall, text),
            "inhalt": inhalt, "form_falsch": inhalt and not ist_belegt}


def zusammenfassen(zeilen, referenz):
    """Je Modell: bestanden, Form falsch, ms je Token, Median der Zeit, Wechsel."""
    return {"bestanden": sum(z["bestanden"] for z in zeilen), "fragen": len(zeilen),
            "form_falsch": sum(z["form_falsch"] for z in zeilen),
            "ms_je_token": statistics.median(z["ms_je_token"] for z in zeilen),
            "median_s": statistics.median(z["sekunden"] for z in zeilen),
            "besser": sum(z["bestanden"] and not referenz[z["frage"]]["antwort"]
                          for z in zeilen),
            "schlechter": sum(not z["bestanden"] and referenz[z["frage"]]["antwort"]
                              for z in zeilen)}


def schlechter_nummern(zeilen, referenz):
    """Die Nummern der Fragen, die die Referenz bestand und das Modell nicht: für --roh."""
    return [z["nr"] for z in zeilen
            if not z["bestanden"] and referenz[z["frage"]]["antwort"]]


def nummern_zeile(nummern):
    return kuerze(f"  schlechter: {', '.join(map(str, nummern))}")


def tabellenzeile(modell, w):
    return (f"{modell:30}{w['bestanden']:>6}/{w['fragen']:<2}  {w['form_falsch']:>6}  "
            f"{dezimal(w['ms_je_token'], 1):>6}  {dezimal(w['median_s'], 1) + ' s':>7}  "
            f"{w['besser']:>7} {w['schlechter']:>10}")


def ollama(pfad):
    return ollama_url(os.environ["LLM_BASE_URL"]) + pfad


def vorhanden():
    url = ollama("/api/tags")
    try:
        return {m["name"] for m in httpx.get(url).json()["models"]}
    except httpx.ConnectError:
        raise SystemExit(f"modelle.py braucht Ollama, nicht erreichbar: {url}")


def entlade(modell):
    """Wie ollama stop, nur über die Schnittstelle: geht auch mit Ollama im Container."""
    httpx.post(ollama("/api/generate"), json={"model": modell, "keep_alive": 0}, timeout=60)


def stoppe_alle():
    """Nur ein Sprachmodell im Speicher: alle laufenden Modelle anhalten."""
    for m in httpx.get(ollama("/api/ps")).json()["models"]:
        entlade(m["name"])


def miss(modell, assistent, faelle, gesucht):
    zeilen = []
    for n, (fall, (quellen, suche_s)) in enumerate(zip(faelle, gesucht), 1):
        parameter = {**assistent.parameter(fall["frage"], quellen), "model": modell}
        d = frage_nativ(parameter)
        try:
            roh = Antwort.model_validate_json(d["message"]["content"])
        except ValidationError:  # wie im Assistenten: im Zweifel nicht da
            roh = Antwort(belege=[], im_handbuch=False, antwort="")
        zeilen.append({"modell": modell, "nr": n, "frage": fall["frage"],
                       "art": fall["art"], "roh": roh.model_dump(),
                       **bewerte(fall, roh, quellen),
                       "tokens": d["eval_count"],
                       "ms_je_token": d["eval_duration"] / 1e6 / max(d["eval_count"], 1),
                       "sekunden": suche_s + d["total_duration"] / 1e9})
        fortschritt(n, len(faelle))
    return zeilen


def zeige_roh(modell, nr):
    for z in lade_jsonl(MESSUNG):
        if z["modell"] == modell and z["nr"] == nr:
            print(kuerze(f"Frage {nr}: {z['frage']}"))
            print(kuerze(f"belege:      {z['roh']['belege']}"))
            print(f"im_handbuch: {z['roh']['im_handbuch']}")
            print(kuerze(f"antwort:     {z['roh']['antwort']}"))
            belegt_text = "ja" if z["belegt"] else "nein"
            print(kuerze(f"belegt: {belegt_text} → gezeigt: {z['text']}"))
            return
    raise SystemExit(f"Nicht in {MESSUNG.name}: {modell} Frage {nr}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("modelle", nargs="*")
    parser.add_argument("--roh", nargs=2, metavar=("MODELL", "NR"))
    args = parser.parse_args()
    if args.roh:
        zeige_roh(args.roh[0], int(args.roh[1]))
        return
    referenz = lade_referenz()
    fehlt = [m for m in args.modelle if m not in vorhanden()]
    if fehlt:
        raise SystemExit(f"Erst laden: ollama pull {' '.join(fehlt)}")
    faelle = lade_jsonl(TESTSET)
    assistent = Assistent()
    gesucht = []
    for fall in faelle:  # einmal suchen, für alle Modelle gleich
        start = time.perf_counter()
        quellen = nummeriert(assistent.finde(fall["frage"]))
        gesucht.append((quellen, time.perf_counter() - start))
    stoppe_alle()
    alle = []
    for modell in args.modelle:
        frage_nativ({**assistent.parameter("Test", "[1] Test"), "model": modell})  # laden
        alle += miss(modell, assistent, faelle, gesucht)
        entlade(modell)
    MESSUNG.write_text("".join(json.dumps(z, ensure_ascii=False) + "\n" for z in alle),
                       encoding="utf-8")
    print(*KOPF, sep="\n")
    for modell in args.modelle:
        zeilen = [z for z in alle if z["modell"] == modell]
        print(tabellenzeile(modell, zusammenfassen(zeilen, referenz)))
        if nummern := schlechter_nummern(zeilen, referenz):
            print(nummern_zeile(nummern))


if __name__ == "__main__":
    main()
