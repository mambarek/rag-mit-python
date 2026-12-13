"""Chunking messen: Variante zerlegen, in Qdrant einbetten, je Frage die ganze Rangliste.

Ein Treffer ist ein Stück aus der richtigen Datei, das den ganzen Belegsatz enthält.

    uv run python messen.py fest | ueberlapp | rekursiv | satzebene | semantisch | struktur
    uv run python messen.py budget | k | anker | urteile strategien | urteile groessen
"""
import json
import os
import sys
import time
from dataclasses import dataclass

import numpy as np

from zerlegen import (
    HIER,
    einheitlich,
    fest,
    lies_gesetze,
    n_tok,
    rekursiv,
    semantisch,
    struktur,
)

SAMMLUNG = "chunking"
MODELL = "BAAI/bge-m3"
# Budgets in Tokens; 1.100 und 2.100 liegen knapp über den Vielfachen von 128 bis 1.024
KURVE = (600, 1100, 1600, 2100, 3100, 4100)
KS = (1, 2, 3, 4, 5, 6, 8)
KNAPP = 0.005  # so nah an null liegt eine Grenze: das Urteil steht auf der Kippe
OHNE_SATZ = ("\n\n", "\n", " ")

VARIANTEN = {
    "fest 128": lambda t, e: fest(t, 128),
    "fest 256": lambda t, e: fest(t, 256),
    "fest 512": lambda t, e: fest(t, 512),
    "fest 1024": lambda t, e: fest(t, 1024),
    "fest 256 +10 %": lambda t, e: fest(t, 256, 0.1),
    "fest 256 +20 %": lambda t, e: fest(t, 256, 0.2),
    "fest 512 +10 %": lambda t, e: fest(t, 512, 0.1),
    "fest 512 +20 %": lambda t, e: fest(t, 512, 0.2),
    "rekursiv 256": lambda t, e: rekursiv(t, 256),
    "rekursiv 512": lambda t, e: rekursiv(t, 512),
    "rekursiv 1024": lambda t, e: rekursiv(t, 1024),
    "rekursiv 512 +20 %": lambda t, e: rekursiv(t, 512, 0.2),
    "rekursiv 256 ohne Satz": lambda t, e: rekursiv(t, 256, trenner=OHNE_SATZ),
    "rekursiv 512 ohne Satz": lambda t, e: rekursiv(t, 512, trenner=OHNE_SATZ),
    "semantisch p90": lambda t, e: semantisch(t, e, 90),
    "semantisch p95": lambda t, e: semantisch(t, e, 95),
    "Struktur 512 ohne Kopf": lambda t, e: struktur(t, 512, mit_kopfzeile=False),
    "Struktur 512": lambda t, e: struktur(t, 512),
    "Struktur 1024": lambda t, e: struktur(t, 1024),
}

# Die neun Kernvergleiche, vor der Messung festgelegt: (Name, alt, neu, Hauptmaß)
KERN = [
    ("K1", "fest 512", "fest 512 +20 %", "MRR"),
    ("K2", "fest 512", "rekursiv 512", "MRR"),
    ("K3", "rekursiv 512", "rekursiv 512 +20 %", "MRR"),
    ("K4", "rekursiv 512", "semantisch p90", "MRR"),
    ("K5", "rekursiv 512", "Struktur 512", "MRR"),
    ("K6", "Struktur 512 ohne Kopf", "Struktur 512", "MRR"),
    ("K7a", "fest 128", "fest 512", "B2100"),
    ("K7b", "fest 512", "fest 1024", "B2100"),
    ("K7c", "rekursiv 512", "rekursiv 1024", "B2100"),
]


def lies_testset(texte, datei=HIER / "testset_gesetze.jsonl"):
    """Fragen mit Belegsatz und Anker. Prüft: Der Beleg steht in seiner Datei und genau
    einmal im ganzen Bestand; der Anker steht im Beleg."""
    zeilen = datei.read_text(encoding="utf-8").splitlines()
    fragen = [json.loads(z) for z in zeilen if z.strip()]
    alle = einheitlich(" ".join(texte.values()))
    for f in fragen:
        beleg = einheitlich(f["beleg"])
        if beleg not in einheitlich(texte[f["quelle"]]) or alle.count(beleg) != 1:
            raise ValueError(f"Beleg nicht genau einmal in {f['quelle']}: {beleg[:60]}")
        if einheitlich(f["anker"]) not in beleg:
            raise ValueError(f"Anker nicht im Beleg: {f['anker']}")
    return fragen


@dataclass
class Ergebnis:
    name: str
    stuecke: int
    tok_mittel: float
    plaetze: list  # je Frage der Platz des ersten Treffers, None ohne Treffer
    budget: dict  # Budget → je Frage: Treffer in den Stücken, die hineinpassen?
    tokens_bei_k: dict  # k → Ø Tokens der ersten k Stücke
    sekunden: float = 0.0


def bewerte(name, stuecke, tokens, ranglisten, fragen, ziel="beleg", budgets=KURVE, ks=KS,
            sekunden=0.0):
    """stuecke: (Datei, Text); ranglisten: je Frage alle Stücke, das ähnlichste zuerst."""
    texte = [einheitlich(t) for _, t in stuecke]
    tokens = np.asarray(tokens)
    plaetze, budget, bei_k = [], {b: [] for b in budgets}, {k: [] for k in ks}
    for f, rang in zip(fragen, ranglisten):
        gesucht = einheitlich(f[ziel])
        gut = [stuecke[i][0] == f["quelle"] and gesucht in texte[i] for i in rang]
        plaetze.append(gut.index(True) + 1 if True in gut else None)
        summe = np.cumsum(tokens[rang])  # Tokens der ersten 1, 2, 3 … Stücke
        for b in budgets:
            n = max(1, int(np.searchsorted(summe, b, side="right")))  # so viele passen
            budget[b].append(any(gut[:n]))
        for k in ks:
            bei_k[k].append(summe[k - 1])
    return Ergebnis(name, len(stuecke), float(tokens.mean()), plaetze, budget,
                    {k: float(np.mean(v)) for k, v in bei_k.items()}, sekunden)


def je_frage(e, mass):
    """Je Frage eine Zahl: Treffer ja (1) oder nein (0), bei MRR 1 durch den Platz."""
    if mass == "MRR":
        return np.array([1 / p if p else 0.0 for p in e.plaetze])
    if mass.startswith("B"):
        return np.array(e.budget[int(mass[1:])], dtype=float)
    grenze = int(mass[2:])  # „T@3“ → 3
    return np.array([1.0 if p and p <= grenze else 0.0 for p in e.plaetze])


def kennzahlen(e):
    k = {mass: je_frage(e, mass).mean() for mass in ("T@1", "T@3", "T@5", "MRR")}
    k.update({f"B{b}": je_frage(e, f"B{b}").mean() for b in e.budget})
    k["ohne"] = sum(p is None for p in e.plaetze)
    k["Tok@3"] = e.tokens_bei_k.get(3)
    return k


def ziehungen(alt, neu, mass, anzahl=10_000):
    """Wie in 4.5: Fragen mit Zurücklegen ziehen, je Ziehung der mittlere Unterschied."""
    diff = je_frage(neu, mass) - je_frage(alt, mass)
    rng = np.random.default_rng(0)
    return diff[rng.integers(0, len(diff), size=(anzahl, len(diff)))].mean(axis=1), diff


def bootstrap(alt, neu, mass):
    return np.percentile(ziehungen(alt, neu, mass)[0], [2.5, 97.5])


def wort(unten, oben):
    """Das Wort zum Bereich: kein Unterschied, hält (vielleicht knapp) oder Zufall."""
    if unten == oben == 0:
        return "kein Unterschied"
    if unten > 0 or oben < 0:  # der ganze Bereich auf einer Seite der Null
        return "hält, knapp" if min(abs(unten), abs(oben)) < KNAPP else "hält"
    return "kann Zufall sein"


def urteil(alt, neu, mass):
    return wort(*bootstrap(alt, neu, mass))


def p_wert(alt, neu, mass):
    """Wie oft landet eine Ziehung auf der anderen Seite der Null? Doppelt, weil wir in
    beide Richtungen fragen. Klein heißt: Ohne echten Unterschied käme das selten vor."""
    mittel, diff = ziehungen(alt, neu, mass)
    if not diff.any():
        return 1.0
    return float(min(1.0, 2 * min((mittel <= 0).mean(), (mittel >= 0).mean())))


def schrittweise(pwerte, alpha=0.05):
    """Streng bei vielen Vergleichen: der kleinste p-Wert muss unter alpha / m liegen, der
    zweitkleinste unter alpha / (m − 1) und so weiter. Der erste, der scheitert, beendet
    die Reihe."""
    haelt = [False] * len(pwerte)
    for j, i in enumerate(sorted(range(len(pwerte)), key=lambda i: pwerte[i])):
        if pwerte[i] > alpha / (len(pwerte) - j):
            break
        haelt[i] = True
    return haelt


# ---------- Qdrant ----------
def verbinde():
    from dotenv import load_dotenv
    from qdrant_client import QdrantClient

    load_dotenv()
    return QdrantClient(url=os.getenv("QDRANT_URL", "http://localhost:6333"))


def indexiere(client, stuecke, vektoren, sammlung=SAMMLUNG):
    """Sammlung neu anlegen; Nummer = Platz in der Liste der Stücke."""
    from qdrant_client import models

    if client.collection_exists(sammlung):
        client.delete_collection(sammlung)
    client.create_collection(sammlung, vectors_config=models.VectorParams(
        size=len(vektoren[0]), distance=models.Distance.COSINE))
    punkte = [models.PointStruct(id=i, vector=v.tolist(), payload={"quelle": q, "text": t})
              for i, ((q, t), v) in enumerate(zip(stuecke, vektoren))]
    for start in range(0, len(punkte), 256):
        client.upsert(sammlung, points=punkte[start:start + 256], wait=True)


def ranglisten(client, fragevektoren, sammlung=SAMMLUNG):
    """Je Frage alle Stücke (limit = Anzahl), exakt gesucht; bei gleichem Score die kleinere
    Nummer zuerst. MRR und Budget brauchen die ganze Liste."""
    from qdrant_client import models

    anzahl = client.count(sammlung).count
    listen = []
    for v in fragevektoren:
        punkte = client.query_points(sammlung, query=np.asarray(v).tolist(), limit=anzahl,
                                     search_params=models.SearchParams(exact=True)).points
        listen.append([p.id for p in sorted(punkte, key=lambda p: (-p.score, p.id))])
    return listen


# ---------- eine Variante messen ----------
class Messung:
    """Lädt Gesetze, Testset, Modell und Qdrant einmal; misst dann beliebig viele
    Varianten."""

    def __init__(self):
        from sentence_transformers import SentenceTransformer  # Import dauert: erst hier

        self.texte = lies_gesetze()
        self.fragen = lies_testset(self.texte)
        self.modell = SentenceTransformer(MODELL)
        self.client = verbinde()
        self.fragevektoren = self.einbetten([f["frage"] for f in self.fragen])
        self.fertig = {}

    def einbetten(self, texte):
        return self.modell.encode(texte, normalize_embeddings=True, batch_size=8)

    def miss(self, name, ziel="beleg", teiler=None):
        """teiler(text) → Stücke, für Varianten außerhalb von VARIANTEN (werkzeuge.py)."""
        if (name, ziel) not in self.fertig:
            start = time.time()
            zerleger = (lambda t, e: teiler(t)) if teiler else VARIANTEN[name]
            stuecke = [(q, s) for q, text in self.texte.items()
                       for s in zerleger(text, self.einbetten)]
            indexiere(self.client, stuecke, self.einbetten([s for _, s in stuecke]))
            sekunden = time.time() - start  # Zerlegen und Einbetten
            listen = ranglisten(self.client, self.fragevektoren)
            tokens = [n_tok(s) for _, s in stuecke]
            for z in ("beleg", "anker"):
                self.fertig[name, z] = bewerte(name, stuecke, tokens, listen, self.fragen,
                                               ziel=z, sekunden=sekunden)
        return self.fertig[name, ziel]


# ---------- Ausgaben ----------
def zahl(n) -> str:
    return f"{n:,.0f}".replace(",", ".")  # 1100 → „1.100“


KOPF = f"{'Variante':<26}{'Stücke':>7}{'Ø Tok':>6}{'ohne':>5}{'T@3':>6}{'MRR':>6}" \
       f"{'B2100':>7}{'Tok@3':>7}"


def zeile(e, zeit=False):
    """„ohne“: Fragen, deren Belegsatz in keinem Stück ganz steht."""
    k = kennzahlen(e)
    text = f"{e.name:<26}{e.stuecke:>7}{e.tok_mittel:>6.0f}{k['ohne']:>5}{k['T@3']:>6.2f}" \
           f"{k['MRR']:>6.2f}{k['B2100']:>7.2f}{zahl(k['Tok@3']):>7}"
    return f"{text}{e.sekunden:>6.0f} s" if zeit else text


def unterschied(diff: float) -> str:
    """+0.10 oder -0.06; was auf zwei Stellen null ist, als ±0.00 (kein „-0.00“)."""
    return "±0.00" if abs(diff) < 0.005 else f"{diff:+.2f}"


def urteilszeile(k, alt, neu, mass):
    """„K1 fest 512 +20 % gegen fest 512: MRR +0.10  hält“"""
    diff = je_frage(neu, mass).mean() - je_frage(alt, mass).mean()
    wort = urteil(alt, neu, mass)
    return f"{k} {neu.name} gegen {alt.name}: {mass} {unterschied(diff)}  {wort}".lstrip()


def tabelle(m, namen, kern=(), zeit=False):
    kopf = f"{KOPF}{'Zeit':>8}" if zeit else KOPF
    zeilen = [kopf] + [zeile(m.miss(n), zeit) for n in namen]
    for k, alt, neu, mass in KERN:
        if k in kern:
            zeilen.append(urteilszeile(k, m.miss(alt), m.miss(neu), mass))
    return zeilen


def befehl_satzebene(m):
    zeilen = tabelle(m, ["rekursiv 256", "rekursiv 256 ohne Satz", "rekursiv 512",
                         "rekursiv 512 ohne Satz"])
    for groesse in (256, 512):
        zeilen.append(urteilszeile("", m.miss(f"rekursiv {groesse}"),
                                   m.miss(f"rekursiv {groesse} ohne Satz"), "MRR"))
    zeilen.append(urteilszeile("", m.miss("fest 512 +20 %"), m.miss("rekursiv 512"), "MRR"))
    return zeilen


def befehl_fest(m):
    zeilen = tabelle(m, ["fest 128", "fest 256", "fest 512", "fest 1024"],
                     kern=("K7a", "K7b"))
    # bei gleich vielen Stücken statt beim gleichen Budget
    zeilen.append(urteilszeile("", m.miss("fest 512"), m.miss("fest 1024"), "T@3"))
    return zeilen


def befehl_budget(m):
    """Treffer, wenn man der Rangliste nach Stücke nimmt, bis das Budget voll ist."""
    namen = ["fest 512", "fest 1024", "rekursiv 256", "rekursiv 512", "rekursiv 1024",
             "Struktur 512"]
    zeilen = [f"{'Budget in Tokens':<22}" + "".join(f"{zahl(b):>7}" for b in KURVE)]
    for n in namen:
        e = m.miss(n)
        zeilen.append(f"{n:<22}" + "".join(f"{je_frage(e, f'B{b}').mean():>7.2f}"
                                           for b in KURVE))
    knapp = urteilszeile("", m.miss("rekursiv 512"), m.miss("rekursiv 1024"), "B1100")
    return zeilen + [knapp]


def befehl_k(m):
    """Treffer@k und wie viele Tokens die ersten k Stücke im Mittel kosten."""
    zeilen = [f"{'k':<22}" + "".join(f"{k:>7}" for k in KS)]
    for n in ("rekursiv 512", "Struktur 512"):
        e = m.miss(n)
        treffer = [je_frage(e, f"T@{k}").mean() for k in KS]
        zeilen.append(f"{n + ' Treffer':<22}" + "".join(f"{t:>7.2f}" for t in treffer))
        zeilen.append(f"{n + ' Tokens':<22}" + "".join(f"{zahl(e.tokens_bei_k[k]):>7}"
                                                       for k in KS))
    return zeilen


def befehl_anker(m):
    """Treffer am ganzen Belegsatz gegen Treffer am Anker, den Wörtern mit der Antwort."""
    kopf = f"{'Variante':<24}{'ohne Beleg':>12}{'ohne Anker':>12}{'B2100 Beleg':>13}" \
           f"{'B2100 Anker':>13}"
    zeilen = [kopf]
    for n in ("fest 128", "fest 256", "fest 512", "fest 1024", "rekursiv 512",
              "Struktur 512"):
        b, a = kennzahlen(m.miss(n)), kennzahlen(m.miss(n, "anker"))
        zeilen.append(f"{n:<24}{b['ohne']:>12}{a['ohne']:>12}{b['B2100']:>13.2f}"
                      f"{a['B2100']:>13.2f}")
    zeilen.append(urteilszeile("Am Anker,", m.miss("fest 128", "anker"),
                               m.miss("fest 512", "anker"), "B2100"))
    return zeilen


def urteile(m, gruppe):
    """Die neun Kernvergleiche. einzeln: Bereich ohne Null; streng: schrittweise."""
    pwerte = [p_wert(m.miss(alt), m.miss(neu), mass) for _, alt, neu, mass in KERN]
    streng = schrittweise(pwerte)
    einzeln = [urteil(m.miss(alt), m.miss(neu), mass).startswith("hält")
               for _, alt, neu, mass in KERN]
    kopf = f"{'Vergleich (neu gegen alt)':<48}{'Maß':>6}{'Unt.':>7}{'p':>8}" \
           f"{'einzeln':>8}{'streng':>7}"
    zeilen = [kopf]
    for i, (k, alt, neu, mass) in enumerate(KERN):
        if k.startswith("K7") != (gruppe == "groessen"):
            continue
        diff = unterschied(je_frage(m.miss(neu), mass).mean()
                           - je_frage(m.miss(alt), mass).mean())
        p = "<0.001" if pwerte[i] < 0.001 else f"{pwerte[i]:.3f}"
        ja = ["ja" if x else "nein" for x in (einzeln[i], streng[i])]
        zeilen.append(f"{k + ' ' + neu + ' gegen ' + alt:<48}{mass:>6}{diff:>7}{p:>8}"
                      f"{ja[0]:>8}{ja[1]:>7}")
    if gruppe == "groessen":
        zeilen.append(f"Hält: einzeln {sum(einzeln)} von 9, streng {sum(streng)} von 9")
    return zeilen


BEFEHLE = {
    "fest": befehl_fest,
    "ueberlapp": lambda m: tabelle(m, ["fest 256", "fest 256 +10 %", "fest 256 +20 %",
                                       "fest 512", "fest 512 +10 %", "fest 512 +20 %"],
                                   kern=("K1",)),
    "rekursiv": lambda m: tabelle(m, ["rekursiv 256", "rekursiv 512", "rekursiv 1024",
                                      "rekursiv 512 +20 %"], kern=("K2", "K3", "K7c")),
    "satzebene": befehl_satzebene,
    "semantisch": lambda m: tabelle(m, ["rekursiv 512", "semantisch p90", "semantisch p95"],
                                    kern=("K4",), zeit=True),
    "struktur": lambda m: tabelle(m, ["rekursiv 512", "Struktur 512 ohne Kopf",
                                      "Struktur 512", "Struktur 1024"], kern=("K5", "K6")),
    "budget": befehl_budget,
    "k": befehl_k,
    "anker": befehl_anker,
}


def main():
    befehl, *rest = sys.argv[1:] or ["fest"]
    m = Messung()
    zeilen = urteile(m, rest[0]) if befehl == "urteile" else BEFEHLE[befehl](m)
    print("\n".join(zeilen))


if __name__ == "__main__":
    main()
