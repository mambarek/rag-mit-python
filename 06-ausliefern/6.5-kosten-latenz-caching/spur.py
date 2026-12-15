"""Neu in 6.3: Tracing von Hand. Ein Trace hält fest, was bei einer Anfrage passiert."""
import json
import time
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

SPUREN = Path(__file__).with_name("spuren.jsonl")  # ein Trace pro Zeile


class Spur:
    """Ein Trace: eine Anfrage mit eigener ID, zerlegt in Spans."""

    def __init__(self):
        self.id = str(uuid.uuid4())  # zufällig, nicht aus dem Inhalt wie in 6.2
        self.zeit = datetime.now().isoformat(timespec="seconds")
        self.daten = {}  # was zur ganzen Anfrage gehört: Frage, Rolle, Antwort
        self.spans = []
        self.tiefe = 0  # wie tief der nächste Span verschachtelt ist
        self.start = time.perf_counter()

    def ms(self):
        """Millisekunden seit dem Beginn der Anfrage."""
        return round((time.perf_counter() - self.start) * 1000, 1)

    @contextmanager
    def span(self, name):
        """Ein Span: ein Schritt der Anfrage mit Beginn, Dauer und eigenen Daten."""
        eintrag = {"name": name, "tiefe": self.tiefe, "beginn_ms": self.ms(), "daten": {}}
        self.spans.append(eintrag)
        self.tiefe += 1
        try:
            yield eintrag["daten"]  # hier läuft der Code im with-Block
        except Exception as fehler:
            eintrag["daten"]["fehler"] = repr(fehler)  # auch Fehler gehören in den Trace
            raise
        finally:
            self.tiefe -= 1
            eintrag["dauer_ms"] = round(self.ms() - eintrag["beginn_ms"], 1)

    def speichere(self):
        """Hängt den Trace als eine Zeile an spuren.jsonl an."""
        zeile = {"trace_id": self.id, "zeit": self.zeit, "dauer_ms": self.ms(),
                 **self.daten, "spans": self.spans}
        with SPUREN.open("a", encoding="utf-8") as datei:
            datei.write(json.dumps(zeile, ensure_ascii=False) + "\n")
