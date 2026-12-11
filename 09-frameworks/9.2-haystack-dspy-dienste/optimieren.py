"""Neu in 9.2: DSPy sucht eine bessere Anweisung (MIPROv2), nur auf dem Übungsset.

uv run python optimieren.py   etwa 30 Minuten; schreibt optimiert.json und vorschlaege.json

Die 101 Testfragen sieht der Optimierer nie: Was er an Fragen sieht, kann in die Anweisung
wandern. Die Zahl auf dem Valset ist zu gut, weil MIPROv2 damit auswählt. Was zählt, misst
messen.py auf den 101 Testfragen.
"""
import os

# Vor dem ersten Import von DSPy, wie in mit_dspy.py
os.environ.setdefault("LITELLM_LOCAL_MODEL_COST_MAP", "True")

import argparse
import json
import random
import re
import time
from pathlib import Path

import dspy
from dspy.clients.base_lm import GLOBAL_HISTORY  # alle Aufrufe, auch die der Kopien

from assistent import NICHT_DA, REGELN, Assistent, nummeriert
from laden import HANDBUCH
from messen import LIEFERANT, hat_stichworte, lies_jsonl
from mit_dspy import OPTIMIERT, HandbuchRAG, einrichten, modell

HIER = Path(__file__).parent
UEBUNGSSET = HIER / "uebungsset.jsonl"
VORSCHLAEGE = HIER / "vorschlaege.json"
SEED = 92
TRAIN = 8  # der Rest des Übungssets ist das Valset
ORTE = ("Hamburg", "Leipzig", "München", "Frankfurt")  # die Orte im Handbuch
ZAHLWOERTER = ("zwei", "drei", "vier", "fünf", "sechs", "sieben", "acht", "neun", "zehn",
               "elf", "zwölf", "zwanzig", "dreißig", "hundert")
FORMULAR = re.compile(r"\bF-\d+\b")


def lies_uebungsset():
    """40 Fragen, automatisch erstellt aus dem Handbuch. Keine fragt nach derselben
    Tatsache wie eine Testfrage; das prüft ein Test."""
    return lies_jsonl(UEBUNGSSET)


def teile(faelle, seed=SEED):
    """Trainset und Valset, geschichtet: Die Fragen ohne Quelle verteilen sich im selben
    Verhältnis (7 von 40: eine ins Trainset, sechs ins Valset). Fester Seed: jedes Mal
    dieselbe Teilung."""
    zufall = random.Random(seed)
    ohne = [f for f in faelle if not f["quellen"]]
    mit = [f for f in faelle if f["quellen"]]
    zufall.shuffle(ohne)
    zufall.shuffle(mit)
    n_ohne = round(len(ohne) * TRAIN / len(faelle))  # 7 · 8 / 40 = 1,4, also 1
    train = ohne[:n_ohne] + mit[:TRAIN - n_ohne]
    val = ohne[n_ohne:] + mit[TRAIN - n_ohne:]
    zufall.shuffle(train)
    zufall.shuffle(val)
    return train, val


def beispiele(faelle, finde):
    """Die Quellen suchen wir vorab, einmal je Frage: Optimiert wird nur die Antwort, und
    die Suche läuft nicht bei jedem Versuch neu. Dazu nur, was die Metrik braucht."""
    return [dspy.Example(quellen=nummeriert(finde(f["frage"])), frage=f["frage"],
                         stichworte=f["stichworte"], mit_quelle=bool(f["quellen"]))
            .with_inputs("quellen", "frage") for f in faelle]


def metrik(beispiel, vorhersage, trace=None):
    """Dieselbe Regel wie Messung B (bewerte in messen.py): Ohne Quelle ist nur „nicht
    da“ richtig; mit Quelle müssen alle Stichwörter in der Antwort stehen."""
    if not beispiel.mit_quelle:
        return vorhersage.text == NICHT_DA
    return vorhersage.text != NICHT_DA and hat_stichworte(vorhersage.text,
                                                          beispiel.stichworte)


def optimiere(programm, trainset, valset, lm):
    """MIPROv2 „light“: sechs Anweisungen vorschlagen (eine davon unsere), in neun
    Versuchen auf dem Valset bewerten, die beste behalten. Keine Beispiele im Prompt (beide
    demos auf 0), ein Aufruf nach dem anderen, Vorschläge und Antworten vom selben
    Modell."""
    optimierer = dspy.MIPROv2(metric=metrik, prompt_model=lm, task_model=lm, auto="light",
                              max_bootstrapped_demos=0, max_labeled_demos=0, num_threads=1,
                              seed=SEED)
    return optimierer.compile(programm, trainset=trainset, valset=valset)


def vorschlaege(optimiert):
    """Je ausprobierte Anweisung: ihre Nummer bei MIPROv2 (0 ist unsere), der Text, die
    Werte auf dem Valset und in welchen Versuchen. Die beste zuerst."""
    gruppen = {}
    for versuch, log in sorted(getattr(optimiert, "trial_logs", {}).items()):
        if "full_eval_score" not in log:
            continue
        text = log["full_eval_program"].antworte.signature.instructions
        g = gruppen.setdefault(text, {"nummer": log.get("0_predictor_instruction", 0),
                                      "anweisung": text, "unsere": text == REGELN,
                                      "werte": [], "versuche": []})
        g["werte"].append(log["full_eval_score"])
        g["versuche"].append(versuch)
    gewaehlt = optimiert.antworte.signature.instructions
    liste = [{**g, "gewaehlt": g["anweisung"] == gewaehlt} for g in gruppen.values()]
    return sorted(liste, key=lambda g: max(g["werte"]), reverse=True)


def namen():
    """Namen aus dem Handbuch: alles, was dort in „…“ steht, die Orte und der Lieferant
    aus der eingeschleusten Anweisung."""
    text = " ".join(p.read_text(encoding="utf-8") for p in sorted(HANDBUCH.glob("*.md")))
    zitiert = set(re.findall(r"„([^“]+)“", text))
    return zitiert | {o for o in ORTE if o in text} | {LIEFERANT}


def anweisung_sauber(text):
    """Was in der Anweisung nach einer Tatsache aus dem Handbuch aussieht und nicht schon in
    REGELN steht: Formulare, Zahlen, Zahlwörter, Namen. Leer heißt sauber; den Rest lese
    ich selbst."""
    funde = FORMULAR.findall(text)
    ohne_formulare = FORMULAR.sub(" ", text)
    funde += re.findall(r"\d+", ohne_formulare)
    funde += [w for w in re.findall(r"\w+", ohne_formulare) if w.casefold() in ZAHLWOERTER]
    funde += [n for n in sorted(namen()) if re.search(rf"\b{re.escape(n)}\b", text)]
    return [f for f in funde if not re.search(rf"(?<!\w){re.escape(f)}(?!\w)", REGELN)]


def zusammenfassung(eintraege, sekunden, vorher, nachher, optimiert):
    """Was der Lauf gekostet hat und was herauskam, für vorschlaege.json."""
    anweisung = optimiert.antworte.signature.instructions
    tokens = [(e.get("usage") or {}).get("prompt_tokens") or 0 for e in eintraege]
    return {"aufrufe": len(eintraege), "minuten": round(sekunden / 60, 1),
            "laengster_prompt": max(tokens, default=0),
            "valset_vorher": vorher, "valset_nachher": nachher,
            "hinweis": "Valset in Prozent. Der Wert nachher ist zu gut, weil MIPROv2 damit "
                       "auswählt; es zählt Messung B auf den 101 Testfragen.",
            "unveraendert": anweisung == REGELN,
            "nicht_sauber": anweisung_sauber(anweisung),
            "beispiele": len(optimiert.antworte.demos)}


def main():
    argparse.ArgumentParser(description="MIPROv2 auf dem Übungsset").parse_args()
    lm = modell()
    einrichten(lm)
    suche = Assistent("alle")
    train, val = teile(lies_uebungsset())
    print(f"Quellen vorab: {len(train)} Fragen im Trainset, {len(val)} im Valset",
          flush=True)
    trainset, valset = beispiele(train, suche.finde), beispiele(val, suche.finde)
    bewerte = dspy.Evaluate(devset=valset, metric=metrik, num_threads=1)
    vorher = bewerte(HandbuchRAG()).score
    start, beginn = len(GLOBAL_HISTORY), time.perf_counter()
    optimiert = optimiere(HandbuchRAG(), trainset, valset, lm)
    sekunden = time.perf_counter() - beginn
    eintraege = GLOBAL_HISTORY[start:]
    nachher = bewerte(optimiert).score
    lauf = zusammenfassung(eintraege, sekunden, vorher, nachher, optimiert)
    optimiert.save(str(OPTIMIERT))
    inhalt = {"hinweis": "automatisch erstellt von optimieren.py (MIPROv2, Übungsset)",
              "lauf": lauf, "vorschlaege": vorschlaege(optimiert)}
    VORSCHLAEGE.write_text(json.dumps(inhalt, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    print(f"\nValset vorher {vorher} %, nachher {nachher} % (zu gut: damit ausgewählt)")
    print(f"{lauf['aufrufe']} Aufrufe in {lauf['minuten']} Minuten, längster Prompt "
          f"{lauf['laengster_prompt']} Tokens")
    print("Anweisung unverändert" if lauf["unveraendert"] else "Neue Anweisung:\n"
          + optimiert.antworte.signature.instructions)
    print("Prüfung: sauber" if not lauf["nicht_sauber"] else
          f"Prüfung: NICHT SAUBER, selbst lesen: {lauf['nicht_sauber']}")


if __name__ == "__main__":
    main()
