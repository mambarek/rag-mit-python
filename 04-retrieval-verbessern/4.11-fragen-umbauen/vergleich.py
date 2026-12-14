"""Lektion 4.11: Fragen umbauen und messen, über die Paragraphen mit Kopfzeile aus 4.10.

Gesucht wird dicht (bge-m3, Qdrant, exakt) und mit BM25 aus 4.3, mit und ohne Wortstamm.
Die Originalfrage kommt immer mit, nach dem Muster der Originalarbeiten:
- ein Suchtext: dicht das Mittel der beiden Vektoren, bei BM25 Frage und Umbau
  hintereinander;
- Step-back nebeneinander: abwechselnd ein Treffer der Frage, einer der allgemeinen Frage;
- mehrere Fassungen: je Paragraph die beste Ähnlichkeit (Multi-Query) oder RRF (RAG-Fusion).
Gezählt wird wie in 4.10 (Lieferregel, Budget 2.100), geurteilt wie in 4.9.

Aufruf:
  uv run python vergleich.py hyde             # auch: umschreiben, mehrere, stepback,
                                              #       stichwort, hybrid
  uv run python vergleich.py urteile hyde     # die Urteile zu einer Tabelle
  uv run python vergleich.py urteile          # die sieben Kernvergleiche
  uv run python vergleich.py kosten           # auch: naehe, beispiel, beispiel 21
Eigene Umbauten: UMBAUTEN=umbauten_qwen3-8b.jsonl uv run python vergleich.py hyde
"""
import dataclasses
import statistics
import sys
import time

import numpy as np
from nltk.stem.snowball import SnowballStemmer

import umbauen as U  # hängt die Ordner aus 4.10 und 4.9 an sys.path
from einheiten import kuerze, lies_gesetze
from messen import indexiere, je_frage, schrittweise, unterschied

# vergleich.py aus 4.10 und bm25.py aus 4.3 unter eigenem Namen, denn unser vergleich.py
# heißt gleich
V10 = U.lade(U.HIER.parent / "4.10-mehr-kontext" / "vergleich.py", "vergleich_4_10")
B = U.lade(U.HIER.parent / "4.3-hybrid-suche" / "bm25.py", "bm25_4_3")

SAMMLUNG = "umbau_messung"
STEMMER = SnowballStemmer("german")
ZEILE_BEISPIEL = 36  # Zeile im Testset: Wie viele Wochen vor der Geburt …?


# ---------- Ranglisten verknüpfen ----------
def rang(werte) -> list[int]:
    """Nummern, der höchste Wert zuerst; bei Gleichstand die kleinere Nummer."""
    return sorted(range(len(werte)), key=lambda i: (-werte[i], i))


def normiert(v):
    return v / np.linalg.norm(v)


def nebeneinander(a: list[int], b: list[int]) -> list[int]:
    """Abwechselnd ein Treffer aus a, einer aus b, a zuerst; Doppelte nur einmal."""
    aus, gesehen = [], set()
    for i in range(max(len(a), len(b))):
        for liste in (a, b):
            if i < len(liste) and liste[i] not in gesehen:
                gesehen.add(liste[i])
                aus.append(liste[i])
    return aus


def beste(werte: list) -> np.ndarray:
    """Multi-Query: je Einheit die beste Ähnlichkeit über alle Fassungen."""
    return np.max(np.stack(werte), axis=0)


def rrf(*ranglisten, k=60) -> list[int]:
    """Reciprocal Rank Fusion wie in 4.3: je Liste 1 / (k + Platz)."""
    summe = np.zeros(len(ranglisten[0]))
    for liste in ranglisten:
        for platz, i in enumerate(liste, 1):
            summe[i] += 1 / (k + platz)
    return rang(summe)


def skaliere(werte):
    """Wie in 4.3: auf 0 bis 1 bringen."""
    spanne = werte.max() - werte.min()
    return (werte - werte.min()) / spanne if spanne else np.zeros_like(werte)


def gewichtet(dicht, woerter, gewicht=0.8) -> list[int]:
    """Hybrid wie in 4.3: 80 Prozent Bedeutung, 20 Prozent Stichwort."""
    return rang(gewicht * skaliere(dicht) + (1 - gewicht) * skaliere(woerter))


def stamm(text: str) -> str:
    """Die Wörter aus 4.3 (klein, ohne Stoppwörter) auf ihren Wortstamm gebracht."""
    return " ".join(STEMMER.stem(w) for w in B.woerter(text))


def neues_belegwort(beleg: str, frage: str, umbau: str) -> bool:
    """Bringt der Umbau ein Wort des Belegsatzes, das die Frage nicht hat?"""
    return bool((set(B.woerter(beleg)) - set(B.woerter(frage))) & set(B.woerter(umbau)))


# ---------- Suchen ----------
class Suche:
    """Struktur 512 aus 4.10, dicht in Qdrant und mit BM25. Scores je Text gemerkt.
    Das Modell lädt erst, wenn dicht gesucht wird; einbetten und client lassen sich für
    Tests ersetzen."""

    def __init__(self, umbauten=None, sammlung=SAMMLUNG, einbetten=None, client=None):
        self.texte = lies_gesetze()
        self.fragen = V10.mit_umfeld(self.texte, V10.lies_testset(self.texte))
        self.variante, self.zusammenlegen = V10.baue("Struktur 512", self.texte, {})
        einheiten = [e.text for e in self.variante.einheiten]
        self.bm25 = B.BM25(einheiten)
        self.bm25_stamm = B.BM25([stamm(t) for t in einheiten])
        self.umbauten = umbauten or U.lies_umbauten(U.datei(), self.fragen)
        self.suchtexte = [{"frage": f["frage"],
                           **{art: self.umbauten[nr][art]["text"] for art in U.PROMPTS},
                           "fassungen": U.fassungen(self.umbauten[nr]["mehrere"]["text"])}
                          for nr, f in enumerate(self.fragen, 1)]
        self.sammlung, self._einbetten, self._client = sammlung, einbetten, client
        self._messung, self._werte, self.fertig = None, {}, {}

    @property
    def messung(self):
        """bge-m3 und Qdrant aus 4.10, beim ersten dichten Gebrauch; die Einheiten kommen
        in die eigene Sammlung."""
        if self._messung is None:
            m = V10.Messung(kontexte={}, sammlung=self.sammlung, einbetten=self._einbetten,
                            client=self._client)
            einheiten = self.variante.einheiten
            indexiere(m.client, [(e.quelle, e.text) for e in einheiten],
                      m.einbetten([e.text for e in einheiten]), self.sammlung)
            self._messung = m
        return self._messung

    def _qdrant(self, vektor) -> np.ndarray:
        """Kosinus zu allen Einheiten, exakt; Index = Nummer der Einheit."""
        from qdrant_client import models

        n = len(self.variante.einheiten)
        punkte = self.messung.client.query_points(
            self.sammlung, query=np.asarray(vektor).tolist(), limit=n,
            search_params=models.SearchParams(exact=True)).points
        werte = np.full(n, -1.0)
        for p in punkte:
            werte[p.id] = p.score
        return werte

    def _gemerkt(self, schluessel, rechne):
        if schluessel not in self._werte:
            self._werte[schluessel] = rechne()
        return self._werte[schluessel]

    def dicht(self, text: str) -> np.ndarray:
        return self._gemerkt(("dicht", text),
                             lambda: self._qdrant(self.messung.einbetten([text])[0]))

    def dicht_mittel(self, a: str, b: str) -> np.ndarray:
        """Ein Suchtext aus zwei: das Mittel der Vektoren, wieder auf Länge 1."""
        def rechne():
            va, vb = self.messung.einbetten([a, b])
            return self._qdrant(normiert(va + vb))
        return self._gemerkt(("mittel", a, b), rechne)

    def woerter(self, text: str) -> np.ndarray:
        return self._gemerkt(("bm25", text), lambda: np.asarray(self.bm25.scores(text)))

    def wortstamm(self, text: str) -> np.ndarray:
        return self._gemerkt(("stamm", text),
                             lambda: np.asarray(self.bm25_stamm.scores(stamm(text))))

    def kosinus(self, a: str, b: str) -> float:
        va, vb = self.messung.einbetten([a, b])
        return float(va @ vb)

    def suchzeit(self) -> float:
        """Sekunden für eine Suche mehr: Frage einbetten und in Qdrant suchen, ohne
        Zwischenspeicher, im Mittel über alle Fragen."""
        m = self.messung
        einbetten = self._einbetten or (
            lambda t: m.modell.encode(t, normalize_embeddings=True))
        start = time.time()
        for f in self.fragen:
            self._qdrant(einbetten([f["frage"]])[0])
        return (time.time() - start) / len(self.fragen)

    def miss(self, name: str):
        """Ergebnis eines Wegs aus WEGE über alle Fragen, mit Lieferregel aus 4.10."""
        if name not in self.fertig:
            _, _, weg = WEGE[name]
            listen = [weg(self, x) for x in self.suchtexte]
            e = V10.bewerte(self.variante, listen, self.fragen, self.zusammenlegen)
            self.fertig[name] = dataclasses.replace(e, name=name)
        return self.fertig[name]


# ---------- Wege ----------
def dicht(s, text):
    return rang(s.dicht(text))


def bm25(s, text):
    return rang(s.woerter(text))


# Name: (Art des Umbaus für die Kosten, Suchen je Frage, Rangliste aus Suche s und den
# Suchtexten x einer Frage).
# Bei BM25 steht die Frage immer mit im Suchtext; Step-back steht immer nebeneinander.
WEGE = {
    "ohne Umbau": (None, 1, lambda s, x: dicht(s, x["frage"])),
    "Umschreiben": ("umschreiben", 1, lambda s, x: dicht(s, x["umschreiben"])),
    "Umschreiben + Frage": ("umschreiben", 1, lambda s, x: rang(
        s.dicht_mittel(x["frage"], x["umschreiben"]))),
    "Gesetzesworte": ("gesetzesworte", 1, lambda s, x: dicht(s, x["gesetzesworte"])),
    "Gesetzesworte + Frage": ("gesetzesworte", 1, lambda s, x: rang(
        s.dicht_mittel(x["frage"], x["gesetzesworte"]))),
    "Multi-Query": ("mehrere", 4, lambda s, x: rang(
        beste([s.dicht(t) for t in [x["frage"], *x["fassungen"]]]))),
    "RAG-Fusion": ("mehrere", 4, lambda s, x: rrf(
        *[dicht(s, t) for t in [x["frage"], *x["fassungen"]]])),
    "HyDE kurz + Frage": ("hyde_kurz", 1,
                          lambda s, x: rang(s.dicht_mittel(x["frage"], x["hyde_kurz"]))),
    "HyDE allein": ("hyde", 1, lambda s, x: dicht(s, x["hyde"])),
    "HyDE + Frage": ("hyde", 1, lambda s, x: rang(s.dicht_mittel(x["frage"], x["hyde"]))),
    "HyDE + Frage, RRF": ("hyde", 2,
                          lambda s, x: rrf(dicht(s, x["frage"]), dicht(s, x["hyde"]))),
    "Step-back allein": ("stepback", 1, lambda s, x: dicht(s, x["stepback"])),
    "Step-back nebeneinander": ("stepback", 2, lambda s, x: nebeneinander(
        dicht(s, x["frage"]), dicht(s, x["stepback"]))),
    "Step-back gemittelt": ("stepback", 1,
                            lambda s, x: rang(s.dicht_mittel(x["frage"], x["stepback"]))),
    "Step-back, RRF": ("stepback", 2,
                       lambda s, x: rrf(dicht(s, x["frage"]), dicht(s, x["stepback"]))),
    "BM25": (None, 1, lambda s, x: bm25(s, x["frage"])),
    "BM25 Wortstamm": (None, 1, lambda s, x: rang(s.wortstamm(x["frage"]))),
    "BM25 Umschreiben": ("umschreiben", 1,
                         lambda s, x: bm25(s, x["frage"] + " " + x["umschreiben"])),
    "BM25 Gesetzesworte": ("gesetzesworte", 1,
                           lambda s, x: bm25(s, x["frage"] + " " + x["gesetzesworte"])),
    "BM25 RAG-Fusion": ("mehrere", 4, lambda s, x: rrf(
        *[bm25(s, t) for t in [x["frage"], *x["fassungen"]]])),
    "BM25 Step-back": ("stepback", 2, lambda s, x: nebeneinander(
        bm25(s, x["frage"]), bm25(s, x["stepback"]))),
    "BM25 HyDE": ("hyde", 1, lambda s, x: bm25(s, x["frage"] + " " + x["hyde"])),
    "BM25 Wortstamm HyDE": ("hyde", 1,
                            lambda s, x: rang(s.wortstamm(x["frage"] + " " + x["hyde"]))),
    "Hybrid gewichtet": (None, 2, lambda s, x: gewichtet(
        s.dicht(x["frage"]), s.woerter(x["frage"]))),
    "Hybrid RRF": (None, 2, lambda s, x: rrf(dicht(s, x["frage"]), bm25(s, x["frage"]))),
}

TABELLEN = {
    "umschreiben": ["ohne Umbau", "Umschreiben", "Umschreiben + Frage", "Gesetzesworte",
                    "Gesetzesworte + Frage"],
    "mehrere": ["ohne Umbau", "Multi-Query", "RAG-Fusion"],
    "hyde": ["ohne Umbau", "HyDE kurz + Frage", "HyDE allein", "HyDE + Frage",
             "HyDE + Frage, RRF"],
    "stepback": ["ohne Umbau", "Step-back allein", "Step-back nebeneinander",
                 "Step-back gemittelt", "Step-back, RRF"],
    "stichwort": ["BM25", "BM25 Wortstamm", "BM25 Umschreiben", "BM25 Gesetzesworte",
                  "BM25 RAG-Fusion", "BM25 Step-back", "BM25 HyDE"],
    "hybrid": ["ohne Umbau", "BM25", "Hybrid gewichtet", "Hybrid RRF"],
}
# Die sieben Kernvergleiche, festgelegt nach den Proben und bevor dieser Code lief.
KERN = [
    ("K1", "ohne Umbau", "Gesetzesworte", "MRR"),
    ("K2", "ohne Umbau", "RAG-Fusion", "MRR"),
    ("K3", "ohne Umbau", "HyDE + Frage", "MRR"),
    ("K4", "ohne Umbau", "HyDE + Frage", "B2100"),
    ("K5", "ohne Umbau", "Step-back nebeneinander", "MRR"),
    ("K6", "BM25", "BM25 HyDE", "MRR"),
    ("K7", "BM25", "BM25 HyDE", "B2100"),
]
# Urteile je Tabelle: (Etikett, alt, neu, Maß). Ohne K-Nummer: gezeigt, keine Kernaussage.
URTEILE = {
    "umschreiben": [("", "ohne Umbau", "Umschreiben", "MRR"),
                    ("", "ohne Umbau", "Umschreiben + Frage", "MRR"),
                    ("K1", "ohne Umbau", "Gesetzesworte", "MRR"),
                    ("", "ohne Umbau", "Gesetzesworte", "B2100"),
                    ("", "ohne Umbau", "Gesetzesworte + Frage", "MRR")],
    "mehrere": [("", "ohne Umbau", "Multi-Query", "MRR"),
                ("K2", "ohne Umbau", "RAG-Fusion", "MRR"),
                ("", "ohne Umbau", "RAG-Fusion", "B2100")],
    "hyde": [("", "ohne Umbau", "HyDE kurz + Frage", "MRR"),
             ("", "ohne Umbau", "HyDE allein", "MRR"),
             ("K3", "ohne Umbau", "HyDE + Frage", "MRR"),
             ("K4", "ohne Umbau", "HyDE + Frage", "B2100"),
             ("", "ohne Umbau", "HyDE + Frage, RRF", "MRR")],
    "stepback": [("", "ohne Umbau", "Step-back allein", "MRR"),
                 ("K5", "ohne Umbau", "Step-back nebeneinander", "MRR"),
                 ("", "ohne Umbau", "Step-back nebeneinander", "B2100"),
                 ("", "ohne Umbau", "Step-back gemittelt", "MRR"),
                 ("", "ohne Umbau", "Step-back, RRF", "MRR")],
    "stichwort": [("", "BM25", "BM25 Wortstamm", "MRR"),
                  ("", "BM25", "BM25 Umschreiben", "MRR"),
                  ("", "BM25", "BM25 Gesetzesworte", "MRR"),
                  ("", "BM25", "BM25 RAG-Fusion", "B2100"),
                  ("", "BM25", "BM25 Step-back", "MRR"),
                  ("K6", "BM25", "BM25 HyDE", "MRR"),
                  ("K7", "BM25", "BM25 HyDE", "B2100"),
                  ("", "BM25 HyDE", "BM25 Wortstamm HyDE", "MRR")],
    "hybrid": [("", "ohne Umbau", "Hybrid gewichtet", "MRR"),
               ("", "ohne Umbau", "Hybrid RRF", "MRR"),
               ("", "BM25", "Hybrid gewichtet", "MRR")],
}


# ---------- Ausgaben ----------
KOPF = f"{'Weg':<26}{'Suchen':>7}{'MRR':>6}{'B2100':>7}{'s je Frage':>11}"
KOSTENKOPF = f"{'Umbau':<15}{'Prompt':>8}{'Antwort':>9}{'s Mittel':>10}{'s Median':>10}" \
             f"{'Grenze':>8}"
NAEHEKOPF = f"{'Umbau':<15}{'Kosinus':>9}{'erste 5 gleich':>16}{'neues Belegwort':>17}"


def sekunden(s, art) -> list[float]:
    """Sekunden je Aufruf aus der Datei, für alle Fragen."""
    return [s.umbauten[nr][art]["sekunden"] for nr in range(1, len(s.fragen) + 1)]


def zeile(s, name: str) -> str:
    """Suchen: wie oft je Frage gesucht wird; s je Frage: der Umbau (Mittel aus der
    Datei)."""
    e, (art, suchen, _) = s.miss(name), WEGE[name]
    zeit = f"{np.mean(sekunden(s, art)):.1f}" if art else "–"
    return f"{name:<26}{suchen:>7}{je_frage(e, 'MRR').mean():>6.2f}" \
           f"{np.mean(e.budget[2100]):>7.2f}{zeit:>11}"


def kernzeilen(s) -> list[str]:
    """Die sieben Kernvergleiche. einzeln: Bereich ohne Null; streng: Schritt für Schritt
    über alle sieben (4.9)."""
    vergleiche = [V10.vergleiche(s.miss(alt), s.miss(neu), mass)
                  for _, alt, neu, mass in KERN]
    streng = schrittweise([v.p for v in vergleiche])
    zeilen = [V10.KERNKOPF]
    for (k, alt, neu, mass), v, st in zip(KERN, vergleiche, streng):
        p = "<0.001" if v.p < 0.001 else f"{v.p:.3f}"
        ja = ["ja" if x else "nein" for x in (v.wort.startswith("hält"), st)]
        zeilen.append(f"{k + ' ' + neu + ' gegen ' + alt:<48}{mass:>6}"
                      f"{unterschied(v.unterschied):>7}{p:>8}{ja[0]:>8}{ja[1]:>7}")
    return zeilen


def befehl_kosten(s) -> list[str]:
    """Je Art: Tokens im Prompt und in der Antwort, Sekunden, wie oft die Grenze von
    MAX_TOKENS erreicht wurde; dazu, was eine Suche mehr kostet."""
    zeilen = [KOSTENKOPF]
    for art in U.PROMPTS:
        alle = [s.umbauten[nr][art] for nr in range(1, len(s.fragen) + 1)]
        zeit = sekunden(s, art)
        zeilen.append(f"{art:<15}{np.mean([d['prompt_tokens'] for d in alle]):>8.0f}"
                      f"{np.mean([d['completion_tokens'] for d in alle]):>9.0f}"
                      f"{np.mean(zeit):>10.1f}{statistics.median(zeit):>10.1f}"
                      f"{sum(d['abgeschnitten'] for d in alle):>8}")
    zeilen.append(f"Eine Suche mehr (Frage einbetten, Qdrant): im Mittel "
                  f"{s.suchzeit():.2f} s")
    return zeilen


def befehl_naehe(s) -> list[str]:
    """Wie nah ist der Umbau an der Frage? Kosinus (bge-m3), wie viele der ersten fünf
    Treffer gleich sind, und bei wie vielen Fragen er ein neues Wort des Belegsatzes
    bringt."""
    zeilen = [NAEHEKOPF]
    for art in U.PROMPTS:
        kosinus, gleich, neu = [], [], 0
        for x, f in zip(s.suchtexte, s.fragen):
            umbauten = x["fassungen"] if art == "mehrere" else [x[art]]
            erste = set(dicht(s, x["frage"])[:5])
            kosinus += [s.kosinus(x["frage"], t) for t in umbauten]
            gleich += [len(erste & set(dicht(s, t)[:5])) for t in umbauten]
            neu += any(neues_belegwort(f["beleg"], x["frage"], t) for t in umbauten)
        zeilen.append(f"{art:<15}{np.mean(kosinus):>9.2f}{np.mean(gleich):>16.1f}"
                      f"{f'{neu} von {len(s.fragen)}':>17}")
    return zeilen


def befehl_beispiel(s, nr: int = ZEILE_BEISPIEL) -> list[str]:
    """Plätze des ersten Treffers für eine Frage, dicht und mit BM25."""
    f = s.fragen[nr - 1]

    def platz(name):
        p = s.miss(name).plaetze[nr - 1]
        return "–" if p is None else str(p)

    def budget(name):
        return "ja" if s.miss(name).budget[2100][nr - 1] else "nein"

    # kurzer Name in der Ausgabe: Name in WEGE
    dichte = {"ohne": "ohne Umbau", "Gesetzesworte": "Gesetzesworte",
              "HyDE + Frage": "HyDE + Frage", "Step-back": "Step-back nebeneinander"}
    stich = {"ohne": "BM25", "Wortstamm": "BM25 Wortstamm", "HyDE": "BM25 HyDE",
             "Wortstamm HyDE": "BM25 Wortstamm HyDE"}
    return [kuerze(f"Zeile {nr}: {f['frage']}"),
            kuerze(f"Beleg: {f['beleg']}"),
            "Platz des ersten Treffers (– = nicht gefunden):",
            "  dicht: " + " · ".join(f"{k} {platz(n)}" for k, n in dichte.items()),
            "  BM25:  " + " · ".join(f"{k} {platz(n)}" for k, n in stich.items()),
            "Beleg im Budget von 2.100 Tokens, BM25:",
            "  " + " · ".join(f"{k} {budget(n)}" for k, n in stich.items())]


def ausgabe(s, argumente: list[str]) -> list[str]:
    """Die Zeilen zu einem Befehl."""
    befehl = argumente[0]
    if befehl in TABELLEN:
        return [KOPF] + [zeile(s, name) for name in TABELLEN[befehl]]
    if argumente == ["urteile"]:
        return kernzeilen(s)
    if befehl == "urteile":
        return [V10.urteilszeile(k, s.miss(alt), s.miss(neu), mass)
                for k, alt, neu, mass in URTEILE[argumente[1]]]
    if befehl == "kosten":
        return befehl_kosten(s)
    if befehl == "naehe":
        return befehl_naehe(s)
    return befehl_beispiel(s, *map(int, argumente[1:]))


def gueltig(a: list[str]) -> bool:
    return (a in ([t] for t in TABELLEN) or a in (["urteile"], ["kosten"], ["naehe"],
                                                    ["beispiel"])
            or (len(a) == 2 and a[0] == "urteile" and a[1] in URTEILE)
            or (len(a) == 2 and a[0] == "beispiel" and a[1].isdigit()
                and 1 <= int(a[1]) <= 64))


def main():
    argumente = sys.argv[1:]
    if gueltig(argumente):
        print("\n".join(ausgabe(Suche(), argumente)))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
