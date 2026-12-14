"""Lektion 4.10: Was gesucht und was geliefert wird.

Gesucht werden Einheiten (ein Text je Vektor), geliefert werden Teile: ein kleines Stück,
ein Elternstück (der Paragraph) oder Sätze um einen Treffer. Jede Einheit sagt, welche Teile
sie mitbringt. Die Lieferregel ist für alle Varianten dieselbe (liefern() weiter unten).

Bestand und Werkzeuge kommen aus Lektion 4.9 (Gesetze, Tokens von bge-m3, Satztrenner).

Aufruf:
  uv run python einheiten.py zeigen eltern   # ein Kind und sein Elternstück
  uv run python einheiten.py zeigen fenster  # ein Satz mit seinen Nachbarn
  uv run python einheiten.py qdrant          # Parent-Child mit Gruppen in Qdrant
"""
import re
import sys
import time
from dataclasses import dataclass
from functools import cache
from pathlib import Path

HIER = Path(__file__).resolve().parent
# Python sucht Module in den Ordnern von sys.path. Wir hängen den Ordner aus 4.9 hinten an
# und nehmen Gesetze, Tokenizer und Satztrenner von dort, unverändert.
sys.path.append(str(HIER.parent / "4.9-chunking"))
from zerlegen import (einheitlich, kopfzeile, lies_gesetze, n_tok,  # noqa: E402
                      rekursiv, saetze)

ZEILE_BEISPIEL = 36  # Zeile im Testset von 4.9, ab 1 gezählt: sechs Wochen vor der Geburt


@dataclass(frozen=True)
class Teil:
    """Etwas, das geliefert werden kann. kopf: die Herkunftszeile, leer, wenn keine;
    satz: der Kontextsatz des Modells, leer, wenn keiner."""
    kopf: str
    text: str
    satz: str = ""


@dataclass(frozen=True)
class Einheit:
    """Eine Sucheinheit: text wird eingebettet, positionen zeigen auf Teile derselben
    Datei."""
    quelle: str
    text: str
    positionen: tuple[int, ...]


@dataclass
class Variante:
    name: str
    einheiten: list[Einheit]
    teile: dict[str, list[Teil]]  # je Datei die Teile in der Reihenfolge des Gesetzes


def ist_ueberschrift(satz: str) -> bool:
    return satz.lstrip().startswith("#")


# ---------- Teile ----------
def paragraph_saetze(text: str) -> list[tuple[str, list[str]]]:
    """Je Paragraph (### …) die Kopfzeile und die Sätze seines Rumpfs."""
    gesetz = re.search(r"^# .+$", text, flags=re.MULTILINE).group(0)
    ergebnis, abschnitt = [], ""
    for block in re.split(r"^(?=## |### )", text, flags=re.MULTILINE):
        if block.startswith("## "):
            abschnitt = block[3:].strip()
            continue
        if not block.startswith("### "):
            continue
        titel, _, rumpf = block[4:].partition("\n")
        ergebnis.append((kopfzeile(gesetz, abschnitt, titel.strip()), saetze(rumpf)))
    return ergebnis


def paragraphen(text: str, max_tok: int) -> list[Teil]:
    """Wie struktur() in 4.9, aber Kopfzeile und Rumpf getrennt: ein Teil je Paragraph,
    lange Paragraphen an Satzgrenzen geteilt."""
    teile = []
    for kopf, saetze_des_rumpfs in paragraph_saetze(text):
        aktuell = []
        for satz in saetze_des_rumpfs:
            if aktuell and n_tok(" ".join([*aktuell, satz])) > max_tok:
                teile.append(Teil(kopf, " ".join(aktuell)))
                aktuell = []
            aktuell.append(satz)
        teile.append(Teil(kopf, " ".join(aktuell)))
    return teile


def koepfe(saetze_der_datei: list[str]) -> list[str]:
    """Je Satz die Kopfzeile seines Paragraphen; leer für Überschriften und alles davor."""
    gesetz, abschnitt, titel, ergebnis = "", "", "", []
    for s in saetze_der_datei:
        z = s.strip()
        if z.startswith("### "):
            titel = z[4:].strip()
        elif z.startswith("## "):
            abschnitt, titel = z[3:].strip(), ""
        elif z.startswith("# "):
            gesetz, titel = z, ""
        im_rumpf = gesetz and titel and not ist_ueberschrift(s)
        ergebnis.append(kopfzeile(gesetz, abschnitt, titel) if im_rumpf else "")
    return ergebnis


def kopf_davor(kopf: str, text: str) -> str:
    return f"{kopf}\n{text}" if kopf else text


# ---------- Varianten ----------
def kleine_stuecke(texte: dict, groesse=128, name="rekursiv 128") -> Variante:
    """Wie 4.9: rekursiv zerlegt; jedes Stück ist Sucheinheit und Teil zugleich."""
    einheiten, teile = [], {}
    for q, text in texte.items():
        teile[q] = [Teil("", s) for s in rekursiv(text, groesse)]
        einheiten += [Einheit(q, t.text, (i,)) for i, t in enumerate(teile[q])]
    return Variante(name, einheiten, teile)


def struktur(texte: dict, max_tok=512, mit_kopf=True, name="Struktur 512") -> Variante:
    """Wie 4.9: der Paragraph wird gesucht und geliefert."""
    einheiten, teile = [], {}
    for q, text in texte.items():
        teile[q] = [t if mit_kopf else Teil("", t.text) for t in paragraphen(text, max_tok)]
        einheiten += [Einheit(q, kopf_davor(t.kopf, t.text), (i,))
                      for i, t in enumerate(teile[q])]
    return Variante(name, einheiten, teile)


def eltern_kind(texte: dict, max_tok=512, kinder="rekursiv", kind_mit_kopf=True,
                name="Parent-Child") -> Variante:
    """Klein suchen, groß liefern. Eltern: die Paragraphen wie Struktur 512. Kinder: kleine
    Stücke aus dem Rumpf (rekursiv 128) oder seine Sätze, auf Wunsch mit der Kopfzeile
    davor. Jedes Kind bringt sein Elternstück mit."""
    einheiten, teile = [], {}
    for q, text in texte.items():
        teile[q] = paragraphen(text, max_tok)
        for nr, eltern in enumerate(teile[q]):
            if kinder == "rekursiv":
                stuecke = rekursiv(eltern.text, 128)
            else:
                stuecke = saetze(eltern.text)
            kopf = eltern.kopf if kind_mit_kopf else ""
            einheiten += [Einheit(q, kopf_davor(kopf, k), (nr,)) for k in stuecke]
    return Variante(name, einheiten, teile)


def satzfenster(texte: dict, w=2, mit_kopf=True, name="Fenster ±2 +Kopf") -> Variante:
    """Satz suchen, Nachbarn mitliefern. Teile: alle Sätze der Datei (auch Überschriften).
    Gesucht werden nur die Sätze aus dem Rumpf, auf Wunsch mit der Kopfzeile davor; jeder
    bringt w Sätze davor und danach mit (am Rand der Datei weniger)."""
    einheiten, teile = [], {}
    for q, text in texte.items():
        ss = saetze(text)
        teile[q] = [Teil("", s) for s in ss]  # geliefert werden die Sätze, ohne Kopfzeile
        for i, (s, kopf) in enumerate(zip(ss, koepfe(ss))):
            if ist_ueberschrift(s):
                continue
            fenster = tuple(range(max(0, i - w), min(len(ss), i + w + 1)))
            einheiten.append(Einheit(q, kopf_davor(kopf if mit_kopf else "", s), fenster))
    return Variante(name, einheiten, teile)


def mit_kontextsatz(texte: dict, kontexte: dict, mit_kopf=True, beim_liefern=True,
                    name="S512 +Kopf +Satz") -> Variante:
    """Struktur 512 mit dem Kontextsatz des Modells vor dem Rumpf. kontexte: (Datei, Nummer
    des Stücks) → Kontextsatz. beim_liefern=False: nur zum Suchen, geliefert wird ohne."""
    einheiten, teile = [], {}
    for q, text in texte.items():
        teile[q] = []
        for nr, t in enumerate(paragraphen(text, 512)):
            satz = kontexte[q, nr]
            kopf = t.kopf if mit_kopf else ""
            einheiten.append(Einheit(q, kopf_davor(kopf, f"{satz}\n{t.text}"), (nr,)))
            teile[q].append(Teil(kopf, t.text, satz if beim_liefern else ""))
    return Variante(name, einheiten, teile)


# ---------- Die Lieferregel ----------
@cache
def tokens_text(text: str) -> int:
    return n_tok(text)  # gemerkt: dieselben Texte kommen bei jeder Frage wieder


def tokens(teil: Teil) -> int:
    """Tokens eines Teils, so wie er geliefert wird: mit Kopfzeile und Kontextsatz."""
    return tokens_text("\n".join(z for z in (teil.kopf, teil.satz, teil.text) if z))


def laeufe(positionen) -> list[list[int]]:
    """[5, 1, 2, 3, 7] → [[1, 2, 3], [5], [7]]: was direkt aneinander anschließt."""
    ergebnis = []
    for p in sorted(positionen):
        if ergebnis and p == ergebnis[-1][-1] + 1:
            ergebnis[-1].append(p)
        else:
            ergebnis.append([p])
    return ergebnis


def text_aus(variante: Variante, quelle: str, positionen) -> str:
    """Die Teile in der Reihenfolge des Gesetzes. Die Kopfzeile steht vor dem ersten Teil
    und immer dann, wenn sie wechselt; zwei Teile desselben Paragraphen bekommen sie
    einmal. Kontextsätze stehen unter der Kopfzeile, so bleibt der Text am Stück."""
    bloecke = []  # je Kopfzeile ein Block: Kopfzeile, Kontextsätze, Texte
    for p in sorted(positionen):
        t = variante.teile[quelle][p]
        if not bloecke or (t.kopf and t.kopf != bloecke[-1]["kopf"]):
            bloecke.append({"kopf": t.kopf, "saetze": [], "texte": []})
        if t.satz:
            bloecke[-1]["saetze"].append(t.satz)
        bloecke[-1]["texte"].append(t.text)
    zeilen = []
    for b in bloecke:
        zeilen += [z for z in (b["kopf"], *b["saetze"]) if z] + [" ".join(b["texte"])]
    return "\n".join(zeilen)


def schritte(variante: Variante, rangliste, zusammenlegen=True) -> list[tuple]:
    """Der Rangliste nach: je Treffer (Datei, Positionen, Tokens).

    Zusammengelegt bringt ein Treffer nur, was noch nicht geliefert ist, und kostet nur das;
    bringt er nichts Neues, fällt er weg. Getrennt fällt nur ein Treffer weg, der genau
    dieselben Positionen bringt wie ein früherer (dasselbe Elternstück)."""
    ergebnis = []
    geliefert = set()  # zusammengelegt: (Datei, Position)
    gesehen = set()    # getrennt: (Datei, Positionen)
    for i in rangliste:
        e = variante.einheiten[i]
        if zusammenlegen:
            neu = tuple(p for p in e.positionen if (e.quelle, p) not in geliefert)
            if not neu:
                continue
            geliefert.update((e.quelle, p) for p in neu)
            kosten = sum(tokens(variante.teile[e.quelle][p]) for p in neu)
            ergebnis.append((e.quelle, neu, kosten))
        elif (e.quelle, e.positionen) not in gesehen:
            gesehen.add((e.quelle, e.positionen))
            kosten = tokens_text(text_aus(variante, e.quelle, e.positionen))
            ergebnis.append((e.quelle, e.positionen, kosten))
    return ergebnis


def im_budget(liste: list[tuple], budget: int) -> int:
    """Wie viele Schritte passen: der Reihe nach, bis der nächste nicht mehr passt;
    mindestens einer, auch wenn er allein schon zu groß ist."""
    anzahl, summe = 0, 0
    for _, _, kosten in liste:
        if anzahl and summe + kosten > budget:
            break
        anzahl, summe = anzahl + 1, summe + kosten
    return anzahl


def liefern(variante: Variante, rangliste, budget: int, zusammenlegen=True) -> list[tuple]:
    """Was in den Prompt kommt: (Datei, Text) in der Reihenfolge der Treffer.

    Zusammengelegt wird je Datei alles Gelieferte, was direkt aneinander anschließt, ein
    Text; er steht an der Stelle seines besten Treffers, innen in der Reihenfolge des
    Gesetzes."""
    alle = schritte(variante, rangliste, zusammenlegen)
    genommen = alle[:im_budget(alle, budget)]
    if not zusammenlegen:
        return [(q, text_aus(variante, q, pos)) for q, pos, _ in genommen]
    gebracht_von = {}  # (Datei, Position) → Nummer des Schritts, der sie gebracht hat
    for nummer, (q, pos, _) in enumerate(genommen):
        for p in pos:
            gebracht_von[q, p] = nummer
    texte = []
    for q in dict.fromkeys(q for q, _, _ in genommen):
        for lauf in laeufe(p for (datei, p) in gebracht_von if datei == q):
            erster = min(gebracht_von[q, p] for p in lauf)
            texte.append((erster, q, text_aus(variante, q, lauf)))
    return [(q, text) for _, q, text in sorted(texte)]


# ---------- Parent-Child in Qdrant ----------
def eltern_nummern(variante: Variante) -> dict[tuple[str, int], int]:
    """(Datei, Position) → eine Nummer über alle Dateien: die Id des Elternstücks."""
    alle = [(q, p) for q, teile in variante.teile.items() for p in range(len(teile))]
    return {stelle: nummer for nummer, stelle in enumerate(alle)}


def qdrant_eltern(client, variante: Variante, vektoren, kinder="kontext_kinder",
                  eltern="kontext_eltern") -> None:
    """Zwei Sammlungen: die Kinder mit Vektor und der Nummer ihres Elternstücks, die Eltern
    nur mit Text (ohne Vektor; sie werden nie gesucht, nur nachgeschlagen)."""
    from qdrant_client import models

    nummer = eltern_nummern(variante)
    for name in (kinder, eltern):
        if client.collection_exists(name):
            client.delete_collection(name)
    client.create_collection(kinder, vectors_config=models.VectorParams(
        size=len(vektoren[0]), distance=models.Distance.COSINE))
    client.create_payload_index(kinder, field_name="eltern",
                                field_schema=models.PayloadSchemaType.INTEGER)
    client.create_collection(eltern, vectors_config={})  # nur Payload
    punkte = [models.PointStruct(id=i, vector=[float(x) for x in v],
                                 payload={"eltern": nummer[e.quelle, e.positionen[0]],
                                          "quelle": e.quelle, "text": e.text})
              for i, (e, v) in enumerate(zip(variante.einheiten, vektoren))]
    for start in range(0, len(punkte), 256):
        client.upsert(kinder, points=punkte[start:start + 256], wait=True)
    client.upsert(eltern, wait=True, points=[
        models.PointStruct(id=n, vector={},
                           payload={"quelle": q, "text": text_aus(variante, q, [p])})
        for (q, p), n in nummer.items()])


def gruppen(client, fragevektor, anzahl: int, kinder="kontext_kinder",
            eltern="kontext_eltern") -> list[tuple[int, str, str]]:
    """Die Treffer nach Elternstück zusammengefasst: je Elternstück das beste Kind
    (group_size=1), in der Reihenfolge der besten Kinder; das Elternstück holt with_lookup
    aus der zweiten Sammlung. → (Nummer des Elternstücks, bestes Kind, Elternstück)"""
    from qdrant_client import models

    antwort = client.query_points_groups(
        kinder, group_by="eltern", query=[float(x) for x in fragevektor], limit=anzahl,
        group_size=1, search_params=models.SearchParams(exact=True),
        with_lookup=models.WithLookup(collection=eltern, with_payload=True,
                                      with_vectors=False))
    return [(g.id, g.hits[0].payload["text"], g.lookup.payload["text"])
            for g in antwort.groups]


# ---------- Befehle ----------
def kurz(kopf: str) -> str:
    """„ArbZG › Arbeitszeit … › § 3 Arbeitszeit der Arbeitnehmer“ → „ArbZG § 3“."""
    teile = kopf.split(" › ")
    paragraph = re.match(r"§+ ?\S+", teile[-1])
    return f"{teile[0]} {paragraph.group(0) if paragraph else teile[-1]}"


def kuerze(text: str, breite=86) -> str:
    """Höchstens breite Zeichen; was nicht passt, endet an einer Wortgrenze mit „…“."""
    if len(text) <= breite:
        return text
    return text[:breite - 2].rsplit(" ", 1)[0] + " …"


def anfang_ende(text: str, breite: int) -> str:
    """„Anfang … Ende“ in höchstens breite Zeichen."""
    text = " ".join(text.split())
    if len(text) <= breite:
        return text
    halb = (breite - 3) // 2
    anfang = text[:halb].rsplit(" ", 1)[0]  # nur ganze Wörter
    ende = text[-halb:].split(" ", 1)[-1]
    return f"{anfang} … {ende}"


def beispiel(texte: dict) -> dict:
    """Die Frage aus Zeile 36 des Testsets (4.9)."""
    from messen import lies_testset

    return lies_testset(texte)[ZEILE_BEISPIEL - 1]


def befehl_zeigen(texte: dict, was: str) -> list[str]:
    """Ein Kind und sein Elternstück, oder ein Satz mit seinem Fenster: am Beispiel."""
    f = beispiel(texte)
    q, beleg = f["quelle"], einheitlich(f["beleg"])
    if was == "eltern":
        v = eltern_kind(texte)
        kind = next(e for e in v.einheiten
                    if e.quelle == q and beleg in einheitlich(e.text))
        nr = kind.positionen[0]
        eltern = v.teile[q][nr]
        geschwister = [e for e in v.einheiten if e.quelle == q and e.positionen == (nr,)]
        return [f"{len(eltern_nummern(v))} Elternstücke (Struktur 512), "
                f"{len(v.einheiten)} Kinder (bis 128 Tokens, davor die Kopfzeile)",
                kuerze(f"Kopfzeile: {eltern.kopf}"),
                f"Kind {geschwister.index(kind) + 1} von {len(geschwister)}, "
                f"mit Kopfzeile {tokens_text(kind.text)} Tokens:",
                "  " + anfang_ende(kind.text.split("\n", 1)[1], 84),
                f"Sein Elternstück (Nummer {eltern_nummern(v)[q, nr]}), "
                f"mit Kopfzeile {tokens(eltern)} Tokens:",
                "  " + anfang_ende(eltern.text, 84),
                "Gesucht wird das Kind, geliefert das Elternstück."]
    if was == "fenster":
        v = satzfenster(texte)
        ss = [t.text for t in v.teile[q]]
        mitte = next(i for i, s in enumerate(ss) if beleg in einheitlich(s))
        alle = sum(map(len, v.teile.values()))
        gesucht = len(v.einheiten)
        zeilen = [f"{zahl(alle)} Sätze und Überschriften; gesucht werden {zahl(gesucht)} "
                  f"Sätze, die {zahl(alle - gesucht)} Überschriften nicht",
                  f"Fenster ±2 um den Belegsatz aus Zeile {ZEILE_BEISPIEL} "
                  f"({kurz(koepfe(ss)[mitte])}):"]
        for i in range(mitte - 2, mitte + 3):
            abstand = "→  0" if i == mitte else f"  {i - mitte:+d}"
            zeilen.append(kuerze(f"{abstand}  {ss[i]}"))
        zeilen.append("Gesucht wird der Satz mit Kopfzeile, geliefert das ganze Fenster.")
        return zeilen
    raise KeyError(was)


def zahl(n) -> str:
    return f"{n:,.0f}".replace(",", ".")  # 1205 → „1.205“


def befehl_qdrant(texte: dict) -> list[str]:
    from messen import MODELL, verbinde
    from sentence_transformers import SentenceTransformer  # Import dauert: erst hier

    modell = SentenceTransformer(MODELL)
    v = eltern_kind(texte)
    vektoren = modell.encode([e.text for e in v.einheiten], normalize_embeddings=True,
                             batch_size=8)
    client = verbinde()
    qdrant_eltern(client, v, vektoren)
    f = beispiel(texte)
    frage = modell.encode([f["frage"]], normalize_embeddings=True)[0]
    start = time.time()
    alle = gruppen(client, frage, len(eltern_nummern(v)))  # die ganze Rangliste
    dauer = (time.time() - start) * 1000
    zeilen = [f"kontext_kinder: {len(v.einheiten)} Kinder mit Vektor und Nummer des "
              "Elternstücks",
              f"kontext_eltern: {len(alle)} Elternstücke, nur Text, ohne Vektor",
              f"Frage (Zeile {ZEILE_BEISPIEL}): {f['frage']}"]
    for platz, (_, kind, eltern) in enumerate(alle[:3], start=1):
        kopf, rumpf = kind.split("\n", 1)
        zeilen.append(kuerze(f"{platz}  {kurz(kopf):<16} bestes Kind: {rumpf}"))
    zeilen.append(f"{len(alle)} Gruppen in {dauer:.0f} ms, jedes Elternstück einmal.")
    return zeilen


def main():
    befehl = sys.argv[1:]
    texte = lies_gesetze()
    if befehl in (["zeigen", "eltern"], ["zeigen", "fenster"]):
        print("\n".join(befehl_zeigen(texte, befehl[1])))
    elif befehl == ["qdrant"]:
        print("\n".join(befehl_qdrant(texte)))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
