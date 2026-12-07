"""Neu in 7.2: derselbe Agent wie in 7.1, gebaut mit LangChain create_agent."""
import argparse
import json
import os
from datetime import date
from uuid import uuid4

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, ModelCallLimitMiddleware
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from werkzeuge import WERKZEUGE, Kontext, name_von, pruefe_antrag, rueckfrage, zeitraum

MAX_RUNDEN = 5  # so oft darf das Modell höchstens antworten
NICHT_FERTIG = "Ich bin nach fünf Runden nicht fertig geworden."
ABGELEHNT = "Nicht bestätigt, es wurde nichts beantragt."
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
    """Die Suche aus 6.3 für das Werkzeug: geprüfte Antwort und zitierte Quellen."""
    from assistent import nummeriert

    def suche(frage):
        stuecke = assistent.finde(frage)
        text, _ = assistent.entscheide(frage, nummeriert(stuecke))
        return text, zitiert(text, [s.herkunft for s in stuecke])
    return suche


def modell():
    """Das Sprachmodell über die OpenAI-kompatible Schnittstelle, wie in 7.1."""
    return ChatOpenAI(model=os.environ["LLM_MODEL"], base_url=os.environ["LLM_BASE_URL"],
                      api_key=os.environ.get("LLM_API_KEY", "lokal"), temperature=0,
                      extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")))


def nur_wenn_erlaubt(anfrage):
    """Nur fragen, wenn die Regeln den Antrag erlauben. Sonst lehnt das Werkzeug ab."""
    kontext = anfrage.runtime.context
    antrag = zeitraum(anfrage.tool_call["args"])
    if antrag is None:  # Datum passt nicht: Das Werkzeug meldet den Fehler, ohne zu fragen
        return False
    von, bis = antrag
    fehler = pruefe_antrag(kontext.person, kontext.heute, von, bis, kontext.portal,
                           kontext.antraege)
    return fehler is None


def frage_text(aufruf, state, runtime):
    """Der Text der Rückfrage, mit Person. Nur, wenn nur_wenn_erlaubt ja gesagt hat."""
    kontext = runtime.context
    name = name_von(kontext.person, kontext.portal)  # aus dem Kontext, nicht vom Modell
    return rueckfrage(name, *zeitraum(aufruf["args"]))


def baue_agent(llm, heute):
    """Modell, Werkzeuge, Regeln und zwei Middlewares: Rundenlimit und Rückfrage."""
    rueckfrage_vorher = HumanInTheLoopMiddleware(interrupt_on={"urlaub_beantragen": {
        "allowed_decisions": ["approve", "reject"], "when": nur_wenn_erlaubt,
        "description": frage_text}})
    limit = ModelCallLimitMiddleware(run_limit=MAX_RUNDEN, exit_behavior="error")
    return create_agent(llm, WERKZEUGE, system_prompt=regeln(heute), context_schema=Kontext,
                        middleware=[limit, rueckfrage_vorher], checkpointer=InMemorySaver())


def zeige_neue(nachrichten, gezeigt, zeige):
    """Aufrufe und Ergebnisse zeigen. Nach einer Rückfrage kommt ein Aufruf noch einmal."""
    for nachricht in nachrichten:
        for aufruf in getattr(nachricht, "tool_calls", None) or []:
            if aufruf["id"] not in gezeigt:
                gezeigt.add(aufruf["id"])
                argumente = json.dumps(aufruf["args"], ensure_ascii=False)
                zeige(f"→ {aufruf['name']}({argumente})")
        if nachricht.type == "tool":
            zeige(f"← {nachricht.content}")


def frage_agent(agent, frage, kontext, antworte, zeige=print):
    """Ein Lauf des Agenten. Hält er für eine Rückfrage an, geht es danach weiter."""
    config = {"configurable": {"thread_id": str(uuid4())},  # ein eigener Verlauf je Frage
              "max_concurrency": 1}  # Werkzeuge nacheinander wie in 7.1, nicht gleichzeitig
    eingabe, gezeigt = {"messages": [{"role": "user", "content": frage}]}, set()
    try:
        while True:
            for schritt in agent.stream(eingabe, config, context=kontext,
                                        stream_mode="updates"):
                for inhalt in schritt.values():
                    if isinstance(inhalt, dict):
                        zeige_neue(inhalt.get("messages", []), gezeigt, zeige)
            stand = agent.get_state(config)
            if not stand.interrupts:  # keine Rückfrage offen: fertig
                return stand.values["messages"][-1].content
            entscheidungen = []
            for anfrage in stand.interrupts[0].value["action_requests"]:
                if antworte(anfrage["description"]):
                    entscheidungen.append({"type": "approve"})
                else:
                    entscheidungen.append({"type": "reject", "message": ABGELEHNT})
            eingabe = Command(resume={"decisions": entscheidungen})
    except ModelCallLimitExceededError:
        return NICHT_FERTIG


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="+")
    # Wer angemeldet ist, bestimmen wir beim Start, nicht das Modell.
    parser.add_argument("--person", default="alex")
    args = parser.parse_args()
    from assistent import Assistent  # lädt die Modelle und verbindet sich mit Qdrant

    load_dotenv()
    heute = date.today()
    kontext = Kontext(args.person, heute, suche_mit(Assistent("alle")))
    antwort = frage_agent(baue_agent(modell(), heute), " ".join(args.frage), kontext,
                          lambda text: zugestimmt(input(f"{text} (j/n) ")))
    print(f"Antwort: {antwort}")
    if kontext.quellen:
        print("Quellen:")
        for quelle in kontext.quellen:
            print(f"- {quelle}")


if __name__ == "__main__":
    main()
