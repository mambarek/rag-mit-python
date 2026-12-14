"""Lektion 4.11: Fragen vor der Suche von einem Sprachmodell umbauen lassen.

Sechs Prompts: neu formulieren (neutral oder mit Gesetzesworten), drei Fassungen, eine
vorläufige Antwort (ausführlich oder kurz im Stil eines Gesetzes) und eine allgemeinere
Frage.

Mitgeliefert: umbauten.jsonl mit allen sechs Umbauten der 64 Fragen aus dem Testset von 4.9,
automatisch erzeugt am 14.12.2026 mit qwen3:8b über Ollama und nicht von Hand geprüft.
Die Texte können falsch sein; sie dienen nur der Suche. Jede Zeile merkt sich ihre Frage
und eine Kennung ihres Prompts: Passt eins nicht mehr, bricht lies_umbauten() mit einem
Hinweis ab.

Aufruf:
  uv run python umbauen.py zeigen umschreiben   # Zeilen 1, 21, 36 live, schreibt nichts
  uv run python umbauen.py datei 36 hyde        # ein Umbau aus umbauten.jsonl
  uv run python umbauen.py erzeugen             # alle, eigene Datei je Modell (LLM_*)
Arten: umschreiben, gesetzesworte, mehrere, hyde, hyde_kurz, stepback
Eigene Datei messen: UMBAUTEN=umbauten_<modell>.jsonl uv run python vergleich.py hyde
"""
import hashlib
import importlib.util
import json
import os
import re
import sys
import time
from datetime import date
from pathlib import Path

HIER = Path(__file__).resolve().parent
# Wie in 4.10: Python sucht Module in den Ordnern von sys.path. Wir hängen den Ordner aus
# 4.10 hinten an; einheiten.py hängt dann den aus 4.9 an.
sys.path.append(str(HIER.parent / "4.10-mehr-kontext"))
import einheiten as E  # noqa: E402
import kontextsaetze as K  # noqa: E402  (sprachmodell() und bloecke() aus 4.10)
from messen import lies_testset  # noqa: E402  (aus 4.9)

MITGELIEFERT = HIER / "umbauten.jsonl"
ZEIGEN = (1, 21, 36)  # Zeilen im Testset für den Live-Lauf
MAX_TOKENS = 1000  # ohne Grenze schrieb ein Aufruf über zehn Minuten
TIMEOUT = 300  # Sekunden je Aufruf

SYSTEM = "Du hilfst bei der Suche in deutschen Arbeitsgesetzen."
PROMPTS = {
    # neu formulieren, wie in der Originalarbeit des Umschreibens: für eine Suchmaschine
    "umschreiben": "Schreibe die Frage als kurze Suchanfrage für eine Suchmaschine um. "
                   "Antworte nur mit der Suchanfrage.\n\nFrage: {frage}",
    # unsere Idee: gleich die Wörter des Gesetzes verlangen
    "gesetzesworte": "Schreibe die Frage als kurze Suchanfrage um, mit den Worten, die ein "
                     "deutsches Gesetz dafür verwenden würde. Antworte nur mit der "
                     "Suchanfrage.\n\nFrage: {frage}",
    # drei Fassungen für Multi-Query und RAG-Fusion
    "mehrere": "Schreibe drei verschiedene Fassungen der Frage, damit eine Suche in "
               "deutschen Gesetzen die passende Stelle findet. Eine Fassung je Zeile, ohne "
               "Nummern und ohne weiteren Text.\n\nFrage: {frage}",
    # HyDE ausführlich: nach dem Standard-Prompt von LlamaIndex, auf Deutsch
    "hyde": "Schreibe einen Absatz, der die Frage beantwortet. Nenne möglichst viele "
            "wichtige Einzelheiten. Antworte nur mit dem Absatz.\n\nFrage: {frage}",
    # HyDE kurz: unsere erste Idee, ein Absatz im Stil eines Gesetzes
    "hyde_kurz": "Schreibe einen kurzen Absatz, wie er in einem deutschen Gesetz stehen "
                 "könnte und der die Frage beantwortet: zwei bis drei Sätze im Stil eines "
                 "Gesetzes, ohne Paragraphennummer. Antworte nur mit dem Absatz.\n\nFrage: "
                 "{frage}",
    # Step-back nach dem Muster der Originalarbeit: Einschränkung weg, Gegenstand bleibt
    "stepback": "Tritt einen Schritt zurück: Formuliere die Frage zu einer allgemeineren "
                "Frage um, die leichter zu beantworten ist. Lass Einschränkungen wie "
                "Zahlen, Zeiträume oder Personen weg, behalte aber den Gegenstand. "
                "Antworte nur mit der allgemeineren Frage.\n\nBeispiele\nFrage: Darf ich "
                "mit 17 allein Auto fahren?\nAllgemeinere Frage: Ab welchem Alter darf man "
                "allein Auto fahren?\nFrage: Was kostet ein Reisepass für ein Kind unter "
                "zwölf Jahren?\nAllgemeinere Frage: Was kostet ein Reisepass?\n\nFrage: "
                "{frage}",
}
# erzeugen schreibt eine eigene Datei je Modell; gemessen wird sie erst mit UMBAUTEN=…
MESSEN = "UMBAUTEN={} uv run python vergleich.py hyde"
NEU = ("Neu erzeugen: uv run python umbauen.py erzeugen\n"
       "Danach messen: " + MESSEN.format("umbauten_<modell>.jsonl"))


def lade(pfad: Path, name: str):
    """Lädt eine Datei als Modul unter eigenem Namen. So kommt vergleich.py aus 4.10 nicht
    mit unserem vergleich.py durcheinander."""
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, pfad)
        modul = importlib.util.module_from_spec(spec)
        sys.modules[name] = modul
        spec.loader.exec_module(modul)
    return sys.modules[name]


def fassungen(text: str, n: int = 3) -> list[str]:
    """Die Fassungen aus der Antwort: je Zeile eine, Nummern und Spiegelstriche weg, leere
    Zeilen weg, höchstens n."""
    zeilen = [re.sub(r"^\s*(\d+[.)]|[-*•])\s*", "", z).strip() for z in text.splitlines()]
    return [z for z in zeilen if z][:n]


def vorlage(art: str) -> str:
    """Kennung des Prompts: ändert sich der Text, ändert sich die Kennung."""
    return hashlib.sha256((SYSTEM + PROMPTS[art]).encode("utf-8")).hexdigest()[:12]


def testset() -> list[dict]:
    return lies_testset(E.lies_gesetze())


# ---------- Datei ----------
def dateiname(modell: str) -> str:
    """„qwen3:8b“ → „umbauten_qwen3-8b.jsonl“: eine eigene Datei je Modell."""
    return "umbauten_" + re.sub(r"[^A-Za-z0-9.]+", "-", modell).strip("-") + ".jsonl"


def datei() -> Path:
    """Die mitgelieferte Datei oder die aus der Umgebungsvariablen UMBAUTEN."""
    if "UMBAUTEN" not in os.environ:
        if not MITGELIEFERT.exists():
            raise SystemExit(f"{MITGELIEFERT.name} fehlt.\n{NEU}")
        return MITGELIEFERT
    pfad = HIER / os.environ["UMBAUTEN"]  # ein absoluter Pfad bleibt, wie er ist
    if not pfad.exists():
        raise SystemExit(f"UMBAUTEN={os.environ['UMBAUTEN']}: Datei nicht gefunden "
                         f"in {HIER.name}.")
    return pfad


def lies_umbauten(pfad: Path, fragen: list[dict]) -> dict[int, dict[str, dict]]:
    """Zeile im Testset (ab 1) → Art → Eintrag. Je Frage und Art gilt die letzte Zeile der
    Datei. Bricht ab, wenn eine Frage oder ein Prompt nicht mehr passt oder etwas fehlt."""
    letzte = {}
    for zeile in pfad.read_text(encoding="utf-8").splitlines():
        if zeile.strip():
            d = json.loads(zeile)
            if d["art"] in PROMPTS:
                letzte[d["zeile"], d["art"]] = d
    for (nr, art), d in letzte.items():
        ort = f"{pfad.name}, Zeile {nr} im Testset, {art}"
        if not 1 <= nr <= len(fragen) or d["frage"] != fragen[nr - 1]["frage"]:
            raise SystemExit(f"{ort}:\nDie Frage passt nicht mehr zum Testset.\n{NEU}")
        if d.get("vorlage") != vorlage(art):
            raise SystemExit(f"{ort}:\nDer Prompt hat sich geändert.\n{NEU}")
    for nr in range(1, len(fragen) + 1):
        for art in PROMPTS:
            if (nr, art) not in letzte:
                raise SystemExit(f"{pfad.name}, Zeile {nr} im Testset, {art}:\n"
                                 f"Der Umbau fehlt.\n{NEU}")
    return {nr: {art: letzte[nr, art] for art in PROMPTS}
            for nr in range(1, len(fragen) + 1)}


# ---------- Sprachmodell ----------
def umbauen(frage: str, art: str, client, modell: str, extra: dict) -> dict:
    """Ein Aufruf: der Umbau mit Tokens, Sekunden und ob er bei MAX_TOKENS abbrach."""
    start = time.time()
    antwort = client.chat.completions.create(
        model=modell, temperature=0, max_tokens=MAX_TOKENS, timeout=TIMEOUT,
        extra_body=extra,
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": PROMPTS[art].format(frage=frage)}])
    wahl = antwort.choices[0]
    # falls das Modell nachdenkt: das Nachdenken weg, auch wenn es nicht fertig wurde
    text = re.sub(r"<think>.*?(</think>|$)", "", wahl.message.content or "", flags=re.S)
    if not text.strip():
        raise RuntimeError(f"Leere Antwort von {modell}. Denkt es nach?\n"
                           "Dann in .env LLM_EXTRA_BODY setzen (README).")
    return {"text": text.strip(), "prompt_tokens": antwort.usage.prompt_tokens,
            "completion_tokens": antwort.usage.completion_tokens,
            "sekunden": round(time.time() - start, 2),
            "abgeschnitten": wahl.finish_reason == "length"}


def erzeugen(fragen: list[dict], client, modell: str, extra: dict, ziel: Path,
             ausgabe=print) -> int:
    """Alle Umbauten nach ziel, Zeile für Zeile. Nach einem Abbruch geht es mit den
    fehlenden weiter; auch mit denen, deren Frage oder Prompt sich geändert hat. Umbauten
    eines anderen Modells werden nie gemischt."""
    fertig = set()
    if ziel.exists():
        for d in map(json.loads, ziel.read_text(encoding="utf-8").splitlines()):
            if d["modell"] != modell:
                raise SystemExit(f"{ziel.name} enthält Umbauten von {d['modell']},\n"
                                 f"nicht von {modell}. Bitte eine eigene Datei nehmen.")
            nr, art = d["zeile"], d["art"]
            if (art in PROMPTS and d.get("vorlage") == vorlage(art)
                    and nr <= len(fragen) and d["frage"] == fragen[nr - 1]["frage"]):
                fertig.add((nr, art))
    neu = 0
    with ziel.open("a", encoding="utf-8") as aus:
        for nr, f in enumerate(fragen, 1):
            for art in PROMPTS:
                if (nr, art) in fertig:
                    continue
                d = umbauen(f["frage"], art, client, modell, extra)
                aus.write(json.dumps({"zeile": nr, "art": art, "frage": f["frage"],
                                      "modell": modell, "erzeugt": date.today().isoformat(),
                                      "vorlage": vorlage(art), **d}, ensure_ascii=False)
                          + "\n")
                aus.flush()  # gleich ans Betriebssystem: ein Abbruch verliert nichts
                neu += 1
            ausgabe(f"\r{nr:>2}/{len(fragen)} Fragen", end="", flush=True)
    return neu


# ---------- Befehle ----------
def als_zeile(art: str, text: str) -> str:
    """Der Umbau in einer Zeile; die Fassungen mit „·“ getrennt."""
    return " · ".join(fassungen(text)) if art == "mehrere" else " ".join(text.split())


def befehl_zeigen(fragen: list[dict], art: str, client, modell: str,
                  extra: dict) -> list[str]:
    """Drei Fragen live umgebaut; schreibt nichts."""
    zeilen, sekunden = [], []
    for nr in ZEIGEN:
        d = umbauen(fragen[nr - 1]["frage"], art, client, modell, extra)
        sekunden.append(d["sekunden"])
        zeilen += [E.kuerze(f"Zeile {nr}: {fragen[nr - 1]['frage']}"),
                   E.kuerze(f"  → {als_zeile(art, d['text'])}")]
    mittel = sum(sekunden) / len(sekunden)
    kopf = f"{art}, live mit {modell}, im Mittel {mittel:.1f} s je Aufruf:"
    return [E.kuerze(kopf)] + zeilen


def befehl_datei(umbauten: dict, fragen: list[dict], zeile: int, art: str) -> list[str]:
    """Ein Umbau aus der Datei; lange Texte gekürzt („…“)."""
    d = umbauten[zeile][art]
    grenze = ", an der Grenze abgeschnitten" if d["abgeschnitten"] else ""
    kopf = [E.kuerze(f"Zeile {zeile}: {fragen[zeile - 1]['frage']}"),
            E.kuerze(f"{art} von {d['modell']} ({d['prompt_tokens']} + "
                     f"{d['completion_tokens']} Tokens, {d['sekunden']:.1f} s{grenze}):")]
    teile = fassungen(d["text"]) if art == "mehrere" else [" ".join(d["text"].split())]
    return kopf + K.bloecke(teile, hoechstens=6)


def main():
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == "zeigen" and a[1] in PROMPTS:
        print("\n".join(befehl_zeigen(testset(), a[1], *K.sprachmodell())))
    elif len(a) == 3 and a[0] == "datei" and a[1].isdigit() and a[2] in PROMPTS:
        fragen = testset()
        if not 1 <= int(a[1]) <= len(fragen):
            raise SystemExit(f"Zeile 1 bis {len(fragen)}")
        umbauten = lies_umbauten(datei(), fragen)
        print("\n".join(befehl_datei(umbauten, fragen, int(a[1]), a[2])))
    elif a == ["erzeugen"]:
        client, modell, extra = K.sprachmodell()
        ziel = HIER / dateiname(modell)
        neu = erzeugen(testset(), client, modell, extra, ziel)
        print(f"\n{neu} Umbauten neu in {ziel.name}\nMessen: {MESSEN.format(ziel.name)}")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
