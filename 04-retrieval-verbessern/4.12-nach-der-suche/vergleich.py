"""Lektion 4.12: Was die Antworten zeigen.

Liest nur antworten.jsonl und urteile.jsonl, ohne Modell und ohne Qdrant, und vergleicht wie
in 4.9: je Frage 1 oder 0, der Unterschied, ein Bereich aus 10.000 Ziehungen, der p-Wert und
streng über alle acht Kernvergleiche. Verglichen werden nur Fragen, die beide Seiten haben.

Aufruf:
  uv run python vergleich.py grundlinien      # ohne Quellen, Beleg-Stück allein
  uv run python vergleich.py beobachtung      # Lieferung wie 4.10, nach Platz des Belegs
  uv run python vergleich.py acht             # die Fragen der Beobachtung im Experiment
  uv run python vergleich.py platz            # Beleg-Stück vorn, in der Mitte, hinten
  uv run python vergleich.py ablenker         # ähnliche und unähnliche Ablenker
  uv run python vergleich.py reihenfolge      # echte Suche: bestes zuerst, zuletzt, Ränder
  uv run python vergleich.py budget|saetze|auswahl
  uv run python vergleich.py urteile [teil]   # ohne Teil: die acht Kernvergleiche
  uv run python vergleich.py kosten           # Tokens und Sekunden, die Gerade
  uv run python vergleich.py faelle [zeile] [wort]   # eine Frage in klein vorn und Mitte
Eigene Dateien messen: ANTWORTEN=<datei> URTEILE=<datei> vor den Befehl schreiben; kosten
braucht keine Urteile.
"""
import dataclasses
import functools
import statistics
import sys
import textwrap
from dataclasses import dataclass

import numpy as np

import nach_suche as N  # liegt daneben; hängt die Ordner aus 4.10 und 4.9 an sys.path
import richter as R
from messen import schrittweise, unterschied  # aus 4.9

# vergleiche() aus 4.10 unter eigenem Namen: Bereich, Wort, p-Wert, besser und schlechter.
V10 = N.lade(N.HIER.parent / "4.10-mehr-kontext" / "vergleich.py", "vergleich_4_10")
zahl = N.zahl


class Daten:
    """Antworten und Urteile; ohne Angabe die Dateien (ANTWORTEN, URTEILE oder die
    mitgelieferten)."""

    def __init__(self, antworten=None, urteile=None):
        if antworten is None:
            antworten = N.lies_antworten(N.datei(), N.testset())
        self.antworten = antworten
        if urteile is not None:
            self.urteile = urteile  # sonst beim ersten Gebrauch, siehe unten

    @functools.cached_property
    def urteile(self) -> dict:
        """Die Urteile erst beim ersten Gebrauch, dann gemerkt: kosten braucht keinen
        Richter und läuft auch mit eigenen Antworten, die noch keine Urteile haben."""
        return R.lies_urteile(R.datei(), self.antworten)

    def zeilen(self, bedingung: str) -> list[int]:
        """Die Zeilen im Testset, für die es eine Antwort gibt (ohne Platzhalter)."""
        return sorted(z for (b, z), e in self.antworten.items()
                      if b == bedingung and "fehlt" not in e)

    def werte(self, bedingung: str, mass: str) -> dict[int, float]:
        """Je Frage 1 oder 0. richtig: Urteil des Richters („unlesbar“ ist nicht richtig);
        zitiert: die Antwort nennt das Beleg-Stück; beleg: das Beleg-Stück war im
        Kontext."""
        werte = {}
        for z in self.zeilen(bedingung):
            e = self.antworten[bedingung, z]
            if mass == "richtig":
                ja = self.urteile[bedingung, z]["urteil"] == "richtig"
            elif mass == "zitiert":
                ja = N.zitiert(e["antwort"], e["gold_nr"])
            else:
                ja = e["beleg_im_kontext"]
            werte[z] = float(ja)
        return werte

    def unlesbar(self, bedingungen) -> int:
        return sum(self.urteile[b, z]["urteil"] == "unlesbar"
                   for b in bedingungen for z in self.zeilen(b))


# ---------- Vergleichen wie 4.9 und 4.10 ----------
@dataclass
class JeFrage:
    """So sieht vergleiche() aus 4.10 die Werte: unter „Budget 0“ je Frage 1 oder 0."""
    name: str
    budget: dict


def vergleich(d: Daten, alt: str, neu: str, mass: str = "richtig"):
    """neu gegen alt, Frage für Frage, nur über die Fragen, die beide haben."""
    wa, wn = d.werte(alt, mass), d.werte(neu, mass)
    gemeinsam = sorted(set(wa) & set(wn))
    if not gemeinsam:
        raise SystemExit(f"{neu} und {alt} haben keine gemeinsame Frage.")
    v = V10.vergleiche(JeFrage(alt, {0: [wa[z] for z in gemeinsam]}),
                       JeFrage(neu, {0: [wn[z] for z in gemeinsam]}), "B0")
    return dataclasses.replace(v, mass=mass)


# (Etikett, alt, neu, Maß). Die acht Kernvergleiche, festgelegt nach den Proben und bevor
# dieser Code lief.
KERN = [
    ("K1", "klein vorn", "klein Mitte", "richtig"),
    ("K2", "klein vorn", "klein Mitte", "zitiert"),
    ("K3", "klein vorn", "klein unähnlich", "richtig"),
    ("K4", "groß vorn", "groß Mitte", "richtig"),
    ("K5", "bestes zuerst", "Ränder", "richtig"),
    ("K6", "bestes zuerst", "Budget 600", "richtig"),
    ("K7", "bestes zuerst", "Sätze ≥ 0,50", "richtig"),
    ("K8", "bestes zuerst", "Auswahl", "richtig"),
]
_K = {k: (k, alt, neu, mass) for k, alt, neu, mass in KERN}
TABELLEN = {
    "grundlinien": ["ohne Quellen", "Beleg allein", "Beleg allein klein"],
    "platz": ["groß vorn", "groß Mitte", "groß hinten", "klein vorn", "klein Mitte",
              "klein hinten"],
    "ablenker": ["Beleg allein klein", "klein vorn", "klein Mitte", "klein unähnlich"],
    "reihenfolge": ["bestes zuerst", "bestes zuletzt", "Ränder", "zusammengelegt"],
    "budget": ["bestes zuerst", "Budget 1.100", "Budget 600"],
    "saetze": ["bestes zuerst", "Sätze ≥ 0,50", "Sätze ≥ 0,55"],
    "auswahl": ["bestes zuerst", "Auswahl"],
}
# Urteile je Teil. Ohne K-Nummer: gezeigt, aber keine Kernaussage.
URTEILE = {
    "platz": [_K["K1"], _K["K2"], ("", "klein vorn", "klein hinten", "richtig"), _K["K4"]],
    "ablenker": [("", "Beleg allein klein", "klein vorn", "richtig"),
                 ("", "Beleg allein klein", "klein Mitte", "richtig"), _K["K3"],
                 ("", "Beleg allein klein", "klein unähnlich", "richtig")],
    "reihenfolge": [_K["K5"], ("", "bestes zuerst", "bestes zuletzt", "richtig"),
                    ("", "bestes zuerst", "zusammengelegt", "richtig")],
    "budget": [_K["K6"], ("", "bestes zuerst", "Budget 1.100", "richtig")],
    "saetze": [_K["K7"], ("", "bestes zuerst", "Sätze ≥ 0,55", "richtig")],
    "auswahl": [_K["K8"]],
}


def urteilszeile(d: Daten, etikett: str, alt: str, neu: str, mass: str) -> str:
    """„K1 klein Mitte gegen klein vorn: richtig -0.17, hält (+2/−13)“: in Klammern, bei wie
    vielen Fragen neu besser und bei wie vielen schlechter ist."""
    v = vergleich(d, alt, neu, mass)
    return (f"{etikett} {neu} gegen {alt}: {mass} {unterschied(v.unterschied)}, "
            f"{v.wort} (+{v.besser}/−{v.schlechter})").lstrip()


KERNKOPF = f"{'Vergleich (neu gegen alt)':<40}{'Maß':>8}{'Unt.':>7}{'p':>8}{'einzeln':>9}" \
           f"{'streng':>7}"


def kernzeilen(d: Daten) -> list[str]:
    """Die acht Kernvergleiche. einzeln: Bereich ohne Null; streng: Schritt für Schritt
    über alle acht (4.9)."""
    vs = [vergleich(d, alt, neu, mass) for _, alt, neu, mass in KERN]
    streng = schrittweise([v.p for v in vs])
    zeilen = [KERNKOPF]
    for (k, alt, neu, mass), v, s in zip(KERN, vs, streng):
        p = "<0.001" if v.p < 0.001 else f"{v.p:.3f}"
        ja = ["ja" if x else "nein" for x in (v.wort.startswith("hält"), s)]
        zeilen.append(f"{k + ' ' + neu + ' gegen ' + alt:<40}{mass:>8}"
                      f"{unterschied(v.unterschied):>7}{p:>8}{ja[0]:>9}{ja[1]:>7}")
    return zeilen


# ---------- Tabellen ----------
KOPF = (f"{'Bedingung':<20}{'n':>4}{'richtig':>9}{'zitiert':>9}{'Beleg':>7}"
        f"{'Tokens Ø':>10}{'s Ø':>7}")


def komma(x: float) -> str:
    return f"{x:.1f}".replace(".", ",")  # 2.8 → „2,8“


def zeile(d: Daten, bedingung: str) -> str:
    """Eine Zeile der Tabelle: n, richtig, zitiert, Beleg im Kontext, Prompt-Tokens und
    Sekunden der Antwort im Mittel; bei Auswahl dazu die Sekunden der Auswahl."""
    n = len(d.zeilen(bedingung))
    zaehle = {m: int(sum(d.werte(bedingung, m).values())) for m in ("richtig", "zitiert",
                                                                    "beleg")}
    ohne = bedingung == "ohne Quellen"
    es = [d.antworten[bedingung, z] for z in d.zeilen(bedingung)]
    text = (f"{bedingung:<20}{n:>4}{zaehle['richtig']:>9}"
            f"{'–' if ohne else zaehle['zitiert']:>9}{'–' if ohne else zaehle['beleg']:>7}"
            f"{zahl(np.mean([e['prompt_tokens'] for e in es])):>10}"
            f"{komma(np.mean([e['sekunden'] for e in es])):>7}")
    if bedingung == "Auswahl":
        text += f"  + Auswahl {komma(np.mean([e['auswahl']['sekunden'] for e in es]))} s"
    return text


def tabelle(d: Daten, namen: list[str]) -> list[str]:
    zeilen = [KOPF] + [zeile(d, b) for b in namen]
    if anzahl := d.unlesbar(namen):
        zeilen.append(f"unlesbar: {anzahl} Urteile, sie zählen als nicht richtig")
    return zeilen


# ---------- Weitere Befehle ----------
LAGEN = ("Beleg-Stück auf Platz 1", "weiter hinten", "nicht im Kontext")


def lage(gold_nr) -> str:
    return LAGEN[2] if gold_nr is None else LAGEN[0] if gold_nr == 1 else LAGEN[1]


def befehl_beobachtung(d: Daten) -> list[str]:
    """Geliefert wie in 4.10 (Nachbarn zusammengelegt): richtig nach Platz des Belegs."""
    richtig = d.werte("zusammengelegt", "richtig")
    zeilen = [f"{'Lieferung wie 4.10, Beleg-Stück':<32}{'richtig':>14}"]
    for name in LAGEN:
        zs = [z for z in richtig
              if lage(d.antworten["zusammengelegt", z]["gold_nr"]) == name]
        zeilen.append(f"{name:<32}{int(sum(richtig[z] for z in zs)):>7} von {len(zs)}")
    return zeilen


def befehl_acht(d: Daten) -> list[str]:
    """Die Fragen der Beobachtung, deren Beleg-Stück weiter hinten lag, im Experiment: Liegt
    es am Platz oder an den Fragen?"""
    zs = [z for z in d.zeilen("zusammengelegt")
          if lage(d.antworten["zusammengelegt", z]["gold_nr"]) == LAGEN[1]]
    zeilen = [textwrap.shorten(f"Beleg weiter hinten bei Zeile {', '.join(map(str, zs))}",
                               86, placeholder=" …"), f"{'Bedingung':<20}{'richtig':>14}"]
    for b in ("zusammengelegt", "Beleg allein", "groß vorn", "groß Mitte", "groß hinten"):
        w = d.werte(b, "richtig")
        zeilen.append(f"{b:<20}{int(sum(w[z] for z in zs)):>7} von {len(zs)}")
    return zeilen


def befehl_kosten(d: Daten) -> list[str]:
    """Tokens und Sekunden je Bedingung, dazu eine Gerade durch alle Antworten der echten
    Suche ohne Auswahl: Sekunden = a · Prompt-Tokens + b · Antwort-Tokens + c."""
    kopf = (f"{'Bedingung':<20}{'Prompt Ø':>9}{'Antwort Ø':>10}{'s Ø':>6}{'s Median':>9}"
            f"{'Auswahl s':>11}")
    zeilen = [kopf]
    for b in ("bestes zuerst", "Budget 1.100", "Budget 600", "Sätze ≥ 0,50", "Auswahl"):
        es = [d.antworten[b, z] for z in d.zeilen(b)]
        sek = [e["sekunden"] for e in es]
        dazu = ""
        if b == "Auswahl":
            dazu = komma(np.mean([e["auswahl"]["sekunden"] for e in es]))
        zeilen.append(f"{b:<20}{zahl(np.mean([e['prompt_tokens'] for e in es])):>9}"
                      f"{np.mean([e['antwort_tokens'] for e in es]):>10.0f}"
                      f"{komma(np.mean(sek)):>6}{komma(statistics.median(sek)):>9}"
                      f"{dazu:>11}")
    es = [d.antworten[b, z] for b in N.SUCHE if b != "Auswahl" for z in d.zeilen(b)]
    prompt = np.array([e["prompt_tokens"] for e in es], dtype=float)
    x = np.column_stack([prompt, [e["antwort_tokens"] for e in es], np.ones(len(es))])
    (a, b, c), *_ = np.linalg.lstsq(x, np.array([e["sekunden"] for e in es]), rcond=None)
    zeilen.append(f"Gerade über {len(es)} Antworten (Prompt {zahl(prompt.min())} bis "
                  f"{zahl(prompt.max())} Tokens):")
    lesen, achse = (f"{x:.2f}".replace(".", ",") for x in (a * 1000, c))
    zeilen.append(f"  {lesen} s je 1.000 gelesene Tokens, {b * 1000:.0f} ms je "
                  f"Antwort-Token, Achsenabschnitt {achse} s")
    return zeilen


def befehl_faelle(d: Daten, zeile_nr=N.ZEILE_BEISPIEL,
                  wort: str | None = None) -> list[str]:
    """Eine Frage mit dem Beleg-Stück vorn und in der Mitte: Antwort, Zitat, Urteil. Mit
    wort: in welcher Quelle der Mitte es steht."""
    if ("klein vorn", zeile_nr) not in d.antworten:
        raise SystemExit(f"Zeile {zeile_nr} gibt es nicht.")
    zeilen = [textwrap.shorten(f"Zeile {zeile_nr}: "
                               f"{d.antworten['klein vorn', zeile_nr]['frage']}", 86,
                               placeholder=" …")]
    for b in ("klein vorn", "klein Mitte"):
        e = d.antworten[b, zeile_nr]
        if "fehlt" in e:
            zeilen.append(f"{b}: kein kleines Stück enthält den Belegsatz ganz")
            continue
        zit = "ja" if N.zitiert(e["antwort"], e["gold_nr"]) else "nein"
        zeilen.append(f"{b:<12} Beleg-Stück [{e['gold_nr']}] von {e['stuecke']}, zitiert: "
                      f"{zit}, Urteil: {d.urteile[b, zeile_nr]['urteil']}")
        zeilen += textwrap.wrap(e["antwort"], 86, initial_indent="  ",
                                subsequent_indent="  ", max_lines=2, placeholder=" …")
    mitte = d.antworten["klein Mitte", zeile_nr]
    if wort and "fehlt" not in mitte:
        for k, t in enumerate(mitte["quellen"], 1):
            text = " ".join(t.split("\n", 1)[-1].split())  # ohne Kopfzeile, eine Zeile
            if (i := text.find(wort)) >= 0:
                # rund 30 Zeichen davor und 40 danach, an Wortgrenzen abgeschnitten
                vorn = text[:i] if i <= 30 else "…" + text[i - 30:i].split(" ", 1)[-1]
                hinten = text[i + len(wort):]
                if len(hinten) > 40:
                    hinten = hinten[:40].rsplit(" ", 1)[0] + " …"
                zeilen.append(textwrap.shorten(f"„{wort}“ steht in [{k}]: {vorn}{wort}"
                                               f"{hinten}", 86, placeholder=" …"))
                break
        else:
            zeilen.append(f"„{wort}“ steht in keiner Quelle.")
    return zeilen


def ausgabe(d: Daten, argumente: list[str]) -> list[str]:
    """Die Zeilen eines Befehls; falsche Argumente: SystemExit mit dem Aufruf."""
    befehl, rest = (argumente[0], argumente[1:]) if argumente else ("", [])
    if befehl in TABELLEN and not rest:
        return tabelle(d, TABELLEN[befehl])
    if befehl == "urteile" and not rest:
        return kernzeilen(d)
    if befehl == "urteile" and len(rest) == 1 and rest[0] in URTEILE:
        return [urteilszeile(d, *u) for u in URTEILE[rest[0]]]
    if befehl == "kosten" and not rest:
        return befehl_kosten(d)
    if befehl == "beobachtung" and not rest:
        return befehl_beobachtung(d)
    if befehl == "acht" and not rest:
        return befehl_acht(d)
    if befehl == "faelle" and len(rest) <= 2 and (not rest or rest[0].isdigit()):
        return befehl_faelle(d, int(rest[0]) if rest else N.ZEILE_BEISPIEL,
                             rest[1] if len(rest) == 2 else None)
    raise SystemExit(__doc__)


def main():
    print("\n".join(ausgabe(Daten(), sys.argv[1:])))


if __name__ == "__main__":
    main()
