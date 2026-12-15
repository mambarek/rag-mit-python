"""Neu in 6.5: Messungen zu den Caches, je Befehl eine. Messungen mit dem Antwort-Cache
schreiben in eine eigene Sammlung und beginnen leer; den Cache der API fassen sie nicht an.

uv run python cache_messen.py gleich      PromptCache: zweimal das Testset, Umformulierungen
uv run python cache_messen.py aehnlich    Ähnlichkeit der Fragepaare als Textbalken
uv run python cache_messen.py schwellen   Treffer und Fehltreffer je Schwelle
uv run python cache_messen.py beispiele   die Gegenfragen mit der höchsten Ähnlichkeit
uv run python cache_messen.py pruefen     Prüfschritt ab der Grauzone, Paar für Paar
uv run python cache_messen.py voll        alle Antworten im Cache, dann jede Frage suchen
uv run python cache_messen.py testset     das Testset mit einem Cache, der sich füllt
uv run python cache_messen.py rolle       alle und personal treffen nicht gegenseitig
uv run python cache_messen.py aufraeumen  alte Stände und Abgelaufenes löschen
uv run python cache_messen.py vergiss "Frage"
uv run python cache_messen.py leeren
"""
import argparse
import copy
import json
import statistics
import time
from pathlib import Path
from types import SimpleNamespace

from schranke import enthaelt
from zeit import dezimal

HIER = Path(__file__).parent
TESTSET = HIER / "testset.jsonl"
FRAGEPAARE = HIER / "fragepaare.jsonl"
REFERENZ = HIER / "referenz.json"
NICHT_DA = "Das steht nicht im Handbuch."  # wie in assistent.py, ohne die Modelle zu laden
BREITE = 86  # Zeichen je Zeile im Terminal
GRENZEN = [round(0.50 + 0.05 * i, 2) for i in range(11)]  # Fächer für die Textbalken
SCHWELLEN = (0.70, 0.75, 0.80, 0.85, 0.90, 0.95)
MESS_SAMMLUNG = "antwort_cache_messung"  # nur für Messungen, die API liest sie nie


def lade_jsonl(pfad):
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    return [json.loads(z) for z in zeilen if z.strip()]


def lade_referenz():
    if not REFERENZ.exists():
        raise SystemExit("Erst eine Referenz anlegen: uv run python schranke.py --referenz")
    return json.loads(REFERENZ.read_text(encoding="utf-8"))


def zaehle(gleich, anders, schwelle):
    """Wie viele Umformulierungen und wie viele Gegenfragen liegen ab der Schwelle?"""
    return sum(s >= schwelle for s in gleich), sum(s >= schwelle for s in anders)


def verteilung(werte, grenzen):
    """Zahl der Werte je Fach. Darunter zählt ins erste, darüber ins letzte Fach."""
    zahlen = [0] * (len(grenzen) - 1)
    for w in werte:
        fach = sum(w >= g for g in grenzen[1:-1])
        zahlen[fach] += 1
    return zahlen


def balken(zahlen, hoechstens, breite=3):
    """Ein Zeichen je Fach, höher bei mehr Werten. Leer heißt: kein Wert."""
    zeichen = "▁▂▃▄▅▆▇█"
    teile = [zeichen[max(0, round(n / hoechstens * 8) - 1)] if n else " " for n in zahlen]
    return "".join(t * breite for t in teile)


def bestanden(fall, text):
    """Wie die Schranke: alle Stichworte als ganze Wörter, ohne Quelle die Absage."""
    if fall["quellen"]:
        return all(enthaelt(text, w) for w in fall["stichworte"])
    return text == NICHT_DA


def kuerze(text, breite=BREITE):
    """Eine Zeile fürs Terminal, wenn möglich an einer Wortgrenze gekürzt."""
    if len(text) <= breite:
        return text
    teil = text[:breite - 2]
    if " " not in teil:
        return text[:breite - 1] + "…"
    return teil[:teil.rfind(" ")] + " …"


def paare_mit_antwort(paare, referenz):
    """Nur Paare, deren Frage eine Antwort hat: Absagen speichert der Cache nicht."""
    return [p for p in paare if referenz[p["frage"]]["text"] != NICHT_DA]


def fortschritt(n, gesamt):
    print(f"\r{n} von {gesamt}", end="", flush=True)
    if n == gesamt:
        print("\r" + " " * 20 + "\r", end="")  # die Zeile wieder leeren


def aehnlich_fragen(naechste):
    """Die Ähnlich-Fragen des Testsets: wie nah kommt die nächste gespeicherte Frage?"""
    ab = sum(s >= 0.75 for s in naechste)
    return (f"{len(naechste)} Ähnlich-Fragen des Testsets: höchstens "
            f"{dezimal(max(naechste), 3)}; {ab} davon ab 0,75")


def beispiel_zeilen(aehnlichkeit, gespeichert, neu):
    return [kuerze(f"{dezimal(aehnlichkeit, 3)}  {gespeichert}"), kuerze(f"{'':7}{neu}")]


def treffer_zeilen(n, frage, daten, text):
    """Teil 6: ein Treffer in drei Zeilen: neue Frage, woher, Antwort."""
    from assistent import cache_zeile

    return [kuerze(f"{n}: {frage}"), kuerze(f"    {cache_zeile(daten)[9:]}"),
            kuerze(f"    → {text}")]


def sek(sekunden):
    return f"{dezimal(sekunden, 2)} s"


def aehnlichkeiten(modell, paare):
    """Cosine je Paar: gespeicherte Frage gegen Umformulierung und gegen Gegenfrage."""
    def vektoren(art):
        return modell.encode([p[art] for p in paare], normalize_embeddings=True)

    frage = vektoren("frage")
    gleich = (frage * vektoren("gleich")).sum(axis=1)
    anders = (frage * vektoren("anders")).sum(axis=1)
    return [float(s) for s in gleich], [float(s) for s in anders]


def einbettung():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer("BAAI/bge-m3")  # wie im Assistenten


def assistent_mit_cache():
    from assistent import Assistent
    from cache import AntwortCache

    assistent = Assistent()
    assistent.cache = AntwortCache(assistent)
    return assistent


def mess_cache(assistent):
    """Ein leerer Antwort-Cache nur für eine Messung, in seiner eigenen Sammlung."""
    from cache import AntwortCache

    cache = AntwortCache(assistent, sammlung=MESS_SAMMLUNG)
    cache.leeren()
    return cache


def cache_daten(spur):
    return next(s["daten"] for s in spur.spans if s["name"] == "cache")


def gleich_messen(args):
    """Teil 3: Der PromptCache trifft nur bei genau demselben Prompt."""
    from assistent import Assistent, nummeriert
    from cache import PromptCache

    assistent = Assistent()
    assistent.prompt_cache = PromptCache()
    faelle = lade_jsonl(TESTSET)
    for durchlauf in (1, 2):
        zeiten, treffer = [], 0
        for n, fall in enumerate(faelle, 1):
            start = time.perf_counter()
            quellen = nummeriert(assistent.finde(fall["frage"]))
            parameter = assistent.parameter(fall["frage"], quellen)
            treffer += assistent.prompt_cache.hole(parameter) is not None
            assistent.entscheide(fall["frage"], quellen)
            zeiten.append(time.perf_counter() - start)
            fortschritt(n, len(faelle))
        print(f"Durchlauf {durchlauf}: Median {sek(statistics.median(zeiten))} je Frage, "
              f"{treffer} von {len(faelle)} aus dem Cache")
    paare = lade_jsonl(FRAGEPAARE)
    treffer = 0
    for n, p in enumerate(paare, 1):
        quellen = nummeriert(assistent.finde(p["gleich"]))
        parameter = assistent.parameter(p["gleich"], quellen)
        treffer += assistent.prompt_cache.hole(parameter) is not None
        fortschritt(n, len(paare))
    print(f"Umformulierungen: {treffer} von {len(paare)} aus dem Cache")


def aehnlich_messen(args):
    """Teil 4: Wie ähnlich sind Umformulierung und Gegenfrage der gespeicherten Frage?"""
    paare = lade_jsonl(FRAGEPAARE)
    gleich, anders = aehnlichkeiten(einbettung(), paare)
    zahlen = verteilung(gleich, GRENZEN), verteilung(anders, GRENZEN)
    hoechstens = max(zahlen[0] + zahlen[1])
    print(f"{len(paare)} Paare, Ähnlichkeit zur gespeicherten Frage:")
    print(f"{'':16}0,50{' ' * 9}0,75{' ' * 9}1,00")
    print(f"{'Umformulierung':16}{balken(zahlen[0], hoechstens)}")
    print(f"{'Gegenfrage':16}{balken(zahlen[1], hoechstens)}")
    print(f"Median: Umformulierung {dezimal(statistics.median(gleich), 2)}, "
          f"Gegenfrage {dezimal(statistics.median(anders), 2)}")
    naeher = sum(a > g for g, a in zip(gleich, anders))
    print(f"Die Gegenfrage liegt näher als die Umformulierung: {naeher} von {len(paare)}")


def schwellen_messen(args):
    """Teil 4: Treffer und Fehltreffer, wenn allein die Schwelle entscheidet."""
    paare = lade_jsonl(FRAGEPAARE)
    modell = einbettung()
    gleich, anders = aehnlichkeiten(modell, paare)
    print(f"{'Schwelle':>8}  {'Treffer':>9}  {'Fehltreffer':>11}")
    for schwelle in SCHWELLEN:
        g, a = zaehle(gleich, anders, schwelle)
        treffer, fehltreffer = f"{g}/{len(paare)}", f"{a}/{len(paare)}"
        print(f"{dezimal(schwelle, 2):>8}  {treffer:>9}  {fehltreffer:>11}")
    fragen = [f["frage"] for f in lade_jsonl(TESTSET) if f["art"] == "ähnlich"]
    gespeichert = modell.encode([p["frage"] for p in paare], normalize_embeddings=True)
    neu = modell.encode(fragen, normalize_embeddings=True)
    naechste = (neu @ gespeichert.T).max(axis=1)
    print(aehnlich_fragen([float(s) for s in naechste]))


def beispiele_messen(args):
    """Teil 4: die drei Gegenfragen, die ihrer gespeicherten Frage am nächsten liegen."""
    paare = lade_jsonl(FRAGEPAARE)
    _, anders = aehnlichkeiten(einbettung(), paare)
    print("Ähnlichkeit, gespeicherte Frage, darunter die Gegenfrage:")
    for s, p in sorted(zip(anders, paare), key=lambda x: -x[0])[:3]:
        print(*beispiel_zeilen(s, p["frage"], p["anders"]), sep="\n")


def pruefen_messen(args):
    """Teil 5: der Prüfschritt ab der Grauzone, jede Frage gegen ihre eigene Antwort."""
    from assistent import Assistent
    from cache import GRAUZONE

    referenz = lade_referenz()
    alle = lade_jsonl(FRAGEPAARE)
    paare = paare_mit_antwort(alle, referenz)
    assistent = Assistent()
    cache = mess_cache(assistent)
    gleich, anders = aehnlichkeiten(assistent.suche.modell, paare)
    cache.passt("Test?", "Test.", "Test?")  # aufwärmen: das Modell ist geladen
    treffer, fehl, zeiten, geprueft = 0, [], [], [0, 0]
    for n, (p, g, a) in enumerate(zip(paare, gleich, anders), 1):
        antwort = referenz[p["frage"]]["text"]
        for art, s in (("gleich", g), ("anders", a)):
            if s < GRAUZONE:
                continue
            geprueft[art == "anders"] += 1
            start = time.perf_counter()
            ja = cache.passt(p["frage"], antwort, p[art])
            zeiten.append(time.perf_counter() - start)
            treffer += ja and art == "gleich"
            if ja and art == "anders":
                fehl.append((s, p))
        fortschritt(n, len(paare))
    ohne = zaehle(gleich, anders, GRAUZONE)[1]
    print(f"{len(paare)} Paare mit gespeicherter Antwort "
          f"({len(alle) - len(paare)} Absagen speichert der Cache nicht)")
    print(f"Grauzone ab {dezimal(GRAUZONE, 2)}: {geprueft[0]} Umformulierungen und "
          f"{geprueft[1]} Gegenfragen geprüft, Median {sek(statistics.median(zeiten))}")
    print(f"Treffer:     {treffer} von {len(paare)} Umformulierungen")
    print(f"Fehltreffer: {len(fehl)} von {len(paare)} Gegenfragen, ohne Prüfung {ohne}")
    for s, p in fehl[:3]:
        print(kuerze(f"  {dezimal(s, 3)} „{p['anders']}“"))


def voll_messen(args):
    """Teil 5: alle Antworten im Cache. Jetzt zählt der nächste Nachbar im ganzen Cache."""
    from assistent import Assistent

    referenz = lade_referenz()
    paare = lade_jsonl(FRAGEPAARE)
    assistent = Assistent()
    cache = mess_cache(assistent)
    gespeichert = 0
    for p in paare_mit_antwort(paare, referenz):
        r = referenz[p["frage"]]
        gespeichert += cache.speichere(p["frage"], r["text"], [], r["gefunden"])
    treffer, fremd, fehl, zeiten = 0, 0, [], {"mit": [], "ohne": []}
    for n, p in enumerate(paare, 1):
        for art in ("gleich", "anders"):
            start = time.perf_counter()
            nach = cache.suche(p[art])
            dauer = time.perf_counter() - start
            zeiten["mit" if nach.art in ("geprueft", "abgelehnt") else "ohne"].append(dauer)
            if nach.treffer and art == "gleich":
                treffer += 1
                fremd += nach.eintrag["frage"] != p["frage"]
            if nach.treffer and art == "anders":
                fehl.append((nach.aehnlichkeit, p[art]))
        fortschritt(n, len(paare))
    print(f"Cache mit {gespeichert} Antworten aus der Referenz")
    print(f"Umformulierungen: {treffer} von {len(paare)} Treffer, "
          f"davon {fremd} auf eine andere Frage")
    print(f"Gegenfragen: {len(fehl)} von {len(paare)} Fehltreffer")
    for s, frage in fehl[:4]:
        print(kuerze(f"  {dezimal(s, 3)} „{frage}“"))
    median = {k: sek(statistics.median(v)) if v else "–" for k, v in zeiten.items()}
    print(f"Nachschlagen: Median {median['mit']} mit Prüfung, {median['ohne']} ohne")


def testset_messen(args):
    """Teil 6: das Testset mit einem Cache, der sich unterwegs füllt."""
    from assistent import Assistent
    from schranke import schlechter
    from spur import Spur

    referenz = lade_referenz()
    faelle = lade_jsonl(TESTSET)
    assistent = Assistent()
    assistent.cache = mess_cache(assistent)
    jetzt, treffer = {}, []
    for n, fall in enumerate(faelle, 1):
        spur = Spur()
        text, _, _ = assistent.antworte(fall["frage"], spur)
        daten = cache_daten(spur)
        if daten["art"] in ("gleich", "geprueft"):
            treffer.append((n, fall["frage"], daten, text))
        jetzt[fall["frage"]] = {"antwort": bestanden(fall, text), "text": text}
        fortschritt(n, len(faelle))
    vorher = sum(referenz[f]["antwort"] for f in jetzt)
    verloren = schlechter(referenz, jetzt)
    bestand = sum(e["antwort"] for e in jetzt.values())
    print(f"{len(faelle)} Fragen mit wachsendem Cache: {len(treffer)} Treffer, "
          f"{bestand} bestanden (Referenz {vorher}), {len(verloren)} schlechter")
    for treffer_daten in treffer[:2]:  # zwei Beispiele, die Ausgabe bleibt bei 8 Zeilen
        print(*treffer_zeilen(*treffer_daten), sep="\n")
    aehnlich = [f for f in faelle if f["art"] == "ähnlich"]
    nachschlaege = [(f, assistent.cache.suche(f["frage"])) for f in aehnlich]
    getroffen = [(f, n) for f, n in nachschlaege if n.treffer]
    falsch = sum(not bestanden(f, n.eintrag["antwort"]) for f, n in getroffen)
    print(f"Ähnlich-Fragen noch einmal: {len(getroffen)} von {len(aehnlich)} "
          f"aus dem Cache, davon {falsch} falsch")


def rolle_messen(args):
    """Teil 7: Jede Rolle hat ihren eigenen Stand. Ihre Einträge treffen sich nie."""
    from assistent import ROLLEN, Assistent, cache_zeile
    from hybrid import Suche
    from spur import Spur

    alle = Assistent()
    personal = copy.copy(alle)  # eigene Suche, dieselben Modelle, wie in api.py
    personal.suche = Suche(alle.suche.client, alle.suche.modell, ROLLEN["personal"])
    alle.cache, personal.cache = mess_cache(alle), mess_cache(personal)
    probezeit, urlaub = "Wie lange dauert die Probezeit?", "Wie viele Urlaubstage habe ich?"
    for rolle, assistent, frage in (("personal", personal, probezeit),
                                    ("alle", alle, probezeit),
                                    ("alle", alle, urlaub),
                                    ("personal", personal, urlaub)):
        spur = Spur()
        text, _, _ = assistent.antworte(frage, spur)
        print(kuerze(f"{rolle}: {frage}"))
        print(kuerze(f"  {cache_zeile(cache_daten(spur))[9:]} → {text}"))


def aufraeumen(args):
    """Teil 6: löscht Einträge, deren Stand keine Rolle mehr hat, und Abgelaufenes."""
    from assistent import ROLLEN, Assistent
    from cache import AntwortCache, alte_eintraege, stand_von
    from hybrid import Suche

    basis = Assistent()
    staende = set()
    for darf in ROLLEN.values():  # der Stand braucht nur die Suche der Rolle
        suche = Suche(basis.suche.client, basis.suche.modell, darf)
        staende.add(stand_von(SimpleNamespace(suche=suche)))
    weg = AntwortCache(basis).aufraeumen(staende)
    print(f"Antwort-Cache: {alte_eintraege(weg)} gelöscht")


def vergiss(args):
    """Löscht den Eintrag zu einer Frage, Rolle alle (falsche Antwort, Löschpflicht)."""
    assistent = assistent_mit_cache()
    frage = " ".join(args.frage)
    da = assistent.cache.vergiss(frage)
    print(kuerze(f"{'Vergessen' if da else 'Nicht im Cache'}: „{frage}“"))


def leeren(args):
    assistent = assistent_mit_cache()
    assistent.cache.leeren()
    print(f"Sammlung {assistent.cache.sammlung} ist leer")


BEFEHLE = {"gleich": gleich_messen, "aehnlich": aehnlich_messen,
           "schwellen": schwellen_messen, "beispiele": beispiele_messen,
           "pruefen": pruefen_messen, "voll": voll_messen, "testset": testset_messen,
           "rolle": rolle_messen, "aufraeumen": aufraeumen, "vergiss": vergiss,
           "leeren": leeren}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("befehl", choices=BEFEHLE)
    parser.add_argument("frage", nargs="*", help="nur für vergiss")
    args = parser.parse_args()
    BEFEHLE[args.befehl](args)


if __name__ == "__main__":
    main()
