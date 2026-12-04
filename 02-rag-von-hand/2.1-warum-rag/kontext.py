# /// script
# requires-python = ">=3.12"
# dependencies = ["openai==3.62.2", "python-dotenv==1.2.4"]
# ///
"""Dieselbe Frage zweimal: einmal ohne, einmal mit Firmenwissen."""
import json
import os
import sys
import textwrap

WISSEN = "Alle Beschäftigten der Nordwind GmbH haben 30 Urlaubstage pro Kalenderjahr."
FRAGE = "Wie viele Urlaubstage habe ich bei der Nordwind GmbH?"


def nachrichten(frage, wissen=None):
    system = "Antworte auf Deutsch in höchstens zwei kurzen Sätzen."
    if wissen:
        system += f"\nNutze nur dieses Wissen:\n{wissen}"
    return [{"role": "system", "content": system}, {"role": "user", "content": frage}]


def frage_modell(messages):
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()  # Variablen aus .env (Lektion 1.2)
    client = OpenAI(
        base_url=os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1"),
        api_key=os.environ.get("LLM_API_KEY", "lokal"),
    )
    antwort = client.chat.completions.create(
        model=os.environ["LLM_MODEL"],
        messages=messages,
        temperature=0,
        extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
    )
    return antwort.choices[0].message.content.strip()


if __name__ == "__main__":
    wissen = WISSEN if "--mit-wissen" in sys.argv else None
    print(textwrap.fill(frage_modell(nachrichten(FRAGE, wissen)), 90))
