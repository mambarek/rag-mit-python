"""Neu in 9.2: unser Assistent mit DSPy. Statt eines Prompts schreiben wir eine Signatur:
welche Felder hinein, welche heraus. Den Prompt baut DSPy daraus selbst.

Die Suche ist unsere (finde aus assistent.py), die Prüfung der Belege auch.
"""
import os

# Vor dem ersten Import von DSPy: Sonst lädt es beim ersten Aufruf eine Preisliste
# aus dem Netz.
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

import argparse
import json
import time
from pathlib import Path

import dspy
from dotenv import load_dotenv
from dspy.utils.exceptions import AdapterParseError

from assistent import K, NICHT_DA, REGELN, Antwort, Assistent, belegt, nummeriert
from mitschnitt import zeile

OPTIMIERT = Path(__file__).with_name("optimiert.json")  # schreibt optimieren.py


class Beantworte(dspy.Signature):
    # Kein Docstring: Er würde zur Anweisung. Unsere Regeln setzt signatur().
    quellen: str = dspy.InputField()
    frage: str = dspy.InputField()
    belege: list[str] = dspy.OutputField()
    im_handbuch: bool = dspy.OutputField()
    antwort: str = dspy.OutputField()


def signatur():
    """Dieselben Regeln wie in assistent.py als Anweisung der Signatur."""
    return Beantworte.with_instructions(REGELN)


def modell():
    """Alles ausdrücklich: model_type "chat" (sonst bei openai/ eine andere
    Schnittstelle), Temperatur 0, 2 statt 3 Wiederholungen, extra_body wie bei uns."""
    load_dotenv()
    return dspy.LM("openai/" + os.environ["LLM_MODEL"], api_base=os.environ["LLM_BASE_URL"],
                   api_key=os.environ.get("LLM_API_KEY", "lokal"), model_type="chat",
                   temperature=0, num_retries=2,
                   **json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")))


def einrichten(lm):
    """Das Modell für alle Module; den Cache ganz aus. Sonst lägen Antworten samt
    Handbuchtext auf der Platte, und eine Messung zählte Treffer aus dem Cache.
    Den Adapter lassen wir: Standard ist der XMLAdapter. Kann er eine Antwort nicht
    lesen, fragt DSPy still ein zweites Mal, dann im JSON-Format."""
    dspy.configure(lm=lm)
    dspy.configure_cache(enable_disk_cache=False, enable_memory_cache=False)


class HandbuchRAG(dspy.Module):
    def __init__(self, finde=None):
        super().__init__()
        self.finde = finde  # ohne: Die Quellen kommen mit der Frage
        self.antworte = dspy.Predict(signatur())

    def forward(self, frage, quellen=None):
        if quellen is None:
            quellen = nummeriert(self.finde(frage))
        try:
            a = self.antworte(quellen=quellen, frage=frage)
        except AdapterParseError:  # auch nach dem stillen zweiten Versuch unlesbar
            return dspy.Prediction(text=NICHT_DA, belege=[], im_handbuch=False, antwort="",
                                   lesefehler=True)
        ok = a.im_handbuch and belegt(a.belege, quellen)  # der Code entscheidet
        return dspy.Prediction(text=a.antwort if ok else NICHT_DA, belege=a.belege,
                               im_handbuch=a.im_handbuch, antwort=a.antwort,
                               lesefehler=False)


def optimiertes_programm(pfad=OPTIMIERT):
    """Das Programm mit der Anweisung, die optimieren.py gefunden hat."""
    if not Path(pfad).exists():
        raise SystemExit(f"{Path(pfad).name} fehlt: erst python optimieren.py")
    programm = HandbuchRAG()
    programm.load(str(pfad))
    if programm.antworte.lm is not None:  # es nähme nicht unser Modell aus modell()
        raise SystemExit(f"{Path(pfad).name} bringt ein eigenes Modell mit")
    return programm


def eintrag(h):
    """Ein Eintrag aus lm.history im Format des Mitschnitts aus 9.1."""
    usage = h.get("usage") or {}  # leer bei einem Treffer aus dem Cache
    details = usage.get("prompt_tokens_details") or {}
    einstellungen = getattr(h.get("request"), "config", None)
    reasoning = getattr(einstellungen, "reasoning", None)  # „off“; gesendet wird „none“
    return {"pfad": "chat/completions (DSPy)",
            "koerper": {"temperature": getattr(einstellungen, "temperature", None),
                        "reasoning_effort": getattr(reasoning, "effort", None),
                        "messages": h.get("messages")},
            "prompt_tokens": usage.get("prompt_tokens"),
            "cached_tokens": details.get("cached_tokens"),
            "sekunden": 0.0, "abgebrochen": False, "ohne_usage": not usage}


class DSPyAssistent:
    def __init__(self, rolle="alle", programm=None):
        self.lm = modell()
        einrichten(self.lm)
        self.suche = Assistent(rolle)  # unsere Suche mit Reranker
        self.programm = programm or HandbuchRAG()
        self.lesefehler = False
        self.sekunden = 0.0

    def finde(self, frage, anzahl=K):
        return self.suche.finde(frage, anzahl=anzahl)

    def entscheide(self, frage, quellen):
        beginn = time.perf_counter()
        v = self.programm(frage=frage, quellen=quellen)
        self.sekunden += time.perf_counter() - beginn
        self.lesefehler = v.lesefehler
        a = Antwort(belege=v.belege, im_handbuch=v.im_handbuch, antwort=v.antwort)
        return v.text, a

    def abholen(self):
        """Wie Mitschnitt.abholen: alle Aufrufe seit dem letzten Mal. Der Mitschnitt
        greift hier nicht, DSPy hat seinen eigenen HTTP-Weg; wir zählen über
        lm.history."""
        eintraege = [eintrag(h) for h in self.lm.history]
        self.lm.history.clear()
        if eintraege:
            eintraege[-1]["sekunden"] = self.sekunden  # gemessen um den ganzen Aufruf
        self.sekunden = 0.0
        return eintraege


def main():
    p = argparse.ArgumentParser(description="Unser Assistent mit DSPy")
    p.add_argument("befehl", choices=["frage", "einblick"])
    p.add_argument("text")
    p.add_argument("--optimiert", action="store_true", help="mit optimiert.json")
    args = p.parse_args()
    assistent = DSPyAssistent(programm=optimiertes_programm() if args.optimiert else None)
    stuecke = assistent.finde(args.text)
    text, _ = assistent.entscheide(args.text, nummeriert(stuecke))
    if args.befehl == "einblick":
        dspy.inspect_history(n=1)  # der Prompt, den DSPy gebaut hat, und die Antwort
    print(f"Antwort: {text}")
    for n, s in enumerate(stuecke, 1):
        print(f"  [{n}] {s.quelle} › {s.herkunft}")
    for e in assistent.abholen():
        print(f"  {zeile(e)}")


if __name__ == "__main__":
    main()
