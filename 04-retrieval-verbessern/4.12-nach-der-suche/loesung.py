"""Lösung zur Übung 4.12: Satzfilter mit Nachbarsatz. Wie der Satzfilter aus dem Video,
aber jeder Satz über der Schwelle bringt den Satz davor und danach mit. Verliert der Filter
den Beleg so seltener, und wie viele Tokens kostet das?

Aufruf (nur bge-m3 und Qdrant, ohne Sprachmodell, rund eine Minute):
  uv run python loesung.py
"""
import nach_suche as N  # liegt daneben; hängt die Ordner aus 4.10 und 4.9 an sys.path

E = N.E
SCHWELLE = 0.5


def mit_nachbarn(behalten: list[bool]) -> list[bool]:
    """Ein Satz bleibt auch, wenn der Satz direkt davor oder danach bleibt."""
    return [any(behalten[max(i - 1, 0):i + 2]) for i in range(len(behalten))]


def nachbarfilter(teile, fragevektor, vektor_von: dict, schwelle: float) -> list[str]:
    """Wie N.satzfilter, nur mit Nachbarn: Kopfzeile und Reihenfolge bleiben, ein Teil
    ohne Satz über der Schwelle fällt weg."""
    stuecke = []
    for _, _, t in teile:
        saetze = N.saetze(t.text)
        ueber = [float(vektor_von[s] @ fragevektor) >= schwelle for s in saetze]
        behalten = [s for s, b in zip(saetze, mit_nachbarn(ueber)) if b]
        if behalten:
            stuecke.append(E.kopf_davor(t.kopf, " ".join(behalten)))
    return stuecke


def zeilen(lauf, schwelle=SCHWELLE) -> list[str]:
    s = f"{schwelle:.2f}".replace(".", ",")

    def nachbarn(nr):
        teile = N.teile_im_budget(lauf.gross, lauf.listen[512][nr - 1], N.BUDGET)
        return nachbarfilter(teile, lauf.fragevektoren[nr - 1], lauf.saetze_vektoren(),
                             schwelle)

    wege = {"Budget 2.100": lambda nr: lauf.stuecke("bestes zuerst", nr),
            "Budget 1.100": lambda nr: lauf.stuecke("Budget 1.100", nr),
            f"Sätze ≥ {s}": lambda nr: lauf.stuecke(f"Sätze ≥ {s}", nr),
            "mit Nachbarsatz": nachbarn}
    n = len(lauf.fragen)
    aus = [f"{f'Kontext ({n} Fragen)':22}{'Beleg im Kontext':>18}{'bge-Tokens Ø':>15}"]
    for name, stuecke_von in wege.items():
        drin, tokens = 0, 0
        for nr, f in enumerate(lauf.fragen, 1):
            stuecke = stuecke_von(nr)
            drin += N.gold_nr(stuecke, f["beleg"]) is not None
            tokens += sum(E.tokens_text(t) for t in stuecke)
        aus.append(f"{name:22}{drin:>18}{N.zahl(tokens / n):>15}")
    return aus


if __name__ == "__main__":
    print("\n".join(zeilen(N.Lauf())))
