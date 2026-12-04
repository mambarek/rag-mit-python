# /// script
# requires-python = ">=3.12"
# dependencies = ["openai==3.62.2", "python-dotenv==1.2.4", "sentence-transformers==6.3.0"]
# ///
"""Prüft das Setup: Sprachmodell und Embedding-Modell je einmal aufrufen."""
import json
import os

from dotenv import load_dotenv
from openai import OpenAI
from sentence_transformers import SentenceTransformer

load_dotenv()  # liest .env, falls vorhanden; schon gesetzte Variablen gelten weiter
client = OpenAI(
    base_url=os.environ["LLM_BASE_URL"],
    api_key=os.environ.get("LLM_API_KEY", "lokal"),
)
antwort = client.chat.completions.create(
    model=os.environ["LLM_MODEL"],
    messages=[
        {"role": "system", "content": "Antworte auf Deutsch in einem kurzen Satz."},
        {"role": "user", "content": "Wofür braucht eine Firma ein Handbuch?"},
    ],
    temperature=0,
    extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
)
print("Sprachmodell:", antwort.choices[0].message.content)

modell = SentenceTransformer("BAAI/bge-m3")
vektor = modell.encode("Wie viele Urlaubstage habe ich?")
print("Embedding-Modell:", len(vektor), "Zahlen")
