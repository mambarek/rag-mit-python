# /// script
# requires-python = ">=3.12"
# dependencies = ["typst==0.15.2", "pypdf==7.3.1", "python-docx==1.2.0"]
# ///
"""Baut die Beispieldateien für Lektion 2.6 (automatisch erstellt, Inhalt aus dem Handbuch).

Aufruf in diesem Ordner: uv run beispiele_erzeugen.py
Ergebnis in beispiele/: handbuch.pdf, reisekosten.docx, nordwind.db, hotels.csv und web/
(kleines Intranet mit robots.txt und einer Schnittstelle).
Du musst das nicht ausführen; die Dateien liegen schon im Repo. Das Skript zeigt, wie sie
entstanden sind.
"""
import json
import re
import sqlite3
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HIER = Path(__file__).resolve().parent
HANDBUCH = HIER.parents[1] / "handbuch"
# ohne einkauf.md (eingeschleuster Text, Lektion 5.3) und personal.md (nur für das Personal)
DATEIEN = ["urlaub.md", "arbeit.md", "reisen.md", "technik.md", "buero.md",
           "weiterbildung.md"]

# Typst setzt das PDF wie eine Textverarbeitung: Blocksatz, Trennung, Kopf- und Fußzeile.
# A5, damit eine Zeile des rohen Textes ins Terminal passt; Kapitel ohne Seitenumbruch,
# damit Sätze und Tabellen über Seitengrenzen laufen wie in echten PDFs
KOPF = r"""
#set document(title: "Mitarbeiterhandbuch", author: "Personalabteilung Nordwind",
  date: datetime(year: 2026, month: 3, day: 1))
#set page(paper: "a5", margin: (x: 1.7cm, top: 2.0cm, bottom: 2.2cm),
  header: [#set text(9pt); Nordwind GmbH · Mitarbeiterhandbuch #h(1fr) Stand: 1. März 2026],
  footer: context [#set text(9pt); #h(1fr) Seite #counter(page).display() von
    #counter(page).final().first() #h(1fr)])
#set text(lang: "de", size: 11pt, hyphenate: true, costs: (widow: 0%, orphan: 0%))
#set par(justify: true)
#show heading.where(level: 1): it => { v(0.6em); set text(18pt); it; v(0.4em) }
#show heading.where(level: 2): it => { set text(13pt); v(0.3em); it }
"""

VERPFLEGUNG = ("Für Reisetage gibt es eine Verpflegungspauschale: 14 Euro bei mehr als "
               "acht Stunden\nAbwesenheit, 28 Euro für einen vollen Tag.")
VERPFLEGUNG_TABELLE = """Für Reisetage gibt es eine Verpflegungspauschale:

#table(columns: 2, align: (left, right),
  table.header(repeat: false, [*Abwesenheit*], [*Pauschale*]),
  [mehr als acht Stunden], [14 Euro], [voller Tag], [28 Euro])
"""

FORMULARE = [("F-17", "die Abrechnung der Reisekosten"),
             ("F-24", "den Antrag auf Arbeiten aus dem Ausland"),
             ("F-31", "den Antrag auf Bildungsurlaub")]

HOTELS = ("Ort;Grenze je Nacht in Euro\n"
          "Hamburg;150\nMünchen;150\nFrankfurt;150\nübrige Orte in Deutschland;120\n")

# Menü auf jeder Seite des Intranets; der Crawler in quellen.py folgt diesen Links
MENUE = """<header><nav><a href="/">Startseite</a> <a href="/reisen.html">Reisen</a>
<a href="/intern/gehaelter.html">Gehälter</a></nav></header>"""

STARTSEITE = f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><title>Nordwind Intranet</title></head>
<body>
{MENUE}
<main><h1>Willkommen im Intranet</h1><p>Wähle oben einen Bereich.</p></main>
</body></html>
"""

WEBSEITE = f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8"><title>Reisen · Nordwind Intranet</title>
<meta name="author" content="Personalabteilung"><meta name="date" content="2026-03-15">
<script>window.statistik = {{seite: "reisen"}};</script>
<style>nav a {{ margin: 0 8px; }}</style></head>
<body>
{MENUE}
<div class="cookie">Wir verwenden Cookies. <button>Alle akzeptieren</button></div>
<main>
<h1>Dienstreisen</h1>
<h2>Bahn und Flug</h2>
<p>Bahnfahrten in der zweiten Klasse werden vollständig erstattet. Die erste Klasse ist
nur bei Fahrten von mehr als vier Stunden erlaubt. Flüge sind innerhalb Deutschlands
nur erlaubt, wenn die Bahnfahrt länger als sechs Stunden dauert.</p>
<h2>Hotel</h2>
<p>Für eine Übernachtung in Deutschland erstattet Nordwind bis zu 120 Euro, in Hamburg,
München und Frankfurt bis zu 150 Euro.</p>
<p>Buche möglichst über das Reiseportal, dann zahlt die Firma direkt.</p>
</main>
<footer>Impressum · Datenschutz · © Nordwind GmbH</footer>
</body></html>
"""

ROBOTS = "User-agent: *\nDisallow: /intern/\nCrawl-delay: 2\n"
INTERN = f"""<!DOCTYPE html>
<html lang="de"><head><meta charset="utf-8">
<title>Gehälter · Nordwind Intranet</title></head>
<body>
{MENUE}
<main><h2>Gehälter</h2><p>Nur für die Personalabteilung.</p></main>
</body></html>
"""

# Die Schnittstelle des Reisekostensystems: Feldnamen für Programme, nicht für Menschen
SCHNITTSTELLE = {"stand": "2026-03-01", "besitzer": "Reisestelle",
                 "eintraege": [{"abwesenheit": "mehr als acht Stunden", "betrag_eur": 14},
                               {"abwesenheit": "voller Tag", "betrag_eur": 28}]}


def schuetze(text):
    """Zeichen, die in Typst etwas bedeuten, im Fließtext entwerten."""
    return re.sub(r"([#$_<>@`\\\[\]*])", r"\\\1", text)


def als_typst(markdown):
    markdown = re.sub(r"<!--.*?-->\n?", "", markdown)
    markdown = markdown.replace(VERPFLEGUNG, "@TABELLE@")
    zeilen = []
    for zeile in markdown.splitlines():
        if zeile.startswith("## "):
            zeilen.append("== " + schuetze(zeile[3:]))
        elif zeile.startswith("# "):
            zeilen.append("= " + schuetze(zeile[2:]))
        else:
            zeilen.append(schuetze(zeile))
    return "\n".join(zeilen).replace(r"\@TABELLE\@", VERPFLEGUNG_TABELLE)


def bindestrich_wie_textverarbeitung(pdf):
    """Typst legt den Bindestrich im PDF als weiches Trennzeichen (U+00AD) ab.

    PDFs aus einer Textverarbeitung liefern an dieser Stelle „-“; so wird es hier auch.
    """
    from pypdf import PdfReader, PdfWriter

    schreiber = PdfWriter(clone_from=PdfReader(pdf))
    for seite in schreiber.pages:
        for schrift in seite["/Resources"].get("/Font", {}).values():
            tabelle = schrift.get_object().get("/ToUnicode")
            if tabelle is not None:
                strom = tabelle.get_object()
                strom.set_data(re.sub(rb"<00[Aa][Dd]>", b"<002D>", strom.get_data()))
    schreiber.write(pdf)


def baue_pdf(handbuch, ziel):
    import typst

    teile = [als_typst((handbuch / d).read_text(encoding="utf-8")) for d in DATEIEN]
    with tempfile.TemporaryDirectory() as tmp:
        quelle = Path(tmp) / "handbuch.typ"
        quelle.write_text(KOPF + "\n\n".join(teile), encoding="utf-8")
        typst.compile(str(quelle), output=str(ziel))
    bindestrich_wie_textverarbeitung(ziel)


def baue_word(ziel):
    import docx

    dok = docx.Document()
    dok.core_properties.author = "Personalabteilung"
    dok.core_properties.created = datetime(2026, 2, 1, 9, 0)
    kopf = dok.sections[0].header.paragraphs[0]
    kopf.text = "Nordwind GmbH · Reisekosten · Stand: 1. Februar 2026"
    dok.add_heading("Reisekosten", level=1)
    dok.add_heading("Verpflegung", level=2)
    dok.add_paragraph("Für Reisetage gibt es eine Verpflegungspauschale:")
    tabelle = dok.add_table(rows=3, cols=2)
    werte = [("Abwesenheit", "Pauschale"), ("mehr als acht Stunden", "14 Euro"),
             ("voller Tag", "28 Euro")]
    for zeile, (links, rechts) in zip(tabelle.rows, werte):
        zeile.cells[0].text, zeile.cells[1].text = links, rechts
    dok.add_paragraph("Ist ein Essen im Hotelpreis enthalten, wird die Pauschale gekürzt.")
    dok.add_heading("Bewirtung", level=2)
    dok.add_paragraph("Lädst du Kundinnen oder Kunden zum Essen ein, erstattet Nordwind "
                      "bis zu 60 Euro pro Person.")
    dok.save(ziel)


def baue_datenbank(ziel):
    ziel.unlink(missing_ok=True)
    db = sqlite3.connect(ziel)
    db.execute("CREATE TABLE formulare (nummer TEXT, zweck TEXT)")
    db.executemany("INSERT INTO formulare VALUES (?, ?)", FORMULARE)
    db.commit()
    db.close()


def baue_webseite(ordner):
    (ordner / "intern").mkdir(parents=True, exist_ok=True)
    (ordner / "api").mkdir(exist_ok=True)
    (ordner / "index.html").write_text(STARTSEITE, encoding="utf-8")
    (ordner / "reisen.html").write_text(WEBSEITE, encoding="utf-8")
    (ordner / "robots.txt").write_text(ROBOTS, encoding="utf-8")
    (ordner / "intern" / "gehaelter.html").write_text(INTERN, encoding="utf-8")
    json_text = json.dumps(SCHNITTSTELLE, ensure_ascii=False, indent=2) + "\n"
    (ordner / "api" / "verpflegung.json").write_text(json_text, encoding="utf-8")


def baue_alles(handbuch, ziel):
    ziel.mkdir(parents=True, exist_ok=True)
    baue_pdf(handbuch, ziel / "handbuch.pdf")
    baue_word(ziel / "reisekosten.docx")
    baue_datenbank(ziel / "nordwind.db")
    (ziel / "hotels.csv").write_text(HOTELS, encoding="utf-8")
    baue_webseite(ziel / "web")


if __name__ == "__main__":
    ziel = Path(sys.argv[1]) if len(sys.argv) > 1 else HIER / "beispiele"
    baue_alles(HANDBUCH, ziel)
    for datei in sorted(p for p in ziel.rglob("*") if p.is_file()):
        print(f"{datei.relative_to(ziel)}: {datei.stat().st_size} Bytes")
