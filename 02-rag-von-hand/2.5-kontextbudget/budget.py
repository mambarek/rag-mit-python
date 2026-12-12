# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "sentence-transformers==6.3.0", "openai==3.62.2",
#                 "python-dotenv==1.2.4", "tokenizers==0.23.3"]
# ///
"""Tokens zählen und das Kontextbudget rechnen (Lektion 2.5).

Aufruf in diesem Ordner: uv run budget.py zaehlen "Deine Frage"
                         (oder stuecke, zeit, zu-lang, budget)
"""
import json
import os
import statistics
import sys
import textwrap
import time
import urllib.request
from pathlib import Path

# Python sucht Module in den Ordnern von sys.path. Wir hängen den Ordner aus 2.4 hinten an
# und nehmen den Assistenten von dort, unverändert.
sys.path.append(str(Path(__file__).resolve().parent.parent / "2.4-antwort"))
from laden import lade  # noqa: E402  (Import erst nach der Zeile oben)
from rag import REGELN, baue_prompt, suche  # noqa: E402

ORDNER = Path(__file__).resolve().parents[2] / "handbuch"
AUSGENOMMEN = {"einkauf.md"}  # enthält einen eingeschleusten Text, Thema von Lektion 5.3
FENSTER = 4096  # so stellt das README Ollama ein; gilt, wenn der Server nichts sagt
RESERVE = 1500  # Platz für eine lange Antwort
MARKE = "<<< Hier ist das Fenster voll >>>"
BREITE = 86  # Zeichen je Zeile, damit im Terminal der Aufnahme nichts umbricht
AUSFUEHRLICH = REGELN.replace("Antworte in höchstens zwei kurzen Sätzen.",
                              "Antworte ausführlich.")
assert AUSFUEHRLICH != REGELN, "Die letzte Regel in rag.py hat sich geändert."
LANGE_FRAGE = ("Erkläre ausführlich alle Regeln zu Urlaub, Reisen, Arbeitszeit, Technik "
               "und Weiterbildung, jede einzeln mit allen Zahlen.")
BEISPIEL = "Wie viele Urlaubstage habe ich?"
# andere Themen als BEISPIEL, sonst kommt der Anfang aus dem Cache des Servers
ZEIT_FRAGEN = ["Wie buche ich einen Besprechungsraum?",
               "Wer zahlt meine Bahnfahrt zur Konferenz?",
               "Wie bekomme ich einen neuen Laptop?",
               "Darf ich von zu Hause arbeiten?"]


def punkt(zahl):
    """4096 -> „4.096“, wie man Zahlen auf Deutsch schreibt."""
    return f"{zahl:,}".replace(",", ".")


def verbinden():
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()  # Variablen aus .env (Lektion 1.2)
    return OpenAI(base_url=os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1"),
                  api_key=os.environ.get("LLM_API_KEY", "lokal"))


def lade_tokenizer():
    """Der Tokenizer von qwen3, aus Lektion 1.3 schon auf deinem Rechner."""
    from tokenizers import Tokenizer

    return Tokenizer.from_pretrained("Qwen/Qwen3-8B")


def lade_tokenizer_embedding():
    """Der Tokenizer von bge-m3, dem Embedding-Modell aus Lektion 2.2."""
    from tokenizers import Tokenizer

    return Tokenizer.from_pretrained("BAAI/bge-m3")


def lade_embed():
    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")
    return lambda texte: modell.encode(texte, normalize_embeddings=True)


def abschnitte():
    return [a for a in lade(ORDNER) if a.quelle not in AUSGENOMMEN]


def zaehle(tokenizer, text):
    """So viele Tokens hat der Text, ohne Sonder-Tokens am Anfang oder Ende."""
    return len(tokenizer.encode(text, add_special_tokens=False).ids)


def anfrage(client, regeln, prompt, **weiteres):
    return client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": regeln},
                  {"role": "user", "content": prompt}],
        temperature=0,
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
        **weiteres,
    )


def miss_rahmen(client, tokenizer, regeln):
    """Der Rahmen der Chat-Vorlage: was der Server mehr zählt als unsere Texte."""
    gelesen = anfrage(client, regeln, "x", max_tokens=1).usage.prompt_tokens
    return gelesen - zaehle(tokenizer, regeln) - zaehle(tokenizer, "x")


def lies_fenster():
    """Fragt Ollama, wie groß das Fenster des geladenen Modells ist (wie `ollama ps`).
    Andere Server kennen diese Adresse nicht; dann kommt None."""
    basis = os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1").removesuffix("/v1")
    try:
        with urllib.request.urlopen(basis + "/api/ps", timeout=5) as antwort:
            modelle = json.load(antwort)["models"]
    except (OSError, ValueError, KeyError):
        return None
    for m in modelle:
        if m.get("name") == os.environ.get("LLM_MODEL"):
            return m.get("context_length")
    return None


def fenster():
    gross = lies_fenster()
    if gross is None:
        print("Hinweis: Der Server nennt kein Fenster; "
              f"angenommen {punkt(FENSTER)} Tokens.")
        return FENSTER
    return gross


def prompt_tokens(tokenizer, regeln, prompt, rahmen):
    return zaehle(tokenizer, regeln) + zaehle(tokenizer, prompt) + rahmen


def quelle(n, a):
    """Ein Quellenblock, genau wie baue_prompt in rag.py ihn schreibt."""
    return f"[{n}] {a.quelle} – {a.titel}\n{a.text}"


def teile(tokenizer, regeln, frage, treffer):
    """Tokens je Teil. „Rest“ sind Überschrift und Leerzeilen, damit die Summe stimmt."""
    quellen = [zaehle(tokenizer, quelle(n, a)) for n, (_, a) in enumerate(treffer, 1)]
    fragezeile = zaehle(tokenizer, f"Frage: {frage}")
    rest = zaehle(tokenizer, baue_prompt(frage, treffer)) - sum(quellen) - fragezeile
    return {"Regeln": zaehle(tokenizer, regeln), "Quellen": quellen,
            "Frage": fragezeile, "Rest": rest}


def fuelle(tokenizer, regeln, frage, treffer, grenze, rahmen):
    """Nimmt die Treffer der Reihe nach, solange der ganze Prompt in die Grenze passt."""
    gewaehlt = []
    for t in treffer:
        prompt = baue_prompt(frage, gewaehlt + [t])
        if prompt_tokens(tokenizer, regeln, prompt, rahmen) > grenze:
            break
        gewaehlt.append(t)
    return gewaehlt, treffer[len(gewaehlt):]


def verdraengt(tokenizer, regeln, frage, treffer, groesse, behalten=4):
    """Welche Quellen ganz verloren gehen, wenn das Fenster während der Antwort voll ist.
    So steht es im Log von Ollama 0.40: Die ersten `behalten` Tokens bleiben, von den
    übrigen wird die ältere Hälfte verworfen. Gerechnet ab Position 0 des Prompts:
    3 Tokens Kopf der Systemnachricht, die Regeln, 5 Tokens bis zur Frage des Nutzers."""
    ende_verworfen = behalten + (groesse - 1 - behalten) // 2
    beginn = 3 + zaehle(tokenizer, regeln) + 5 + zaehle(tokenizer, "Quellen:\n\n")
    weg = []
    for n, (_, a) in enumerate(treffer, 1):
        beginn += zaehle(tokenizer, quelle(n, a))  # jetzt: Ende dieser Quelle
        if beginn > ende_verworfen:
            break
        weg.append(n)
        beginn += zaehle(tokenizer, "\n\n")
    return weg


def drucke(puffer):
    """Gibt jede fertige Zeile umgebrochen aus und gibt die angefangene zurück."""
    zeilen = puffer.split("\n")
    for zeile in zeilen[:-1]:
        print(textwrap.fill(zeile, BREITE, subsequent_indent="  "), flush=True)
    return zeilen[-1]


def streame(client, regeln, prompt, frei, danach=150, **weiteres):
    """Zeigt die Antwort, während sie entsteht. Ollama schickt jedes Token als eigenes
    Stück, darum zählt die Schleife die Stücke: Nach `frei` Stücken ist das Fenster voll."""
    text, angefangen, anzahl, ende = "", "", 0, None
    for stueck in anfrage(client, regeln, prompt, stream=True, **weiteres):
        if not stueck.choices:
            continue  # das letzte Stück bringt nur noch die Zählung
        if stueck.choices[0].finish_reason:
            ende = stueck.choices[0].finish_reason  # „stop“ oder „length“
        neu = stueck.choices[0].delta.content
        if not neu:
            continue
        anzahl += 1
        if anzahl == frei:
            neu += f"\n{MARKE}\n"
        text += neu
        angefangen = drucke(angefangen + neu)
        if anzahl == frei + danach:
            break  # genug gesehen
    drucke(angefangen + "\n")
    return text, anzahl, 0 < frei <= anzahl, ende


def hinweise():
    modell = os.environ.get("LLM_MODEL", "")
    if not modell.startswith("qwen3"):
        print(f"Hinweis: Gezählt wird mit dem Tokenizer von qwen3; {modell} zählt anders.")


def nachsehen(text, wort):
    """Zeigt die Zeilen mit dem Wort noch einmal am Stück, ohne die Marke dazwischen."""
    for zeile in text.replace(f"\n{MARKE}\n", "").splitlines():
        if wort in zeile:
            print(textwrap.fill(f"Zum Nachsehen: {zeile.strip()}", BREITE,
                                subsequent_indent="  "))


def zaehlen(client, frage):
    """Wohin die Tokens im Prompt aus 2.4 gehen, lokal gezählt und beim Server geprüft."""
    hinweise()
    tok = lade_tokenizer()
    treffer = suche(frage, abschnitte(), lade_embed())
    rahmen = miss_rahmen(client, tok, REGELN)
    t = teile(tok, REGELN, frage, treffer)
    print(f"{'Regeln (Systemnachricht)':<52}{t['Regeln']:>6}")
    for n, ((_, a), zahl) in enumerate(zip(treffer, t["Quellen"]), 1):
        name = f"Quelle [{n}] {a.quelle} – {a.titel}"
        print(f"{name[:51]:<52}{zahl:>6}")
    print(f"{'Frage':<52}{t['Frage']:>6}")
    print(f"{'Überschrift „Quellen:“ und Leerzeilen':<52}{t['Rest']:>6}")
    print(f"{'Rahmen der Chat-Vorlage':<52}{rahmen:>6}")
    prompt = baue_prompt(frage, treffer)
    lokal = prompt_tokens(tok, REGELN, prompt, rahmen)
    antwort = anfrage(client, REGELN, prompt)
    print(f"Prompt: lokal {punkt(lokal)}, Server {punkt(antwort.usage.prompt_tokens)}\n")
    print(textwrap.fill(antwort.choices[0].message.content.strip(), BREITE))
    geschrieben = antwort.usage.completion_tokens
    print(f"\nAntwort {geschrieben} Tokens. Zusammen {punkt(lokal + geschrieben)} "
          f"von {punkt(fenster())} Tokens im Fenster.")


def stuecke(client):
    """Wie groß unsere Stücke in Tokens sind und wie viele ins Fenster passen."""
    hinweise()
    tok, ab = lade_tokenizer(), abschnitte()
    texte = [f"{a.titel}: {a.text}" for a in ab]  # so liest bge-m3 die Stücke (2.2)
    for name, tokenizer in (("qwen3", tok), ("bge-m3", lade_tokenizer_embedding())):
        zahlen = [zaehle(tokenizer, x) for x in texte]
        je = f"{sum(len(x) for x in texte) / sum(zahlen):.1f}".replace(".", ",")
        median = f"{statistics.median(zahlen):g}".replace(".", ",")
        print(f"Tokenizer von {name}: {len(zahlen)} Stücke, {min(zahlen)} bis "
              f"{max(zahlen)} Tokens, Median {median}, {je} Zeichen je Token")
    dateien = [d for d in sorted(ORDNER.glob("*.md")) if d.name not in AUSGENOMMEN]
    groessen = [zaehle(tok, d.read_text(encoding="utf-8")) for d in dateien]
    print(f"Ganze Dateien: {min(groessen)} bis {max(groessen)} Tokens, "
          f"zusammen {punkt(sum(groessen))}")
    rahmen = miss_rahmen(client, tok, REGELN)
    groesse = fenster()
    alle = [(0.0, a) for a in ab]  # wie Treffer der Suche: (Wert, Abschnitt)
    passen, _ = fuelle(tok, REGELN, BEISPIEL, alle, groesse - 200, rahmen)
    print(f"Bei {punkt(groesse)} Tokens und 200 für die Antwort passen {len(passen)} "
          f"von {len(ab)} Stücken.")


def zeit(client):
    """Einlesen mit drei und mit allen Stücken. Was der Server schon kennt, liest er nicht
    noch einmal (Cache, mehr dazu in Lektion 8.5); darum steht dabei, wie viel neu war."""
    ab, embed = abschnitte(), lade_embed()
    anfrage(client, REGELN, "x", max_tokens=1)  # Modell laden, bevor die Uhr läuft
    dauer = [(3, []), (len(ab), [])]  # je Anzahl Stücke die frischen Messungen
    for frage in ZEIT_FRAGEN:
        for k, zeiten in dauer:
            prompt = baue_prompt(frage, suche(frage, ab, embed, k=k))
            start = time.perf_counter()
            usage = anfrage(client, REGELN, prompt, max_tokens=1).usage
            sekunden = time.perf_counter() - start
            details = getattr(usage, "prompt_tokens_details", None)
            neu = usage.prompt_tokens - (getattr(details, "cached_tokens", 0) or 0)
            print(f"{frage:<41}{k:>3} Stücke {punkt(usage.prompt_tokens):>6} Tokens, "
                  f"neu {punkt(neu):>5} {f'{sekunden:5.2f}'.replace('.', ',')} s")
            if neu > usage.prompt_tokens / 2:
                zeiten.append(sekunden)
    if all(zeiten for _, zeiten in dauer):
        print("Mittel: " + ", ".join(f"{k} Stücke {statistics.mean(z):.2f} s"
                                     for k, z in dauer).replace(".", ","))
    else:
        print("Das meiste kam aus dem Cache. Für frische Zahlen bei Ollama vorher: "
              f"ollama stop {os.environ['LLM_MODEL']}")


def zu_lang(client):
    """Alle Stücke und eine Frage, die eine lange Antwort will."""
    hinweise()
    tok, ab = lade_tokenizer(), abschnitte()
    treffer = suche(LANGE_FRAGE, ab, lade_embed(), k=len(ab))
    prompt = baue_prompt(LANGE_FRAGE, treffer)
    rahmen = miss_rahmen(client, tok, AUSFUEHRLICH)
    groesse = fenster()
    gelesen = prompt_tokens(tok, AUSFUEHRLICH, prompt, rahmen)
    frei = groesse - gelesen
    print(f"Prompt {punkt(gelesen)} Tokens mit {len(treffer)} Stücken. "
          f"Bis {punkt(groesse)} bleiben {punkt(frei)} für die Antwort.\n")
    text, anzahl, voll, _ = streame(client, AUSFUEHRLICH, prompt, frei)
    if not voll:
        print(f"Fenster nicht voll geworden: {punkt(gelesen + anzahl)} "
              f"von {punkt(groesse)} Tokens.")
    else:
        print(f"Prompt {punkt(gelesen)} + Antwort bis hier {punkt(anzahl)} = "
              f"{punkt(gelesen + anzahl)} Tokens, mehr als {punkt(groesse)}.")
        print("Bis hier keine Fehlermeldung; abgebrochen hat das Skript, nicht der Server.")
        weg = verdraengt(tok, AUSFUEHRLICH, LANGE_FRAGE, treffer, groesse)
        welche = f"die Regeln und die Quellen [1] bis [{weg[-1]}]" if weg else "die Regeln"
        print("Gerechnet nach dem Log von Ollama 0.40 fielen dabei aus dem Fenster:")
        print(f"{welche}.")
    nachsehen(text, "Freitag")


def mit_budget(client):
    """Dieselbe Frage mit Budget: Platz für die Antwort, der Rest für die besten Stücke."""
    hinweise()
    tok, ab = lade_tokenizer(), abschnitte()
    treffer = suche(LANGE_FRAGE, ab, lade_embed(), k=len(ab))
    rahmen = miss_rahmen(client, tok, AUSFUEHRLICH)
    groesse = fenster()
    grenze = groesse - RESERVE
    gewaehlt, weg = fuelle(tok, AUSFUEHRLICH, LANGE_FRAGE, treffer, grenze, rahmen)
    prompt = baue_prompt(LANGE_FRAGE, gewaehlt)
    gelesen = prompt_tokens(tok, AUSFUEHRLICH, prompt, rahmen)
    print(f"Budget {punkt(groesse)} - {punkt(RESERVE)} Reserve = {punkt(grenze)}: "
          f"{len(gewaehlt)} von {len(treffer)} Stücken, Prompt {punkt(gelesen)} Tokens")
    print(textwrap.fill("weggelassen: " + (", ".join(a.titel for _, a in weg) or "keins"),
                        BREITE, subsequent_indent="  ") + "\n")
    text, anzahl, _, ende = streame(client, AUSFUEHRLICH, prompt, groesse - gelesen,
                                    max_tokens=RESERVE)
    print(f"Prompt {punkt(gelesen)} + Antwort {punkt(anzahl)} = {punkt(gelesen + anzahl)} "
          f"von {punkt(groesse)} Tokens. Ende: {ende}")
    nachsehen(text, "Freitag")


BEFEHLE = {"zaehlen": zaehlen, "stuecke": stuecke, "zeit": zeit, "zu-lang": zu_lang,
           "budget": mit_budget}


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in BEFEHLE:
        sys.exit('Aufruf: uv run budget.py zaehlen "Deine Frage"\n'
                 "        (oder stuecke, zeit, zu-lang, budget)")
    client = verbinden()
    if sys.argv[1] == "zaehlen":
        zaehlen(client, sys.argv[2] if len(sys.argv) > 2 else BEISPIEL)
    else:
        BEFEHLE[sys.argv[1]](client)


if __name__ == "__main__":
    main()
