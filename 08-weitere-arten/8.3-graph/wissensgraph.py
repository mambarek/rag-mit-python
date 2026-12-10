"""Neu in 8.3: ein Wissensgraph aus dem Handbuch, lokale und globale Suche wie bei GraphRAG.

  uv run python wissensgraph.py extrahiere            # rund sieben Minuten mit qwen3:8b
  uv run python wissensgraph.py zeige
  uv run python wissensgraph.py berichte              # Community Reports, rund 85 Sekunden
  uv run python wissensgraph.py nachbarn "Formular F-17"
  uv run python wissensgraph.py frage "Wofür brauche ich einen Beleg?" --weg lokal
"""
import argparse
import collections
import json
import os
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

import networkx as nx
import numpy as np
import openai
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

from dokument import lade
from laden import saetze

ORDNER = Path(__file__).parent
EXTRAKTION_DATEI = ORDNER / "wissensgraph.jsonl"
BERICHTE_DATEI = ORDNER / "berichte.json"

# Bei Prompts zählt jedes Zeichen. Ein \ am Zeilenende setzt die Zeile im Code fort,
# ohne Umbruch im Text.
EXTRAKTION = """Du baust einen Wissensgraphen aus dem Handbuch der Nordwind GmbH. \
Nenne aus dem Abschnitt die wichtigen Dinge (Entitäten): Regeln, Formulare, Fristen, \
Beträge, Stellen und Personen, Orte, Werkzeuge, Vorgänge wie Dienstreise oder \
Urlaubsantrag. Schreib jeden Namen kurz und so, wie er im Text steht, im Singular. Ein \
Formular heißt mit seiner Nummer, zum Beispiel F-17. Wähle für jede Entität die passende \
Art aus der Liste. Nenne dann die Beziehungen zwischen diesen Entitäten, jede mit einem \
kurzen Satz aus dem Text. Erfinde nichts, was nicht im Abschnitt steht."""
BERICHT = """Du fasst einen Ausschnitt eines Wissensgraphen aus dem Handbuch der Nordwind \
GmbH zusammen. titel: ein kurzer Titel für diese Gruppe. zusammenfassung: was die \
Entitäten und Beziehungen aussagen, mit allen Regeln, Fristen, Beträgen und Formularen, \
in höchstens fünf Sätzen."""
TEIL = """Du bekommst einen Bericht über einen Teil des Handbuchs der Nordwind GmbH und \
eine Frage. antwort: was der Bericht zur Frage beiträgt, als kurze Liste, leer, wenn \
nichts. punkte: wie hilfreich der Bericht für die Frage ist, von 0 bis 100."""
ANTWORT = """Du beantwortest Fragen zum Handbuch der Nordwind GmbH nur aus dem gegebenen \
Text. Nenne alles aus dem Text, was zur Frage passt, als kurze Liste. Steht nichts dazu \
im Text, sag das."""

ARTEN = Literal[
    "Stelle",
    "Formular",
    "Frist",
    "Betrag",
    "Ort",
    "Werkzeug",
    "Vorgang",
    "Regel",
    "Person",
    "Gegenstand",
]
GRENZE = {"extraktion": 2000}  # höchstens so viele Tokens Antwort, je Zweck
GRENZE_SONST = 1000
ZEIT = 180  # Sekunden je Aufruf
KEIN_BERICHT = "Dazu steht nichts in den Berichten."
WEGE = ("vektor5", "vektor10", "vektor_gleich", "lokal", "vektor5_lokal", "global",
        "alles", "orakel")
SCHWELLE = 0.85  # ab hier gehören zwei Namen zusammen (Kosinus)


class Entitaet(BaseModel):
    name: str
    art: ARTEN
    beschreibung: str


class Beziehung(BaseModel):
    von: str
    zu: str
    beschreibung: str


class Graphstueck(BaseModel):
    entitaeten: list[Entitaet]
    beziehungen: list[Beziehung]


class Bericht(BaseModel):
    titel: str
    zusammenfassung: str


class Teil(BaseModel):
    punkte: int
    antwort: str


class Antwort(BaseModel):
    antwort: str


def korpus():
    """Die Abschnitte, die die Rolle alle sehen darf, ohne Quarantäne (5.2, 5.3).
    Kennung „datei#Überschrift“ wie in den Testsets; Stücke eines Abschnitts verbunden.
    Stücke überlappen um einen Satz (2.3): Der doppelte Satz kommt nur einmal hinein."""
    texte = {}
    for s in lade():
        if s.zugriff != "alle":
            continue
        kennung = f"{s.quelle}#{s.abschnitte[0]}"
        if kennung not in texte:
            texte[kennung] = s.text
            continue
        erster, *rest = saetze(s.text)
        if texte[kennung].endswith(erster):
            texte[kennung] = " ".join([texte[kennung], *rest])
        else:  # das Stück davor ist in Quarantäne
            texte[kennung] = f"{texte[kennung]} {s.text}"
    return texte


@dataclass
class Kosten:
    """Zähler je Zweck: Aufrufe, Abbrüche (mit Grund) und Tokens („… ein“, „… aus“)."""
    aufrufe: collections.Counter = field(default_factory=collections.Counter)
    abbrueche: collections.Counter = field(default_factory=collections.Counter)
    tokens: collections.Counter = field(default_factory=collections.Counter)


def verbinde():
    """max_retries=0: Die Zeitgrenze gilt wirklich, und jeder Aufruf wird gezählt."""
    load_dotenv()
    return openai.OpenAI(base_url=os.environ["LLM_BASE_URL"],
                         api_key=os.environ["LLM_API_KEY"], max_retries=0)


def frage_modell(client, system, nachricht, klasse, zweck, kosten):
    """Wie frage_modell aus 7.4, dazu Grenzen für Länge und Zeit und Zähler. Abbruch und
    ungültiges JSON geben None und werden je Zweck gezählt; Fehler im Code brechen ab."""
    kosten.aufrufe[zweck] += 1
    schema = {"name": klasse.__name__.lower(), "schema": klasse.model_json_schema()}
    try:
        antwort = client.chat.completions.create(
            model=os.environ["LLM_MODEL"],
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": nachricht}],
            temperature=0,
            max_tokens=GRENZE.get(zweck, GRENZE_SONST),
            timeout=ZEIT,
            response_format={"type": "json_schema", "json_schema": schema},
            extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")),
        )
    except openai.APIError as fehler:  # Zeitgrenze, Verbindung, Fehler des Servers
        kosten.abbrueche[f"{zweck} {type(fehler).__name__}"] += 1
        return None
    kosten.tokens[f"{zweck} ein"] += antwort.usage.prompt_tokens
    kosten.tokens[f"{zweck} aus"] += antwort.usage.completion_tokens
    wahl = antwort.choices[0]
    if wahl.finish_reason == "length":
        kosten.abbrueche[f"{zweck} Länge"] += 1
        return None
    try:
        return klasse.model_validate_json(wahl.message.content)
    except ValidationError:
        kosten.abbrueche[f"{zweck} ungültig"] += 1
        return None


def extrahiere(client, texte, kosten, ziel):
    """Je Abschnitt ein Aufruf; jede Zeile wird sofort geschrieben (flush)."""
    ergebnis = {}
    with open(ziel, "w", encoding="utf-8") as aus:
        for kennung, text in texte.items():
            beginn = time.time()
            stueck = frage_modell(client, EXTRAKTION, f"Abschnitt {kennung}:\n{text}",
                                  Graphstueck, "extraktion", kosten)
            ergebnis[kennung] = stueck.model_dump() if stueck else None
            zeile = {"kennung": kennung, "sekunden": round(time.time() - beginn, 2),
                     "stueck": ergebnis[kennung]}
            aus.write(json.dumps(zeile, ensure_ascii=False) + "\n")
            aus.flush()
            n = len(stueck.entitaeten) if stueck else "ungültig"
            print(f"{kennung:48} {zeile['sekunden']:5.1f} s  {n} Entitäten", flush=True)
    return ergebnis


def lade_extraktion(pfad=EXTRAKTION_DATEI):
    zeilen = Path(pfad).read_text(encoding="utf-8").splitlines()
    return {z["kennung"]: z["stueck"] for z in map(json.loads, zeilen)}


def normal(name):
    """Einheitliche Schreibung: NFKC (z. B. „ﬁ“ wird „fi“), klein, ohne Kommas, Leerraum."""
    name = unicodedata.normalize("NFKC", name).casefold().replace(",", "")
    return " ".join(name.split())


def zusammenfuehren(namen, vektoren, schwelle=SCHWELLE):
    """Name -> Gewinner. Ein Hilfsgraph bekommt eine Kante je Paar mit Kosinus >= Schwelle;
    jeder zusammenhängende Teil wird ein Knoten, der kürzeste Name gewinnt."""
    hilfe = nx.Graph()
    hilfe.add_nodes_from(namen)
    if namen:
        aehnlich = vektoren @ vektoren.T  # Vektoren sind normiert: Skalarprodukt = Kosinus
        for i, j in zip(*np.nonzero(np.triu(aehnlich >= schwelle, k=1))):
            hilfe.add_edge(namen[i], namen[j])
    zu = {}
    for teil in nx.connected_components(hilfe):
        gewinner = min(teil, key=lambda n: (len(n), n))
        zu.update({n: gewinner for n in teil})
    return zu


def zusammengelegt(zu):
    """Die Gruppen mit mehr als einem Namen, sortiert (für die Ausgabe)."""
    gruppen = collections.defaultdict(list)
    for name, gewinner in zu.items():
        gruppen[gewinner].append(name)
    return sorted(sorted(g) for g in gruppen.values() if len(g) > 1)


def baue_wissensgraph(extraktion, modell, schwelle=SCHWELLE):
    """Knoten mit art, beschreibungen und abschnitte (Herkunft), Kanten mit beschreibungen.
    Gibt auch zurück, was verworfen wurde."""
    verworfen = collections.Counter()
    gueltig = {k: g for k, g in extraktion.items() if g is not None}
    verworfen["ungültig"] = len(extraktion) - len(gueltig)
    namen = sorted({normal(e["name"]) for g in gueltig.values() for e in g["entitaeten"]}
                   - {""})
    vektoren = modell.encode(namen, normalize_embeddings=True) if namen else None
    zu = zusammenfuehren(namen, vektoren, schwelle)
    wissensgraph = nx.Graph()
    arten = collections.defaultdict(list)
    for kennung, g in gueltig.items():
        for e in g["entitaeten"]:
            n = zu.get(normal(e["name"]))
            if n is None:
                verworfen["leerer Name"] += 1
                continue
            if n not in wissensgraph:
                wissensgraph.add_node(n, beschreibungen=[], abschnitte=set())
            wissensgraph.nodes[n]["beschreibungen"].append(e["beschreibung"])
            wissensgraph.nodes[n]["abschnitte"].add(kennung)
            arten[n].append(e["art"])
    for n, liste in arten.items():  # die häufigste Art; bei Gleichstand die zuerst gesehene
        wissensgraph.nodes[n]["art"] = collections.Counter(liste).most_common(1)[0][0]
    for g in gueltig.values():
        for b in g["beziehungen"]:
            a, z = zu.get(normal(b["von"])), zu.get(normal(b["zu"]))
            if a not in wissensgraph or z not in wissensgraph:
                verworfen["unbekanntes Ende"] += 1
            elif a == z:
                verworfen["Schleife"] += 1
            else:
                if not wissensgraph.has_edge(a, z):
                    wissensgraph.add_edge(a, z, beschreibungen=[])
                wissensgraph.edges[a, z]["beschreibungen"].append(b["beschreibung"])
    return wissensgraph, +verworfen  # + lässt Zähler mit 0 weg


class Vektorsuche:
    """Dieselbe Ebene wie der Graph: ganze Abschnitte, bge-m3, Kosinus mit numpy.
    Schlichter als die Suche des Assistenten (ohne Qdrant, BM25 und Reranker)."""

    def __init__(self, modell, texte):
        self.modell = modell
        self.kennungen = list(texte)
        eingaben = [f"{k.split('#', 1)[1]}\n{t}" for k, t in texte.items()]  # Titel, Text
        self.vektoren = modell.encode(eingaben, normalize_embeddings=True)

    def suche(self, frage, k):
        v = self.modell.encode(frage, normalize_embeddings=True)
        beste = np.argsort(-(self.vektoren @ v), kind="stable")[:k]
        return [self.kennungen[i] for i in beste]


class Entitaetssuche:
    """Lokale Suche, angelehnt an GraphRAG local: Entitäten finden, die zur Frage passen,
    dann ihre Abschnitte und ihre Beziehungen im Graphen holen."""

    def __init__(self, modell, wissensgraph, kennungen):
        self.modell = modell
        self.wissensgraph = wissensgraph
        self.rang = {k: i for i, k in enumerate(kennungen)}  # Reihenfolge im Korpus
        self.namen = sorted(wissensgraph.nodes)
        daten = wissensgraph.nodes
        eingaben = [f"{n}: {' '.join(daten[n]['beschreibungen'][:2])}" for n in self.namen]
        self.vektoren = modell.encode(eingaben, normalize_embeddings=True)

    def entitaeten(self, frage, n=2):
        v = self.modell.encode(frage, normalize_embeddings=True)
        return [self.namen[i] for i in np.argsort(-(self.vektoren @ v), kind="stable")[:n]]

    def lokal(self, frage, n=2):
        """Abschnitte der n besten Entitäten (nach Rang, dann wie im Korpus) und die
        Beziehungen ihrer direkten Kanten als Zeilen, höchstens zehn."""
        beste = self.entitaeten(frage, n)
        abschnitte = []
        for name in beste:
            for k in sorted(self.wissensgraph.nodes[name]["abschnitte"], key=self.rang.get):
                if k not in abschnitte:
                    abschnitte.append(k)
        zeilen = set()
        for name in beste:
            for a, b, daten in self.wissensgraph.edges(name, data=True):
                a, b = sorted((a, b))  # ungerichtet: jede Kante nur einmal
                zeilen.add(f"{a} – {b}: {' '.join(daten['beschreibungen'][:2])}")
        return abschnitte, sorted(zeilen)[:10]


def kontext(kennungen, texte, kanten=()):
    """Kennung und Text je Abschnitt, Leerzeile dazwischen; Beziehungen als eigener Teil."""
    teile = [f"{k}\n{texte[k]}" for k in kennungen]
    if kanten:
        teile.append("Beziehungen:\n" + "\n".join(f"- {z}" for z in kanten))
    return "\n\n".join(teile)


def antworte(client, kontext_text, frage, kosten, zweck="antwort"):
    """Derselbe Antwort-Prompt für jeden Weg; nur der Kontext unterscheidet sich."""
    a = frage_modell(client, ANTWORT, f"Text:\n{kontext_text}\n\nFrage: {frage}", Antwort,
                     zweck, kosten)
    return a.antwort if a else ""


def communities(wissensgraph):
    """Louvain mit festem seed (gleiches Ergebnis bei jedem Lauf); nur Communities mit mehr
    als einem Knoten, größte zuerst."""
    teile = nx.community.louvain_communities(wissensgraph, seed=42)
    return sorted((c for c in teile if len(c) > 1), key=lambda c: (-len(c), min(c)))


def community_text(wissensgraph, knoten):
    """Eingabe für einen Community Report: Knoten mit Art, dann Kanten im Teilgraphen."""
    daten = wissensgraph.nodes
    zeilen = [f"- {n} ({daten[n]['art']}): {' '.join(daten[n]['beschreibungen'][:2])}"
              for n in sorted(knoten)]
    teil = wissensgraph.subgraph(knoten)
    for a, b in sorted(tuple(sorted(k)) for k in teil.edges):
        zeilen.append(f"- {a} – {b}: {' '.join(teil.edges[a, b]['beschreibungen'][:2])}")
    return "\n".join(zeilen)


def schreibe_berichte(client, wissensgraph, gruppen, kosten):
    """Ein Community Report je Community; None, wenn der Aufruf scheitert."""
    return [frage_modell(client, BERICHT, community_text(wissensgraph, c), Bericht,
                         "bericht", kosten) for c in gruppen]


def beste_teile(teile, n=10):
    """Map-Ergebnisse auswählen: Punkte auf 0 bis 100 begrenzt, nur Punkte > 0 mit Antwort,
    die n besten; bei Gleichstand der frühere Report."""
    gut = []
    for i, t in enumerate(teile):
        if t is None:
            continue
        punkte = min(max(t.punkte, 0), 100)
        if punkte > 0 and t.antwort.strip():
            gut.append((i, Teil(punkte=punkte, antwort=t.antwort)))
    return sorted(gut, key=lambda x: (-x[1].punkte, x[0]))[:n]


def global_suche(client, berichte, frage, kosten):
    """Map-Reduce wie GraphRAG global: Jeder Report trägt zur Frage bei (Map), die besten
    Teilantworten werden zu einer Antwort (Reduce). Gibt auch die Zahl der Teile zurück."""
    teile = []
    for b in berichte:
        if b is None:  # Report gescheitert: nichts zu fragen
            teile.append(None)
            continue
        nachricht = f"Bericht: {b.titel}\n{b.zusammenfassung}\n\nFrage: {frage}"
        teile.append(frage_modell(client, TEIL, nachricht, Teil, "map", kosten))
    beste = beste_teile(teile)
    if not beste:  # kein Aufruf ohne Inhalt
        kosten.abbrueche["global ohne Teile"] += 1
        return KEIN_BERICHT, 0
    text = "\n\n".join(f"Teilantwort ({t.punkte} Punkte):\n{t.antwort}" for _, t in beste)
    return antworte(client, text, frage, kosten, zweck="reduce"), len(beste)


class Wege:
    """Wege zur Antwort, alle mit demselben Antwort-Prompt; nur der Kontext wechselt."""

    def __init__(self, texte, modell, wissensgraph, berichte=()):
        self.texte = texte
        self.vektor = Vektorsuche(modell, texte)
        self.entitaeten = Entitaetssuche(modell, wissensgraph, list(texte))
        self.berichte = list(berichte)

    def abschnitte(self, weg, frage, quellen=()):
        """Kennungen und Kanten-Zeilen, die ein Weg in den Kontext gibt (außer global)."""
        if weg == "vektor5":
            return self.vektor.suche(frage, 5), []
        if weg == "vektor10":
            return self.vektor.suche(frage, 10), []
        if weg == "alles":
            return list(self.texte), []
        if weg == "orakel":  # perfekte Suche: genau die Quellen, Reihenfolge wie im Korpus
            return [k for k in self.texte if k in quellen], []
        lokal, kanten = self.entitaeten.lokal(frage)
        if weg == "lokal":
            return lokal, kanten
        if weg == "vektor_gleich":  # so viele Abschnitte wie lokal: fairer Vergleich
            return self.vektor.suche(frage, len(lokal)), []
        if weg == "vektor5_lokal":
            v5 = self.vektor.suche(frage, 5)
            return v5 + [k for k in lokal if k not in v5], kanten
        raise ValueError(f"kein Weg mit Abschnitten: {weg}")

    def beantworte(self, client, weg, frage, kosten, quellen=()):
        if weg == "global":
            text, teile = global_suche(client, self.berichte, frage, kosten)
            return {"antwort": text, "abschnitte": [], "kanten": [], "teile": teile}
        kennungen, kanten = self.abschnitte(weg, frage, quellen)
        text = antworte(client, kontext(kennungen, self.texte, kanten), frage, kosten)
        return {"antwort": text, "abschnitte": kennungen, "kanten": kanten, "teile": None}


def speichere_berichte(pfad, gruppen, berichte):
    daten = [{"knoten": sorted(c), "bericht": b.model_dump() if b else None}
             for c, b in zip(gruppen, berichte)]
    Path(pfad).write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")


def lade_berichte(pfad=BERICHTE_DATEI):
    daten = json.loads(Path(pfad).read_text(encoding="utf-8"))
    return [Bericht(**d["bericht"]) if d["bericht"] else None for d in daten]


def lade_modell():
    from sentence_transformers import SentenceTransformer  # erst hier: Laden dauert

    return SentenceTransformer("BAAI/bge-m3")


def zeige(extraktion, modell):
    """Was im Graphen steckt: Zusammenführen bei zwei Schwellen, Arten, Communities."""
    texte = korpus()
    ungueltig = sum(g is None for g in extraktion.values())
    print(f"{len(extraktion)} Abschnitte, ungültig: {ungueltig}")
    namen = sorted({normal(e["name"]) for g in extraktion.values() if g
                    for e in g["entitaeten"]} - {""})
    vektoren = modell.encode(namen, normalize_embeddings=True)
    for schwelle in (SCHWELLE, 0.80):
        gruppen = zusammengelegt(zusammenfuehren(namen, vektoren, schwelle))
        print(f"\nZusammengelegt ab {schwelle:.2f} ({len(gruppen)} Gruppen):")
        for gruppe in gruppen:
            print("  " + " | ".join(gruppe))
    wissensgraph, verworfen = baue_wissensgraph(extraktion, modell)
    g = wissensgraph
    print(f"\n{g.number_of_nodes()} Knoten, {g.number_of_edges()} Kanten,"
          f" verworfen: {dict(verworfen)}")
    arten = collections.Counter(d["art"] for _, d in wissensgraph.nodes(data=True))
    print("Arten:", ", ".join(f"{a} {n}" for a, n in arten.most_common()))
    teile = nx.community.louvain_communities(wissensgraph, seed=42)
    gruppen = communities(wissensgraph)
    guete = nx.community.modularity(wissensgraph, teile)
    print(f"\n{len(gruppen)} Communities mit mehr als einem Knoten,"
          f" Modularität {guete:.3f}")
    for nr, c in enumerate(gruppen):
        mehr = " …" if len(c) > 6 else ""
        print(f"  {nr:2}: {len(c):2} Knoten: {', '.join(sorted(c)[:6])}{mehr}")
    drin = {k for c in gruppen for n in c for k in wissensgraph.nodes[n]["abschnitte"]}
    print("Abschnitte ohne Community:", ", ".join(sorted(set(texte) - drin)) or "keine")


def nachbarn(wissensgraph, modell, name):
    n = normal(name)
    if n not in wissensgraph:
        aehnlich = Entitaetssuche(modell, wissensgraph, []).entitaeten(name, 5)
        print(f"Kein Knoten „{n}“. Ähnlich: {', '.join(aehnlich)}")
        return
    daten = wissensgraph.nodes[n]
    print(f"{n} ({daten['art']}), aus {', '.join(sorted(daten['abschnitte']))}")
    for b in daten["beschreibungen"]:
        print(f"  · {b}")
    for nachbar in sorted(wissensgraph.neighbors(n)):
        kante = wissensgraph.edges[n, nachbar]
        print(f"  – {nachbar}: {'; '.join(kante['beschreibungen'])}")


def zeige_stueck(stueck):
    """Ein Graphstück lesbar ausgeben, so, wie das Modell es geschrieben hat."""
    if stueck is None:
        print("(kein gültiges Graphstück)")
        return
    for e in stueck.entitaeten:
        print(f"{e.name} ({e.art}): {e.beschreibung}")
    print("Beziehungen:")
    for b in stueck.beziehungen:
        print(f"  {b.von} – {b.zu}: {b.beschreibung}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    befehle = parser.add_subparsers(dest="befehl", required=True)
    p = befehle.add_parser("extrahiere")
    p.add_argument("--nur", metavar="KENNUNG", help="nur ein Abschnitt, nichts speichern")
    befehle.add_parser("zeige")
    befehle.add_parser("berichte")
    p = befehle.add_parser("nachbarn")
    p.add_argument("name")
    p = befehle.add_parser("frage")
    p.add_argument("text")
    p.add_argument("--weg", choices=[w for w in WEGE if w != "orakel"], default="lokal")
    a = parser.parse_args()
    kosten = Kosten()
    if a.befehl == "extrahiere":
        texte = korpus()
        if a.nur is None:
            extrahiere(verbinde(), texte, kosten, EXTRAKTION_DATEI)
        elif a.nur not in texte:
            raise SystemExit(f"Unbekannter Abschnitt: {a.nur}")
        else:  # derselbe Aufruf wie in extrahiere, nur ohne Datei
            nachricht = f"Abschnitt {a.nur}:\n{texte[a.nur]}"
            zeige_stueck(frage_modell(verbinde(), EXTRAKTION, nachricht, Graphstueck,
                                      "extraktion", kosten))
        print(f"Aufrufe {dict(kosten.aufrufe)}, Abbrüche {dict(kosten.abbrueche)},"
              f" Tokens {dict(kosten.tokens)}")
        return
    modell = lade_modell()
    if a.befehl == "zeige":
        zeige(lade_extraktion(), modell)
        return
    wissensgraph, _ = baue_wissensgraph(lade_extraktion(), modell)
    if a.befehl == "nachbarn":
        nachbarn(wissensgraph, modell, a.name)
    elif a.befehl == "berichte":
        gruppen = communities(wissensgraph)
        berichte = schreibe_berichte(verbinde(), wissensgraph, gruppen, kosten)
        speichere_berichte(BERICHTE_DATEI, gruppen, berichte)
        for nr, b in enumerate(berichte):
            text = f"{b.titel}: {b.zusammenfassung}" if b else "(gescheitert)"
            print(f"{nr:2} {text}")
    else:
        berichte = lade_berichte() if a.weg == "global" else []
        wege = Wege(korpus(), modell, wissensgraph, berichte)
        if a.weg in ("lokal", "vektor5_lokal"):
            print("Entitäten:", ", ".join(wege.entitaeten.entitaeten(a.text)))
        ergebnis = wege.beantworte(verbinde(), a.weg, a.text, kosten)
        print("Abschnitte:", ", ".join(ergebnis["abschnitte"]) or "-")
        for z in ergebnis["kanten"]:
            print("  Beziehung:", z)
        print(f"\n{ergebnis['antwort']}\n\nAufrufe: {sum(kosten.aufrufe.values())}")
    if kosten.abbrueche:
        print("Abbrüche:", dict(kosten.abbrueche))


if __name__ == "__main__":
    main()
