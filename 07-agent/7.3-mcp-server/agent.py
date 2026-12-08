"""Neu in 7.3: der Agent aus 7.2 holt seine Werkzeuge von einem MCP-Server."""
import argparse
import asyncio
import json
import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain.agents.middleware.model_call_limit import ModelCallLimitExceededError
from langchain_core.tools import StructuredTool
from langchain_openai import ChatOpenAI
from mcp import Client, StdioServerParameters
from mcp.types import ElicitResult

HIER = Path(__file__).parent
# Der Server läuft als eigener Prozess. Diese Variablen geben wir ihm mit (siehe umgebung).
LLM_VARIABLEN = ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY", "LLM_EXTRA_BODY")
MAX_RUNDEN = 5  # so oft darf das Modell höchstens antworten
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


def modell():
    """Das Sprachmodell über die OpenAI-kompatible Schnittstelle, wie in 7.1."""
    return ChatOpenAI(model=os.environ["LLM_MODEL"], base_url=os.environ["LLM_BASE_URL"],
                      api_key=os.environ.get("LLM_API_KEY", "lokal"), temperature=0,
                      extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")))


def umgebung():
    """Die gesetzten LLM-Variablen. Mit ihnen nutzt der Server dasselbe Modell."""
    return {name: os.environ[name] for name in LLM_VARIABLEN if name in os.environ}


def als_langchain(client, werkzeug):
    """Der Anschluss: ein Werkzeug des Servers als Werkzeug für LangChain."""
    async def aufrufen(**argumente):
        ergebnis = await client.call_tool(werkzeug.name, argumente)
        # Auch ein Fehler (is_error) geht als Text an das Modell, wie in 7.1.
        return "\n".join(teil.text for teil in ergebnis.content if teil.type == "text")

    # Name, Beschreibung und Schema kommen vom Server, nicht aus einer Funktion hier.
    return StructuredTool(name=werkzeug.name, description=werkzeug.description,
                          args_schema=werkzeug.input_schema, coroutine=aufrufen)


async def werkzeuge_von(client):
    """Alle Werkzeuge, die der Server anbietet, angeschlossen an LangChain."""
    liste = await client.list_tools()
    return [als_langchain(client, werkzeug) for werkzeug in liste.tools]


def baue_agent(llm, werkzeuge, heute):
    """Modell, Werkzeuge vom Server, Regeln und das Rundenlimit. Die Rückfrage stellt jetzt
    der Server, darum gibt es keine Rückfrage-Middleware und keinen Checkpointer mehr."""
    limit = ModelCallLimitMiddleware(run_limit=MAX_RUNDEN, exit_behavior="error")
    return create_agent(llm, werkzeuge, system_prompt=regeln(heute), middleware=[limit])


def zeige_neue(nachrichten, gezeigt, zeige):
    """Aufrufe und Ergebnisse zeigen, jeden Aufruf nur einmal."""
    for nachricht in nachrichten:
        for aufruf in getattr(nachricht, "tool_calls", None) or []:
            if aufruf["id"] not in gezeigt:
                gezeigt.add(aufruf["id"])
                argumente = json.dumps(aufruf["args"], ensure_ascii=False)
                zeige(f"→ {aufruf['name']}({argumente})")
        if nachricht.type == "tool":
            zeige(f"← {nachricht.content}")


def quellen_aus(nachrichten):
    """Die Quellen aus den Ergebnissen der Suche, jede nur einmal."""
    quellen = []
    for nachricht in nachrichten:
        if nachricht.type != "tool":
            continue
        try:
            ergebnis = json.loads(nachricht.content)
        except json.JSONDecodeError:  # kein JSON, etwa eine Fehlermeldung des Servers
            continue
        if isinstance(ergebnis, dict):
            for quelle in ergebnis.get("quellen", []):
                if quelle not in quellen:
                    quellen.append(quelle)
    return quellen


async def frage_agent(agent, frage, zeige=print):
    """Ein Lauf des Agenten. Fragt der Server nach, wartet der Lauf auf die Antwort."""
    eingabe = {"messages": [{"role": "user", "content": frage}]}
    config = {"max_concurrency": 1}  # Werkzeuge nacheinander wie in 7.1, nicht gleichzeitig
    nachrichten, gezeigt = [], set()
    try:
        async for schritt in agent.astream(eingabe, config, stream_mode="updates"):
            for inhalt in schritt.values():
                if isinstance(inhalt, dict):
                    neue = inhalt.get("messages", [])
                    zeige_neue(neue, gezeigt, zeige)
                    nachrichten += neue
    except ModelCallLimitExceededError:
        return NICHT_FERTIG, []
    return nachrichten[-1].content, quellen_aus(nachrichten)


async def frage_im_terminal(context, params):
    """Die Rückfrage des Servers im Terminal. Nur ein klares Ja zählt, wie in 7.2."""
    # input wartet auf die Tastatur. In einem eigenen Thread hält es den Agenten nicht an.
    eingabe = await asyncio.to_thread(input, f"{params.message} (j/n) ")
    if zugestimmt(eingabe):
        return ElicitResult(action="accept", content={"ja": True})
    return ElicitResult(action="decline")


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="+")
    # Wer angemeldet ist, bestimmen wir beim Start des Servers, nicht das Modell.
    parser.add_argument("--person", default="alex")
    args = parser.parse_args()

    load_dotenv()
    server = StdioServerParameters(command="uv",
                                   args=["run", "server.py", "--person", args.person],
                                   cwd=HIER, env=umgebung())
    async with Client(server, elicitation_callback=frage_im_terminal) as client:
        agent = baue_agent(modell(), await werkzeuge_von(client), date.today())
        antwort, quellen = await frage_agent(agent, " ".join(args.frage))
    print(f"Antwort: {antwort}")
    if quellen:
        print("Quellen:")
        for quelle in quellen:
            print(f"- {quelle}")


if __name__ == "__main__":
    asyncio.run(main())
