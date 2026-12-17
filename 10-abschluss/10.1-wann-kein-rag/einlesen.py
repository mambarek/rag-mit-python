"""Neu in 10.1: Was wächst, wenn alles in den Prompt geht?

Misst je Fenster, wie lange der Server lädt, liest (kalt und mit Cache) und schreibt, und
wie viel Speicher das Modell belegt. Wie zeit.py aus 6.5 über die eigene Schnittstelle von
Ollama; neu ist nur num_ctx je Anfrage. Mit --rechnung rechnet es ohne Modell, was jede
Frage bei wachsendem Bestand kostet.
"""
import argparse
import os
from pathlib import Path

import httpx

HIER = Path(__file__).resolve().parent
HANDBUCH = HIER.parent.parent / "handbuch"
GESETZE = HIER.parent.parent / "04-retrieval-verbessern/4.9-chunking/gesetze"

ZEICHEN_JE_TOKEN = 3.4  # wie 8.5: gemessen 3,46 beim Handbuch, etwas vorsichtiger
GEKUERZT = 0.75  # wie 8.5: liest der Server weniger als diesen Teil der Schätzung, kürzt er
OHNE = ("einkauf.md",)  # enthält den eingeschleusten Text aus 5.3, nie ungeprüft ans Modell
FRAGE = "\n\nFrage: "
STUFEN = ((3_000, 4_096), (7_000, 8_192), (14_000, 16_384), (28_000, 32_768))  # mit Rand
ANTWORT_WARM = 32  # Antwort-Tokens im warmen Aufruf: misst das Schreiben
FREMD = "Sag nur: ok."  # lädt das Modell, ohne gemeinsamen Anfang mit dem Handbuch
FRAGE_KALT = "Wie viele Urlaubstage habe ich im Jahr?"
FRAGE_WARM = "Wer genehmigt eine Dienstreise?"

# Für --rechnung: gemessen in 8.5, Preise ausgedacht wie in 2.5. Setz deine eigenen ein.
RAG_TOKENS = 359  # 8.5: Prompt der Antwort mit drei Stücken
ALLES_TOKENS = 3_121  # 8.5: ganzes Handbuch und Frage
AUS_CACHE = 3_094  # 8.5: davon der gleiche Anfang
RAG_74 = 886  # gemessen in 10.1: alle Aufrufe des Ablaufs aus 7.4, im Mittel 2,4 je Frage
PRUEF_ANTWORT = 15  # dabei: Antwort-Tokens der Prüfschritte je Frage (91 statt 76)
ANTWORT_TOKENS = 52  # 2.5
PREIS_PROMPT, PREIS_ANTWORT = 1.0, 5.0  # € je Million Tokens, ausgedacht wie in 2.5
CACHE_ANTEIL = 0.1  # 2.5: gleicher Anfang aus dem Cache meist ein Zehntel
FRAGEN_AM_TAG = 1_000
ZEICHEN_JE_SEITE = 3_000
GROESSEN = (1, 10, 100)


def ollama_url(base_url):
    """Aus http://localhost:11434/v1 wird http://localhost:11434: ohne den OpenAI-Teil."""
    url = base_url.rstrip("/")
    return url[:-3] if url.endswith("/v1") else url


def lies(pfade):
    return "\n\n".join(p.read_text(encoding="utf-8") for p in pfade)


def texte(handbuch=HANDBUCH, gesetze=GESETZE):
    """Das Handbuch und der Fülltext aus den Gesetzen von 4.9, je in fester Reihenfolge."""
    hb = [p for p in sorted(Path(handbuch).glob("*.md")) if p.name not in OHNE]
    return lies(hb), lies(sorted(Path(gesetze).glob("*.md")))


def schaetze(text):
    return round(len(text) / ZEICHEN_JE_TOKEN)


def anfang(handbuch, fuell, tokens):
    """Das Handbuch, dahinter so viel Fülltext, dass die Schätzung tokens erreicht."""
    fehlt = round(tokens * ZEICHEN_JE_TOKEN) - len(handbuch)
    if fehlt <= 0:
        return handbuch + FRAGE
    return handbuch + fuell[:fehlt] + FRAGE


def anfrage(modell, text, fenster, antwort):
    """Körper für /api/chat. num_ctx setzt das Fenster nur für diese Anfrage."""
    return {"model": modell, "messages": [{"role": "user", "content": text}],
            "stream": False, "think": False,
            "options": {"num_ctx": fenster, "num_predict": antwort, "temperature": 0}}


def zerlege(d):
    """Die Zeitfelder von Ollama (Nanosekunden) in Sekunden und Millisekunden je Token."""
    schreiben_ms = d["eval_duration"] / 1e6
    return {"laden_s": d["load_duration"] / 1e9,
            "prompt": d["prompt_eval_count"],
            "aus_cache": d.get("prompt_eval_cached_count") or 0,
            "lesen_s": d["prompt_eval_duration"] / 1e9,
            "antwort": d["eval_count"],
            "ms_je_token": schreiben_ms / d["eval_count"] if d["eval_count"] else 0}


def pruefe(gemessen, geschaetzt, fenster, antwort):
    """Hat der Server alles gelesen, und bleibt im Fenster Platz für die Antwort?"""
    if gemessen < GEKUERZT * geschaetzt:
        raise SystemExit(f"Der Server hat still gekürzt: nur {gemessen} von geschätzt "
                         f"{geschaetzt} Tokens gelesen. Die Stufe misst etwas anderes.")
    if gemessen + antwort > fenster:
        raise SystemExit(f"Im Fenster {fenster} ist kein Platz für die Antwort: Der Prompt "
                         f"hat {gemessen} Tokens. ZEICHEN_JE_TOKEN kleiner setzen.")


def speicher(ps, modell):
    """Aus /api/ps: GB insgesamt, GB auf der Grafikeinheit und eine Warnung, falls nötig."""
    for m in ps["models"]:
        if m["name"] == modell:
            gesamt, grafik = round(m["size"] / 1e9, 1), round(m["size_vram"] / 1e9, 1)
            warnung = ("" if m["size_vram"] >= m["size"] else
                       f"{modell} liegt teils auf dem Prozessor, Zeiten nicht vergleichbar")
            return gesamt, grafik, warnung
    raise SystemExit(f"{modell} ist nicht geladen.")


def rufe(base, pfad, koerper=None):
    """Eine Anfrage an Ollama. Ohne Körper GET, sonst POST."""
    try:
        if koerper is None:
            antwort = httpx.get(base + pfad)
        else:
            antwort = httpx.post(base + pfad, json=koerper, timeout=600)
    except httpx.ConnectError:
        raise SystemExit(f"einlesen.py braucht Ollama, nicht erreichbar: {base}")
    antwort.raise_for_status()
    return antwort.json()


def entlade(base, modell):
    """Wie ollama stop, nur über die Schnittstelle (wie modelle.py in 6.5)."""
    rufe(base, "/api/generate", {"model": modell, "keep_alive": 0})


def stufe(base, modell, handbuch, fuell, tokens, fenster):
    """Frisch laden, dann einmal kalt lesen und einmal mit gleichem Anfang aus dem Cache."""
    entlade(base, modell)
    laden = zerlege(rufe(base, "/api/chat", anfrage(modell, FREMD, fenster, 1)))
    text = anfang(handbuch, fuell, tokens)
    kalt = zerlege(rufe(base, "/api/chat", anfrage(modell, text + FRAGE_KALT, fenster, 1)))
    pruefe(kalt["prompt"], schaetze(text + FRAGE_KALT), fenster, ANTWORT_WARM)
    warm = zerlege(rufe(base, "/api/chat",
                        anfrage(modell, text + FRAGE_WARM, fenster, ANTWORT_WARM)))
    gb, gb_grafik, warnung = speicher(rufe(base, "/api/ps"), modell)
    return {"fenster": fenster, "tokens": kalt["prompt"], "laden_s": laden["laden_s"],
            "kalt_s": kalt["lesen_s"], "warm_s": warm["lesen_s"],
            "aus_cache": warm["aus_cache"], "ms_je_token": warm["ms_je_token"],
            "gb": gb, "gb_grafik": gb_grafik, "warnung": warnung}


def messe(modell, base, handbuch, fuell, stufen=STUFEN, laeufe=2):
    """Alle Stufen, der zweite Lauf absteigend. Am Ende entladen, auch bei Abbruch."""
    zeilen = []
    try:
        for lauf in range(1, laeufe + 1):
            folge = stufen if lauf % 2 else tuple(reversed(stufen))
            for tokens, fenster in folge:
                zeilen.append({"lauf": lauf,
                               **stufe(base, modell, handbuch, fuell, tokens, fenster)})
    finally:
        try:
            entlade(base, modell)
        except SystemExit:
            pass  # Server weg: dann ist auch nichts mehr geladen
    return zeilen


def komma(x, stellen=1):
    return f"{x:.{stellen}f}".replace(".", ",")


def tsd(n):
    return f"{n:,}".replace(",", ".")


KOPF = "Lauf  Fenster   Tokens  Laden   Lesen kalt  je 1.000  mit Cache  ms/Token  Speicher"


def tabelle(zeilen):
    """Eine Zeile je Stufe, Warnungen einmal darunter. Höchstens 86 Zeichen breit."""
    aus = [KOPF]
    for z in zeilen:
        je_1000 = z["kalt_s"] / z["tokens"] * 1000
        aus.append(f"{z['lauf']:>4}  {tsd(z['fenster']):>7}  {tsd(z['tokens']):>7}  "
                   f"{komma(z['laden_s']):>4} s  {komma(z['kalt_s']):>9} s  "
                   f"{komma(je_1000, 2):>6} s  {komma(z['warm_s'], 2):>7} s  "
                   f"{komma(z['ms_je_token']):>8}  {komma(z['gb']):>5} GB")
    for warnung in dict.fromkeys(z["warnung"] for z in zeilen if z["warnung"]):
        aus.append("Achtung: " + warnung)
    return aus


def stufen_bis(grenze):
    stufen = tuple(s for s in STUFEN if s[0] <= grenze)
    if not stufen:
        raise SystemExit(f"Bis {grenze} Tokens gibt es keine Stufe; die kleinste hat "
                         f"{STUFEN[0][0]}.")
    return stufen


def oder_strich(x, form):
    return "–" if x is None else form(x)


def geld(x):
    return komma(x, 2)


def preis(x):
    return f"{x:g}".replace(".", ",")


def handbuch_zeichen():
    """Zeichen des ganzen Handbuchs, wie es in 8.5 gezählt wurde (für die Seiten)."""
    return len(lies(sorted(HANDBUCH.glob("*.md"))))


def je_frage(mal):
    """Prompt-Tokens je Frage bei mal-fachem Bestand. Mit Cache: so viel, wie volle
    Tokens kosten würden."""
    frage = ALLES_TOKENS - AUS_CACHE
    return {"rag": RAG_TOKENS, "rag_74": RAG_74, "alles": mal * AUS_CACHE + frage,
            "cache": mal * AUS_CACHE * CACHE_ANTEIL + frage}


def euro_am_tag(tokens, antwort=ANTWORT_TOKENS):
    if tokens is None:
        return None
    return FRAGEN_AM_TAG * (tokens * PREIS_PROMPT + antwort * PREIS_ANTWORT) / 1e6


def rechnung(handbuch_zeichen, rag_74=RAG_74):
    """Zwei Tabellen: Tokens je Frage und Euro am Tag, je Größe des Bestands."""
    fenster = STUFEN[-1][1]
    kopf = "{:<15} {:>8} {:>8} {:>8} {:>10} {:>10}"
    aus = [kopf.format("Tokens je Frage", "Seiten", "RAG", "RAG 7.4", "alles", "mit Cache")]
    euro = [kopf.format("Euro am Tag", "", "RAG", "RAG 7.4", "alles", "mit Cache")]
    for mal in GROESSEN:
        t = {**je_frage(mal), "rag_74": rag_74}
        seiten = mal * handbuch_zeichen / ZEICHEN_JE_SEITE
        stern = "*" if t["alles"] > fenster else ""
        seiten = komma(seiten) if seiten < 10 else tsd(round(seiten))
        aus.append(kopf.format(f"{mal}-fach", seiten,
                               tsd(t["rag"]), oder_strich(t["rag_74"], tsd),
                               tsd(t["alles"]) + stern, tsd(round(t["cache"])) + stern))
        e = {k: euro_am_tag(v) for k, v in t.items()}
        e["rag_74"] = euro_am_tag(t["rag_74"], ANTWORT_TOKENS + PRUEF_ANTWORT)
        werte = [oder_strich(e[k], geld) + (stern if k in ("alles", "cache") else "")
                 for k in ("rag", "rag_74", "alles", "cache")]
        euro.append(kopf.format(f"{mal}-fach", "", *werte))
    return aus + euro + [
        f"* passt in kein Fenster bis {tsd(fenster)} Tokens",
        f"Annahmen: {tsd(FRAGEN_AM_TAG)} Fragen am Tag, je {ANTWORT_TOKENS} "
        f"Antwort-Tokens; {preis(PREIS_PROMPT)} € je Million",
        f"Prompt-Tokens, {preis(PREIS_ANTWORT)} € je Million Antwort-Tokens (ausgedacht); "
        f"{tsd(ZEICHEN_JE_SEITE)} Zeichen je Seite.",
        f"RAG 7.4: alle Aufrufe je Frage, dazu {PRUEF_ANTWORT} Antwort-Tokens der "
        "Prüfschritte (gemessen).",
        "Cache: gleicher Anfang zu einem Zehntel, nur ab einer Mindestlänge und solange "
        "der",
        "Anbieter ihn hält; das erste Schreiben kostet oft mehr (6.5)."]


def main(argv=None):
    teile = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    teile.add_argument("--bis", type=int, default=STUFEN[-1][0],
                       help="nur Stufen bis zu so vielen Tokens (14000 bei 16 GB)")
    teile.add_argument("--laeufe", type=int, default=2, help="der zweite Lauf absteigend")
    teile.add_argument("--rechnung", action="store_true", help="nur rechnen, ohne Modell")
    args = teile.parse_args(argv)
    if args.rechnung:
        print("\n".join(rechnung(handbuch_zeichen())))
        return
    base = ollama_url(os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1"))
    modell = os.environ.get("LLM_MODEL", "qwen3:8b")
    handbuch, fuell = texte()
    zeilen = messe(modell, base, handbuch, fuell, stufen_bis(args.bis), args.laeufe)
    print("\n".join(tabelle(zeilen)))


if __name__ == "__main__":
    main()
