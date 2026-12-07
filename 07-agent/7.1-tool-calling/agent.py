"""Neu in 7.1: ein Agent von Hand. Das Modell wünscht sich Werkzeuge, wir führen sie aus."""
import argparse
import json
import os
from datetime import date

from dotenv import load_dotenv
from openai import OpenAI

from werkzeuge import WERKZEUGE, Werkzeugkasten

MAX_RUNDEN = 5  # so oft darf das Modell höchstens Werkzeuge anfordern
NICHT_FERTIG = "Ich bin nach fünf Runden nicht fertig geworden."
WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag",
              "Sonntag"]


def regeln(heute):
    """Der Systemprompt. Das Datum steht drin, sonst kennt das Modell das Jahr nicht."""
    return ("Du bist der Assistent der Nordwind GmbH und hilfst der angemeldeten Person. "
            "Sprich sie mit du an.\n"
            f"Heute ist {WOCHENTAGE[heute.weekday()]}, der {heute.isoformat()}.\n"
            "Regeln, Fristen und Abläufe der Firma kennst du nicht. Dafür rufst du immer "
            "suche_im_handbuch auf.\n"
            "Antworte kurz und auf Deutsch.")


def zugestimmt(eingabe):
    """Nur ein klares Ja zählt. Alles andere, auch eine leere Eingabe, ist ein Nein."""
    return eingabe.strip().lower() in ("j", "ja")


def zitiert(text, herkuenfte):
    """Nur die Quellen, die der Text mit [1], [2] … zitiert, und jede nur einmal."""
    quellen = []
    for nummer, herkunft in enumerate(herkuenfte, 1):
        if f"[{nummer}]" in text and herkunft not in quellen:
            quellen.append(herkunft)
    return quellen


def suche_mit(assistent):
    """Die Suche aus 6.3 für den Werkzeugkasten: geprüfte Antwort und zitierte Quellen."""
    from assistent import nummeriert

    def suche(frage):
        stuecke = assistent.finde(frage)
        text, _ = assistent.entscheide(frage, nummeriert(stuecke))
        return text, zitiert(text, [s.herkunft for s in stuecke])
    return suche


def frage_agent(client, modell, frage, kasten, zeige=print, extra_body=None):
    """Die Schleife: Modell fragen, Werkzeuge ausführen, Ergebnisse zurückgeben."""
    verlauf = [{"role": "system", "content": regeln(kasten.heute)},
               {"role": "user", "content": frage}]
    for _ in range(MAX_RUNDEN):
        nachricht = client.chat.completions.create(
            model=modell, messages=verlauf, tools=WERKZEUGE, temperature=0,
            extra_body=extra_body or {},
        ).choices[0].message
        if not nachricht.tool_calls:
            return nachricht.content  # keine Wünsche mehr: Das ist die Antwort
        verlauf.append(nachricht.model_dump(exclude_none=True))  # mit den tool_calls
        for aufruf in nachricht.tool_calls:
            name, argumente = aufruf.function.name, aufruf.function.arguments
            zeige(f"→ {name}({argumente})")
            ergebnis = kasten.aufrufen(name, argumente)
            zeige(f"← {ergebnis}")
            verlauf.append({"role": "tool", "tool_call_id": aufruf.id, "content": ergebnis})
    return NICHT_FERTIG


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="+")
    # Wer angemeldet ist, bestimmen wir beim Start, nicht das Modell.
    parser.add_argument("--person", default="alex")
    args = parser.parse_args()
    from assistent import Assistent  # lädt die Modelle und verbindet sich mit Qdrant

    load_dotenv()
    client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                    api_key=os.environ.get("LLM_API_KEY", "lokal"))
    kasten = Werkzeugkasten(args.person, date.today(),
                            lambda text: zugestimmt(input(f"{text} (j/n) ")),
                            suche=suche_mit(Assistent("alle")))
    antwort = frage_agent(client, os.environ["LLM_MODEL"], " ".join(args.frage), kasten,
                          extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")))
    print(f"Antwort: {antwort}")
    if kasten.quellen:
        print("Quellen:")
        for quelle in kasten.quellen:
            print(f"- {quelle}")


if __name__ == "__main__":
    main()
