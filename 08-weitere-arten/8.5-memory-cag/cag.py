"""Neu in 8.5: Cache-Augmented Generation (CAG). Statt zu suchen, steht das ganze Handbuch
der Rolle im Prompt, die Frage am Ende. Den gleichen Anfang rechnet der Server nur einmal.

uv run python cag.py "Wann ist die Kernzeit?" "Gibt es ein Jobticket?"
uv run python cag.py --rolle personal "Wie lange dauert die Probezeit?"
uv run python cag.py --frage-zuerst "Wann ist die Kernzeit?"   die Frage vor dem Handbuch
uv run python cag.py --mal 2 "Wann ist die Kernzeit?"          das Handbuch doppelt
uv run python cag.py --mal 2 --ohne-vorpruefung "Wann …?"      was der Server dann tut
"""
import argparse
import json
import os
import time

from assistent import REGELN, ROLLEN, Assistent, nummeriert
from dokument import lade

KONTEXT = 4096  # Tokens, wie im README für Ollama eingestellt
ANTWORT = 500  # Platz für die Antwort mit Belegen
ZEICHEN_JE_TOKEN = 3.4  # gemessen: 3,46 bei unserem Handbuch mit qwen3; etwas vorsichtiger
GEKUERZT = 0.75  # liest der Server weniger als diesen Teil der Schätzung, hat er gekürzt


def handbuch(rolle="alle", mal=1, geprueft=True):
    """Alle Stücke, die die Rolle lesen darf, in der Reihenfolge der Dateien. Hier, und
    nur hier, wirken die Rechte. Mit Prüfung fehlen die Stücke in Quarantäne, wie bei der
    Suche."""
    stuecke = [s for s in lade(geprueft=geprueft) if s.zugriff in ROLLEN[rolle]]
    return stuecke * mal  # mal=2 nur, um zu sehen, was passiert, wenn es nicht passt


def schaetze(text):
    """Grobe Zahl der Tokens, ohne das Modell zu fragen."""
    return round(len(text) / ZEICHEN_JE_TOKEN)


def pruefe_laenge(quellen):
    """Vorher: Passt alles in den Kontext, mit Platz für die Antwort? Sonst nicht fragen."""
    geschaetzt = schaetze(REGELN + quellen)
    if geschaetzt + ANTWORT > KONTEXT:
        raise SystemExit(f"Passt nicht in den Kontext: geschätzt {geschaetzt} Tokens und "
                         f"{ANTWORT} für die Antwort, Kontext {KONTEXT}. Nimm die Suche.")
    return geschaetzt


def anfang(quellen):
    """Was vor jeder Frage gleich ist. Genau so beginnt die Nachricht in frage_modell."""
    return f"Quellen:\n\n{quellen}\n\nFrage: "


def aus_cache(verbrauch):
    """Wie viele Tokens der Server nicht neu gerechnet hat. Manche melden es nicht."""
    details = verbrauch.prompt_tokens_details
    return (details.cached_tokens or 0) if details else 0


def ein_token(assistent, nachricht):
    """Den Prompt einlesen lassen und nach einem Token aufhören. Misst nur das Einlesen."""
    beginn = time.perf_counter()
    antwort = assistent.client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": REGELN},
                  {"role": "user", "content": nachricht}],
        max_tokens=1,
        temperature=0,
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
    )
    return antwort.usage, time.perf_counter() - beginn


def vorwaermen(assistent, quellen, geschaetzt):
    """Einmal den Anfang schicken. Danach liegt er im Cache des Servers.
    Meldet der Server viel weniger Tokens als geschätzt, hat er still gekürzt."""
    verbrauch, sekunden = ein_token(assistent, anfang(quellen))
    if verbrauch.prompt_tokens < GEKUERZT * geschaetzt:
        raise SystemExit(f"Gekürzt: Der Server hat nur {verbrauch.prompt_tokens} von "
                         f"geschätzt {geschaetzt} Tokens gelesen. Oder dein Modell zählt "
                         "anders: dann ZEICHEN_JE_TOKEN anpassen.")
    return verbrauch.prompt_tokens, sekunden


def beantworte(assistent, frage, quellen):
    """Eine Frage mit dem ganzen Handbuch. entscheide wie bisher, dazu Zeit und Cache."""
    beginn = time.perf_counter()
    text, _ = assistent.entscheide(frage, quellen)
    verbrauch = assistent.verbrauch
    return (text, time.perf_counter() - beginn, verbrauch.prompt_tokens,
            aus_cache(verbrauch))


def frage_zuerst(assistent, frage, quellen):
    """Zum Vergleich: die Frage vor dem Handbuch. Gleich bleiben nur die Regeln davor."""
    verbrauch, sekunden = ein_token(assistent, f"Frage: {frage}\n\nQuellen:\n\n{quellen}")
    return sekunden, verbrauch.prompt_tokens, aus_cache(verbrauch)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("fragen", nargs="+")
    parser.add_argument("--rolle", choices=ROLLEN, default="alle")
    parser.add_argument("--mal", type=int, default=1, help="das Handbuch so oft")
    parser.add_argument("--frage-zuerst", action="store_true")
    parser.add_argument("--ohne-vorpruefung", action="store_true", help="nur zum Zeigen")
    args = parser.parse_args()
    assistent = Assistent(mit_suche=False)  # die Rechte wirken in handbuch()
    stuecke = handbuch(args.rolle, args.mal)
    quellen = nummeriert(stuecke)
    if args.ohne_vorpruefung:
        geschaetzt = schaetze(REGELN + quellen)
    else:
        geschaetzt = pruefe_laenge(quellen)
    print(f"Rolle {args.rolle}: {len(stuecke)} Stücke, geschätzt {geschaetzt} Tokens, "
          f"Kontext {KONTEXT}")
    if args.frage_zuerst:
        for frage in args.fragen:
            sekunden, tokens, cache = frage_zuerst(assistent, frage, quellen)
            print(f"\nFrage zuerst: {frage}\n  eingelesen in {sekunden:.1f} s, "
                  f"{cache} von {tokens} Tokens aus dem Cache")
        return
    tokens, sekunden = vorwaermen(assistent, quellen, geschaetzt)
    print(f"Vorwärmen: {sekunden:.1f} s, {tokens} Tokens im Prompt")
    for frage in args.fragen:
        text, sekunden, tokens, cache = beantworte(assistent, frage, quellen)
        print(f"\nFrage: {frage}\n  {sekunden:.1f} s, {cache} von {tokens} Tokens aus dem "
              f"Cache\n  Antwort: {text}")


if __name__ == "__main__":
    main()
