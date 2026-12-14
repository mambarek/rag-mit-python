"""Lektion 4.10: Kontextsätze erzeugen (Contextual Retrieval).

Ein Sprachmodell liest die Umgebung eines Stücks und schreibt ein bis zwei Sätze, die das
Stück einordnen. Dieser Kontextsatz steht dann beim Suchen vor dem Stück, auf Wunsch auch
beim Liefern.

Mitgeliefert: kontexte.jsonl mit den Kontextsätzen der 194 Stücke von Struktur 512,
automatisch erzeugt am 14.12.2026 mit qwen3:8b über Ollama und nicht von Hand geprüft;
einzelne sind schwach. Statt des Stücks steht dort nur seine Prüfsumme: Ändert sich ein
Gesetz, merkt lies_kontexte(), dass die Sätze nicht mehr passen. Dann neu erzeugen.

Aufruf:
  uv run python kontextsaetze.py beispiele   # vier Kontextsätze aus kontexte.jsonl
  uv run python kontextsaetze.py zeigen      # drei Stücke live erzeugen, schreibt nichts
  uv run python kontextsaetze.py erzeugen    # alle 194, eigene Datei je Modell (LLM_*)
"""
import hashlib
import json
import os
import re
import sys
import textwrap
import time
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

import einheiten as E  # hängt auch den Ordner aus 4.9 an sys.path
from zerlegen import n_tok

HIER = Path(__file__).resolve().parent
MITGELIEFERT = HIER / "kontexte.jsonl"
UMGEBUNG = 2000  # Tokens Umgebung: der Prompt passt in ein Kontextfenster von 4.096

SYSTEM = "Du bereitest Stücke aus deutschen Gesetzen für eine Suche auf."
# Zuerst das Dokument, dann das Stück: Bei gleichem Anfang kann ein Anbieter den Prompt
# zwischenspeichern (Prompt-Caching). Mit der Umgebung je Stück ist der Anfang nie gleich.
AUFGABE = """<dokument>
{dokument}
</dokument>
Dieses Stück stammt aus dem Dokument oben:
<stueck>
{stueck}
</stueck>
Ordne das Stück in ein bis zwei kurzen Sätzen in das Dokument ein, damit man es \
bei einer Suche besser findet.
Antworte nur mit diesen Sätzen."""

# Live-Lauf: die ersten drei Stücke des NachwG, dieselben wie in werkzeuge.py kontext
ZEIGEN = (("nachwg.md", 0), ("nachwg.md", 1), ("nachwg.md", 2))
# aus kontexte.jsonl: drei gute (MuSchG § 3, ArbZG § 4, EntgFG § 3a) und ein schwacher
# (KSchG § 8: wiederholt nur das Stück und nennt es „Stück 8“)
BEISPIELE = (("muschg_2018.md", 4), ("arbzg.md", 3), ("entgfg.md", 3), ("kschg.md", 9))


def stuecke(texte: dict) -> list[tuple[str, int, str, str]]:
    """(Datei, Nummer, Kopfzeile, Rumpf) der Stücke von Struktur 512, wie einheiten.py."""
    return [(q, nr, t.kopf, t.text) for q, text in texte.items()
            for nr, t in enumerate(E.paragraphen(text, 512))]


def umgebung(text: str, stueck: str, grenze=UMGEBUNG) -> str:
    """Die Zeilen um das Stück, abwechselnd eine davor und eine danach, solange sie in die
    Grenze passen. Passt eine Zeile nicht, ist auf dieser Seite Schluss: keine Lücken. Die
    Gesetzeszeile steht immer vorn."""
    zeilen = text.splitlines()
    gesetz = next(z for z in zeilen if z.startswith("# "))
    worte = stueck.split()
    # das ganze Stück, Wort für Wort, mit beliebigem Leerraum dazwischen: Paragraphen mit
    # gleichem Anfang (MuSchG § 4 bis § 6) werden so nicht verwechselt
    fund = re.search(r"\s+".join(map(re.escape, worte)), text)
    if not fund:
        raise ValueError(f"Stück nicht gefunden: {' '.join(worte[:8])}")
    a = text.count("\n", 0, fund.start())  # erste Zeile des Stücks
    b = text.count("\n", 0, fund.end())    # letzte Zeile
    tokens = sum(n_tok(z) for z in zeilen[a:b + 1])
    if tokens > grenze:  # das Stück allein ist schon zu lang
        return f"{gesetz}\n…\n{stueck}"
    oben, unten, weiter_oben, weiter_unten = a - 1, b + 1, True, True
    while weiter_oben or weiter_unten:
        if weiter_oben:
            if oben >= 0 and tokens + n_tok(zeilen[oben]) <= grenze:
                tokens, oben = tokens + n_tok(zeilen[oben]), oben - 1
            else:
                weiter_oben = False
        if weiter_unten:
            if unten < len(zeilen) and tokens + n_tok(zeilen[unten]) <= grenze:
                tokens, unten = tokens + n_tok(zeilen[unten]), unten + 1
            else:
                weiter_unten = False
    teil = "\n".join(zeilen[oben + 1:unten])
    return teil if oben < 0 else f"{gesetz}\n…\n{teil}"


def pruefsumme(stueck: str) -> str:
    """Die ersten 12 Zeichen von SHA-1: ändert sich das Stück, ändert sich die Summe."""
    return hashlib.sha1(stueck.encode("utf-8")).hexdigest()[:12]


def kontextsatz(client, modell: str, extra: dict, dokument: str, stueck: str):
    """Ein Aufruf des Sprachmodells → (Kontextsatz, Sekunden)."""
    start = time.time()
    antwort = client.chat.completions.create(
        model=modell, temperature=0, max_tokens=200, extra_body=extra,
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user",
                   "content": AUFGABE.format(dokument=dokument, stueck=stueck)}])
    wahl = antwort.choices[0]
    # falls das Modell nachdenkt: das Nachdenken weg, auch wenn es nicht fertig wurde
    text = re.sub(r"<think>.*?(</think>|$)", "", wahl.message.content or "", flags=re.S)
    satz = " ".join(text.split())
    if not satz:
        raise RuntimeError(f"Leere Antwort von {modell}. Denkt es nach? Dann in .env "
                           "LLM_EXTRA_BODY setzen (README).")
    if wahl.finish_reason == "length":  # bei max_tokens abgeschnitten: sichtbar machen
        satz += " …"
    return satz, time.time() - start


def lies_kontexte(datei: Path, texte: dict) -> dict[tuple[str, int], str]:
    """(Datei, Nummer) → Kontextsatz. Bricht ab, wenn ein Satz nicht mehr zu seinem Stück
    passt oder ein Stück keinen hat."""
    summen = {(q, nr): pruefsumme(rumpf) for q, nr, _, rumpf in stuecke(texte)}
    kontexte = {}
    for zeile in datei.read_text(encoding="utf-8").splitlines():
        z = json.loads(zeile)
        if summen.get((z["quelle"], z["nr"])) != z["pruefsumme"]:
            raise SystemExit(f"{datei.name}: Der Kontextsatz für {z['quelle']} "
                             f"Nr. {z['nr']} passt nicht mehr zum Stück. Neu erzeugen: "
                             "kontextsaetze.py erzeugen")
        kontexte[z["quelle"], z["nr"]] = z["kontext"]
    fehlen = sorted(summen.keys() - kontexte.keys())
    if fehlen:
        q, nr = fehlen[0]
        raise SystemExit(f"{datei.name}: Für {q} Nr. {nr} fehlt der Kontextsatz (fehlend "
                         f"insgesamt: {len(fehlen)}). Neu erzeugen: "
                         "kontextsaetze.py erzeugen")
    return kontexte


def dateiname(modell: str) -> str:
    """„qwen3:8b“ → „kontexte_qwen3-8b.jsonl“: eine eigene Datei je Modell."""
    return "kontexte_" + re.sub(r"[^A-Za-z0-9.]+", "-", modell).strip("-") + ".jsonl"


def sprachmodell():
    """Client, Modell und Zusatzangaben aus LLM_* (Datei .env), wie in 3.3."""
    from openai import OpenAI

    load_dotenv()
    if not (os.getenv("LLM_BASE_URL") and os.getenv("LLM_MODEL")):
        raise SystemExit("LLM_BASE_URL und LLM_MODEL fehlen: bitte in .env eintragen "
                         "(README).")
    client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                    api_key=os.environ.get("LLM_API_KEY", "lokal"))
    extra = json.loads(os.environ.get("LLM_EXTRA_BODY", "{}"))
    return client, os.environ["LLM_MODEL"], extra


def erzeugen(texte: dict, client, modell: str, extra: dict, ziel: Path,
             ausgabe=print) -> int:
    """Kontextsätze für alle Stücke nach ziel, Zeile für Zeile. Nach einem Abbruch geht es
    mit den fehlenden weiter; Sätze eines anderen Modells werden nie gemischt."""
    fertig = set()
    if ziel.exists():
        for z in map(json.loads, ziel.read_text(encoding="utf-8").splitlines()):
            if z["modell"] != modell:
                raise SystemExit(f"{ziel.name} enthält Sätze von {z['modell']}, nicht von "
                                 f"{modell}. Bitte eine eigene Datei nehmen.")
            fertig.add((z["quelle"], z["nr"]))
    neu = 0
    with ziel.open("a", encoding="utf-8") as aus:
        for q, nr, kopf, rumpf in stuecke(texte):
            if (q, nr) in fertig:
                continue
            dokument = umgebung(texte[q], rumpf)
            satz, sekunden = kontextsatz(client, modell, extra, dokument, rumpf)
            aus.write(json.dumps({"quelle": q, "nr": nr, "pruefsumme": pruefsumme(rumpf),
                                  "kontext": satz, "modell": modell,
                                  "erzeugt": date.today().isoformat()},
                                 ensure_ascii=False) + "\n")
            aus.flush()  # gleich ans Betriebssystem: ein Programmabbruch verliert nichts
            neu += 1
            ausgabe(f"{q:16}{nr:4}{sekunden:6.1f} s  {satz[:52]}")
    return neu


# ---------- Befehle ----------
def bloecke(texte: list[str], hoechstens=8, breite=86) -> list[str]:
    """Jeder Text umbrochen; ist alles zusammen zu lang, wird der längste gekürzt („…“)."""
    umbrochen = [textwrap.wrap(t, breite) for t in texte]
    while sum(map(len, umbrochen)) > hoechstens:
        b = max(umbrochen, key=len)
        b[-2:] = [textwrap.shorten(" ".join(b[-2:]), breite, placeholder=" …")]
    return [z for b in umbrochen for z in b]


def befehl_beispiele(texte: dict) -> list[str]:
    kontexte = lies_kontexte(MITGELIEFERT, texte)
    koepfe = {(q, nr): kopf for q, nr, kopf, _ in stuecke(texte)}
    return bloecke([f"{E.kurz(koepfe[s])}: {kontexte[s]}" for s in BEISPIELE])


def zeigen(texte: dict, client, modell: str, extra: dict) -> list[str]:
    """Drei Stücke live; schreibt nichts."""
    alle = {(q, nr): (kopf, rumpf) for q, nr, kopf, rumpf in stuecke(texte)}
    zeilen = []
    for q, nr in ZEIGEN:
        kopf, rumpf = alle[q, nr]
        dokument = umgebung(texte[q], rumpf)
        satz, sekunden = kontextsatz(client, modell, extra, dokument, rumpf)
        zeilen.append(f"{E.kurz(kopf)} ({sekunden:.1f} s): {satz}")
    return bloecke(zeilen)


def main():
    befehl = sys.argv[1] if len(sys.argv) > 1 else ""
    texte = E.lies_gesetze()
    if befehl == "beispiele":
        print("\n".join(befehl_beispiele(texte)))
    elif befehl == "zeigen":
        print("\n".join(zeigen(texte, *sprachmodell())))
    elif befehl == "erzeugen":
        client, modell, extra = sprachmodell()
        ziel = HIER / dateiname(modell)
        neu = erzeugen(texte, client, modell, extra, ziel)
        print(f"{neu} Kontextsätze neu in {ziel.name}")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
