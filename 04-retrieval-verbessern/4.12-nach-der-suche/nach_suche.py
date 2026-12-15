"""Lektion 4.12: Was nach der Suche passiert, bevor das Modell liest.

Zwei Versuche mit denselben 64 Fragen aus dem Testset von 4.9:
- Experiment: dasselbe Beleg-Stück (das Stück mit dem Belegsatz) vorn, in der Mitte oder
  hinten; dazu ohne Quellen, das Beleg-Stück allein und unähnliche Stücke gleicher Länge.
  Große Stücke aus Struktur 512, kleine aus Struktur mit höchstens 128 Tokens.
- Echte Suche: die Rangliste über Struktur 512, wie sie kommt; Reihenfolge, Budget,
  Satzfilter, Auswahl durch das Modell und die Lieferung von 4.10.
Jeder Teil ist ein eigenes Stück (in 4.10 wurden Nachbarn zusammengelegt).

Mitgeliefert: antworten.jsonl mit allen Antworten von qwen3:8b, automatisch erzeugt und
nicht von Hand geprüft. Die Antworten sind keine Rechtsauskunft.

Aufruf:
  uv run python nach_suche.py zeigen [zeile]   # eine Frage, Beleg-Stück vorn und Mitte
  uv run python nach_suche.py auswahl [zeile]  # eine Frage: welche Sätze das Modell wählt
  uv run python nach_suche.py verdichten       # Beleg im Kontext je Budget und Schwelle
  uv run python nach_suche.py erzeugen         # alle Antworten, eigene Datei je Modell
Eigene Antworten brauchen erst Urteile (richter.py urteilen), dann misst vergleich.py; vor
beide Befehle ANTWORTEN=antworten_<modell>.jsonl schreiben. Nur kosten geht ohne Urteile.
"""
import ast
import importlib.util
import json
import os
import re
import sys
import textwrap
import time
from datetime import date
from pathlib import Path

HIER = Path(__file__).resolve().parent
# Wie in 4.11: Python sucht Module in den Ordnern von sys.path. Wir hängen den Ordner aus
# 4.10 hinten an; einheiten.py hängt dann den aus 4.9 an.
sys.path.append(str(HIER.parent / "4.10-mehr-kontext"))
import einheiten as E  # noqa: E402
import kontextsaetze as K  # noqa: E402  (sprachmodell() aus 4.10)
from messen import indexiere, lies_testset, ranglisten  # noqa: E402  (aus 4.9)
from zerlegen import einheitlich, saetze  # noqa: E402  (aus 4.9)

BUDGET = 2100  # bge-Tokens, wie in 4.10
MAX_ANTWORT = 300  # Tokens je Antwort
MAX_AUSWAHL = 200  # Tokens für die Liste der Nummern
SAMMLUNG = "nach_suche"
MITGELIEFERT = HIER / "antworten.jsonl"
NEU = ("Neu erzeugen: uv run python nach_suche.py erzeugen\n"
       "Danach urteilen (richter.py urteilen), dann messen (vergleich.py).")
ZEILE_BEISPIEL = 36  # Zeile im Testset: Wie viele Wochen vor der Geburt …?

# Die Regeln aus 2.4, hier für die Arbeitsgesetze.
REGELN = """Du beantwortest Fragen zu deutschen Arbeitsgesetzen.
Nutze nur die Quellen. Nenne hinter jeder Aussage die Quellennummer, zum Beispiel [1].
Steht die Antwort nicht in den Quellen, sage: Das steht nicht in den Quellen.
Antworte in höchstens zwei kurzen Sätzen."""
REGELN_OHNE = """Du beantwortest Fragen zu deutschen Arbeitsgesetzen.
Antworte aus deinem Wissen in höchstens zwei kurzen Sätzen."""
AUSWAHL = (
    "Du bekommst eine Frage und nummerierte Sätze aus deutschen Arbeitsgesetzen.\n"
    "Welche Sätze braucht man, um die Frage zu beantworten? Nimm alle nötigen Sätze, auch "
    "Bedingungen und Ausnahmen.\n"
    "Antworte nur mit einer Liste der Nummern, zum Beispiel [3, 7]. Braucht man keinen, "
    "antworte [].")

EXPERIMENT = [
    "ohne Quellen", "Beleg allein", "groß vorn", "groß Mitte", "groß hinten",
    "Beleg allein klein", "klein vorn", "klein Mitte", "klein hinten", "klein unähnlich"]
SUCHE = [
    "bestes zuerst", "bestes zuletzt", "Ränder", "Budget 1.100", "Budget 600",
    "Sätze ≥ 0,50", "Sätze ≥ 0,55", "Auswahl", "zusammengelegt"]
BEDINGUNGEN = EXPERIMENT + SUCHE


def lade(pfad: Path, name: str):
    """Lädt eine Datei als Modul unter eigenem Namen. So kommt vergleich.py aus 4.10 nicht
    mit unserem vergleich.py durcheinander."""
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, pfad)
        modul = importlib.util.module_from_spec(spec)
        sys.modules[name] = modul
        spec.loader.exec_module(modul)
    return sys.modules[name]


def testset() -> list[dict]:
    """Die 64 Fragen aus 4.9 mit Belegsatz, ohne bge-m3 und ohne Qdrant."""
    return lies_testset(E.lies_gesetze())


# ---------- Quellen ----------
def quellen(stuecke: list[str]) -> str:
    """Die Stücke mit Nummern, so wie das Modell sie liest: „[1] …“, Leerzeile, „[2] …“."""
    return "\n\n".join(f"[{k}] {t}" for k, t in enumerate(stuecke, 1))


def gold_nr(stuecke: list[str], beleg: str) -> int | None:
    """Die Nummer (ab 1) des ersten Stücks, in dem der Belegsatz ganz steht; sonst None."""
    beleg = einheitlich(beleg)
    return next((k for k, t in enumerate(stuecke, 1) if beleg in einheitlich(t)), None)


def zitiert(antwort: str, nr: int | None) -> bool:
    """Nennt die Antwort die Nummer nr in eckigen Klammern, auch in „[2, 3]“?"""
    genannt = {int(n) for gruppe in re.findall(r"\[([\d,\s]+)\]", antwort)
               for n in re.findall(r"\d+", gruppe)}
    return nr is not None and nr in genannt


# ---------- Experiment ----------
def getrennt(v, liste) -> list[tuple[str, int]]:
    """Die Rangliste als Texte mit ihren Tokens, jeder Teil für sich."""
    return [(E.text_aus(v, q, pos), kosten)
            for q, pos, kosten in E.schritte(v, liste, zusammenlegen=False)]


def _mit_ablenkern(texte, reihenfolge, beleg, budget):
    """Gold = der erste Text mit dem Belegsatz; Ablenker = die anderen Texte in der
    gegebenen Reihenfolge, bis der nächste das Budget sprengen würde."""
    beleg = einheitlich(beleg)
    gold = next(((t, k) for t, k in texte if beleg in einheitlich(t)), None)
    if gold is None:
        return None
    summe, ablenker = gold[1], []
    for t, k in reihenfolge:
        if beleg in einheitlich(t):
            continue
        if summe + k > budget:
            break
        ablenker.append(t)
        summe += k
    return gold[0], ablenker


def experiment(v, liste, beleg: str, budget=BUDGET) -> tuple[str, list[str]] | None:
    """Das Beleg-Stück und als Ablenker die nächsten Stücke der Rangliste bis zum Budget.
    None, wenn kein Stück den Belegsatz ganz enthält."""
    texte = getrennt(v, liste)
    return _mit_ablenkern(texte, texte, beleg, budget)


def unaehnlich(v, liste, beleg: str, budget=BUDGET) -> tuple[str, list[str]] | None:
    """Wie experiment, aber die Ablenker vom Ende der Rangliste: gleich lang, aber sie
    ähneln der Frage nicht."""
    texte = getrennt(v, liste)
    return _mit_ablenkern(texte, texte[::-1], beleg, budget)


def anordnen(gold: str, ablenker: list[str], wo: str) -> list[str]:
    """Das Beleg-Stück vorn, in der Mitte (nach der Hälfte der Ablenker) oder hinten."""
    if wo == "vorn":
        return [gold] + ablenker
    if wo == "hinten":
        return ablenker + [gold]
    k = len(ablenker) // 2  # bei sechs Ablenkern Platz 4 von 7
    return ablenker[:k] + [gold] + ablenker[k:]


# ---------- Echte Suche ----------
def teile_im_budget(v, liste, budget: int) -> list[tuple]:
    """Die Teile der Rangliste nach, jeder mit seiner Kopfzeile gezählt, bis der nächste
    nicht mehr passt; der erste kommt immer. Je Teil (Datei, Position, Teil)."""
    teile, summe = [], 0
    for q, positionen, _ in E.schritte(v, liste, zusammenlegen=True):
        for p in positionen:
            t = v.teile[q][p]
            kosten = E.tokens_text(stueck(t))
            if teile and summe + kosten > budget:
                return teile
            teile.append((q, p, t))
            summe += kosten
    return teile


def stueck(teil) -> str:
    """Ein Teil, wie das Modell ihn liest: Kopfzeile, dann der Text."""
    return E.kopf_davor(teil.kopf, teil.text)


def raender(xs: list) -> list:
    """Die besten an den Rand, die schwächsten in die Mitte, wie LongContextReorder: Liste
    umdrehen, dann abwechselnd vorn einfügen und hinten anhängen."""
    ergebnis = []
    for i, x in enumerate(reversed(xs)):
        if i % 2 == 1:
            ergebnis.append(x)
        else:
            ergebnis.insert(0, x)
    return ergebnis


def satzfilter(teile, fragevektor, vektor_von: dict, schwelle: float) -> list[str]:
    """Jeder Teil behält nur die Sätze, deren Kosinus zur Frage mindestens schwelle ist;
    Kopfzeile und Reihenfolge bleiben, ein Teil ohne Satz fällt weg. Kein Nachfüllen."""
    stuecke = []
    for _, _, t in teile:
        behalten = [s for s in saetze(t.text)
                    if float(vektor_von[s] @ fragevektor) >= schwelle]
        if behalten:
            stuecke.append(E.kopf_davor(t.kopf, " ".join(behalten)))
    return stuecke


# ---------- Auswahl durch das Modell ----------
def nummeriert(stuecke: list[str]) -> tuple[str, list[tuple[str, list[str]]]]:
    """Text für das Modell: je Stück die Kopfzeile, darunter „(1) Satz“, über alle Stücke
    durchgezählt. Dazu je Stück (Kopfzeile, Sätze)."""
    zeilen, gliederung, n = [], [], 0
    for st in stuecke:
        kopf, _, rumpf = st.partition("\n")
        ss = saetze(rumpf)
        zeilen.append(kopf)
        for s in ss:
            n += 1
            zeilen.append(f"({n}) {s}")
        gliederung.append((kopf, ss))
    return "\n".join(zeilen), gliederung


def lies_nummern(roh: str) -> list[int]:
    """Die erste Liste aus Zahlen in der Antwort, zum Beispiel „[3, 7]“. Nie eval: Wir
    suchen eine Liste nur aus Ziffern, Kommas und Leerzeichen, und literal_eval liest nur
    Werte, es führt nichts aus. Doppelte einmal; ohne Liste eine leere."""
    roh = re.sub(r"<think>.*?</think>", "", roh, flags=re.S)
    m = re.search(r"\[[\d,\s]*\]", roh)
    try:
        werte = ast.literal_eval(m.group(0)) if m else []
    except (ValueError, SyntaxError):
        return []
    return list(dict.fromkeys(werte))


def ausgewaehlt(gliederung, nummern) -> list[str]:
    """Nur die gewählten Sätze, je Stück unter seiner Kopfzeile; Stücke ohne gewählten Satz
    fallen weg, Nummern, die es nicht gibt, ebenso."""
    gewaehlt, stuecke, n = set(nummern), [], 0
    for kopf, ss in gliederung:
        drin = []
        for s in ss:
            n += 1
            if n in gewaehlt:
                drin.append(s)
        if drin:
            stuecke.append(E.kopf_davor(kopf, " ".join(drin)))
    return stuecke


# ---------- Sprachmodell ----------
def _ohne_denken(text: str | None) -> str:
    """Falls das Modell nachdenkt: das Nachdenken weg, auch wenn es nicht fertig wurde."""
    return re.sub(r"<think>.*?(</think>|$)", "", text or "", flags=re.S).strip()


def antworte(client, modell: str, extra: dict, frage: str,
             stuecke: list[str] | None) -> dict:
    """Eine Antwort. Mit Stücken nach den Regeln (nur die Quellen, Nummern nennen), ohne
    Stücke (None) aus dem Wissen des Modells."""
    if stuecke is None:
        system, nutzer = REGELN_OHNE, f"Frage: {frage}"
    else:
        system, nutzer = REGELN, f"Quellen:\n\n{quellen(stuecke)}\n\nFrage: {frage}"
    start = time.time()
    r = client.chat.completions.create(
        model=modell, temperature=0, max_tokens=MAX_ANTWORT, extra_body=extra,
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": nutzer}])
    return {"antwort": _ohne_denken(r.choices[0].message.content),
            "prompt_tokens": r.usage.prompt_tokens,
            "antwort_tokens": r.usage.completion_tokens,
            "sekunden": round(time.time() - start, 2), "ende": r.choices[0].finish_reason}


def auswahl(client, modell: str, extra: dict, frage: str,
            stuecke: list[str]) -> tuple[list[str], dict]:
    """Das Modell wählt die nötigen Sätze aus; zurück kommen nur diese, je Stück mit seiner
    Kopfzeile. Dazu, was die Auswahl gekostet hat."""
    text, gliederung = nummeriert(stuecke)
    start = time.time()
    r = client.chat.completions.create(
        model=modell, temperature=0, max_tokens=MAX_AUSWAHL, extra_body=extra,
        messages=[{"role": "system", "content": AUSWAHL},
                  {"role": "user", "content": f"Frage: {frage}\n\n{text}"}])
    roh = (r.choices[0].message.content or "").strip()
    nummern = lies_nummern(roh)
    return ausgewaehlt(gliederung, nummern), {
        "nummern": nummern, "roh": roh, "sekunden": round(time.time() - start, 2),
        "prompt_tokens": r.usage.prompt_tokens, "antwort_tokens": r.usage.completion_tokens}


# ---------- Datei ----------
def dateiname(modell: str) -> str:
    """„qwen3:8b“ → „antworten_qwen3-8b.jsonl“: eine eigene Datei je Modell."""
    return "antworten_" + re.sub(r"[^A-Za-z0-9.]+", "-", modell).strip("-") + ".jsonl"


def datei() -> Path:
    """Die mitgelieferte Datei oder die aus der Umgebungsvariablen ANTWORTEN."""
    if "ANTWORTEN" not in os.environ:
        if not MITGELIEFERT.exists():
            raise SystemExit(f"{MITGELIEFERT.name} fehlt.\n{NEU}")
        return MITGELIEFERT
    pfad = HIER / os.environ["ANTWORTEN"]  # ein absoluter Pfad bleibt, wie er ist
    if not pfad.exists():
        raise SystemExit(f"ANTWORTEN={os.environ['ANTWORTEN']}: Datei nicht gefunden "
                         f"in {HIER.name}.")
    return pfad


def eintrag(bedingung: str, zeile: int, frage: str, modell: str, stuecke: list[str] | None,
            beleg: str, antwort: dict | None, extra_felder: dict | None = None) -> dict:
    """Eine Zeile der Datei. Ohne Antwort ein Platzhalter: Für diese Frage gibt es kein
    Beleg-Stück (in den Vergleichen fehlt sie dann auf dieser Seite)."""
    kopf = {"bedingung": bedingung, "zeile": zeile, "frage": frage, "modell": modell,
            "erzeugt": date.today().isoformat()}
    if antwort is None:
        return kopf | {"fehlt": "kein Stück enthält den Belegsatz ganz"}
    stuecke = stuecke or []
    nr = gold_nr(stuecke, beleg)
    return kopf | {"quellen": stuecke, "stuecke": len(stuecke),
                   "bge_tokens": sum(E.tokens_text(t) for t in stuecke), "gold_nr": nr,
                   "beleg_im_kontext": nr is not None} | antwort | (extra_felder or {})


def _lies(pfad: Path) -> list[dict]:
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    return [json.loads(z) for z in zeilen if z.strip()]


def lies_antworten(pfad: Path, fragen: list[dict]) -> dict[tuple[str, int], dict]:
    """(Bedingung, Zeile im Testset ab 1) → Eintrag. Bricht mit Datei, Zeile und Bedingung
    ab, wenn eine Frage nicht mehr passt, etwas fehlt, doppelt ist oder zwei Modelle
    gemischt sind: lieber keine Zahlen als falsche."""
    d, modelle = {}, set()
    for e in _lies(pfad):
        ort = f"{pfad.name}, Zeile {e.get('zeile')} im Testset, {e.get('bedingung')}"
        nr = e.get("zeile")
        if e.get("bedingung") not in BEDINGUNGEN:
            raise SystemExit(f"{ort}:\nDiese Bedingung gibt es nicht.\n{NEU}")
        if not isinstance(nr, int) or not 1 <= nr <= len(fragen) \
                or e.get("frage") != fragen[nr - 1]["frage"]:
            raise SystemExit(f"{ort}:\nDie Frage passt nicht mehr zum Testset.\n{NEU}")
        if (e["bedingung"], nr) in d:
            raise SystemExit(f"{ort}:\nDiese Antwort steht doppelt in der Datei.\n{NEU}")
        d[e["bedingung"], nr] = e
        modelle.add(e.get("modell"))
    if len(modelle) > 1:
        raise SystemExit(f"{pfad.name}: Antworten von mehr als einem Modell "
                         f"({', '.join(sorted(map(str, modelle)))}).\n{NEU}")
    for b in BEDINGUNGEN:
        for nr in range(1, len(fragen) + 1):
            if (b, nr) not in d:
                raise SystemExit(f"{pfad.name}, Zeile {nr} im Testset, {b}:\n"
                                 f"Die Antwort fehlt.\n{NEU}")
    return d


def erzeugen(lauf, client, modell: str, extra: dict, ziel: Path, ausgabe=print) -> int:
    """Alle Antworten nach ziel, Zeile für Zeile. Nach einem Abbruch geht es mit den
    fehlenden weiter. Antworten eines anderen Modells werden nie gemischt."""
    fertig = set()
    if ziel.exists():
        for e in _lies(ziel):
            if e["modell"] != modell:
                raise SystemExit(f"{ziel.name} enthält Antworten von {e['modell']},\n"
                                 f"nicht von {modell}. Bitte eine eigene Datei nehmen.")
            nr = e["zeile"]
            if nr <= len(lauf.fragen) and e["frage"] == lauf.fragen[nr - 1]["frage"]:
                fertig.add((e["bedingung"], nr))
    neu = 0
    with ziel.open("a", encoding="utf-8") as aus:
        for b in BEDINGUNGEN:
            for nr, f in enumerate(lauf.fragen, 1):
                if (b, nr) in fertig:
                    continue
                stuecke = lauf.stuecke(b, nr)
                mehr = None
                if b == "ohne Quellen":
                    antwort = antworte(client, modell, extra, f["frage"], None)
                elif stuecke is None:
                    antwort = None
                else:
                    if b == "Auswahl":
                        stuecke, info = auswahl(client, modell, extra, f["frage"], stuecke)
                        mehr = {"auswahl": info}
                    antwort = antworte(client, modell, extra, f["frage"], stuecke)
                e = eintrag(b, nr, f["frage"], modell, stuecke, f["beleg"], antwort, mehr)
                aus.write(json.dumps(e, ensure_ascii=False) + "\n")
                aus.flush()  # gleich ans Betriebssystem: ein Abbruch verliert nichts
                neu += 1
            ausgabe(f"\r{BEDINGUNGEN.index(b) + 1:>2}/{len(BEDINGUNGEN)} Bedingungen, "
                    f"zuletzt {b:20}", end="", flush=True)
    return neu


# ---------- Der Lauf über Qdrant ----------
class Lauf:
    """Gesetze, Testset und die Ranglisten für Struktur 512 und 128, einmal berechnet;
    dann die Stücke je Bedingung und Frage. einbetten und client lassen sich für Tests
    ersetzen."""

    def __init__(self, sammlung=SAMMLUNG, einbetten=None, client=None):
        # Messung aus 4.10: lädt Gesetze, Testset, bge-m3 und Qdrant. Unter eigenem Namen
        # geladen, damit sie nicht mit unserem vergleich.py durcheinanderkommt.
        V10 = lade(HIER.parent / "4.10-mehr-kontext" / "vergleich.py", "vergleich_4_10")
        self.messung = V10.Messung(kontexte={}, sammlung=sammlung, einbetten=einbetten,
                                   client=client)
        self.texte, self.fragen = self.messung.texte, self.messung.fragen
        self.fragevektoren = self.messung.fragevektoren
        self.gross = E.struktur(self.texte, max_tok=512, name="Struktur 512")
        self.klein = E.struktur(self.texte, max_tok=128, name="Struktur 128")
        self.listen = {}
        # erst 512, dann 128, wie die Proben: gleiche Stapel, gleiche Vektoren
        for groesse, v in ((512, self.gross), (128, self.klein)):
            vektoren = self.messung.einbetten([e.text for e in v.einheiten])
            indexiere(self.messung.client, [(e.quelle, e.text) for e in v.einheiten],
                      vektoren, sammlung)
            self.listen[groesse] = ranglisten(self.messung.client, self.fragevektoren,
                                              sammlung)
        self._satzvektoren = None

    def saetze_vektoren(self) -> dict:
        """Satz → Vektor für alle Sätze der großen Stücke, beim ersten Gebrauch
        berechnet."""
        if self._satzvektoren is None:
            alle = sorted({s for ts in self.gross.teile.values() for t in ts
                           for s in saetze(t.text)})
            self._satzvektoren = dict(zip(alle, self.messung.einbetten(alle)))
        return self._satzvektoren

    def stuecke(self, bedingung: str, nr: int) -> list[str] | None:
        """Die Stücke für eine Bedingung und die Frage in Zeile nr (ab 1). None nur, wenn im
        Experiment kein Stück den Belegsatz ganz enthält."""
        f = self.fragen[nr - 1]
        if bedingung == "ohne Quellen":
            return []
        if bedingung in EXPERIMENT:
            klein = "klein" in bedingung
            v = self.klein if klein else self.gross
            liste = self.listen[128 if klein else 512][nr - 1]
            if bedingung == "klein unähnlich":
                a = unaehnlich(v, liste, f["beleg"])
                return None if a is None else [a[0]] + a[1]
            a = experiment(v, liste, f["beleg"])
            if a is None:
                return None
            if bedingung.startswith("Beleg allein"):
                return [a[0]]
            return anordnen(*a, bedingung.split()[-1])
        liste = self.listen[512][nr - 1]
        if bedingung == "zusammengelegt":  # wie 4.10: Nachbarn einer Datei als ein Stück
            return [text for _, text in E.liefern(self.gross, liste, BUDGET)]
        budget = {"Budget 1.100": 1100, "Budget 600": 600}.get(bedingung, BUDGET)
        teile = teile_im_budget(self.gross, liste, budget)
        if bedingung.startswith("Sätze"):
            schwelle = float(bedingung.split("≥ ")[1].replace(",", "."))
            return satzfilter(teile, self.fragevektoren[nr - 1], self.saetze_vektoren(),
                              schwelle)
        stuecke = [stueck(t) for _, _, t in teile]
        if bedingung == "bestes zuletzt":
            return stuecke[::-1]
        if bedingung == "Ränder":
            return raender(stuecke)
        return stuecke  # bestes zuerst, Budget, Auswahl (ausgewählt wird in erzeugen)


# ---------- Befehle ----------
def zahl(n) -> str:
    return f"{n:,.0f}".replace(",", ".")  # 1205 → „1.205“


def befehl_zeigen(lauf, client, modell: str, extra: dict,
                  zeile=ZEILE_BEISPIEL) -> list[str]:
    """Eine Frage live: dasselbe kleine Beleg-Stück vorn und in der Mitte. Schreibt
    nichts."""
    f = lauf.fragen[zeile - 1]
    zeilen = [textwrap.shorten(f"Zeile {zeile}: {f['frage']}", 86, placeholder=" …")]
    for b in ("klein vorn", "klein Mitte"):
        stuecke = lauf.stuecke(b, zeile)
        if stuecke is None:
            zeilen.append(f"{b}: kein kleines Stück enthält den Belegsatz ganz")
            continue
        a = antworte(client, modell, extra, f["frage"], stuecke)
        nr = gold_nr(stuecke, f["beleg"])
        sekunden = f"{a['sekunden']:.1f}".replace(".", ",")
        zeilen.append(f"{b}: Beleg-Stück [{nr}] von {len(stuecke)}, "
                      f"{zahl(a['prompt_tokens'])} Tokens, {sekunden} s, "
                      f"zitiert: {'ja' if zitiert(a['antwort'], nr) else 'nein'}")
        zeilen += textwrap.wrap(a["antwort"], 86, initial_indent="  ",
                                subsequent_indent="  ", max_lines=2, placeholder=" …")
    return zeilen


def befehl_auswahl(lauf, client, modell: str, extra: dict,
                   zeile=ZEILE_BEISPIEL) -> list[str]:
    """Eine Frage live: Welche Sätze wählt das Modell aus den Stücken von bestes zuerst?
    Derselbe Aufruf wie in erzeugen. Schreibt nichts; höchstens 8 Zeilen."""
    f = lauf.fragen[zeile - 1]
    stuecke = lauf.stuecke("bestes zuerst", zeile)
    _, gliederung = nummeriert(stuecke)
    alle = [s for _, ss in gliederung for s in ss]
    behalten, info = auswahl(client, modell, extra, f["frage"], stuecke)
    gewaehlt = [n for n in info["nummern"] if 1 <= n <= len(alle)]
    roh = " ".join(info["roh"].split())
    if len(roh) > 40:  # die Liste steht meist am Ende
        roh = "… " + roh[-38:]
    sekunden = f"{info['sekunden']:.1f}".replace(".", ",")
    gelesen = zahl(info["prompt_tokens"])
    vorher = zahl(sum(E.tokens_text(t) for t in stuecke))
    nachher = zahl(sum(E.tokens_text(t) for t in behalten))
    beleg = "ja" if gold_nr(behalten, f["beleg"]) is not None else "nein"
    zeilen = [textwrap.shorten(f"Zeile {zeile}: {f['frage']}", 86, placeholder=" …"),
              (f"bestes zuerst: {len(stuecke)} Stücke, {len(alle)} Sätze, "
               f"{vorher} bge-Tokens"),
              f"Modell: „{roh}“ ({gelesen} Tokens gelesen, {sekunden} s)",
              (f"behalten: {len(gewaehlt)} von {len(alle)} Sätzen, {nachher} bge-Tokens; "
               f"Beleg im Kontext: {beleg}")]
    zeigen = gewaehlt if len(gewaehlt) <= 4 else gewaehlt[:3]
    # „Satz 3:“ statt „(3)“, denn Gesetzessätze beginnen oft selbst mit „(1)“
    zeilen += ["  " + textwrap.shorten(f"Satz {n}: {alle[n - 1]}", 84, placeholder=" …")
               for n in zeigen]
    if len(zeigen) < len(gewaehlt):
        zeilen.append(f"  … und {len(gewaehlt) - len(zeigen)} weitere Sätze")
    return zeilen


VERDICHTEN = ["bestes zuerst", "Budget 1.100", "Budget 600", "Sätze ≥ 0,45", "Sätze ≥ 0,50",
              "Sätze ≥ 0,55", "Sätze ≥ 0,60"]


def befehl_verdichten(lauf) -> list[str]:
    """Ohne Sprachmodell: Wie oft ist der Belegsatz noch im Kontext, und wie viele Tokens
    bleiben? Weniger ganze Stücke gegen weniger Sätze je Stück."""
    zeilen = [f"{'Kontext (64 Fragen)':22}{'Beleg im Kontext':>18}{'bge-Tokens Ø':>15}"]
    for b in VERDICHTEN:
        drin, tokens = 0, 0
        for nr, f in enumerate(lauf.fragen, 1):
            stuecke = lauf.stuecke(b, nr)
            drin += gold_nr(stuecke, f["beleg"]) is not None
            tokens += sum(E.tokens_text(t) for t in stuecke)
        name = "Budget 2.100" if b == "bestes zuerst" else b
        zeilen.append(f"{name:22}{drin:>18}{zahl(tokens / len(lauf.fragen)):>15}")
    return zeilen


def nach_erzeugen(neu: int, name: str) -> list[str]:
    """Was nach erzeugen kommt: Ohne Urteile gehen nur die Kosten, alles andere braucht
    erst den Richter."""
    return [f"{neu} Zeilen neu in {name}",
            "Kosten gehen ohne Richter:",
            f"  ANTWORTEN={name} uv run python vergleich.py kosten",
            "Alles andere braucht erst Urteile (Richter siehe .env.example):",
            f"  ANTWORTEN={name} RICHTER_MODEL=<modell> \\",
            "    uv run python richter.py urteilen"]


def main():
    a = sys.argv[1:]
    eine_frage = len(a) == 1 or (len(a) == 2 and a[1].isdigit())
    if a[:1] in (["zeigen"], ["auswahl"]) and eine_frage:
        zeile = int(a[1]) if len(a) == 2 else ZEILE_BEISPIEL
        if not 1 <= zeile <= 64:
            raise SystemExit("Zeile 1 bis 64")
        client, modell, extra = K.sprachmodell()
        befehl = befehl_zeigen if a[0] == "zeigen" else befehl_auswahl
        print("\n".join(befehl(Lauf(), client, modell, extra, zeile)))
    elif a == ["verdichten"]:
        print("\n".join(befehl_verdichten(Lauf())))
    elif a == ["erzeugen"]:
        client, modell, extra = K.sprachmodell()
        ziel = HIER / dateiname(modell)
        neu = erzeugen(Lauf(), client, modell, extra, ziel)
        print("\n" + "\n".join(nach_erzeugen(neu, ziel.name)))
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
