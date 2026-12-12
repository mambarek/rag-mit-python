# /// script
# requires-python = ">=3.12"
# dependencies = ["pypdf==7.3.1", "python-docx==1.2.0", "beautifulsoup4==4.15.0",
#                 "pandas==3.1.2", "httpx==0.29.0", "numpy==2.5.5",
#                 "sentence-transformers==6.3.0"]
# ///
"""Andere Quellen laden und bereinigen (Lektion 2.6).

Aufruf in diesem Ordner: uv run quellen.py pdf
  pdf --roh | pdf --regex   eine Seite roh oder mit dem ersten Regex-Versuch
  messen [roh bereinigt ueberschriften markdown]   wie oft das richtige Stück vorn ist
  dateien   Word, HTML, Datenbank und Tabelle als Abschnitte
  web    kleine Website: robots.txt, Crawler, Schnittstelle
  alle   alle Quellen zusammen, ohne Duplikate
"""
import json
import re
import sqlite3
import sys
import textwrap
import threading
import time
import unicodedata
import urllib.robotparser
from collections import Counter
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urljoin

import numpy as np

HIER = Path(__file__).resolve().parent
BEISPIELE = HIER / "beispiele"
HANDBUCH = HIER.parents[1] / "handbuch"
TESTSET = HIER.parents[1] / "03-erst-messen" / "3.1-testset" / "testset.jsonl"
# dieselben sechs Dateien, aus denen beispiele/handbuch.pdf gesetzt ist
DATEIEN = ["urlaub.md", "arbeit.md", "reisen.md", "technik.md", "buero.md",
           "weiterbildung.md"]
BREITE = 86  # Zeichen je Zeile, damit im Terminal der Aufnahme nichts umbricht

# Zerlegen nehmen wir unverändert aus 2.4 (wie in 2.5: Ordner hinten an sys.path)
sys.path.append(str(HIER.parent / "2.4-antwort"))
from laden import teile_saetze, zerlege  # noqa: E402


@dataclass
class Abschnitt:
    quelle: str
    titel: str
    text: str
    seite: int | None = None  # Metadaten: alles, was über den Text etwas sagt
    datum: str | None = None
    besitzer: str | None = None
    zugriff: str = "alle"


# ---------- Bereinigen ----------

def bereinige(text):
    """Vereinheitlicht Zeichen (NFKC, etwa die Ligatur ﬁ zu fi), fasst Leerraum zusammen."""
    return " ".join(unicodedata.normalize("NFKC", text).split())


def nur_mit_regex(text):
    """Der erste Versuch: Seitenzahl und Leerraum mit regulären Ausdrücken entfernen."""
    text = re.sub(r"Seite \d+ von \d+", "", text)  # \d+: eine oder mehrere Ziffern
    return re.sub(r"\s+", " ", text).strip()  # \s+: Leerzeichen und Zeilenumbrüche


def heile_trennung(text):
    """Setzt Wörter wieder zusammen, die der Blocksatz am Zeilenende getrennt hat."""
    text = re.sub(r"(\w)-\n(und|oder|bis|sowie)\b", r"\1- \2", text)  # Kopf- und Fußzeile
    text = re.sub(r"(\w)-\n([a-zäöüß])", r"\1\2", text)  # Perso-nalportal: Personalportal
    return re.sub(r"(\w)-\n(\w)", r"\1-\2", text)  # E-Mail bleibt E-Mail


def ohne_ziffern(zeile):
    return re.sub(r"\d+", "#", zeile)


def kopf_und_fuss(seiten):
    """Zeilen, die auf mindestens der Hälfte der Seiten ganz oben oder ganz unten stehen."""
    if len(seiten) < 2:
        return set()
    zaehler = Counter()
    for zeilen in seiten:
        if zeilen:
            zaehler.update({ohne_ziffern(zeilen[0]), ohne_ziffern(zeilen[-1])})
    mindestens = max(2, len(seiten) / 2)  # bei zwei Seiten muss es auf beiden stehen
    return {zeile for zeile, n in zaehler.items() if n >= mindestens}


# ---------- PDF ----------

def zeilen_mit_groesse(seite):
    """Die Zeilen einer Seite von oben nach unten, jede mit ihrer Schriftgröße."""
    teile = {}

    def merke(text, cm, tm, schrift, groesse):  # pypdf ruft das für jedes Textstück auf
        if text.strip("\n"):
            hoehe = round(cm[5] + tm[5] * cm[3])
            groesse = round(groesse * tm[0], 1)  # tm[0]: wie stark die Schrift skaliert ist
            teile.setdefault(hoehe, []).append((groesse, text.strip("\n")))

    seite.extract_text(visitor_text=merke)
    zeilen = []
    for hoehe in sorted(teile, reverse=True):
        zeile = "".join(t for _, t in teile[hoehe]).strip()
        if zeile:
            zeilen.append((max(g for g, _ in teile[hoehe]), zeile))
    return zeilen


def schriftgroessen(seiten):
    """Die häufigste Größe ist Text; größere sind Überschriften, die größte zuerst."""
    zeichen = Counter()
    for zeilen in seiten:
        for groesse, zeile in zeilen:
            zeichen[groesse] += len(zeile)
    text = zeichen.most_common(1)[0][0]
    return text, sorted((g for g in zeichen if g > text), reverse=True)


def lies_pdf(pfad):
    """PDF in Abschnitte: ohne Kopf- und Fußzeilen, ohne Trennungen, mit Überschriften."""
    from pypdf import PdfReader

    leser = PdfReader(pfad)
    angaben = leser.metadata  # Titel, Autor, Datum, wenn das PDF sie mitbringt
    datum = besitzer = None
    if angaben:
        besitzer = angaben.author
        if angaben.creation_date:
            datum = angaben.creation_date.date().isoformat()
    seiten = [zeilen_mit_groesse(s) for s in leser.pages]
    weg = kopf_und_fuss([[zeile for _, zeile in zeilen] for zeilen in seiten])
    _, ueberschriften = schriftgroessen(seiten)
    abschnitte, titel, seite, teile = [], None, None, []

    def fertig():
        if titel and teile:
            text = bereinige(heile_trennung("\n".join(teile)))
            abschnitte.append(Abschnitt(Path(pfad).name, titel, text, seite, datum,
                                        besitzer))

    for nummer, zeilen in enumerate(seiten, 1):
        for groesse, zeile in zeilen:
            if ohne_ziffern(zeile) in weg:
                continue
            if groesse in ueberschriften:
                fertig()
                titel, seite, teile = zeile, nummer, []
            else:
                teile.append(zeile)
    fertig()
    return abschnitte


def seiten_ohne_text(pfad):
    """Seiten, aus denen pypdf keinen Text holt: meist gescannt, brauchen OCR (8.4)."""
    from pypdf import PdfReader

    seiten = PdfReader(pfad).pages
    return [n for n, s in enumerate(seiten, 1) if not s.extract_text().strip()]


# ---------- Word, HTML, Datenbank, Tabelle ----------

def tabelle_als_saetze(zeilen):
    """Erste Zeile sind die Spaltennamen; jede weitere wird ein Satz „Spalte: Wert, …“."""
    kopf, *rest = zeilen
    return [", ".join(f"{k}: {v}" for k, v in zip(kopf, zeile)) + "." for zeile in rest]


def lies_word(pfad):
    """Absätze und Tabellen in der Reihenfolge des Dokuments, geteilt an Überschriften."""
    import docx
    from docx.table import Table

    dok = docx.Document(pfad)
    angaben = dok.core_properties
    datum = angaben.created.date().isoformat() if angaben.created else None
    abschnitte, titel, teile = [], None, []

    def fertig():
        if titel and teile:
            abschnitte.append(Abschnitt(Path(pfad).name, titel, bereinige(" ".join(teile)),
                                        datum=datum, besitzer=angaben.author))

    for block in dok.iter_inner_content():  # .paragraphs allein ließe die Tabellen weg
        if isinstance(block, Table):
            zeilen = [[zelle.text for zelle in zeile.cells] for zeile in block.rows]
            teile += tabelle_als_saetze(zeilen)
        elif block.style.name.startswith("Heading"):  # Überschrift an der Formatvorlage
            fertig()
            titel, teile = block.text, []
        elif block.text.strip():
            teile.append(block.text)
    fertig()
    return abschnitte


WEG = ["script", "style", "nav", "header", "footer"]  # auf jeder Seite gleich, kein Inhalt


def lies_html(html, quelle):
    """Nur der Inhalt: Menü, Cookie-Hinweis, Fußzeile weg; ein Abschnitt je <h2>."""
    from bs4 import BeautifulSoup

    suppe = BeautifulSoup(html, "html.parser")
    metas = suppe.find_all("meta", attrs={"name": True})  # etwa <meta name="date" …>
    angaben = {m["name"]: m.get("content") for m in metas}
    inhalt = suppe.find("main")  # der Hauptteil, wenn die Seite ihn auszeichnet
    if inhalt is None:  # sonst wegwerfen, was auf jeder Seite gleich ist
        for tag in suppe.find_all(WEG) + suppe.select(".cookie"):
            tag.decompose()
        inhalt = suppe
    abschnitte = []
    for h2 in inhalt.find_all("h2"):
        teile = []
        for nachbar in h2.find_next_siblings():
            if nachbar.name in ("h1", "h2"):
                break
            teile.append(nachbar.get_text(" ", strip=True))
        abschnitte.append(Abschnitt(quelle, h2.get_text(strip=True),
                                    bereinige(" ".join(teile)), datum=angaben.get("date"),
                                    besitzer=angaben.get("author")))
    return abschnitte


def lies_formulare(pfad, besitzer="Personalabteilung"):
    """Jede Zeile der Tabelle formulare wird ein Satz nach fester Vorlage."""
    db = sqlite3.connect(pfad)
    zeilen = db.execute("SELECT nummer, zweck FROM formulare ORDER BY nummer").fetchall()
    db.close()
    return [Abschnitt(Path(pfad).name, f"Formular {nummer}",
                      f"Das Formular {nummer} brauchst du für {zweck}.", besitzer=besitzer)
            for nummer, zweck in zeilen]


def lies_tabelle(pfad, titel, besitzer=None):
    """CSV mit pandas; jede Zeile mit ihren Spaltennamen, die Tabelle wird ein Abschnitt."""
    import pandas as pd

    tabelle = pd.read_csv(pfad, sep=";")  # ohne sep liest pandas eine einzige Spalte
    zeilen = [list(tabelle.columns)] + tabelle.astype(str).values.tolist()
    return [Abschnitt(Path(pfad).name, titel, " ".join(tabelle_als_saetze(zeilen)),
                      besitzer=besitzer)]


# ---------- Webseite ----------

NAME = "nordwind-lader"  # so meldet sich unser Programm bei der Website (User-Agent)


class LeiserHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):  # keine Zeile je Abruf im Terminal
        pass


@contextmanager
def website(ordner, port=0):
    """Ein kleiner Webserver auf dem eigenen Rechner, nur für die Vorführung.

    Mit `with website(ordner) as basis:` läuft er, solange der Block läuft; Port 0 heißt:
    der Rechner wählt einen freien.
    """
    server = ThreadingHTTPServer(("127.0.0.1", port),
                                 partial(LeiserHandler, directory=str(ordner)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def darf_laden(url, name=NAME):
    """Fragt die robots.txt: Ist die Seite erlaubt, wie lange zwischen Abrufen warten?"""
    import httpx

    antwort = httpx.get(urljoin(url, "/robots.txt"), headers={"User-Agent": name},
                        timeout=10)
    if antwort.status_code >= 500:  # Website gestört: dann gilt alles als verboten
        return False, None
    regeln = urllib.robotparser.RobotFileParser()
    regeln.parse(antwort.text.splitlines() if antwort.status_code < 400 else [])  # keine
    return regeln.can_fetch(name, url), regeln.crawl_delay(name)  # robots.txt: alles frei


ZULETZT = {}  # je Website: wann wir sie zuletzt abgerufen haben


def abrufen(url, name=NAME):
    """Holt eine Adresse nur, wenn robots.txt es erlaubt; wartet vorher den Crawl-delay."""
    import httpx

    erlaubt, pause = darf_laden(url, name)
    if not erlaubt:
        return None
    seite = urljoin(url, "/")
    warten = ZULETZT.get(seite, 0) + (pause or 0) - time.monotonic()
    if warten > 0:
        time.sleep(warten)
    antwort = httpx.get(url, headers={"User-Agent": name}, timeout=10)
    ZULETZT[seite] = time.monotonic()
    antwort.raise_for_status()
    return antwort


def lade_webseite(url, name=NAME):
    """Eine Seite als Abschnitte; eine verbotene Seite wird gar nicht abgerufen."""
    antwort = abrufen(url, name)
    return [] if antwort is None else lies_html(antwort.text, url)


def links(html, url):
    """Alle Links einer Seite, die auf derselben Website bleiben, als volle Adressen."""
    from bs4 import BeautifulSoup

    seite = urljoin(url, "/")
    alle = [urljoin(url, a["href"]).split("#")[0]
            for a in BeautifulSoup(html, "html.parser").find_all("a", href=True)]
    return [link for link in dict.fromkeys(alle) if link.startswith(seite)]


def crawle(start, name=NAME, hoechstens=20):
    """Folgt von der Startseite aus den Links; liefert Abschnitte und ein Protokoll.

    Im Protokoll steht je Adresse die Zahl der Abschnitte, None heißt: verboten.
    """
    offen, gesehen, abschnitte, protokoll = [start], set(), [], []
    while offen and len(gesehen) < hoechstens:
        url = offen.pop(0)
        if url in gesehen:
            continue
        gesehen.add(url)
        antwort = abrufen(url, name)
        if antwort is None:
            protokoll.append((url, None))
            continue
        neu = lies_html(antwort.text, url)
        abschnitte += neu
        protokoll.append((url, len(neu)))
        offen += links(antwort.text, url)
    return abschnitte, protokoll


FELDER = {"abwesenheit": "Abwesenheit", "betrag_eur": "Pauschale in Euro"}


def lies_schnittstelle(url, titel, felder, name=NAME):
    """JSON von einer Schnittstelle: Feldnamen lesbar machen, jeder Eintrag ein Satz."""
    antwort = abrufen(url, name)
    if antwort is None:
        return []
    daten = antwort.json()  # aus dem JSON-Text werden Dictionaries und Listen
    zeilen = [list(felder.values())]
    zeilen += [[eintrag[feld] for feld in felder] for eintrag in daten["eintraege"]]
    return [Abschnitt(url, titel, " ".join(tabelle_als_saetze(zeilen)),
                      datum=daten.get("stand"), besitzer=daten.get("besitzer"))]


# ---------- Duplikate ----------

def normalform(text):
    """Nur die Wörter, kleingeschrieben: Satzzeichen und Großschreibung zählen nicht."""
    return " ".join(re.findall(r"\w+", text.lower()))


def ohne_doppelte(abschnitte):
    """Steht ein Text mehrfach da, bleibt die neuere Fassung (Datum), sonst die erste."""
    beste = {}
    for a in abschnitte:
        schluessel = normalform(a.text)
        if schluessel not in beste or (a.datum or "") > (beste[schluessel].datum or ""):
            beste[schluessel] = a
    return [a for a in abschnitte if beste[normalform(a.text)] is a]


def lade_alle(basis):
    """Alle Beispielquellen in einer Liste; basis ist die Adresse der Website."""
    return (lies_pdf(BEISPIELE / "handbuch.pdf")
            + lies_word(BEISPIELE / "reisekosten.docx")
            + lies_formulare(BEISPIELE / "nordwind.db")
            + lies_tabelle(BEISPIELE / "hotels.csv", "Hotelkosten je Nacht", "Reisestelle")
            + lade_webseite(basis + "/reisen.html")
            + lies_schnittstelle(basis + "/api/verpflegung.json", "Verpflegungspauschalen",
                                 FELDER))


def alle_quellen(basis):
    return ohne_doppelte(lade_alle(basis))


# ---------- Messen: die drei Stufen gegen das Markdown ----------

def roher_text(pfad):
    from pypdf import PdfReader

    return "\n".join(s.extract_text() for s in PdfReader(pfad).pages)


def bereinigter_text(pfad):
    """Stufe zwei: Kopf- und Fußzeilen weg, Trennungen geheilt, noch ohne Überschriften."""
    from pypdf import PdfReader

    seiten = [[z.rstrip() for z in s.extract_text().splitlines()]
              for s in PdfReader(pfad).pages]
    weg = kopf_und_fuss([[z.strip() for z in zeilen] for zeilen in seiten])
    behalten = [z for zeilen in seiten for z in zeilen
                if ohne_ziffern(z.strip()) not in weg]
    return bereinige(heile_trennung("\n".join(behalten)))


def stuecke(abschnitte, max_zeichen=300):
    """Wie in 2.3: lange Abschnitte nach Sätzen teilen; der Titel steht vor jedem Stück."""
    return [f"{a.titel}: {s}"
            for a in abschnitte for s in teile_saetze(a.text, max_zeichen)]


def markdown_stuecke():
    ergebnis = []
    for datei in DATEIEN:
        markdown = (HANDBUCH / datei).read_text(encoding="utf-8")
        ergebnis += [f"{a.titel}: {a.text}" for a in zerlege(markdown, datei)]
    return ergebnis


def testfragen():
    """Fragen aus dem Testset von Lektion 3.1, die Antwort in einem Abschnitt der sechs."""
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]
    return [f for f in fragen
            if len(f["quellen"]) == 1 and f["quellen"][0].split("#")[0] in DATEIEN]


def enthaelt(stueck, stichworte):
    """Stehen alle Stichworte als ganze Wörter im Stück? „IT“ zählt nicht in „mit“."""
    text = stueck.casefold()
    return all(re.search(rf"(?<!\w){re.escape(w.casefold())}(?!\w)", text)
               for w in stichworte)


def platz_eins(stuecke, fragen, embed):
    """Auf welchem Platz steht das erste Stück, in dem alle Stichworte der Frage stehen?"""
    vektoren = embed(stuecke)
    je_frage = []
    for f, frage in zip(fragen, embed([f["frage"] for f in fragen])):
        reihe = np.argsort(-(vektoren @ frage))
        rang = next((r for r, i in enumerate(reihe, 1)
                     if enthaelt(stuecke[i], f["stichworte"])), None)
        je_frage.append({"frage": f["frage"], "rang": rang, "oben": stuecke[reihe[0]]})
    return {"platz_1": sum(f["rang"] == 1 for f in je_frage),
            "unter_3": sum(f["rang"] is not None and f["rang"] <= 3 for f in je_frage),
            "je_frage": je_frage}


KOPF_FUSS = r"Nordwind GmbH · Mitarbeiterhandbuch|Seite \d+ von \d+"
GETRENNT = r"\w- (?!und\b|oder\b|bis\b|sowie\b)[a-zäöüß]"  # „Formu- lar“, nicht „Kopf- und“


def maengel(stuecke):
    """Wie viele Stücke Kopf- oder Fußzeile enthalten, wie viele Wörter getrennt blieben."""
    kopf_fuss = sum(bool(re.search(KOPF_FUSS, s)) for s in stuecke)
    getrennt = sum(len(re.findall(GETRENNT, s)) for s in stuecke)
    return kopf_fuss, getrennt


def vergleiche(vorher, nachher):
    """Frage für Frage: wie oft nachher auf Platz 1 und vorher nicht, und umgekehrt."""
    paare = list(zip(vorher, nachher))
    besser = sum(n["rang"] == 1 and v["rang"] != 1 for v, n in paare)
    schlechter = sum(v["rang"] == 1 and n["rang"] != 1 for v, n in paare)
    return besser, schlechter


# ---------- Befehle ----------

SEITE = 4  # diese Seite zeigt die Vorführung


def umbrechen(text, einzug=""):
    """Auf BREITE umbrechen, nie am Bindestrich (sonst sähe es aus wie eine Trennung)."""
    return textwrap.fill(text, BREITE, initial_indent=einzug, subsequent_indent=einzug,
                         break_on_hyphens=False)


def drucke(text, einzug="   "):
    print(umbrechen(text, einzug))


def zeige_pdf(art, seite=SEITE):
    pdf = BEISPIELE / "handbuch.pdf"
    if art in ("--roh", "--regex"):
        from pypdf import PdfReader

        text = PdfReader(pdf).pages[seite - 1].extract_text()
        print(text if art == "--roh" else umbrechen(nur_mit_regex(text)))
        return
    abschnitte = [a for a in lies_pdf(pdf) if a.seite == seite]
    a = abschnitte[0]
    print(f"{a.quelle} · Datum {a.datum} · Besitzer {a.besitzer} · Zugriff {a.zugriff}\n")
    for a in abschnitte:
        print(f"Seite {a.seite} · {a.titel}")
        drucke(a.text)
    leer = seiten_ohne_text(pdf)
    print(f"\nSeiten ohne Text (brauchen OCR): {leer or 'keine'}")


LESARTEN = {"roh": "PDF roh", "bereinigt": "bereinigt",
            "ueberschriften": "mit Überschriften", "markdown": "Markdown-Dateien"}


def stuecke_fuer(lesart):
    pdf = BEISPIELE / "handbuch.pdf"
    if lesart == "roh":
        return teile_saetze(" ".join(roher_text(pdf).split()), 300)
    if lesart == "bereinigt":
        return teile_saetze(bereinigter_text(pdf), 300)
    if lesart == "ueberschriften":
        return stuecke(lies_pdf(pdf))
    return markdown_stuecke()


def messen(lesarten):
    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")

    def embed(texte):
        return modell.encode(texte, normalize_embeddings=True)

    fragen = testfragen()
    print(f"{len(fragen)} Fragen aus dem Testset, je eine Quelle\n")
    print(f"{'Lesart':<18} {'Stücke':>6} {'Platz 1':>8} {'unter den ersten 3':>19}"
          "  besser / schlechter als roh")
    roh, inhalt = None, []
    for lesart in lesarten:
        liste = stuecke_fuer(lesart)
        e = platz_eins(liste, fragen, embed)
        if lesart == "roh":
            roh, vergleich = e["je_frage"], "–"
        else:
            vergleich = "{} / {}".format(*vergleiche(roh, e["je_frage"])) if roh else ""
        print(f"{LESARTEN[lesart]:<18} {len(liste):>6} {e['platz_1']:>8} {e['unter_3']:>19}"
              f"  {vergleich:^27}")
        inhalt.append((LESARTEN[lesart], *maengel(liste)))
    print(f"\n{'Was in den Stücken steht':<24} {'mit Kopf- oder Fußzeile':>24}"
          f" {'getrennte Wörter':>17}")
    for name, kopf_fuss, getrennt in inhalt:
        print(f"{name:<24} {kopf_fuss:>24} {getrennt:>17}")


def zeige_dateien():
    reisen = (BEISPIELE / "web" / "reisen.html").read_text(encoding="utf-8")
    hotels = lies_tabelle(BEISPIELE / "hotels.csv", "Hotelkosten je Nacht", "Reisestelle")
    quellen = [lies_word(BEISPIELE / "reisekosten.docx"), lies_html(reisen, "reisen.html"),
               lies_formulare(BEISPIELE / "nordwind.db"), hotels]
    for nummer, abschnitte in enumerate(quellen):
        a = abschnitte[0]
        datum = f" · Datum {a.datum}" if a.datum else ""
        print(("\n" if nummer else "") + f"{a.quelle}{datum} · Besitzer {a.besitzer}")
        for a in abschnitte:
            drucke(f"{a.titel}: {a.text}")


def zeige_web():
    robots = (BEISPIELE / "web" / "robots.txt").read_text(encoding="utf-8")
    print("robots.txt der Website:")
    for zeile in robots.splitlines():
        print("   " + zeile)
    with website(BEISPIELE / "web") as basis:
        print(f"\nCrawler startet bei {basis}/ als {NAME}")
        beginn = time.monotonic()
        abschnitte, protokoll = crawle(basis + "/")
        dauer = time.monotonic() - beginn
        for url, anzahl in protokoll:
            pfad = url[len(basis):]
            if anzahl is None:
                print(f"   {pfad:<24} verboten, nicht abgerufen")
                continue
            titel = ", ".join(a.titel for a in abschnitte if a.quelle == url)
            print(f"   {pfad:<24} {anzahl} Abschnitte {titel}".rstrip())
        abrufe = sum(anzahl is not None for _, anzahl in protokoll)
        print(f"   {abrufe} Seiten abgerufen in {dauer:.1f} s, dazwischen gewartet")
        api = lies_schnittstelle(basis + "/api/verpflegung.json", "Verpflegungspauschalen",
                                 FELDER)
    print("\nSchnittstelle /api/verpflegung.json")
    for a in api:
        print(f"{a.titel} · Stand {a.datum} · Besitzer {a.besitzer}")
        drucke(a.text)


def zeige_alle():
    with website(BEISPIELE / "web") as basis:
        vorher = lade_alle(basis)
    print(f"{'Quelle':<20} {'Abschnitte':>10}  {'Datum':<11} Besitzer")
    for quelle in dict.fromkeys(a.quelle for a in vorher):
        liste = [a for a in vorher if a.quelle == quelle]
        name = quelle.rsplit("/", 1)[-1]
        erster = liste[0]
        print(f"{name:<20} {len(liste):>10}  {erster.datum or '–':<11} {erster.besitzer}")
    nachher = ohne_doppelte(vorher)
    weg = [a for a in vorher if a not in nachher]
    doppelt = ", ".join(f"{a.titel} ({a.quelle})" for a in weg)
    print(f"\nzusammen {len(vorher)}, doppelt {len(weg)}: {doppelt}")
    print(f"bleiben {len(nachher)}")


if __name__ == "__main__":
    befehl = sys.argv[1] if len(sys.argv) > 1 else "pdf"
    weitere = sys.argv[2:]
    if befehl == "pdf" and weitere in ([], ["--roh"], ["--regex"]):
        zeige_pdf(weitere[0] if weitere else None)
    elif befehl == "messen" and all(lesart in LESARTEN for lesart in weitere):
        messen(weitere or list(LESARTEN))
    elif befehl == "dateien":
        zeige_dateien()
    elif befehl == "web":
        zeige_web()
    elif befehl == "alle":
        zeige_alle()
    else:
        print(__doc__)
