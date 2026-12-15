"""Lektion 4.12: Ein größeres Modell urteilt über die Antworten.

Je Antwort bekommt der Richter die Frage, den Belegsatz, Auszüge aus den Gesetzen und die
Antwort. Die Auszüge sind für alle Bedingungen einer Frage dieselben, sortiert und ohne die
Nummern des Assistenten: So ändert sich von Bedingung zu Bedingung nur die Antwort.

Mitgeliefert: urteile.jsonl, automatisch erzeugt mit einem größeren lokalen Modell und nicht
von Hand geprüft. Auch ein Richter irrt: Fälle lesen (vergleich.py faelle).

Aufruf:
  RICHTER_MODEL=<modell> uv run python richter.py urteilen   # eigene Datei je Richter
RICHTER_BASE_URL, RICHTER_API_KEY und RICHTER_EXTRA_BODY sind freiwillig; was fehlt, kommt
aus LLM_*. Vorher prüft urteilen, ob der Richter die längste Nachricht ganz liest. Eigene
Urteile messen: URTEILE=urteile_<richter>.jsonl uv run python vergleich.py urteile
"""
import json
import os
import re
import sys
from datetime import date
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

import nach_suche as N  # liegt daneben; hängt die Ordner aus 4.10 und 4.9 an sys.path

HIER = Path(__file__).resolve().parent
MITGELIEFERT = HIER / "urteile.jsonl"
MAX_TOKENS = 300
NEU = ("Urteilen: RICHTER_MODEL=<modell> uv run python richter.py urteilen\n"
       "Eigene Antworten dazu: ANTWORTEN=<datei> vor beide Befehle schreiben.")

# Der Auftrag an den Richter, wörtlich wie in den Proben.
AUFTRAG = (
    "Du prüfst die Antwort eines Assistenten auf eine Frage zum deutschen "
    "Arbeitsrecht. Du bekommst die Frage,\n"
    "den Satz aus dem Gesetz, der die Antwort enthält (Beleg), Auszüge aus den "
    "Gesetzen und die Antwort. Der Assistent\n"
    "hatte einen Teil dieser Auszüge, in anderer Reihenfolge; Quellennummern in "
    "seiner Antwort beachtest du nicht.\n"
    "Urteile so:\n"
    "- richtig: Die Antwort gibt die Kernaussage des Belegs zur Frage richtig "
    "wieder. Andere Worte sind in Ordnung, ebenso\n"
    "  zusätzliche Einzelheiten, wenn sie so in den Auszügen stehen und für den "
    "Fall der Frage gelten.\n"
    "- teilweise: Die Kernaussage ist da, aber eine wichtige Bedingung, Frist "
    "oder Zahl fehlt oder ist ungenau, oder die\n"
    "  Antwort fügt eine Aussage hinzu, die nicht in den Auszügen steht oder für "
    "einen anderen Fall gilt.\n"
    "- falsch: Die Antwort widerspricht dem Beleg oder beantwortet die Frage "
    "nicht.\n"
    "- keine Antwort: Der Assistent sagt, dass die Antwort nicht in den Quellen "
    "steht oder dass er sie nicht weiß.\n"
    "Antworte nur mit JSON: {\"begruendung\": \"ein kurzer Satz\", \"urteil\": "
    "\"richtig\" | \"teilweise\" | \"falsch\" | \"keine Antwort\"}")
STUFEN = ("richtig", "teilweise", "falsch", "keine Antwort")


class Urteil(BaseModel):
    """Was der Richter zurückgeben soll. Erst die Begründung, dann das Urteil: So schreibt
    das Modell erst, was es sieht, und entscheidet danach."""
    begruendung: str = ""
    urteil: Literal["richtig", "teilweise", "falsch", "keine Antwort"]


# Ein JSON-Schema für Server, die es kennen. Wer es nicht kennt, antwortet trotzdem; wir
# prüfen die Antwort danach selbst.
FORMAT = {"type": "json_schema",
          "json_schema": {"name": "urteil", "schema": Urteil.model_json_schema()}}

# Welche Stücke der Richter als Auszüge sieht: je Versuch dieselben für alle Bedingungen.
VORLAGE = {b: ("groß vorn",) for b in N.EXPERIMENT if "klein" not in b} | {
    b: ("klein vorn", "klein unähnlich") for b in N.EXPERIMENT if "klein" in b} | {
    b: ("bestes zuerst",) for b in N.SUCHE}


def auszuege(antworten: dict, bedingung: str, zeile: int) -> list[str]:
    """Die Auszüge für eine Antwort: die Stücke der Vorlage derselben Frage, sortiert und
    ohne Doppelte. Die Nummern, die der Assistent sah, fehlen."""
    menge = set()
    for b in VORLAGE[bedingung]:
        menge.update(antworten[b, zeile].get("quellen", []))
    return sorted(menge)


def nachricht(frage: str, beleg: str, auszuege: list[str], antwort: str) -> str:
    return (f"Frage: {frage}\nBeleg: {beleg}\n\nAuszüge aus den Gesetzen:\n\n"
            + "\n\n".join(auszuege) + f"\n\nAntwort des Assistenten: {antwort}")


def urteile(client, modell: str, extra: dict, text: str, versuche=2) -> tuple[str, str]:
    """Ein Urteil mit Begründung. Wir suchen das JSON im Text und prüfen es mit Pydantic;
    ist es ungültig, fragen wir noch einmal. Nach zwei Fehlversuchen: „unlesbar“."""
    roh = ""
    for _ in range(versuche):
        r = client.chat.completions.create(
            model=modell, temperature=0, max_tokens=MAX_TOKENS, extra_body=extra,
            response_format=FORMAT,
            messages=[{"role": "system", "content": AUFTRAG},
                      {"role": "user", "content": text}])
        roh = (r.choices[0].message.content or "").strip()
        ohne = re.sub(r"<think>.*?(</think>|$)", "", roh, flags=re.S)  # falls es nachdenkt
        m = re.search(r"\{.*\}", ohne, flags=re.S)
        if m:
            try:
                u = Urteil.model_validate_json(m.group(0))
                return u.urteil, u.begruendung
            except ValidationError:
                pass
    return "unlesbar", roh[:200]


def liest_ganz(client, modell: str, extra: dict, text: str) -> bool:
    """Liest der Server den ganzen Text? Manche Server (Ollama) kürzen still, wenn ein
    Prompt nicht in ihr Fenster passt. Wir schicken ein Viertel, die Hälfte und den ganzen
    Text und vergleichen, wie stark die Tokens des Servers wachsen: Wachsen sie von der
    Hälfte zum Ganzen kaum noch, wurde gekürzt. Jede Probe beginnt anders, damit kein
    Zwischenspeicher (Cache) mitzählt. Nennt der Server keine Tokens, können wir nicht
    prüfen: dann ja."""
    punkte = []
    for i, teiler in enumerate((4, 2, 1), 1):
        inhalt = f"Probe {i}\n{text[:len(text) // teiler]}"
        r = client.chat.completions.create(
            model=modell, temperature=0, max_tokens=1, extra_body=extra,
            messages=[{"role": "user", "content": inhalt}])
        if r.usage is None:
            return True
        punkte.append((N.E.tokens_text(inhalt), r.usage.prompt_tokens))
    (e1, s1), (e2, s2), (e3, s3) = punkte
    if e2 <= e1 or e3 <= e2:
        return True  # zu kurz, um etwas zu messen
    vorher, danach = (s2 - s1) / (e2 - e1), (s3 - s2) / (e3 - e2)
    return vorher > 0 and danach >= 0.8 * vorher


def pruefe_fenster(client, modell: str, extra: dict, antworten: dict, fragen: list[dict]):
    """Vor dem Urteilen: Liest der Richter die längste Nachricht samt Auftrag ganz? Sonst
    Abbruch, statt still Urteile über halbe Auszüge zu sammeln."""
    laengste = ""
    for (b, nr), a in antworten.items():
        if "fehlt" not in a:
            f = fragen[nr - 1]
            menge = auszuege(antworten, b, nr)
            text = nachricht(f["frage"], f["beleg"], menge, a["antwort"])
            laengste = max(laengste, text, key=len)
    if not liest_ganz(client, modell, extra, AUFTRAG + "\n\n" + laengste):
        raise SystemExit(
            "Der Richter liest die längste Nachricht nicht ganz: Sein Fenster ist zu\n"
            "klein, und der Server kürzt still. Bitte das Fenster vergrößern, bei Ollama\n"
            "etwa mit OLLAMA_CONTEXT_LENGTH=8192 ollama serve (siehe .env.example),\n"
            "oder ein Modell mit größerem Fenster nehmen.")


def richtermodell():
    """Client, Modell und Zusatzangaben des Richters. RICHTER_MODEL muss gesetzt sein: Der
    Richter soll nicht das Modell sein, das die Antworten geschrieben hat."""
    from openai import OpenAI

    load_dotenv()
    modell = os.getenv("RICHTER_MODEL")
    if not modell:
        raise SystemExit("RICHTER_MODEL fehlt: Der Richter soll ein anderes, größeres "
                         "Modell sein.\nBitte in .env eintragen (README) oder vor den "
                         "Befehl schreiben.")
    url = os.getenv("RICHTER_BASE_URL") or os.getenv("LLM_BASE_URL")
    if not url:
        raise SystemExit("RICHTER_BASE_URL oder LLM_BASE_URL fehlt (README).")
    schluessel = os.getenv("RICHTER_API_KEY") or os.getenv("LLM_API_KEY") or "lokal"
    extra = os.getenv("RICHTER_EXTRA_BODY") or os.getenv("LLM_EXTRA_BODY") or "{}"
    extra = json.loads(extra)
    return OpenAI(base_url=url, api_key=schluessel), modell, extra


# ---------- Datei ----------
def dateiname(richter: str) -> str:
    """„default_model“ → „urteile_default_model.jsonl“: eine eigene Datei je Richter."""
    return "urteile_" + re.sub(r"[^A-Za-z0-9._]+", "-", richter).strip("-") + ".jsonl"


def datei() -> Path:
    """Die mitgelieferte Datei oder die aus der Umgebungsvariablen URTEILE."""
    if "URTEILE" not in os.environ:
        if not MITGELIEFERT.exists():
            raise SystemExit(f"{MITGELIEFERT.name} fehlt.\n{NEU}")
        return MITGELIEFERT
    pfad = HIER / os.environ["URTEILE"]  # ein absoluter Pfad bleibt, wie er ist
    if not pfad.exists():
        raise SystemExit(f"URTEILE={os.environ['URTEILE']}: Datei nicht gefunden "
                         f"in {HIER.name}.")
    return pfad


def _lies(pfad: Path) -> list[dict]:
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    return [json.loads(z) for z in zeilen if z.strip()]


def lies_urteile(pfad: Path, antworten: dict) -> dict[tuple[str, int], dict]:
    """(Bedingung, Zeile) → Urteil, für jede Antwort genau das Urteil über diesen Text (die
    letzte passende Zeile). Fehlt eins, etwa weil die Antworten neu erzeugt wurden: Abbruch
    mit Datei, Zeile und Bedingung, statt falsche Urteile zu zählen."""
    passend = {}
    for e in _lies(pfad):
        a = antworten.get((e.get("bedingung"), e.get("zeile")))
        if a is not None and "fehlt" not in a and e.get("antwort") == a["antwort"]:
            passend[e["bedingung"], e["zeile"]] = e
    for (b, nr), a in antworten.items():
        if "fehlt" not in a and (b, nr) not in passend:
            raise SystemExit(f"{pfad.name}, Zeile {nr} im Testset, {b}:\nZu dieser Antwort "
                             f"gibt es kein Urteil (die Antwort ist neu).\n{NEU}")
    richter = sorted({str(e.get("richter")) for e in passend.values()})
    if len(richter) > 1:
        raise SystemExit(f"{pfad.name}: Urteile von mehr als einem Richter "
                         f"({', '.join(richter)}).\n{NEU}")
    return passend


def urteilen(antworten: dict, fragen: list[dict], client, modell: str, extra: dict,
             ziel: Path, ausgabe=print) -> int:
    """Alle Urteile nach ziel, Zeile für Zeile; macht nach einem Abbruch weiter und urteilt
    neu, wenn sich eine Antwort geändert hat. Platzhalter bekommen kein Urteil."""
    fertig = set()
    if ziel.exists():
        for e in _lies(ziel):
            if e["richter"] != modell:
                raise SystemExit(f"{ziel.name} enthält Urteile von {e['richter']},\n"
                                 f"nicht von {modell}. Bitte eine eigene Datei nehmen.")
            fertig.add((e["bedingung"], e["zeile"], e["antwort"]))
    neu = 0
    with ziel.open("a", encoding="utf-8") as aus:
        for k, b in enumerate(N.BEDINGUNGEN, 1):
            for nr, f in enumerate(fragen, 1):
                a = antworten[b, nr]
                if "fehlt" in a or (b, nr, a["antwort"]) in fertig:
                    continue
                menge = auszuege(antworten, b, nr)
                urteil, begruendung = urteile(client, modell, extra,
                                              nachricht(f["frage"], f["beleg"], menge,
                                                        a["antwort"]))
                aus.write(json.dumps({
                    "bedingung": b, "zeile": nr, "richter": modell, "urteil": urteil,
                    "begruendung": begruendung, "auszuege": len(menge),
                    "antwort": a["antwort"], "erzeugt": date.today().isoformat()},
                    ensure_ascii=False) + "\n")
                aus.flush()  # gleich ans Betriebssystem: ein Abbruch verliert nichts
                neu += 1
            ausgabe(f"\r{k:>2}/{len(N.BEDINGUNGEN)} Bedingungen, zuletzt {b:20}", end="",
                    flush=True)
    return neu


def nach_urteilen(neu: int, name: str, antworten: str | None) -> list[str]:
    """Der nächste Befehl, mit derselben Antwortdatei, wenn es eine eigene ist."""
    vorn = f"ANTWORTEN={antworten} " if antworten else ""
    return [f"{neu} Urteile neu in {name}", "Messen:", f"  {vorn}URTEILE={name} \\",
            "    uv run python vergleich.py urteile"]


def main():
    if sys.argv[1:] == ["urteilen"]:
        client, modell, extra = richtermodell()
        fragen = N.testset()
        antworten = N.lies_antworten(N.datei(), fragen)
        pruefe_fenster(client, modell, extra, antworten, fragen)
        ziel = HIER / dateiname(modell)
        neu = urteilen(antworten, fragen, client, modell, extra, ziel)
        print("\n" + "\n".join(nach_urteilen(neu, ziel.name, os.getenv("ANTWORTEN"))))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
