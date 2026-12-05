"""Dokumentmodell für 4.2: Stücke mit Herkunft, auf zwei Arten zerlegt."""
import re
from dataclasses import dataclass
from pathlib import Path

from laden import HANDBUCH, saetze, teile_saetze


@dataclass
class Stueck:
    quelle: str            # Datei, zum Beispiel reisen.md
    herkunft: str          # Kapitel › Abschnitt, leer bei fester Länge
    text: str
    abschnitte: list[str]  # woher die Sätze stammen, nur für die Messung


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


def lade(zerlege=nach_struktur, max_zeichen=300, ordner=HANDBUCH):
    stuecke = []
    for datei in sorted(Path(ordner).glob("*.md")):
        stuecke += zerlege(datei.read_text(encoding="utf-8"), datei.name, max_zeichen)
    return stuecke


if __name__ == "__main__":
    for zerlege in (nach_struktur, nach_laenge):
        stuecke = lade(zerlege)
        s = stuecke[2]
        print(f"{zerlege.__name__}: {len(stuecke)} Stücke, zum Beispiel:")
        print(f"  herkunft:   {s.herkunft or '(keine)'}")
        print(f"  abschnitte: {s.abschnitte}")
        print(f"  text:       {s.text}\n")
