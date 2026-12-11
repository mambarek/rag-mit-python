"""Neu in 9.1: Was geht wirklich an das Modell? Ein Haken im HTTP-Client merkt sich
jede Anfrage.

Beide Frameworks schicken ihre Anfragen über das Paket httpx. Wir geben ihnen einen
eigenen Client mit zwei Haken (event hooks): einer läuft vor dem Senden, einer nach
der Antwort.
"""
import json
import time

import httpx


class Mitschnitt:
    def __init__(self):
        self.anfragen = []

    def client(self, transport=None):
        """Ein httpx.Client mit Haken; transport nur für Tests."""
        haken = {"request": [self.gesendet], "response": [self.zurueck]}
        return httpx.Client(timeout=600, transport=transport, event_hooks=haken)

    def gesendet(self, anfrage):
        self.abschliessen()  # die letzte Anfrage ohne Antwort ist jetzt vorbei
        try:
            koerper = json.loads(anfrage.content)
        except ValueError:
            koerper = {}
        self.anfragen.append({"pfad": anfrage.url.path, "koerper": koerper,
                              "beginn": time.perf_counter()})

    def zurueck(self, antwort):
        antwort.read()  # erst lesen, dann ist der Körper da
        eintrag = self.anfragen[-1]
        eintrag["sekunden"] = time.perf_counter() - eintrag.pop("beginn")
        try:
            usage = antwort.json().get("usage") or {}
        except ValueError:
            usage = {}
        eintrag["prompt_tokens"] = usage.get("prompt_tokens")
        details = usage.get("prompt_tokens_details") or {}
        eintrag["cached_tokens"] = details.get("cached_tokens")  # aus dem Cache des Servers
        eintrag["abgebrochen"] = False

    def abschliessen(self):
        """Kam auf die letzte Anfrage keine Antwort, etwa nach einem Timeout, dann ohne
        Tokens. Das openai-Paket fragt danach still noch einmal."""
        if self.anfragen and "beginn" in self.anfragen[-1]:
            eintrag = self.anfragen[-1]
            eintrag["sekunden"] = time.perf_counter() - eintrag.pop("beginn")
            eintrag.update(prompt_tokens=None, cached_tokens=None, abgebrochen=True)

    def abholen(self):
        """Alle bisherigen Anfragen, danach ist die Liste leer."""
        self.abschliessen()
        anfragen, self.anfragen = self.anfragen, []
        return anfragen


def zeile(eintrag):
    """Eine Anfrage in einer Zeile: wohin, welche Einstellungen, wie groß, wie lange."""
    k = eintrag["koerper"]
    tokens = ("keine Antwort" if eintrag.get("abgebrochen")
              else f"{eintrag['prompt_tokens']} Prompt-Tokens")
    return (f"POST {eintrag['pfad']}  temperature {k.get('temperature', '–')}  "
            f"reasoning_effort {k.get('reasoning_effort', '–')}  "
            f"{tokens}  {eintrag['sekunden']:.1f} s")
