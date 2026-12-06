"""Alter und neuer Weg auf allen Testfragen: Wie oft verweigert, wie oft erfunden?"""
import json
import os
from collections import Counter
from pathlib import Path

from assistent import NICHT_DA, Assistent, nummeriert

HIER = Path(__file__).parent
OHNE_ANTWORT = ["fehlt", "ähnlich"]
REGELN_ALT = """Du beantwortest Fragen zum Handbuch der Nordwind GmbH.
Nutze nur die Quellen. Nenne hinter jeder Aussage die Quellennummer, zum Beispiel [1].
Steht die Antwort nicht in den Quellen, sage: Das steht nicht im Handbuch.
Antworte in höchstens zwei kurzen Sätzen."""


def alter_weg(client, frage, quellen):
    """Wie in 2.4: freier Text, das Modell entscheidet allein."""
    antwort = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=[{"role": "system", "content": REGELN_ALT},
                  {"role": "user", "content": f"Quellen:\n\n{quellen}\n\nFrage: {frage}"}],
        temperature=0,
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
    )
    return antwort.choices[0].message.content.strip()


def main():
    assistent = Assistent()
    zeilen = (HIER / "testset.jsonl").read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]

    fehler = Counter()
    with (HIER / "antworten.jsonl").open("w", encoding="utf-8") as datei:
        for n, f in enumerate(fragen, 1):
            stuecke = assistent.finde(f["frage"])
            quellen = nummeriert(stuecke)
            alt = alter_weg(assistent.client, f["frage"], quellen)
            neu, a = assistent.entscheide(f["frage"], quellen)
            abgelehnt = {"alt": "steht nicht im handbuch" in alt.casefold(),
                         "neu": neu == NICHT_DA}
            for weg in ("alt", "neu"):
                if f["art"] in OHNE_ANTWORT and not abgelehnt[weg]:
                    fehler[weg, f["art"]] += 1
                if f["art"] not in OHNE_ANTWORT and abgelehnt[weg]:
                    fehler[weg, "verweigert"] += 1
            eintrag = f | {"gefunden": [s.herkunft for s in stuecke], "alt": alt,
                           "neu": neu, "belege": a.belege, "im_handbuch": a.im_handbuch}
            datei.write(json.dumps(eintrag, ensure_ascii=False) + "\n")
            print(f"[{n}/{len(fragen)}] {f['frage'][:60]}", flush=True)

    anzahl = Counter(f["art"] for f in fragen)
    mit_antwort = len(fragen) - sum(anzahl[art] for art in OHNE_ANTWORT)
    print(f"\n{'Fehler':<22} {'Fragen':>6} {'alt':>5} {'neu':>5}")
    print(f"{'verweigert':<22} {mit_antwort:>6} "
          f"{fehler['alt', 'verweigert']:>5} {fehler['neu', 'verweigert']:>5}")
    for art in OHNE_ANTWORT:
        print(f"{'erfunden (' + art + ')':<22} {anzahl[art]:>6} "
              f"{fehler['alt', art]:>5} {fehler['neu', art]:>5}")


if __name__ == "__main__":
    main()
