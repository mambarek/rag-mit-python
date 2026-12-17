"""Dokumentmodell wie in 5.3. Neu in 6.2: fingerabdruck, eine feste ID aus dem Inhalt."""
import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from laden import HANDBUCH, saetze, teile_saetze

QUARANTAENE = Path(__file__).with_name("quarantaene.json")  # schreibt pruefen.py


@dataclass
class Stueck:
    quelle: str            # Datei, zum Beispiel reisen.md
    herkunft: str          # Kapitel › Abschnitt, leer bei fester Länge
    text: str
    abschnitte: list[str]  # woher die Sätze stammen, nur für die Messung
    zugriff: str = "alle"  # wer das Stück lesen darf, zum Beispiel personal


def fingerabdruck(inhalt):
    """Gleicher Text, gleiche ID. Ändert sich ein Zeichen, entsteht eine ganz andere."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, inhalt))  # irgendein fester Namensraum


def gliedere(markdown):
    """Kapitel (#) und die Abschnitte (##) mit ihrem Text."""
    kapitel = re.search(r"^# (.+)$", markdown, flags=re.MULTILINE).group(1).strip()
    abschnitte = []
    for block in re.split(r"^## ", markdown, flags=re.MULTILINE)[1:]:
        titel, _, rest = block.partition("\n")
        abschnitte.append((titel.strip(), " ".join(rest.split())))
    return kapitel, abschnitte


def nach_struktur(markdown, quelle, max_zeichen=300):
    """Schneidet an den Überschriften; jedes Stück weiß, woher es kommt."""
    kapitel, abschnitte = gliedere(markdown)
    return [
        Stueck(quelle, f"{kapitel} › {titel}", teil, [titel])
        for titel, text in abschnitte
        for teil in teile_saetze(text, max_zeichen)
    ]


def nach_laenge(markdown, quelle, max_zeichen=300):
    """Feste Länge: Überschriften zählen nicht, die Sätze laufen am Stück durch."""
    _, abschnitte = gliedere(markdown)
    alle = [(titel, satz) for titel, text in abschnitte for satz in saetze(text)]
    gruppen, aktuell = [], []
    for titel, satz in alle:
        if aktuell and len(" ".join(s for _, s in [*aktuell, (titel, satz)])) > max_zeichen:
            gruppen.append(aktuell)
            aktuell = aktuell[-1:]  # Überlappung wie in 2.3
        aktuell.append((titel, satz))
    gruppen.append(aktuell)
    return [
        Stueck(quelle, "", " ".join(s for _, s in g), list(dict.fromkeys(t for t, _ in g)))
        for g in gruppen
    ]


def zugriff(markdown):
    """Steht im Kopf <!-- zugriff: personal -->, gilt das für die ganze Datei."""
    treffer = re.search(r"<!-- zugriff: (\w+) -->", markdown)
    return treffer.group(1) if treffer else "alle"


def in_quarantaene():
    """Die Texte der Stücke, die pruefen.py aussortiert hat."""
    if not QUARANTAENE.exists():
        raise SystemExit("Erst prüfen: uv run python pruefen.py")
    return {s["text"] for s in json.loads(QUARANTAENE.read_text(encoding="utf-8"))}


def lade(zerlege=nach_struktur, max_zeichen=300, ordner=HANDBUCH, geprueft=True):
    """geprueft=False nur für pruefen.py: alle Stücke, noch ohne Quarantäne."""
    verdacht = in_quarantaene() if geprueft else set()
    stuecke = []
    for datei in sorted(Path(ordner).glob("*.md")):
        markdown = datei.read_text(encoding="utf-8")
        for stueck in zerlege(markdown, datei.name, max_zeichen):
            stueck.zugriff = zugriff(markdown)
            if stueck.text in verdacht:
                stueck.zugriff = "quarantaene"  # diese Rolle hat niemand
            stuecke.append(stueck)
    return stuecke


if __name__ == "__main__":
    for zerlege in (nach_struktur, nach_laenge):
        stuecke = lade(zerlege, geprueft=False)
        s = stuecke[2]  # dasselbe Beispiel für beide Arten
        print(f"{zerlege.__name__} ({len(stuecke)} Stücke): {s.herkunft or '(keine Herkunft)'}")
        print(f"  abschnitte: {s.abschnitte}")
        print(f"  text: {s.text[:60]} …")
