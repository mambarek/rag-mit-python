"""Zeigt, was das Modell von unseren Werkzeugen sieht: Name, Beschreibung und Schema."""
import json

from langchain_core.utils.function_calling import convert_to_openai_tool

from werkzeuge import WERKZEUGE

for werkzeug in WERKZEUGE:
    print(json.dumps(convert_to_openai_tool(werkzeug), ensure_ascii=False, indent=2))
