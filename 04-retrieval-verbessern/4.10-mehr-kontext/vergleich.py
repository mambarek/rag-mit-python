"""Lektion 4.10: Mehr Kontext je Stück messen, beim gleichen Budget.

Gezählt wird an dem, was geliefert wird (Lieferregel aus einheiten.py):
- Treffer: ein gelieferter Text aus der richtigen Datei enthält den ganzen Belegsatz.
- Umfeld: er enthält den Belegsatz mit dem Satz davor und danach aus demselben Paragraphen,
  am Stück (am Anfang eines Paragraphen nur mit dem Satz danach). Eine Näherung: Ob die
  Nachbarn beim Antworten helfen, zeigt erst die Antwort.

Gesucht wird in Qdrant, exakt, über alle Einheiten. Bootstrap, Urteile und die strenge
Rechnung kommen unverändert aus 4.9 (messen.py).

Aufruf:
  uv run python vergleich.py umfeld                  # das Umfeld am Beispiel
  uv run python vergleich.py parent-child            # Tabelle Parent-Child
  uv run python vergleich.py urteile parent-child    # die Urteile dazu
  uv run python vergleich.py fenster | kontext       # Tabellen Sentence-Window, Kontextsatz
  uv run python vergleich.py urteile fenster | urteile kontext
  uv run python vergleich.py urteile                 # die sieben Kernvergleiche
"""
import dataclasses
import sys
import time
from dataclasses import dataclass, field

import numpy as np

import einheiten as E  # hängt auch den Ordner aus 4.9 an sys.path
import kontextsaetze as K
from messen import (MODELL, Ergebnis, bootstrap, indexiere, je_frage, lies_testset, p_wert,
                    ranglisten, schrittweise, unterschied, verbinde, wort, zahl)
from zerlegen import einheitlich

BUDGETS = (1100, 2100)
SAMMLUNG = "kontext_messung"
ZEILE_BEISPIEL = E.ZEILE_BEISPIEL  # Zeile im Testset, ab 1 gezählt


# ---------- Umfeld ----------
def umfeld(texte: dict, frage: dict) -> tuple[str, str, str]:
    """(Satz davor, Belegsätze, Satz danach) im selben Paragraphen; leer, wo keiner ist."""
    beleg = einheitlich(frage["beleg"])
    for _, s in E.paragraph_saetze(texte[frage["quelle"]]):
        for bis in range(len(s)):
            for von in range(bis, -1, -1):  # die kürzeste Folge von Sätzen mit dem Beleg
                if beleg in einheitlich(" ".join(s[von:bis + 1])):
                    davor = s[von - 1] if von > 0 else ""
                    danach = s[bis + 1] if bis + 1 < len(s) else ""
                    return davor, " ".join(s[von:bis + 1]), danach
    return "", frage["beleg"], ""


def umfeld_ziel(texte: dict, frage: dict) -> str:
    return einheitlich(" ".join(t for t in umfeld(texte, frage) if t))


def mit_umfeld(texte: dict, fragen: list[dict]) -> list[dict]:
    """Kopien der Fragen mit dem Feld „umfeld“."""
    return [{**f, "umfeld": umfeld_ziel(texte, f)} for f in fragen]


# ---------- Bewerten ----------
@dataclass
class ErgebnisUmfeld(Ergebnis):
    umfeld: dict = field(default_factory=dict)  # Budget → je Frage: Umfeld am Stück dabei?


def lauf_um(menge: set, p: int) -> list[int]:
    """Die Positionen aus menge, die mit p direkt zusammenhängen."""
    von, bis = p, p
    while von - 1 in menge:
        von -= 1
    while bis + 1 in menge:
        bis += 1
    return list(range(von, bis + 1))


def treffer_je_schritt(variante, liste, frage, zusammenlegen=True):
    """Je Schritt: Steht der Belegsatz (das Umfeld) jetzt in einem gelieferten Text?
    Zusammengelegt zählt der Text, zu dem die neuen Positionen gehören."""
    beleg, ziel = einheitlich(frage["beleg"]), einheitlich(frage["umfeld"])
    geliefert, trifft, umfasst = set(), [], []
    for quelle, positionen, _ in liste:
        if quelle != frage["quelle"]:
            trifft.append(False)
            umfasst.append(False)
            continue
        if zusammenlegen:
            geliefert.update(positionen)
            positionen = lauf_um(geliefert, positionen[0])
        text = einheitlich(E.text_aus(variante, quelle, positionen))
        trifft.append(beleg in text)
        umfasst.append(ziel in text)
    return trifft, umfasst


def bewerte(variante, ranglisten, fragen, zusammenlegen=True, budgets=BUDGETS,
            sekunden=0.0) -> ErgebnisUmfeld:
    """ranglisten: je Frage alle Einheiten, die ähnlichste zuerst. fragen mit „umfeld“."""
    plaetze, drei = [], []
    budget, im_umfeld = {b: [] for b in budgets}, {b: [] for b in budgets}
    for f, rang in zip(fragen, ranglisten):
        liste = E.schritte(variante, rang, zusammenlegen)
        trifft, umfasst = treffer_je_schritt(variante, liste, f, zusammenlegen)
        plaetze.append(trifft.index(True) + 1 if True in trifft else None)
        for b in budgets:
            n = E.im_budget(liste, b)
            budget[b].append(any(trifft[:n]))
            im_umfeld[b].append(any(umfasst[:n]))
        drei.append(sum(kosten for _, _, kosten in liste[:3]))
    tok = np.mean([E.tokens_text(e.text) for e in variante.einheiten])
    return ErgebnisUmfeld(variante.name, len(variante.einheiten), float(tok), plaetze,
                          budget, {3: float(np.mean(drei))}, sekunden, im_umfeld)


# ---------- Vergleichen ----------
def als_umfeld(e: ErgebnisUmfeld) -> Ergebnis:
    """Kopie, deren Budget-Spalten das Umfeld zählen: so rechnen bootstrap und urteil aus
    4.9 mit „U2100“ wie mit „B2100“."""
    return Ergebnis(e.name, e.stuecke, e.tok_mittel, e.plaetze, e.umfeld, e.tokens_bei_k,
                    e.sekunden)


@dataclass
class Vergleich:
    mass: str
    unterschied: float
    unten: float
    oben: float
    wort: str
    p: float
    besser: int  # Fragen, bei denen neu besser ist
    schlechter: int


def vergleiche(alt, neu, mass: str) -> Vergleich:
    """mass: „MRR“, „B2100“, „U1100“ oder „U2100“."""
    if mass.startswith("U"):
        alt, neu, mass_b = als_umfeld(alt), als_umfeld(neu), "B" + mass[1:]
    else:
        mass_b = mass
    diff = je_frage(neu, mass_b) - je_frage(alt, mass_b)
    unten, oben = bootstrap(alt, neu, mass_b)
    return Vergleich(mass, float(diff.mean()), float(unten), float(oben), wort(unten, oben),
                     p_wert(alt, neu, mass_b), int((diff > 0).sum()), int((diff < 0).sum()))


# ---------- Varianten ----------
# Name → (Bauer, zusammenlegen). Ein Bauer bekommt die Gesetze und die Kontextsätze.
VARIANTEN = {
    "rekursiv 128": (lambda t, k: E.kleine_stuecke(t), True),
    "rekursiv 128 getrennt": (lambda t, k: E.kleine_stuecke(t), False),
    "Struktur 512": (lambda t, k: E.struktur(t), True),
    "Struktur 512 ohne Kopf": (lambda t, k: E.struktur(t, mit_kopf=False), True),
    "Struktur 1024": (lambda t, k: E.struktur(t, max_tok=1024), True),
    "Parent-Child": (lambda t, k: E.eltern_kind(t), True),
    "Parent-Child ohne Kopf": (lambda t, k: E.eltern_kind(t, kind_mit_kopf=False), True),
    "Parent-Child Sätze": (lambda t, k: E.eltern_kind(t, kinder="saetze"), True),
    "Parent-Child 1024": (lambda t, k: E.eltern_kind(t, max_tok=1024), True),
    "Fenster ±2": (lambda t, k: E.satzfenster(t, mit_kopf=False), True),
    "Fenster ±2 +Kopf": (lambda t, k: E.satzfenster(t), True),
    "Fenster ±1 +Kopf": (lambda t, k: E.satzfenster(t, w=1), True),
    "Fenster ±2 getrennt": (lambda t, k: E.satzfenster(t, mit_kopf=False), False),
    "S512 +Satz": (lambda t, k: E.mit_kontextsatz(t, k, mit_kopf=False), True),
    "S512 +Kopf +Satz": (lambda t, k: E.mit_kontextsatz(t, k), True),
    "S512 +Kopf +Satz (Suche)": (lambda t, k: E.mit_kontextsatz(t, k, beim_liefern=False),
                                 True),
}
# Nur diese drei brauchen die Kontextsätze aus kontexte.jsonl.
MIT_KONTEXTSATZ = {"S512 +Satz", "S512 +Kopf +Satz", "S512 +Kopf +Satz (Suche)"}

# Die sieben Kernvergleiche, festgelegt nach den Proben und bevor dieser Code lief.
KERN = [
    ("K1", "rekursiv 128", "Parent-Child", "U2100"),
    ("K2", "Struktur 512", "Parent-Child", "MRR"),
    ("K3", "rekursiv 128", "Fenster ±2 +Kopf", "U2100"),
    ("K4", "Fenster ±2", "Fenster ±2 +Kopf", "MRR"),
    ("K5", "Struktur 512 ohne Kopf", "S512 +Satz", "MRR"),
    ("K6", "Struktur 512", "S512 +Satz", "MRR"),
    ("K7", "Struktur 512", "S512 +Kopf +Satz", "MRR"),
]


def baue(name: str, texte: dict, kontexte: dict):
    """Die Variante mit ihrem Namen und ob zusammengelegt wird."""
    bauer, zusammenlegen = VARIANTEN[name]
    return dataclasses.replace(bauer(texte, kontexte), name=name), zusammenlegen


# ---------- Messen über Qdrant ----------
class Messung:
    """Lädt Gesetze, Testset und Qdrant einmal; misst dann beliebig viele Varianten.
    einbetten und client lassen sich für Tests ersetzen."""

    def __init__(self, kontexte=None, sammlung=SAMMLUNG, einbetten=None, client=None):
        self.texte = E.lies_gesetze()
        self.fragen = mit_umfeld(self.texte, lies_testset(self.texte))
        self._kontexte = kontexte  # None: die mitgelieferten, erst beim ersten Gebrauch
        self.sammlung = sammlung
        self.client = client or verbinde()
        self._einbetten, self._modell, self._vektoren = einbetten, None, {}
        self.fragevektoren = self.einbetten([f["frage"] for f in self.fragen])
        self.fertig = {}

    @property
    def kontexte(self) -> dict:
        """Die Kontextsätze aus kontexte.jsonl, erst gelesen, wenn eine Variante sie
        braucht: Passt die Datei nicht mehr, laufen Befehle ohne Kontextsatz trotzdem."""
        if self._kontexte is None:
            self._kontexte = (K.lies_kontexte(K.MITGELIEFERT, self.texte)
                              if K.MITGELIEFERT.exists() else {})
        return self._kontexte

    @property
    def modell(self):
        """bge-m3, beim ersten Gebrauch geladen (auch für werkzeuge.py)."""
        if self._modell is None:
            from sentence_transformers import SentenceTransformer  # Import dauert

            self._modell = SentenceTransformer(MODELL)
        return self._modell

    def einbetten(self, texte: list[str]):
        """Vektoren je Text, gemerkt: Varianten mit denselben Einheiten rechnen nicht
        neu."""
        neu = [t for t in dict.fromkeys(texte) if t not in self._vektoren]
        if neu:
            vektoren = (self._einbetten(neu) if self._einbetten else
                        self.modell.encode(neu, normalize_embeddings=True, batch_size=8))
            self._vektoren.update(zip(neu, vektoren))
        return np.stack([self._vektoren[t] for t in texte])

    def miss(self, name: str) -> ErgebnisUmfeld:
        if name not in self.fertig:
            start = time.time()
            kontexte = self.kontexte if name in MIT_KONTEXTSATZ else {}
            v, zusammenlegen = baue(name, self.texte, kontexte)
            vektoren = self.einbetten([e.text for e in v.einheiten])
            indexiere(self.client, [(e.quelle, e.text) for e in v.einheiten], vektoren,
                      self.sammlung)
            sekunden = time.time() - start  # Bauen und Einbetten
            listen = ranglisten(self.client, self.fragevektoren, self.sammlung)
            self.fertig[name] = bewerte(v, listen, self.fragen, zusammenlegen,
                                        sekunden=sekunden)
        return self.fertig[name]


# ---------- Ausgaben ----------
KOPF = f"{'Variante':<24}{'Einh.':>6}{'Ø Tok':>6}{'MRR':>6}{'B2100':>7}{'U1100':>7}" \
       f"{'U2100':>7}{'Tok@3':>7}"
KERNKOPF = f"{'Vergleich (neu gegen alt)':<48}{'Maß':>6}{'Unt.':>7}{'p':>8}{'einzeln':>8}" \
           f"{'streng':>7}"


def zeile(e: ErgebnisUmfeld) -> str:
    """Einh.: Sucheinheiten (Vektoren); Ø Tok je Sucheinheit; Tok@3: die ersten drei
    Treffer."""
    mittel = {m: je_frage(e, m).mean() for m in ("MRR", "B2100")}
    u1, u2 = (np.mean(e.umfeld[b]) for b in (1100, 2100))
    return f"{e.name:<24}{zahl(e.stuecke):>6}{e.tok_mittel:>6.0f}{mittel['MRR']:>6.2f}" \
           f"{mittel['B2100']:>7.2f}{u1:>7.2f}{u2:>7.2f}{zahl(e.tokens_bei_k[3]):>7}"


def urteilszeile(etikett: str, alt, neu, mass: str) -> str:
    """„K1 Parent-Child gegen rekursiv 128: U2100 +0.14, hält (+9/−0)“: in Klammern, bei
    wie vielen Fragen neu besser und bei wie vielen schlechter ist."""
    v = vergleiche(alt, neu, mass)
    return (f"{etikett} {neu.name} gegen {alt.name}: {mass} {unterschied(v.unterschied)}, "
            f"{v.wort} (+{v.besser}/−{v.schlechter})").lstrip()


def kernzeilen(m) -> list[str]:
    """Die sieben Kernvergleiche. einzeln: Bereich ohne Null; streng: Schritt für Schritt
    über alle sieben (4.9)."""
    vergleiche_k = [vergleiche(m.miss(alt), m.miss(neu), mass)
                    for _, alt, neu, mass in KERN]
    streng = schrittweise([v.p for v in vergleiche_k])
    zeilen = [KERNKOPF]
    for (k, alt, neu, mass), v, s in zip(KERN, vergleiche_k, streng):
        p = "<0.001" if v.p < 0.001 else f"{v.p:.3f}"
        ja = ["ja" if x else "nein" for x in (v.wort.startswith("hält"), s)]
        zeilen.append(f"{k + ' ' + neu + ' gegen ' + alt:<48}{mass:>6}"
                      f"{unterschied(v.unterschied):>7}{p:>8}{ja[0]:>8}{ja[1]:>7}")
    return zeilen


TABELLEN = {
    "parent-child": ["rekursiv 128 getrennt", "rekursiv 128", "Struktur 512",
                     "Parent-Child", "Parent-Child ohne Kopf", "Parent-Child Sätze"],
    "fenster": ["rekursiv 128", "Struktur 512", "Fenster ±2", "Fenster ±2 +Kopf",
                "Fenster ±1 +Kopf"],
    "kontext": ["Struktur 512 ohne Kopf", "Struktur 512", "S512 +Satz", "S512 +Kopf +Satz",
                "S512 +Kopf +Satz (Suche)"],
}
# Urteile je Teil: (Etikett, alt, neu, Maß). Ohne K-Nummer: gezeigt, aber keine Kernaussage.
URTEILE = {
    "parent-child": [("", "rekursiv 128 getrennt", "rekursiv 128", "U2100"),
                     ("K1", "rekursiv 128", "Parent-Child", "U2100"),
                     ("Gegenprobe", "rekursiv 128", "Parent-Child", "B2100"),
                     ("K2", "Struktur 512", "Parent-Child", "MRR"),
                     ("", "Parent-Child ohne Kopf", "Parent-Child", "MRR"),
                     ("", "Struktur 1024", "Parent-Child 1024", "MRR")],
    "fenster": [("", "Struktur 512", "Fenster ±2", "MRR"),
                ("K4", "Fenster ±2", "Fenster ±2 +Kopf", "MRR"),
                ("K3", "rekursiv 128", "Fenster ±2 +Kopf", "U2100"),
                ("", "Struktur 512", "Fenster ±2 +Kopf", "MRR"),
                ("", "Struktur 512", "Fenster ±2 +Kopf", "U2100"),
                ("", "Fenster ±1 +Kopf", "Fenster ±2 +Kopf", "MRR")],
    "kontext": [("", "Struktur 512 ohne Kopf", "Struktur 512", "MRR"),
                ("K5", "Struktur 512 ohne Kopf", "S512 +Satz", "MRR"),
                ("K6", "Struktur 512", "S512 +Satz", "MRR"),
                ("K7", "Struktur 512", "S512 +Kopf +Satz", "MRR"),
                ("", "S512 +Kopf +Satz", "S512 +Kopf +Satz (Suche)", "U2100")],
}


def ausgabe(m, argumente: list[str]) -> list[str]:
    """Die Zeilen zu einem Befehl (außer umfeld)."""
    if argumente == ["urteile"]:
        return kernzeilen(m)
    if argumente[0] == "urteile":
        return [urteilszeile(k, m.miss(alt), m.miss(neu), mass)
                for k, alt, neu, mass in URTEILE[argumente[1]]]
    return [KOPF] + [zeile(m.miss(name)) for name in TABELLEN[argumente[0]]]


def befehl_umfeld(texte: dict, fragen: list[dict]) -> list[str]:
    f = fragen[ZEILE_BEISPIEL - 1]
    davor, mitte, danach = umfeld(texte, f)
    lagen = [umfeld(texte, x) for x in fragen]
    ohne_davor = sum(d == "" for d, _, _ in lagen)
    ohne_danach = sum(n == "" for _, _, n in lagen)
    allein = sum(d == n == "" for d, _, n in lagen)
    davor = davor or "— (der Belegsatz beginnt den Paragraphen)"
    return [E.kuerze(f"Frage (Zeile {ZEILE_BEISPIEL}): {f['frage']}"),
            E.kuerze(f"Satz davor:   {davor}"),
            E.kuerze(f"Belegsatz:    {mitte}"),
            E.kuerze(f"Satz danach:  {danach or '—'}"),
            "Umfeld: Belegsatz und Nachbarn am Stück, in einem gelieferten Text.",
            f"Im Testset: {ohne_davor} von {len(fragen)} Belegsätzen ohne Satz davor, "
            f"{ohne_danach} ohne Satz danach, {allein} allein."]


def main():
    argumente = sys.argv[1:]
    gueltig = (argumente in ([name] for name in TABELLEN) or argumente == ["urteile"]
               or (len(argumente) == 2 and argumente[0] == "urteile"
                   and argumente[1] in URTEILE))
    if argumente == ["umfeld"]:
        texte = E.lies_gesetze()
        print("\n".join(befehl_umfeld(texte, mit_umfeld(texte, lies_testset(texte)))))
    elif gueltig:
        print("\n".join(ausgabe(Messung(), argumente)))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
