"""Neu in 6.3: Tracing von Hand. Ein Trace hält fest, was bei einer Anfrage passiert.

Neu in 6.6: Vor dem Speichern werden die Personendaten der Frage überall im Trace maskiert;
lief die Erkennung nicht, bleiben Frage und Antwort ganz weg. Die Datei kann nur der eigene
Benutzer lesen, und aufraeumen löscht Traces nach 30 Tagen.

Neu in 10.2: Der Trace kennt die Angaben aus Nachricht und Frage (angaben). Lief die
Erkennung nicht, bleibt nur, was sicher harmlos ist (HARMLOS); alles andere fällt weg, auch
Felder, die erst später dazukommen. Personalnummern stehen nie im Klartext darin.
"""
import json
import os
import re
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from personendaten import UNGEPRUEFT, maskiere_alles

SPUREN = Path(__file__).with_name("spuren.jsonl")  # ein Trace pro Zeile
FRIST_TAGE = 30  # Neu in 6.6: so lange bleibt ein Trace
SPERRE = threading.Lock()  # Neu in 6.6: nie gleichzeitig anhängen und neu schreiben
# Neu in 10.2: Schlüssel, deren Texte auch ohne Prüfung bleiben dürfen
HARMLOS = frozenset({"name", "rolle", "ausgang", "weg", "quelle", "grund", "arten", "art",
                     "gefunden", "stueck", "kennung", "trace_id", "zeit"})
PERSONALNUMMER = re.compile(r"P-\d{4}")  # wie in messen.py aus 8.2


def oeffne(pfad, modus):
    """Neu in 6.6: öffnet die Datei so, dass nur der eigene Benutzer sie lesen kann."""
    flags = os.O_WRONLY | os.O_CREAT | (os.O_APPEND if modus == "a" else os.O_TRUNC)
    fd = os.open(pfad, flags, 0o600)
    os.fchmod(fd, 0o600)  # auch eine ältere Datei mit anderen Rechten
    return os.fdopen(fd, modus, encoding="utf-8")


def schreibe_neu(pfad, zeilen):
    """Neu in 6.6: schreibt die Datei neu, erst daneben, dann in einem Schritt ersetzt.
    Bricht das Programm mittendrin ab, bleibt die alte Datei ganz."""
    neu = pfad.with_name(pfad.name + ".neu")
    with oeffne(neu, "w") as datei:
        datei.write("".join(z + "\n" for z in zeilen))
    os.replace(neu, pfad)


class Spur:
    """Ein Trace: eine Anfrage mit eigener ID, zerlegt in Spans."""

    def __init__(self):
        self.id = str(uuid.uuid4())  # zufällig, nicht aus dem Inhalt wie in 6.2
        self.zeit = datetime.now().isoformat(timespec="seconds")
        self.daten = {}  # was zur ganzen Anfrage gehört: Frage, Rolle, Antwort
        self.spans = []
        self.tiefe = 0  # wie tief der nächste Span verschachtelt ist
        self.start = time.perf_counter()
        self.angaben = None  # Neu in 10.2: (Art, Wortlaut) aus Nachricht und Frage,
                             # None = nicht geprüft
        self.ende_ms = None  # Neu in 6.6: wann die Antwort fertig war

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

    def fertig(self):
        """Neu in 6.6: Die Antwort ist beim Nutzer. Was danach läuft (Erkennen, Cache),
        zählt nicht mehr zur Dauer der Anfrage."""
        if self.ende_ms is None:
            self.ende_ms = self.ms()

    def speichere(self):
        """Hängt den Trace als eine Zeile an spuren.jsonl an. Neu in 6.6: maskiert.
        Neu in 10.2: im Notfall nur Harmloses, danach nie eine Personalnummer."""
        inhalt = {**self.daten, "spans": self.spans}
        if self.angaben is None:
            inhalt = notfall(inhalt)
        else:
            inhalt = maskiere_alles(inhalt, self.angaben)
        inhalt = ohne_personalnummern(inhalt)
        dauer = self.ms() if self.ende_ms is None else self.ende_ms
        zeile = {"trace_id": self.id, "zeit": self.zeit, "dauer_ms": dauer, **inhalt}
        with SPERRE, oeffne(SPUREN, "a") as datei:
            datei.write(json.dumps(zeile, ensure_ascii=False) + "\n")


def notfall(wert, harmlos=False):
    """Neu in 10.2: Ohne Prüfung bleibt kein Text im Klartext, außer unter einem Schlüssel
    aus HARMLOS, auch tiefer darunter. Zahlen, Wahrheitswerte und None bleiben."""
    if isinstance(wert, str):
        return wert if harmlos else UNGEPRUEFT
    if isinstance(wert, list):
        return [notfall(w, harmlos) for w in wert]
    if isinstance(wert, dict):
        return {k: notfall(w, harmlos or k in HARMLOS) for k, w in wert.items()}
    return wert


def ohne_personalnummern(wert):
    """Neu in 10.2: jede Personalnummer durch <PERSONALNUMMER> ersetzt, so tief sie
    steht."""
    if isinstance(wert, str):
        return PERSONALNUMMER.sub("<PERSONALNUMMER>", wert)
    if isinstance(wert, list):
        return [ohne_personalnummern(w) for w in wert]
    if isinstance(wert, dict):
        return {k: ohne_personalnummern(w) for k, w in wert.items()}
    return wert


def jung(zeile, grenze):
    """Neu in 6.6: Ist der Trace jünger als die Grenze? Eine unlesbare Zeile, etwa beim
    Schreiben abgebrochen, gilt als alt: Sie darf das Aufräumen nicht aufhalten."""
    try:
        return datetime.fromisoformat(json.loads(zeile)["zeit"]) >= grenze
    except (ValueError, KeyError, TypeError):
        return False


def traces(zahl):
    return "1 Trace" if zahl == 1 else f"{zahl} Traces"


def aufraeumen(jetzt=None):
    """Neu in 6.6: löscht Traces, die älter als FRIST_TAGE sind. Gibt die Zahl zurück."""
    grenze = (jetzt or datetime.now()) - timedelta(days=FRIST_TAGE)
    with SPERRE:
        if not SPUREN.exists():
            return 0
        zeilen = [z for z in SPUREN.read_text(encoding="utf-8").splitlines() if z.strip()]
        bleiben = [z for z in zeilen if jung(z, grenze)]
        if len(bleiben) < len(zeilen):
            schreibe_neu(SPUREN, bleiben)
        return len(zeilen) - len(bleiben)
