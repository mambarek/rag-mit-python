"""Neu in 6.4: Dieselben Traces zusätzlich in Langfuse. Die Spur von Hand aus 6.3 bleibt."""
import os
from contextlib import contextmanager

from langfuse import Langfuse

from spur import Spur


class LangfuseSpur(Spur):
    """Wie Spur, aber jeder Span geht auch als Observation an Langfuse."""

    client = None  # einer für alle Anfragen, er sendet im Hintergrund

    def __init__(self):
        super().__init__()
        self.id = self.id.replace("-", "")  # Langfuse will 32 Hex-Zeichen ohne Bindestriche
        if LangfuseSpur.client is None:
            # ohne Adresse ginge alles in die Cloud, darum hier ausdrücklich verlangen
            LangfuseSpur.client = Langfuse(base_url=os.environ["LANGFUSE_BASE_URL"])
        anfrage = self.client.start_observation(trace_context={"trace_id": self.id},
                                                name="anfrage")
        self.offen = [anfrage]  # die Observations, die gerade laufen, die innerste zuletzt

    @contextmanager
    def span(self, name):
        """Wie in 6.3, dazu eine Observation in Langfuse mit denselben Daten."""
        beobachtung = self.offen[-1].start_observation(name=name)  # im Span von außen
        self.offen.append(beobachtung)
        try:
            with super().span(name) as daten:  # die Spur von Hand läuft weiter
                yield daten
        finally:
            self.offen.pop()
            beobachtung.update(output=daten, level="ERROR" if "fehler" in daten else None)
            beobachtung.end()

    def speichere(self):
        super().speichere()  # spuren.jsonl wie bisher
        anfrage = self.offen[0]
        anfrage.update(input=self.daten.get("frage"), output=self.daten.get("antwort"),
                       metadata={"rolle": self.daten.get("rolle")})
        anfrage.end()  # nur beendet, nicht gewartet: das Senden läuft im Hintergrund
