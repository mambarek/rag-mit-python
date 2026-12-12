"""Die 74 bewerteten Antworten aus Lektion 3.3, aufbereitet für die Werkzeuge."""
import json
import re
import sys
from pathlib import Path

HIER = Path(__file__).parent
QUELLE = HIER.parent / "3.3-antworten" / "beispiel" / "urteile.jsonl"


def lade(pfad=QUELLE):
    zeilen = Path(pfad).read_text(encoding="utf-8").splitlines()
    return [{"nr": nr, **json.loads(z)} for nr, z in enumerate(zeilen, 1)]


def stuecke(kontext):
    """Die gefundenen Stücke als Liste, ohne die Kopfzeile „[1] datei#Titel“."""
    teile = re.split(r"\n\n(?=\[\d+\] )", kontext)
    return [teil.split("\n", 1)[1] for teil in teile]


def ohne_zitate(antwort):
    """Nimmt „[1]“, „[2]“ heraus: Die Nummern sind für die Nutzer, nicht für den Richter."""
    return re.sub(r"\s*\[\d+\]", "", antwort)


def auswahl(faelle, nummern):
    """Ohne Nummern alle Fälle, sonst nur die genannten."""
    if not nummern:
        return faelle
    nach_nr = {e["nr"]: e for e in faelle}
    fehlend = [n for n in nummern if int(n) not in nach_nr]
    if fehlend:
        sys.exit(f"Diese Nummern gibt es nicht: {' '.join(fehlend)}")
    return [nach_nr[int(n)] for n in nummern]
