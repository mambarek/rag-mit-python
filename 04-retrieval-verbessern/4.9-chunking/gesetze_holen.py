"""Lädt die acht Arbeitsgesetze als XML und wandelt sie in Markdown um.

Aufbau jeder Datei: # Gesetz (Kürzel), ## Abschnitt, ### § n Titel, darunter die Absätze.
Ausgelassen: Eingangsformel, Inhaltsübersicht, Fußnoten, weggefallene Paragraphen, Anlagen.

Schreibt nach gesetze_neu/ und meldet, was sich gegenüber gesetze/ geändert hat.
gesetze/ bleibt unverändert: Das Testset passt zu den Texten vom 13.12.2026.

    uv run python gesetze_holen.py
"""
import io
import sys
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HIER = Path(__file__).parent
ADRESSE = "https://www.gesetze-im-internet.de/{}/xml.zip"
KUERZEL = ("arbzg", "burlg", "entgfg", "kschg", "muschg_2018", "nachwg", "pflegezg",
           "tzbfg")


def text_aus(element) -> str:
    """Text eines Absatzes ohne Fußnoten; jeder Listenpunkt (DT) beginnt eine neue Zeile."""
    teile = []

    def lauf(e):
        if e.tag in ("FnR", "SUP"):  # Verweis auf eine Fußnote
            return
        if e.tag == "DT":  # Nummer eines Listenpunkts, z. B. „1.“
            teile.append("\n" + " ".join("".join(e.itertext()).split()) + " ")
            if e.tail:
                teile.append(e.tail)
            return
        if e.tag == "BR":
            teile.append(" ")
        if e.text:
            teile.append(e.text)
        for kind in e:
            lauf(kind)
            if kind.tail and kind.tag != "DT":
                teile.append(kind.tail)

    lauf(element)
    zeilen = "".join(teile).split("\n")
    return "\n".join(" ".join(z.split()) for z in zeilen if z.strip())


def ganz(element) -> str:
    """Der ganze Text eines Elements, auch aus Unterelementen; ohne Element leer."""
    return " ".join("".join(element.itertext()).split()) if element is not None else ""


def umwandeln(xml: bytes) -> tuple[str, str]:
    """XML eines Gesetzes → (Kürzel, Markdown)."""
    normen = ET.fromstring(xml).findall("norm")
    meta = normen[0].find("metadaten")
    abk = meta.findtext("jurabk").strip()
    name = (meta.findtext("kurzue") or meta.findtext("langue")).strip()
    zeilen = [f"# {name} ({abk})", ""]
    for norm in normen[1:]:
        m = norm.find("metadaten")
        gliederung = m.find("gliederungseinheit")
        if gliederung is not None:  # Abschnitt
            bez = ganz(gliederung.find("gliederungsbez"))
            titel = ganz(gliederung.find("gliederungstitel"))
            if "Anlage" in bez:
                break
            zeilen += [f"## {' · '.join(x for x in (bez, titel) if x)}", ""]
            continue
        enbez = (m.findtext("enbez") or "").strip()
        if not enbez.startswith("§"):
            continue  # Eingangsformel, Inhaltsübersicht
        titel = ganz(m.find("titel"))
        inhalt = norm.find("textdaten/text/Content")
        if inhalt is None:
            continue
        absaetze = [a for a in (text_aus(p) for p in inhalt.findall("P")) if a]
        if not absaetze or absaetze == ["(weggefallen)"] or "(weggefallen)" in titel:
            continue
        zeilen += [f"### {enbez} {titel}".rstrip(), ""]
        for a in absaetze:
            zeilen += [a, ""]
    return abk, "\n".join(zeilen).rstrip() + "\n"


def aus_zip(daten: bytes) -> bytes:
    """Das Archiv enthält genau eine XML-Datei."""
    with zipfile.ZipFile(io.BytesIO(daten)) as z:
        return z.read(next(n for n in z.namelist() if n.endswith(".xml")))


def unterschiede(neu: Path, alt: Path) -> list[str]:
    meldungen = []
    for p in sorted(neu.glob("*.md")):
        a = alt / p.name
        if not a.exists():
            meldungen.append(f"{p.name} fehlt in {alt.name}")
        elif a.read_text(encoding="utf-8") != p.read_text(encoding="utf-8"):
            meldungen.append(f"{p.name} geändert")
    return meldungen


def main(ziel: Path = HIER / "gesetze_neu", archive: Path | None = None):
    """archive: Ordner mit <kürzel>.zip statt Download (für Tests ohne Netz)."""
    if ziel.resolve() == (HIER / "gesetze").resolve():
        sys.exit("gesetze/ bleibt unverändert; bitte einen anderen Zielordner wählen.")
    ziel.mkdir(parents=True, exist_ok=True)
    for k in KUERZEL:
        if archive:
            daten = (archive / f"{k}.zip").read_bytes()
        else:
            with urllib.request.urlopen(ADRESSE.format(k), timeout=30) as antwort:
                daten = antwort.read()
        abk, md = umwandeln(aus_zip(daten))
        (ziel / f"{k}.md").write_text(md, encoding="utf-8")
        print(f"{abk:10} {md.count('### §'):3} Paragraphen")
    meldungen = unterschiede(ziel, HIER / "gesetze")
    print("\n".join(meldungen) or "keine Unterschiede zu gesetze/")


if __name__ == "__main__":
    main()
