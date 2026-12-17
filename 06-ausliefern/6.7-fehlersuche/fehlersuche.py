"""Neu in 6.7: Fehlersuche mit System. Prüft einen Fall der Reihe nach, von der Messung
bis zur Prüfung; der erste Fehler zählt.

Ein Fall:      uv run python fehlersuche.py "Wann ist die Kernzeit?"   (oder seine Nummer)
Eigene Frage:  uv run python fehlersuche.py "Frage" --quelle datei.md#Abschnitt \
                 --stichwort …
Alle Fehler:   uv run python fehlersuche.py --alle lauf.json   (aus schranke.py --lauf)
"""
import argparse
import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from assistent import K, NICHT_DA, ROLLEN, Assistent, schluessel
from dokument import lade
from indexieren import einbettungstext, vergleiche
from rerank import KANDIDATEN
from schranke import NICHT_IM_BILD, enthaelt, kuerze, lade_faelle, pruefe

SCHICHTEN = ("Messung", "Daten", "Stücke", "Suche", "Prompt", "Modell", "Prüfung")
KONTEXT = int(os.environ.get("KONTEXT", "4096"))  # das Kontextfenster aus 1.2
ZEICHEN_JE_TOKEN = 3.4  # beim Handbuch gemessen: 3,46 Zeichen je Token, etwas vorsichtiger
GEKUERZT = 0.75  # liest der Server weniger als drei Viertel der Schätzung, hat er gekürzt
ZEICHEN = {True: "✓", False: "✗", None: "·"}


@dataclass
class Befund:
    schicht: str
    ok: bool | None  # None: nur ein Hinweis, zählt nie als Fehler
    text: str
    art: str = ""    # die Art des Fehlers, zum Zählen


def liste(woerter):
    return ", ".join(f"„{w}“" for w in woerter)


def andere_form(stichwort, text):
    """Ein Wort im Text mit demselben Anfang (mindestens fünf Zeichen), aber anders."""
    for wort in re.findall(r"\w+", stichwort):
        if len(wort) < 5:
            continue
        for t in re.findall(r"\w+", text):
            if t.casefold() != wort.casefold() and t.casefold().startswith(
                    wort[:5].casefold()):
                return t
    return None


def messung(fall, text, belege):
    """Schritt 0: Misst der Test das Richtige? Drei Hinweise, entscheiden muss ein Mensch.
    Es zählt die Antwort, nicht die Belege. text None: noch keine Antwort."""
    hinweise = []
    for w in fall["stichworte"]:
        if fall.get("musterantwort") and not enthaelt(fall["musterantwort"], w):
            hinweise.append(Befund("Messung", None, f"„{w}“ fehlt in der eigenen "
                                   "Musterantwort", "Musterantwort"))
        if text is None or enthaelt(text, w):
            continue
        form = andere_form(w, text)
        if form:
            hinweise.append(Befund("Messung", None, f"„{form}“ statt „{w}“ in der Antwort",
                                   "Wortform"))
        if enthaelt(" ".join(belege), w):
            hinweise.append(Befund("Messung", None, f"„{w}“ steht im Beleg, nicht in der "
                                   "Antwort", "nur im Beleg"))
    return hinweise or [Befund("Messung", True, "keine Auffälligkeit")]


def steht_in(teile, wort):
    """Im Abschnitt am Stück oder in einem Stück mit seiner Überschrift, wie im Prompt."""
    return (enthaelt(" ".join(s.text for s in teile), wort)
            or any(enthaelt(einbettungstext(s), wort) for s in teile))


def daten(neu, weg, quelle_stuecke, darf, stichworte):
    """Daten: Ist der Index aktuell, darf die Rolle die Quelle lesen, steht es drin?"""
    if neu or weg:
        return [Befund("Daten", False, f"Index veraltet ({neu} neu, {weg} weg): "
                       "indexieren.py ausführen", "veraltet")]
    if not quelle_stuecke:
        return [Befund("Daten", False, "diesen Abschnitt gibt es im Handbuch nicht",
                       "nicht im Handbuch")]
    erlaubt = [s for s in quelle_stuecke if s.zugriff in darf]
    gesperrt = sorted({s.zugriff for s in quelle_stuecke if s.zugriff not in darf})
    grund = ("in Quarantäne (pruefen.py)" if "quarantaene" in gesperrt
             else f"nur für {', '.join(gesperrt)}")
    if gesperrt and not erlaubt:
        return [Befund("Daten", False, f"Quelle ausgeschlossen, {grund}. Gewollt?",
                       "ausgeschlossen")]
    nur_gesperrt = [w for w in stichworte  # nur die erlaubten Stücke sieht die Suche
                    if steht_in(quelle_stuecke, w) and not steht_in(erlaubt, w)]
    if nur_gesperrt:
        return [Befund("Daten", False, f"{liste(nur_gesperrt)} nur im gesperrten Stück, "
                       f"{grund}. Gewollt?", "ausgeschlossen")]
    fehlen = [w for w in stichworte if not steht_in(quelle_stuecke, w)]
    if fehlen:
        return [Befund("Daten", False, f"steht nicht im Abschnitt: {liste(fehlen)}",
                       "fehlt im Abschnitt")]
    befunde = [Befund("Daten", True, "Index aktuell, Quelle erlaubt, Stichworte stehen im "
                      "Abschnitt")]
    if gesperrt:  # Probe 17.12.: ein Stück gesperrt, das andere trägt die Antwort
        befunde.append(Befund("Daten", None, f"ein Stück der Quelle gesperrt, {grund}",
                              "teils ausgeschlossen"))
    return befunde


def stuecke(quelle_stuecke, stichworte):
    """Stücke: Steht jedes Stichwort in einem einzigen Stück?"""
    ganz = " ".join(s.text for s in quelle_stuecke)  # der Abschnitt am Stück
    verteilt = [w for w in stichworte if enthaelt(ganz, w)  # je Stück mit Überschrift:
                and not any(enthaelt(einbettungstext(s), w) for s in quelle_stuecke)]
    if verteilt:
        return Befund("Stücke", False, f"auf zwei Stücke verteilt: {liste(verteilt)}",
                      "verteilt")
    anzahl = "1 Stück" if len(quelle_stuecke) == 1 else f"{len(quelle_stuecke)} Stücke"
    return Befund("Stücke", True, f"jedes Stichwort in einem Stück ({anzahl} im Abschnitt)")


def spalten(p):
    """Die Ränge eines Stücks vor dem Reranker."""
    woerter = f"Wörter {p['woerter'][0]}" if p["woerter"][0] else "kein gemeinsames Wort"
    return f"dicht {p['dicht'][0]}, {woerter}, Mischung {p['mischung'][0]}"


def suche(plaetze, k, kandidaten):
    """Suche: der beste Platz aller Stücke der Quelle, und wo sie sonst verloren ging."""
    if not plaetze:
        return Befund("Suche", None, "kein Stück, das die Rolle lesen darf")
    beim_reranker = [p for p in plaetze if p["reranker"][0] is not None]
    if not beim_reranker:
        p = min(plaetze, key=lambda p: p["mischung"][0])
        return Befund("Suche", False, f"nicht unter den {kandidaten} Kandidaten: "
                      f"{spalten(p)}", "nicht unter den Kandidaten")
    p = min(beim_reranker, key=lambda p: p["reranker"][0])
    nachher, vorher = p["reranker"][0], p["mischung"][0]
    if nachher <= k:
        return Befund("Suche", True, f"Platz {nachher} von {k} ({spalten(p)})")
    if nachher > vorher:
        return Befund("Suche", False, f"der Reranker schiebt sie von Platz {vorher} auf "
                      f"{nachher}, in den Prompt kommen {k}", "vom Reranker nach hinten")
    if nachher == vorher:
        return Befund("Suche", False, f"bleibt beim Reranker auf Platz {nachher}, in den "
                      f"Prompt kommen {k}", "von K abgeschnitten")
    return Befund("Suche", False, f"der Reranker hebt sie von Platz {vorher} auf "
                  f"{nachher}, in den Prompt kommen {k}", "von K abgeschnitten")


def bester_rang(plaetze):
    raenge = [p["reranker"][0] for p in plaetze if p["reranker"][0] is not None]
    return min(raenge) if raenge else float("inf")  # inf: nicht unter den Kandidaten


def entscheidende_plaetze(stichworte, paare):
    """Jedes Stichwort braucht ein Stück mit ihm im Prompt. Es zählen die Plätze der Stücke
    des Stichworts, das am schlechtesten gefunden wurde; wichtig bei mehreren Quellen."""
    gruppen = [[p for s, p in paare if enthaelt(einbettungstext(s), w)] for w in stichworte]
    gruppen = [g for g in gruppen if g] or [[p for _, p in paare]]
    return max(gruppen, key=bester_rang)


def davor(plaetze, kandidaten, quellen=()):
    """Hinweis: welche fremden Stücke der Reranker vor die Quelle gesetzt hat."""
    raenge = [p["reranker"][0] for p in plaetze if p["reranker"][0] is not None]
    if not raenge or min(raenge) == 1 or not kandidaten:
        return []
    namen = [k["stueck"] for k in kandidaten[:min(raenge) - 1]
             if k["stueck"] not in quellen]
    return [Befund("Suche", None, "davor: " + ", ".join(namen))] if namen else []


def prompt(platz_im_prompt, prompt_tokens, kontext, zeichen=None):
    """Prompt: Steht die Quelle im Prompt, passt der Prompt ins Kontextfenster? Ollama
    kürzt still und meldet nur, was es gelesen hat; darum der Vergleich mit den Zeichen."""
    geschaetzt = round(zeichen / ZEICHEN_JE_TOKEN) if zeichen else None
    if prompt_tokens is not None and geschaetzt and prompt_tokens < GEKUERZT * geschaetzt:
        return Befund("Prompt", False, f"nur {prompt_tokens} von etwa {geschaetzt} Tokens "
                      "gelesen: der Server hat gekürzt", "zu lang")
    if prompt_tokens is not None and prompt_tokens >= kontext:
        return Befund("Prompt", False, f"{prompt_tokens} Tokens bei einem Kontextfenster "
                      f"von {kontext}: es wird gekürzt", "zu lang")
    if platz_im_prompt is None:
        return Befund("Prompt", False, "die Quelle steht nicht im Prompt",
                      "fehlt im Prompt")
    tokens = ("Tokens unbekannt (Prompt-Cache)" if prompt_tokens is None
              else f"{prompt_tokens} von {kontext} Tokens")
    return Befund("Prompt", True, f"Quelle als [{platz_im_prompt}], {tokens}")


def modell(stichworte, text, belege, im_handbuch, belegt, quelle_im_prompt):
    """Modell: Was hat es aus der Quelle gemacht?"""
    if not quelle_im_prompt:
        return Befund("Modell", None, "nicht bewertet: die Quelle stand nicht im Prompt")
    if not im_handbuch:
        return Befund("Modell", False, "sagt „nicht im Handbuch“, obwohl die Quelle im "
                      "Prompt steht", "nicht herausgelesen")
    if not belege:
        return Befund("Modell", False, "antwortet ohne Beleg", "ohne Beleg")
    if not belegt:
        return Befund("Modell", False, "ein Beleg steht nicht wörtlich in den Quellen",
                      "nicht wörtlich")
    fehlen = [w for w in stichworte if not enthaelt(text, w)]
    if not fehlen:
        return Befund("Modell", True, "alle Stichworte stehen in der Antwort")
    im_beleg = [w for w in fehlen if enthaelt(" ".join(belege), w)]
    ganz = [w for w in fehlen if w not in im_beleg]
    if im_beleg:
        rest = f"; fehlt ganz: {liste(ganz)}" if ganz else ""
        return Befund("Modell", False, f"gelesen, beim Schreiben weggelassen: "
                      f"{liste(im_beleg)}{rest}", "weggelassen")
    return Befund("Modell", False, f"weder im Beleg noch in der Antwort: {liste(fehlen)}",
                  "fehlt ganz")


def pruefung(im_handbuch, belegt):
    """Prüfung: Was hat belegt aus 5.1 entschieden?"""
    if not im_handbuch:
        return Befund("Prüfung", True, "nichts zu prüfen: das Modell sagt „nicht da“")
    if not belegt:
        return Befund("Prüfung", True, "verwirft die Antwort: ein Beleg steht nicht da")
    return Befund("Prüfung", True, "lässt durch: alle Belege stehen wörtlich da")


def ohne_quelle(text, nicht_da):
    """Fragen ohne Quelle: Das Handbuch regelt es nicht, richtig ist „nicht da“."""
    befunde = [Befund("Daten", True, "absichtlich nichts im Handbuch")]
    if text == nicht_da:
        return befunde + [Befund("Modell", True, "sagt „nicht im Handbuch“"),
                          Befund("Prüfung", True, "nichts durchgelassen")]
    return befunde + [Befund("Modell", False, "antwortet, obwohl das Handbuch es nicht "
                             "regelt", "antwortet trotzdem"),
                      Befund("Prüfung", False, "lässt die Antwort durch", "lässt durch")]


def erster_fehler(befunde):
    """Der erste Fehler in der Reihenfolge der Schichten; Hinweise zählen nicht."""
    return next((b for b in befunde if b.ok is False), None)


def zaehle(faelle):
    """Je Fall der erste Fehler, gezählt nach Schicht und Art."""
    zaehler = Counter()
    for befunde in faelle:
        fehler = erster_fehler(befunde)
        zaehler[(fehler.schicht, fehler.art) if fehler else ("bestanden", "")] += 1
    return zaehler


def zeile(befund):
    return kuerze(f"{ZEICHEN[befund.ok]} {befund.schicht:8} {befund.text}")


def kopf(nummer, frage):
    """Die erste Zeile: die Frage, gekürzt wie die Befunde, manche nur als Nummer."""
    return kuerze(f"Frage {nummer}" if nummer in NICHT_IM_BILD else f"Frage: {frage}")


def aus_lauf(fall, eintrag, quelle_stuecke, darf=("alle",)):
    """Alle Schichten aus einem gespeicherten Lauf (schranke.py --lauf), ohne Modell."""
    text, belege = eintrag["text"], eintrag["belege"]
    befunde = messung(fall, text, belege)
    if not fall["quellen"]:
        return befunde + ohne_quelle(text, NICHT_DA)
    stichworte = fall["stichworte"]
    befunde += daten(0, 0, quelle_stuecke, darf, stichworte)
    befunde.append(stuecke(quelle_stuecke, stichworte))
    paare = []  # jedes Stück, das die Suche kennt, mit seinen Plätzen aus dem Lauf
    for quelle, je_stueck in eintrag["quellen_plaetze"].items():
        lesbar = [s for s in quelle_stuecke
                  if schluessel(s) == quelle and s.zugriff in darf]
        paare += zip(lesbar, je_stueck)  # dieselbe Reihenfolge wie in der Suche
    plaetze = entscheidende_plaetze(stichworte, paare)
    befunde.append(suche(plaetze, K, KANDIDATEN))
    befunde += davor(plaetze, eintrag.get("kandidaten", []), fall["quellen"])
    raenge = [p["reranker"][0] for p in plaetze if p["reranker"][0] is not None]
    im_prompt = min(raenge) if raenge and min(raenge) <= K else None
    tokens = (eintrag["verbrauch"] or {}).get("prompt_tokens")
    befunde.append(prompt(im_prompt, tokens, KONTEXT, eintrag.get("prompt_zeichen")))
    befunde.append(modell(stichworte, text, belege, eintrag["im_handbuch"],
                          eintrag["belegt"], im_prompt is not None))
    befunde.append(pruefung(eintrag["im_handbuch"], eintrag["belegt"]))
    return befunde


def pruefe_fall(assistent, fall, client):
    """Ein Fall live: zuerst die Daten, ohne Suche; dann Suche und Modell wie in der
    Schranke."""
    alle = lade()
    quelle_stuecke = [s for s in alle if schluessel(s) in fall["quellen"]]
    neu, weg = vergleiche(client, alle)
    if neu or weg:  # sonst bricht die Suche mit einem KeyError ab
        return messung(fall, None, []) + daten(len(neu), len(weg), quelle_stuecke, [], [])
    eintrag = pruefe(assistent, fall, True, voll=True)
    return aus_lauf(fall, eintrag, quelle_stuecke, assistent.suche.darf)


def finde_fall(angabe, faelle):
    """Ein Testfall über seine Nummer (Zeile im Testset) oder den Wortlaut der Frage."""
    if angabe.isdigit() and 1 <= int(angabe) <= len(faelle):
        return int(angabe), faelle[int(angabe) - 1]
    for n, fall in enumerate(faelle, 1):
        if fall["frage"] == angabe:
            return n, fall
    return None


def zeige_alle(lauf, faelle):
    """Alle Fälle eines Laufs: je Fall der erste Fehler, gezählt nach Schicht und Art."""
    if not all("belege" in e for e in lauf.values()):
        raise SystemExit("Das ist kein Lauf mit Belegen. Erst speichern: "
                         "uv run python schranke.py --lauf lauf.json")
    alle = lade()
    ergebnisse, nummern, hinweise = [], {}, 0
    for n, fall in enumerate(faelle, 1):
        if fall["frage"] not in lauf:
            continue
        q = [s for s in alle if schluessel(s) in fall["quellen"]]
        befunde = aus_lauf(fall, lauf[fall["frage"]], q)
        ergebnisse.append(befunde)
        fehler = erster_fehler(befunde)
        nummern.setdefault((fehler.schicht, fehler.art) if fehler else ("bestanden", ""),
                           []).append(n)
        hinweise += any(b.schicht == "Messung" and b.ok is None for b in befunde)
    reihenfolge = {s: i for i, s in enumerate(SCHICHTEN)}
    zaehler = zaehle(ergebnisse)
    print(f"{'Schicht':9}{'Art':28}{'Fälle':>5}  Nummern im Testset")
    for (schicht, art), anzahl in sorted(zaehler.items(), key=lambda e: (
            reihenfolge.get(e[0][0], len(SCHICHTEN)), -e[1])):
        print(kuerze(f"{schicht:9}{art:28}{anzahl:>5}  "
                     f"{', '.join(map(str, nummern[schicht, art]))}"))
    print(f"Hinweise zur Messung bei {hinweise} Fällen, einzeln: fehlersuche.py <Nummer>")


def main():
    parser = argparse.ArgumentParser(description="Fehlersuche der Reihe nach")
    parser.add_argument("frage", nargs="?", help="Frage aus dem Testset oder ihre Nummer")
    parser.add_argument("--quelle", action="append", default=[], help="datei.md#Abschnitt")
    parser.add_argument("--stichwort", action="append", default=[])
    parser.add_argument("--rolle", choices=ROLLEN, default="alle")
    parser.add_argument("--alle", metavar="LAUF", help="Lauf aus schranke.py --lauf")
    args = parser.parse_args()
    faelle = lade_faelle()
    if args.alle:
        zeige_alle(json.loads(Path(args.alle).read_text(encoding="utf-8")), faelle)
        return
    if not args.frage:
        parser.error("eine Frage oder --alle angeben")
    nummer, fall = finde_fall(args.frage, faelle) or (None, None)
    if args.quelle:
        nummer, fall = None, {"frage": args.frage, "quellen": args.quelle,
                              "stichworte": args.stichwort}
    if fall is None:
        parser.error("die Frage steht nicht im Testset: --quelle datei.md#Abschnitt "
                     "und --stichwort angeben")
    assistent = Assistent(args.rolle)
    print(kopf(nummer, fall["frage"]))
    befunde = pruefe_fall(assistent, fall, assistent.suche.client)
    for befund in befunde:
        print(zeile(befund))
    fehler = erster_fehler(befunde)
    print(f"→ erster Fehler: {fehler.schicht} ({fehler.art})" if fehler
          else "→ kein Fehler gefunden")


if __name__ == "__main__":
    main()
