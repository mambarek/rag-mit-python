# /// script
# requires-python = ">=3.12"
# dependencies = ["openai==3.62.2", "python-dotenv==1.2.4", "tokenizers==0.23.3"]
# ///
"""Fünf Begriffe am eigenen Modell (Lektion 1.3).

Aufruf: uv run 01-setup/begriffe.py tokens
        (oder fenster, temperatur, stichtag, halluzination)
"""
import json
import os
import sys
import textwrap
from pathlib import Path

from dotenv import load_dotenv
from openai import BadRequestError, OpenAI
from tokenizers import Tokenizer

DATEI = Path(__file__).parent.parent / "handbuch" / "urlaub.md"
FRAGE = "Wie viele Urlaubstage habe ich?"
REGEL = "Antworte nur mit einer Zahl."
KURZ = "Antworte auf Deutsch in einem kurzen Satz."


def verbinden():
    load_dotenv()  # liest .env, falls vorhanden; schon gesetzte Variablen gelten weiter
    return OpenAI(
        base_url=os.environ["LLM_BASE_URL"],
        api_key=os.environ.get("LLM_API_KEY", "lokal"),
    )


def lade_tokenizer():
    """Der Tokenizer von qwen3; lädt beim ersten Mal rund 11 MB von Hugging Face."""
    return Tokenizer.from_pretrained("Qwen/Qwen3-8B")


def frage(client, text, system=None, temperatur=0.0, **weiteres):
    """Eine Anfrage. Gibt die Antwort zurück und wie viele Tokens der Server gelesen hat."""
    nachrichten = [{"role": "system", "content": system}] if system else []
    antwort = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=nachrichten + [{"role": "user", "content": text}],
        temperature=temperatur,
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
        **weiteres,
    )
    gelesen = antwort.usage.prompt_tokens if antwort.usage else 0
    return (antwort.choices[0].message.content or "").strip(), gelesen


def zaehle(client, text):
    """Nur zählen: Der Server liest den Text und schreibt ein einziges Token."""
    _, gelesen = frage(client, text, max_tokens=1)
    return gelesen


def zerlege(tokenizer, text):
    """Die Tokens als lesbare Stücke, ohne das Leerzeichen am Anfang."""
    ids = tokenizer.encode(text, add_special_tokens=False).ids
    return [tokenizer.decode([i]).strip() for i in ids]


def zahl(n):
    return f"{n:,}".replace(",", ".")


def kuerze(text, breite=76, zeilen=2):
    """Lange Antworten auf zwei Zeilen; was fehlt, zeigt das Zeichen …"""
    teile = textwrap.wrap(" ".join(text.split()), breite)
    if len(teile) <= zeilen:
        return "\n".join(teile)
    return "\n".join(teile[: zeilen - 1] + [teile[zeilen - 1] + " …"])


def zeige(antwort):
    print(textwrap.indent(kuerze(antwort), "  "))


def tokens(client, tokenizer):
    print("Zerlegt mit dem Tokenizer von qwen3:")
    for text in (FRAGE, "How many vacation days do I have?", "Reisekostenabrechnung"):
        stuecke = zerlege(tokenizer, text)
        woerter = len(text.split())
        print(text)
        print("  " + " | ".join(stuecke))
        print(f"  {woerter} {'Wort' if woerter == 1 else 'Wörter'}, {len(stuecke)} Tokens")
    mit, ohne = zaehle(client, FRAGE), zaehle(client, "")
    print(f"Der Server zählt {mit} mit der Frage, {ohne} ohne: {mit - ohne} Tokens")


def fenster(client, tokenizer):
    inhalt = DATEI.read_text(encoding="utf-8")
    print("Regel am Anfang:", REGEL)
    for mal in (1, 10):
        system = REGEL + "\n\n" + "\n\n".join([inhalt] * mal)
        text = len(tokenizer.encode(system + FRAGE, add_special_tokens=False).ids)
        try:
            antwort, gelesen = frage(client, FRAGE, system=system)
        except BadRequestError as fehler:
            print(f"urlaub.md {mal}-mal: Text {zahl(text)} Tokens")
            print("  Der Server lehnt den Prompt ab:")
            zeige(str(fehler))
            continue
        print(f"urlaub.md {mal}-mal: Text {zahl(text)} Tokens, verarbeitet {zahl(gelesen)}")
        zeige(antwort)
        if mal == 10 and gelesen >= text:
            print("  (nicht gekürzt: Dein Kontextfenster ist größer als 4.096 Tokens.)")


def temperatur(client):
    bitte = "Schlag einen Namen für einen Wissensassistenten vor. Nur den Namen."
    for wert in (1.0, 0.0):
        print(f"Temperatur {wert:g}:")
        namen = []
        for nr in range(1, 9):
            name, _ = frage(client, bitte, system=KURZ, temperatur=wert)
            namen.append(name)
            print(f"  {nr}  {kuerze(name, zeilen=1)}")
        print(f"  verschieden: {len(set(namen))} von 8")


def stichtag(client):
    for text in ("Welche ist die neueste stabile Python-Version?",
                 "Bis wann reichen deine Trainingsdaten?",
                 "Welches Jahr haben wir?"):
        antwort, _ = frage(client, text, system=KURZ)
        print(text)
        zeige(antwort)


def halluzination(client):
    text = "Was macht die Funktion os.path.ensure_tree in Python?"
    print(text)
    print(f"Mit der Regel „{KURZ}“:")
    zeige(frage(client, text, system=KURZ)[0])
    print("Ohne Systemnachricht:")
    zeige(frage(client, text)[0])


def hinweise(befehl, umgebung):
    """Was bei dir anders aussehen kann als im Video."""
    modell = umgebung.get("LLM_MODEL", "")
    liste = []
    if befehl in ("tokens", "fenster") and not modell.startswith("qwen3"):
        liste.append("Hinweis: Gezählt wird mit dem Tokenizer von qwen3, "
                     "dein Modell zählt anders.")
    if modell.startswith("qwen3") and "LLM_EXTRA_BODY" not in umgebung:
        liste.append("Hinweis: Ohne LLM_EXTRA_BODY denkt qwen3 vor jeder Antwort "
                     "(siehe README und .env.example).")
    return liste


BEFEHLE = {
    "tokens": tokens,
    "fenster": fenster,
    "temperatur": temperatur,
    "stichtag": stichtag,
    "halluzination": halluzination,
}


def main(argv):
    if len(argv) != 1 or argv[0] not in BEFEHLE:
        print("Aufruf: uv run 01-setup/begriffe.py " + " | ".join(BEFEHLE), file=sys.stderr)
        sys.exit(2)
    name = argv[0]
    client = verbinden()
    for hinweis in hinweise(name, os.environ):
        print(hinweis)
    if name in ("tokens", "fenster"):
        BEFEHLE[name](client, lade_tokenizer())
    else:
        BEFEHLE[name](client)


if __name__ == "__main__":
    main(sys.argv[1:])
