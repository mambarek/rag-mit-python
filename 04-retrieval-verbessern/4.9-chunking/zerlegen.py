"""Vier Wege, einen Text in Stücke zu zerlegen; Größen in Tokens von bge-m3.

    uv run python zerlegen.py zaehlen
    uv run python zerlegen.py zeigen fest 128 arbzg.md "§ 4"
"""
import re
import sys
from functools import cache
from pathlib import Path

import numpy as np

HIER = Path(__file__).parent
GESETZE = HIER / "gesetze"
HANDBUCH = HIER.parent.parent / "handbuch"
SATZ = "SATZ"  # Platzhalter in der Trennerliste: an Satzgrenzen teilen
TRENNER = ("\n\n", "\n", SATZ, " ")
ABK = r"(Abs|Nr|S|Art|Buchst|bzw|vgl|ggf|z\. B|d\. h|u\. a)\.$"
LISTENPUNKT = r"\d+\."  # „1.“ am Anfang einer Zeile ist kein Satz
SATZENDE = r"(?<=[.;!?:])\s+(?=[A-ZÄÖÜ(„§0-9])"


def lies_gesetze(ordner: Path = GESETZE) -> dict[str, str]:
    return {p.name: p.read_text(encoding="utf-8") for p in sorted(ordner.glob("*.md"))}


@cache
def tokenizer():
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained("BAAI/bge-m3")


def n_tok(text: str) -> int:
    """Tokens so, wie bge-m3 sie zählt; ohne die Sondertokens am Anfang und Ende."""
    return len(tokenizer()(text, add_special_tokens=False, verbose=False)["input_ids"])


def einheitlich(text: str) -> str:
    return " ".join(text.split())


def saetze(text: str) -> list[str]:
    """Sätze je Zeile. Ein Satz endet vor einem Großbuchstaben, „(“, „„“, „§“ oder einer
    Ziffer, aber nicht nach Abkürzungen wie „Abs.“ oder „Nr.“ und nicht nach „1.“."""
    ergebnis = []
    for zeile in text.splitlines():
        teile = [t for t in re.split(SATZENDE, zeile.strip()) if t]
        for i, teil in enumerate(teile):
            gehoert_dazu = i > 0 and (re.search(ABK, ergebnis[-1])
                                      or re.fullmatch(LISTENPUNKT, teile[i - 1]))
            if gehoert_dazu:
                ergebnis[-1] += " " + teil  # „Abs. 2“ und „1. Großeltern“ bleiben zusammen
            else:
                ergebnis.append(teil)
    return ergebnis


# ---------- 1. Feste Länge ----------
def fest(text: str, groesse: int, ueberlapp: float = 0.0) -> list[str]:
    """Fenster über die Tokens; der Text kommt aus den Zeichen-Positionen der Tokens."""
    positionen = tokenizer()(text, add_special_tokens=False, verbose=False,
                             return_offsets_mapping=True)["offset_mapping"]
    schritt = max(1, int(groesse * (1 - ueberlapp)))  # mit 20 % Überlappung: 80 % weiter
    stuecke = []
    for start in range(0, len(positionen), schritt):
        fenster = positionen[start:start + groesse]
        stuecke.append(text[fenster[0][0]:fenster[-1][1]])
        if start + groesse >= len(positionen):
            break
    return stuecke


# ---------- 2. Rekursiv ----------
def rekursiv(text: str, groesse: int, ueberlapp: float = 0.0, trenner=TRENNER) -> list[str]:
    """Erst an Absätzen teilen, zu große Teile an Zeilen, dann an Sätzen, dann an Wörtern.
    Danach kleine Teile zusammenlegen, bis die Größe erreicht ist."""

    def teile(stueck: str, trenner) -> list[str]:
        if n_tok(stueck) <= groesse or not trenner:
            return [stueck]
        erster, rest = trenner[0], trenner[1:]
        stuecke = saetze(stueck) if erster == SATZ else stueck.split(erster)
        stuecke = [s for s in stuecke if s.strip()]
        if len(stuecke) == 1:  # dieser Trenner kommt nicht vor: den nächsten nehmen
            return teile(stueck, rest)
        ergebnis = []
        for s in stuecke:
            ergebnis += teile(s, rest)  # die Funktion ruft sich selbst auf
        return ergebnis

    stuecke, aktuell = [], []  # aktuell: Liste von (Teil, Tokens)
    for teil in teile(text, list(trenner)):
        n = n_tok(teil)
        if aktuell and sum(t for _, t in aktuell) + n > groesse:
            stuecke.append("\n".join(s for s, _ in aktuell))
            behalten = []  # Überlappung: ganze Teile vom Ende des letzten Stücks
            for s, t in reversed(aktuell):
                if sum(x for _, x in behalten) + t > ueberlapp * groesse:
                    break
                behalten.insert(0, (s, t))
            aktuell = behalten
        aktuell.append((teil, n))
    stuecke.append("\n".join(s for s, _ in aktuell))
    return stuecke


# ---------- 3. Semantisch ----------
def semantisch(text: str, einbetten, perzentil: float = 90, puffer: int = 1) -> list[str]:
    """Schnitt, wo benachbarte Sätze sich am wenigsten ähneln.
    einbetten(liste) gibt normierte Vektoren zurück. Jeder Satz wird mit puffer Nachbarn
    links und rechts eingebettet, damit auch kurze Sätze genug Inhalt haben."""
    s = saetze(text)
    fenster = [" ".join(s[max(0, i - puffer):i + puffer + 1]) for i in range(len(s))]
    v = np.asarray(einbetten(fenster))
    abstand = 1 - np.sum(v[:-1] * v[1:], axis=1)  # 1 − Kosinus-Ähnlichkeit der Nachbarn
    grenze = np.percentile(abstand, perzentil)  # je Text: die größten 10 % bei 90
    stuecke, aktuell = [], [s[0]]
    for i, d in enumerate(abstand):
        if d > grenze:
            stuecke.append("\n".join(aktuell))
            aktuell = []
        aktuell.append(s[i + 1])
    stuecke.append("\n".join(aktuell))
    return stuecke


# ---------- 4. Struktur ----------
def kopfzeile(gesetz_zeile: str, abschnitt: str, paragraph: str) -> str:
    """„# Arbeitszeitgesetz (ArbZG)“, „Erster Abschnitt · Allgemeine Vorschriften“, „§ 3 …“
    → „ArbZG › Allgemeine Vorschriften › § 3 …“."""
    kuerzel = re.search(r"\(([^)]+)\)\s*$", gesetz_zeile).group(1)
    teile = (kuerzel, abschnitt.split(" · ")[-1] if abschnitt else "", paragraph)
    return " › ".join(t for t in teile if t)


def struktur(text: str, max_tok: int, mit_kopfzeile: bool = True) -> list[str]:
    """Ein Stück je Paragraph; lange Paragraphen an Satzgrenzen geteilt. Mit Kopfzeile wie
    die Herkunftszeile aus 4.2; ohne Kopfzeile steht keine Überschrift im Stück."""
    gesetz = re.search(r"^# .+$", text, flags=re.MULTILINE).group(0)
    stuecke, abschnitt = [], ""
    for block in re.split(r"^(?=## |### )", text, flags=re.MULTILINE):
        if block.startswith("## "):
            abschnitt = block[3:].strip()
            continue
        if not block.startswith("### "):
            continue
        titel, _, rumpf = block[4:].partition("\n")
        zeile = kopfzeile(gesetz, abschnitt, titel.strip())
        teile, aktuell = [], []
        for satz in saetze(rumpf):
            if aktuell and n_tok(" ".join([*aktuell, satz])) > max_tok:
                teile.append(" ".join(aktuell))
                aktuell = []
            aktuell.append(satz)
        teile.append(" ".join(aktuell))
        stuecke += [f"{zeile}\n{t}" if mit_kopfzeile else t for t in teile]
    return stuecke


# ---------- Befehle ----------
def zahl(n) -> str:
    return f"{n:,}".replace(",", ".")  # 45882 → „45.882“


def paragraphen(text: str) -> list[str]:
    """Jeder Paragraph mit seiner Überschrift „### § n Titel“."""
    bloecke = re.split(r"^(?=## |### )", text, flags=re.MULTILINE)
    return [b for b in bloecke if b.startswith("### ")]


def zaehlen() -> list[str]:
    """Wie groß ist der Bestand? Je Gesetz Paragraphen, Tokens und der längste Paragraph."""
    kopf = f"{'Gesetz':<12}{'§§':>4}{'Tokens':>8}{'längster':>10}"
    zeilen, alle = [], []
    for text in lies_gesetze().values():
        kuerzel = re.search(r"\(([^)]+)\)\s*$", text.splitlines()[0]).group(1)
        laengen = [n_tok(p) for p in paragraphen(text)]
        alle += laengen
        zeilen.append(f"{kuerzel:<12}{len(laengen):>4}{zahl(n_tok(text)):>8}"
                      f"{zahl(max(laengen)):>10}")
    paare = [f"{a}      {b}" for a, b in zip(zeilen[::2], zeilen[1::2])]
    gesamt = sum(n_tok(t) for t in lies_gesetze().values())
    handbuch = sum(n_tok(p.read_text(encoding="utf-8")) for p in HANDBUCH.glob("*.md"))
    summe = (f"Summe: {len(alle)} Paragraphen, {zahl(gesamt)} Tokens; Median je Paragraph "
             f"{int(np.median(alle))}, über 512: {sum(n > 512 for n in alle)}")
    return [f"{kopf}      {kopf}", *paare, summe,
            f"Zum Vergleich das Handbuch: {zahl(handbuch)} Tokens"]


def zerleger(art: str, groesse: int, einbetten=None):
    """art und Größe aus der Befehlszeile; bei semantisch ist die Größe das Perzentil."""
    if art == "semantisch":
        return lambda text: semantisch(text, einbetten, perzentil=groesse)
    wege = {"fest": fest, "rekursiv": rekursiv, "struktur": struktur}
    return lambda text: wege[art](text, groesse)


def kurz(text: str, breite: int = 33) -> str:
    """Anfang … Ende eines Stücks, in einer Zeile."""
    text = einheitlich(text)
    if len(text) <= 2 * breite + 3:
        return text
    return f"{text[:breite].rstrip()} … {text[-breite:].lstrip()}"


def zeigen(art: str, groesse: int, datei: str, paragraph: str, einbetten=None) -> list[str]:
    """Die Stücke, die einen Paragraphen berühren; ‖ markiert Anfang und Ende."""
    text = lies_gesetze()[datei]
    if art == "semantisch" and einbetten is None:
        from sentence_transformers import SentenceTransformer  # Import dauert: erst hier

        modell = SentenceTransformer("BAAI/bge-m3")

        def einbetten(saetze):
            return modell.encode(saetze, normalize_embeddings=True, batch_size=8)
    alles = einheitlich(text)
    gesucht = next(p for p in paragraphen(text) if p.startswith(f"### {paragraph} "))
    anfang = alles.index(einheitlich(gesucht))
    ende = anfang + len(einheitlich(gesucht))
    titel = einheitlich(gesucht.splitlines()[0][4:])
    treffer, ab = [], 0
    for stueck in zerleger(art, groesse, einbetten)(text):
        rumpf = einheitlich(stueck)
        if rumpf not in alles:  # Struktur: die Kopfzeile steht nicht im Gesetz
            rumpf = einheitlich(stueck.partition("\n")[2])
        pos = alles.find(rumpf, ab)
        ab = max(ab, pos + 1)
        if pos < ende and pos + len(rumpf) > anfang:
            treffer.append(stueck)
    anzahl = f"{len(treffer)} Stück" + ("e" if len(treffer) != 1 else "")
    zeilen = [f"{datei} {titel} · {art} {groesse}: {anzahl}"]
    for nr, stueck in enumerate(treffer[:7], 1):
        zeilen.append(f"{nr:>2} {n_tok(stueck):>4} Tok ‖{kurz(stueck)}‖")
    return zeilen


def main():
    befehl, *rest = sys.argv[1:] or ["zaehlen"]
    if befehl == "zeigen":
        art, groesse, datei, paragraph = rest
        zeilen = zeigen(art, int(groesse), datei, paragraph)
    else:
        zeilen = zaehlen()
    print("\n".join(zeilen))


if __name__ == "__main__":
    main()
