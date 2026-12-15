"""Neu in 6.5: Wo die Zeit im Modell steckt. Fragt das Modell wie der Assistent, aber
über die eigene Schnittstelle von Ollama: Die liefert die Zeiten mit (in Nanosekunden).

uv run python zeit.py "Wie viele Urlaubstage habe ich im Jahr?"
uv run python zeit.py "…" --nochmal             dieselbe Anfrage gleich noch einmal
uv run python zeit.py "…" --zeitstempel oben    mit Datum und Uhrzeit vor den Regeln
uv run python zeit.py "…" --usage               über das OpenAI-Paket: Tokens aus dem Cache
uv run python zeit.py --testset                 Median über alle Fragen des Testsets
"""
import argparse
import json
import os
import statistics
import time
from datetime import datetime
from pathlib import Path

import httpx

TESTSET = Path(__file__).with_name("testset.jsonl")
KOPF = (f"{'':10} {'Laden':>6} {'Lesen':>6} {'Prompt':>7} {'aus Cache':>9} "
        f"{'Schreiben':>9} {'Antwort':>7} {'ms/Token':>8}")


def ollama_url(base_url):
    """Aus http://localhost:11434/v1 wird http://localhost:11434: ohne den OpenAI-Teil."""
    url = base_url.rstrip("/")
    return url[:-3] if url.endswith("/v1") else url


def nativ(parameter):
    """Dieselbe Anfrage wie im Assistenten, in der Form der Ollama-Schnittstelle.
    think: False entspricht reasoning_effort none. Andere Optionen laden das Modell neu."""
    return {"model": parameter["model"], "messages": parameter["messages"],
            "stream": False, "think": False,
            "format": parameter["response_format"]["json_schema"]["schema"],
            "options": {"temperature": parameter["temperature"]}}


def frage_nativ(parameter):
    url = ollama_url(os.environ["LLM_BASE_URL"]) + "/api/chat"
    try:
        antwort = httpx.post(url, json=nativ(parameter), timeout=600)
    except httpx.ConnectError:
        raise SystemExit(f"zeit.py braucht Ollama, nicht erreichbar: {url}")
    antwort.raise_for_status()
    return antwort.json()


def zerlege(d):
    """Die Zeitfelder von Ollama in Millisekunden und Tokens."""
    schreiben_ms = d["eval_duration"] / 1e6
    return {"laden_ms": d["load_duration"] / 1e6,
            "prompt": d["prompt_eval_count"],
            "aus_cache": d.get("prompt_eval_cached_count") or 0,
            "lesen_ms": d["prompt_eval_duration"] / 1e6,
            "antwort_tokens": d["eval_count"],
            "schreiben_ms": schreiben_ms,
            "ms_je_token": schreiben_ms / d["eval_count"] if d["eval_count"] else 0,
            "gesamt_ms": d["total_duration"] / 1e6}


def mit_zeitstempel(regeln, wo, jetzt):
    """Ein Satz mit Datum und Uhrzeit, oben oder unten an den Regeln."""
    stempel = f"Heute ist der {jetzt.strftime('%d.%m.%Y, %H:%M:%S')} Uhr."
    return f"{stempel}\n{regeln}" if wo == "oben" else f"{regeln}\n{stempel}"


def tausend(n):
    return f"{n:,.0f}".replace(",", ".")


def dezimal(x, stellen):
    return f"{x:.{stellen}f}".replace(".", ",")


def zeile(name, z):
    return (f"{name:10} {tausend(z['laden_ms']):>6} {tausend(z['lesen_ms']):>6} "
            f"{tausend(z['prompt']):>7} {tausend(z['aus_cache']):>9} "
            f"{tausend(z['schreiben_ms']):>9} {z['antwort_tokens']:>7} "
            f"{dezimal(z['ms_je_token'], 1):>8}")


def zusammenfassung(zeilen):
    """Median je Frage über alle Fragen; Anteil des Modells an der Summe."""
    def median(feld):
        return statistics.median(z[feld] for z in zeilen)

    def sek(ms):
        return f"{dezimal(ms / 1000, 2)} s"

    gesamt = statistics.median(z["suche_ms"] + z["gesamt_ms"] for z in zeilen)
    anteil = sum(z["gesamt_ms"] for z in zeilen) / sum(z["suche_ms"] + z["gesamt_ms"]
                                                         for z in zeilen)
    return "\n".join([
        f"{len(zeilen)} Fragen, Median je Frage:",
        f"{'Suche und Reranker':<20} {sek(median('suche_ms'))}",
        f"{'Laden':<20} {sek(median('laden_ms'))}",
        f"{'Lesen':<20} {sek(median('lesen_ms'))}  ({tausend(median('prompt'))} Tokens, "
        f"davon {tausend(median('aus_cache'))} aus dem Cache)",
        f"{'Schreiben':<20} {sek(median('schreiben_ms'))}  "
        f"({tausend(median('antwort_tokens'))} Tokens, "
        f"{dezimal(median('ms_je_token'), 1)} ms je Token)",
        f"{'Gesamt':<20} {sek(gesamt)}  (das Modell: {anteil:.0%} der Zeit)".replace(
            "%", " %")])


def gesucht(assistent, frage):
    """Suche und Reranker wie im Assistenten, mit der Zeit in ms."""
    from assistent import nummeriert

    start = time.perf_counter()
    stuecke = assistent.finde(frage)
    return nummeriert(stuecke), (time.perf_counter() - start) * 1000


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="*")
    parser.add_argument("--nochmal", action="store_true", help="dieselbe Anfrage zweimal")
    parser.add_argument("--zeitstempel", choices=("oben", "unten"))
    parser.add_argument("--usage", action="store_true", help="über das OpenAI-Paket fragen")
    parser.add_argument("--testset", action="store_true", help="Median über das Testset")
    args = parser.parse_args()
    from assistent import REGELN, Assistent

    assistent = Assistent()
    if args.testset:
        faelle = [json.loads(z) for z in TESTSET.read_text(encoding="utf-8").splitlines()
                  if z.strip()]
        zeilen = []
        for n, fall in enumerate(faelle, 1):
            quellen, suche_ms = gesucht(assistent, fall["frage"])
            roh = frage_nativ(assistent.parameter(fall["frage"], quellen))
            zeilen.append({"suche_ms": suche_ms, **zerlege(roh)})
            print(f"\r{n} von {len(faelle)} Fragen", end="", flush=True)
        print()
        print(zusammenfassung(zeilen))
        return
    frage = " ".join(args.frage) or "Wie viele Urlaubstage habe ich im Jahr?"
    quellen, suche_ms = gesucht(assistent, frage)
    parameter = assistent.parameter(frage, quellen)
    print(f"Frage: {frage}")
    if args.usage:  # so sieht man es auch bei einem Anbieter in der Cloud
        usage = assistent.client.chat.completions.create(**parameter).usage
        details = usage.prompt_tokens_details
        print(f"prompt_tokens {usage.prompt_tokens}, "
              f"cached_tokens {details.cached_tokens if details else None}, "
              f"completion_tokens {usage.completion_tokens}")
        return
    print(f"Suche und Reranker: {dezimal(suche_ms / 1000, 1)} s")
    print("Im Modell, Zeiten in ms:")
    print(KOPF)
    print(zeile("erste", zerlege(frage_nativ(parameter))))
    if args.nochmal:
        print(zeile("nochmal", zerlege(frage_nativ(parameter))))
    if args.zeitstempel:
        regeln = mit_zeitstempel(REGELN, args.zeitstempel, datetime.now())
        anders = {**parameter, "messages": [{"role": "system", "content": regeln},
                                            parameter["messages"][1]]}
        print(zeile(f"Zeit {args.zeitstempel}", zerlege(frage_nativ(anders))))


if __name__ == "__main__":
    main()
