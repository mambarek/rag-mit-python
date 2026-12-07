"""Neu in 7.1: ein einzelner Aufruf mit Werkzeugen. Was gibt das Modell zurück?"""
import json
import os

from dotenv import load_dotenv
from openai import OpenAI

from werkzeuge import WERKZEUGE

load_dotenv()
client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                api_key=os.environ.get("LLM_API_KEY", "lokal"))
antwort = client.chat.completions.create(
    model=os.environ["LLM_MODEL"],
    messages=[{"role": "user", "content": "Wie viele Urlaubstage habe ich noch?"}],
    tools=WERKZEUGE,  # neu: die Werkzeuge mit Namen, Beschreibung und Schema
    temperature=0,
    extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
)
wahl = antwort.choices[0]
print("finish_reason:", wahl.finish_reason)
print("content:      ", repr(wahl.message.content))
for aufruf in wahl.message.tool_calls or []:
    print("tool_call:    ", aufruf.id, aufruf.function.name, aufruf.function.arguments)
