"""Handbuch laden und in Abschnitte zerlegen (wie in 2.4, dazu eine feste Kennung je Abschnitt)."""
import re
from dataclasses import dataclass
from pathlib import Path

HANDBUCH = Path(__file__).parents[2] / "handbuch"


@dataclass
class Abschnitt:
    quelle: str
    titel: str
    text: str

    @property
    def kennung(self):
        return f"{self.quelle}#{self.titel}"


KEIN_ENDE = r"\b(z|d|u|z\. B|d\. h|u\. a|Nr|ca|bzw|ggf|inkl|Dr)\.$"
MONAT = r"(Jan\w*|Feb\w*|März|April|Mai|Juni|Juli|August|Sep\w*|Okt\w*|Nov\w*|Dez\w*)\b"


def saetze(text):
    """Trennt an Satzenden, nicht nach häufigen Abkürzungen oder in Datumsangaben."""
    ergebnis = []
    for teil in re.split(r"(?<=[.!?])\s+", text):
        vorher = ergebnis[-1] if ergebnis else ""
        datum = re.search(r"\d\.$", vorher) and re.match(MONAT, teil)
        if datum or re.search(KEIN_ENDE, vorher):
            ergebnis[-1] = f"{vorher} {teil}"
        else:
            ergebnis.append(teil)
    return ergebnis


def teile_saetze(text, max_zeichen):
    """Packt Sätze zu Stücken; der letzte Satz wird ins nächste Stück übernommen."""
    stuecke, aktuell = [], []
    for satz in saetze(text):
        if aktuell and len(" ".join([*aktuell, satz])) > max_zeichen:
            stuecke.append(" ".join(aktuell))
            aktuell = aktuell[-1:]  # Überlappung
            if len(" ".join([*aktuell, satz])) > max_zeichen:
                aktuell = []
        aktuell.append(satz)
    return [*stuecke, " ".join(aktuell)]


def zerlege(markdown, quelle, max_zeichen=300):
    """Ein Abschnitt je Überschrift; lange Abschnitte werden weiter geteilt."""
    ergebnis = []
    for block in re.split(r"^## ", markdown, flags=re.MULTILINE)[1:]:
        titel, _, rest = block.partition("\n")
        text = " ".join(rest.split())
        if text:
            for stueck in teile_saetze(text, max_zeichen):
                ergebnis.append(Abschnitt(quelle, titel.strip(), stueck))
    return ergebnis


def lade(ordner=HANDBUCH, max_zeichen=300):
    abschnitte = []
    for datei in sorted(Path(ordner).glob("*.md")):
        text = datei.read_text(encoding="utf-8")
        abschnitte += zerlege(text, datei.name, max_zeichen)
    return abschnitte


def ganze_abschnitte(ordner=HANDBUCH):
    """Kennung und vollständiger Text je Überschrift, ohne Zerlegen."""
    return {a.kennung: a.text for a in lade(ordner, max_zeichen=10_000)}


if __name__ == "__main__":
    abschnitte = ganze_abschnitte()
    print(f"{len(abschnitte)} Abschnitte, zum Beispiel:")
    for kennung in list(abschnitte)[:3]:
        print(" ", kennung)
