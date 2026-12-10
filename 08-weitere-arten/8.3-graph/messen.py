"""Neu in 8.3: alle Wege messen. Messung A: nur Suche, die Fälle aus 7.5. Messung B:
Sammelfragen und Fragen ohne Antwort, Ende-zu-Ende. Jeder Lauf baut alles neu.

  uv run python messen.py lauf 1            # rund 25 Minuten mit qwen3:8b
  uv run python messen.py korpus            # für LightRAG: Korpus und Fragen als JSON
  uv run lightrag_versuch.py einfuegen      # dann kontexte und eigene (eigene Umgebung)
  uv run python messen.py lightrag          # Kontexte von LightRAG mit unserem Prompt
  uv run python messen.py zusammenfassen    # nach drei Läufen und LightRAG
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path

import numpy as np

import wissensgraph as wg

ORDNER = Path(__file__).parent
MESSUNG = ORDNER / "messung"
LIGHTRAG = MESSUNG / "lightrag"
FRAGEN = ORDNER / "sammelfragen.jsonl"
TESTSET = ORDNER.parents[1] / "07-agent/7.5-router/testset.jsonl"
WEGE_A = ("vektor3", "vektor5", "vektor10", "vektor_gleich", "lokal", "vektor5_lokal")
# Nur ein Vorschlag für die Handprüfung: sagt die Antwort, dass nichts im Text steht?
NICHT_DRIN = re.compile(
    r"\b(steh\w*|find\w*|gib\w*|enth\w*|sag\w*|nenn\w*|erwähn\w*)\b[^.\n]{0,60}"
    r"\b(nicht|nichts|keine?n?)\b|\bkeine (angaben|informationen|hinweise)\b"
    # oder Verneinung zuerst, dann das Verb; ein Punkt nach einer Zahl („50.“) endet nicht
    r"|\b(nicht|nichts|keine?n?)\b(?:[^.\n]|(?<=\d)\.){0,80}"
    r"\b(erwähn\w*|genannt|enthalten|angegeben)\b",
    re.IGNORECASE)


def muster(stichwort):
    """\\b vorn: „50 Euro“ trifft nicht „150 Euro“; vor einer Zahl auch kein Punkt oder
    Komma, sonst träfe „500 Euro“ in „1.500 Euro“. \\b hinten nur bei kurzen Stichwörtern
    und Zahlen am Ende: „EU“ nicht in „Euro“, „F-24“ nicht in „F-245“, aber „Parkpl“."""
    vorn = r"(?<![\d.,])\b" if stichwort[0].isdigit() else r"\b"
    hinten = r"\b" if len(stichwort) <= 3 or stichwort[-1].isdigit() else ""
    return re.compile(rf"{vorn}{re.escape(stichwort)}{hinten}", re.IGNORECASE)


def bewerte(antwort, teile):
    """Je Teil eine Gruppe von Stichwörtern; der Teil zählt, wenn eines davon vorkommt."""
    return [any(muster(s).search(antwort) for s in gruppe) for gruppe in teile]


def sagt_nicht_drin(antwort):
    return bool(NICHT_DRIN.search(antwort))


def testset():
    zeilen = TESTSET.read_text(encoding="utf-8").splitlines()
    return [{"id": f"t{i:03d}", **json.loads(z)} for i, z in enumerate(zeilen)]


def faelle_a(texte):
    """Messung A: Fälle aus 7.5 mit Quellen, deren Quellen alle im Korpus liegen."""
    return [f for f in testset() if f["quellen"] and set(f["quellen"]) <= set(texte)]


def fragen_b():
    """Messung B: die 14 Sammelfragen, dann die fünf Fälle „fehlt“ aus 7.5."""
    zeilen = FRAGEN.read_text(encoding="utf-8").splitlines()
    fehlt = [{"id": f["id"], "unterart": "fehlt", "frage": f["frage"], "quellen": [],
              "teile": []} for f in testset() if f["art"] == "fehlt"]
    return [json.loads(z) for z in zeilen] + fehlt


def gefunden(fall, geliefert):
    """Bei Ketten und mehreren Quellen müssen alle dabei sein, sonst eine."""
    noetig = all if fall["art"] in ("kette", "mehrere") else any
    return noetig(q in geliefert for q in fall["quellen"])


def suche_a(wege, frage):
    """Je Weg die gelieferten Abschnitte, ohne Antwort (dauert nur Sekunden)."""
    geliefert = {"vektor3": wege.vektor.suche(frage, 3)}
    for weg in WEGE_A[1:]:
        geliefert[weg] = wege.abschnitte(weg, frage)[0]
    return geliefert


def bootstrap(a, b, n=10_000, seed=0):
    """Gepaart über die Fragen: Fragen mit Zurücklegen ziehen, Summe der Differenzen b - a.
    Gibt die Differenz und den Bereich zurück, in dem 95 von 100 Ziehungen liegen."""
    diff = np.asarray(b, dtype=float) - np.asarray(a, dtype=float)
    ziehungen = np.random.default_rng(seed).integers(0, len(diff), size=(n, len(diff)))
    unten, oben = np.percentile(diff[ziehungen].sum(axis=1), [2.5, 97.5])
    return float(diff.sum()), float(unten), float(oben)


def mehrheit(listen):
    """Je Teil: gefunden, wenn in mehr als der Hälfte der Läufe gefunden (2 von 3)."""
    return [sum(werte) * 2 > len(werte) for werte in zip(*listen)]


def md5(daten):
    return hashlib.md5(daten).hexdigest()


def korpus_md5(texte):
    return md5(json.dumps(texte, ensure_ascii=False).encode())


def eingaben_md5(texte):
    """Was LightRAG und alle Läufe gleich haben müssen: Fragen, Testset, Korpus."""
    return {"fragen": md5(FRAGEN.read_bytes()), "testset": md5(TESTSET.read_bytes()),
            "korpus": korpus_md5(texte)}


def ollama_ps():
    try:
        return subprocess.run(["ollama", "ps"], capture_output=True, text=True,
                              timeout=30).stdout
    except (OSError, subprocess.TimeoutExpired) as fehler:
        return f"nicht abrufbar: {fehler}"


def schreibe_zeile(datei, zeile):
    datei.write(json.dumps(zeile, ensure_ascii=False) + "\n")
    datei.flush()


def index_kosten(kosten, zweck, sekunden):
    tokens = kosten.tokens[f"{zweck} ein"] + kosten.tokens[f"{zweck} aus"]
    return {"sekunden": round(sekunden, 1), "aufrufe": kosten.aufrufe[zweck],
            "tokens": tokens}


def tokens(kosten, richtung):
    """Summe über alle Zwecke, nur Eingabe („ein“) oder nur Ausgabe („aus“)."""
    return sum(v for k, v in kosten.tokens.items() if k.endswith(f" {richtung}"))


def zeile_b(f, weg, e, kosten, sekunden):
    """Eine Zeile von Messung B. Eingabe und Ausgabe getrennt: Nur so sieht man später,
    ob ein Prompt fast die 4.096 Tokens gefüllt hat."""
    return {"id": f["id"], "unterart": f["unterart"], "weg": weg,
            "antwort": e["antwort"], "abschnitte": e["abschnitte"], "kanten": e["kanten"],
            "global_teile": e["teile"], "aufrufe": sum(kosten.aufrufe.values()),
            "tokens": sum(kosten.tokens.values()), "tokens_ein": tokens(kosten, "ein"),
            "tokens_aus": tokens(kosten, "aus"), "sekunden": round(sekunden, 2),
            "abbrueche": dict(kosten.abbrueche)}


def schreibe_kopf(ziel, kopf):
    (ziel / "kopf.json").write_text(json.dumps(kopf, ensure_ascii=False, indent=1),
                                    encoding="utf-8")


def lauf(nummer, ordner=MESSUNG):
    """Ein Lauf: Extraktion, Graph, Communities, Reports neu; dann Messung A und B."""
    ziel = ordner / f"lauf-{nummer}"
    if ziel.exists():
        raise SystemExit(f"{ziel} gibt es schon. Zum Wiederholen erst den Ordner löschen.")
    texte = wg.korpus()
    client = wg.verbinde()  # lädt auch die .env, erst danach die Umgebung lesen
    warm = wg.antworte(client, "Der Himmel ist blau.", "Welche Farbe hat er?", wg.Kosten())
    if not warm:  # lieber jetzt als nach 41 leeren Extraktionen
        raise SystemExit("Das Modell antwortet nicht. Läuft der Server, stimmt LLM_MODEL?")
    modell = wg.lade_modell()
    ziel.mkdir(parents=True)
    kopf = {"md5": {**eingaben_md5(texte),
                    "wissensgraph.py": md5((ORDNER / "wissensgraph.py").read_bytes()),
                    "messen.py": md5(Path(__file__).read_bytes())},
            "modell": os.environ["LLM_MODEL"],
            "extra_body": os.environ.get("LLM_EXTRA_BODY"),
            "beginn": time.strftime("%Y-%m-%d %H:%M"), "ollama_ps_vorher": ollama_ps()}
    schreibe_kopf(ziel, kopf)

    kosten = wg.Kosten()
    beginn = time.time()
    extraktion = wg.extrahiere(client, texte, kosten, ziel / "wissensgraph.jsonl")
    kopf["index"] = {"extraktion": index_kosten(kosten, "extraktion", time.time() - beginn)}
    wissensgraph, verworfen = wg.baue_wissensgraph(extraktion, modell)
    gruppen = wg.communities(wissensgraph)
    beginn = time.time()
    berichte = wg.schreibe_berichte(client, wissensgraph, gruppen, kosten)
    kopf["index"]["berichte"] = index_kosten(kosten, "bericht", time.time() - beginn)
    beginn = time.time()  # zum Vergleich: der Index der Vektorsuche, nur Embeddings
    wg.Vektorsuche(modell, texte)
    kopf["index"]["embeddings"] = {"sekunden": round(time.time() - beginn, 1)}
    wg.speichere_berichte(ziel / "berichte.json", gruppen, berichte)
    drin = {k for c in gruppen for n in c for k in wissensgraph.nodes[n]["abschnitte"]}
    kopf["wissensgraph"] = {"knoten": wissensgraph.number_of_nodes(),
                            "kanten": wissensgraph.number_of_edges(),
                            "verworfen": dict(verworfen), "communities": len(gruppen),
                            "berichte_gescheitert": sum(b is None for b in berichte),
                            "ohne_community": sorted(set(texte) - drin),
                            "abbrueche": dict(kosten.abbrueche)}
    wege = wg.Wege(texte, modell, wissensgraph, berichte)

    with open(ziel / "suche.jsonl", "w", encoding="utf-8") as aus:  # Messung A
        for fall in faelle_a(texte):
            geliefert = suche_a(wege, fall["frage"])
            schreibe_zeile(aus, {"id": fall["id"], "art": fall["art"],
                                 "geliefert": {w: len(k) for w, k in geliefert.items()},
                                 "gefunden": {w: gefunden(fall, k)
                                              for w, k in geliefert.items()}})

    with open(ziel / "antworten.jsonl", "w", encoding="utf-8") as aus:  # Messung B
        for f in fragen_b():
            for weg in wg.WEGE:  # feste Reihenfolge
                kosten = wg.Kosten()
                beginn = time.time()
                e = wege.beantworte(client, weg, f["frage"], kosten, f["quellen"])
                zeile = zeile_b(f, weg, e, kosten, time.time() - beginn)
                schreibe_zeile(aus, zeile)
                n = f"{sum(bewerte(e['antwort'], f['teile']))}/{len(f['teile'])}"
                print(f"{f['id']} {weg:14} {n}  {zeile['sekunden']:5.1f} s", flush=True)
    kopf["ende"] = time.strftime("%Y-%m-%d %H:%M")
    kopf["ollama_ps_nachher"] = ollama_ps()
    schreibe_kopf(ziel, kopf)


def schreibe_korpus(ziel=MESSUNG / "korpus.json"):
    """Für lightrag_versuch.py: Die eigene Umgebung von LightRAG hat dokument.py nicht."""
    texte = wg.korpus()
    daten = {"md5": eingaben_md5(texte),
             "texte": texte,
             "fragen": [{"id": f["id"], "unterart": f["unterart"], "frage": f["frage"]}
                        for f in fragen_b()]}
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(json.dumps(daten, ensure_ascii=False, indent=1), encoding="utf-8")


def lightrag_abbrueche(zeile):
    """Was lightrag_versuch.py als Fehler oder fehlenden Kontext vermerkt hat."""
    abbrueche = {}
    if zeile.get("fehler"):
        abbrueche[f"lightrag {zeile['fehler']}"] = 1
    if zeile.get("kein_kontext"):
        abbrueche["lightrag ohne Kontext"] = 1
    return abbrueche


def lightrag_beantworten(client, ordner=LIGHTRAG, fragen=None):
    """Die Kontexte von LightRAG mit unserem Antwort-Prompt beantworten, wie bei den eigenen
    Wegen; dazu die Antworten, die LightRAG selbst gegeben hat (eigener Prompt, 32k).
    Tokens bleiben leer: Die Aufrufe von LightRAG selbst (Stichwörter) zählt niemand mit;
    tokens_ein und tokens_aus sind nur unser Antwortaufruf."""
    fragen = {f["id"]: f for f in (fragen or fragen_b())}
    eigene = ordner / "eigene.jsonl"
    with open(ordner / "antworten.jsonl", "w", encoding="utf-8") as aus:
        for k in lies_jsonl(ordner / "kontexte.jsonl"):
            f = fragen[k["id"]]
            kosten = wg.Kosten()
            beginn = time.time()
            text = wg.antworte(client, k["kontext"], f["frage"], kosten)
            abbrueche = {**kosten.abbrueche, **lightrag_abbrueche(k)}
            schreibe_zeile(aus, {"id": k["id"], "unterart": f["unterart"],
                                 "weg": f"lightrag_{k['modus']}", "antwort": text,
                                 "abschnitte": None, "kontext_tokens": k["kontext_tokens"],
                                 "aufrufe": k["aufrufe"] + sum(kosten.aufrufe.values()),
                                 "tokens": None, "tokens_ein": tokens(kosten, "ein"),
                                 "tokens_aus": tokens(kosten, "aus"),
                                 "sekunden": round(k["sekunden"] + time.time() - beginn, 2),
                                 "abbrueche": abbrueche})
        for e in lies_jsonl(eigene) if eigene.exists() else []:
            schreibe_zeile(aus, {"id": e["id"], "unterart": fragen[e["id"]]["unterart"],
                                 "weg": f"lightrag_eigen_{e['modus']}",
                                 "antwort": e["antwort"], "abschnitte": None,
                                 "aufrufe": e["aufrufe"], "tokens": None,
                                 "sekunden": e["sekunden"],
                                 "abbrueche": lightrag_abbrueche(e)})


def lies_jsonl(pfad):
    return [json.loads(z) for z in pfad.read_text(encoding="utf-8").splitlines()]


def lade_laeufe(ordner):
    """Alle fertigen Läufe; bricht ab, wenn Fragen, Korpus oder Code sich unterscheiden."""
    laeufe = []
    for pfad in sorted(ordner.glob("lauf-*")):
        kopf = json.loads((pfad / "kopf.json").read_text(encoding="utf-8"))
        if "ende" not in kopf:
            raise SystemExit(f"{pfad.name} ist nicht fertig")
        laeufe.append({"name": pfad.name, "kopf": kopf,
                       "antworten": lies_jsonl(pfad / "antworten.jsonl"),
                       "suche": lies_jsonl(pfad / "suche.jsonl")})
    if not laeufe:
        raise SystemExit(f"keine Läufe in {ordner}")
    for schluessel in laeufe[0]["kopf"]["md5"]:
        if len({lauf_["kopf"]["md5"][schluessel] for lauf_ in laeufe}) > 1:
            raise SystemExit(f"Läufe nicht vergleichbar: md5 von {schluessel} verschieden")
    for schluessel in ("modell", "extra_body"):
        if len({lauf_["kopf"][schluessel] for lauf_ in laeufe}) > 1:
            raise SystemExit(f"Läufe nicht vergleichbar: {schluessel} verschieden")
    return laeufe


def pruefe_vollstaendig(namen, quellen, fragen):
    """Jeder Weg jeder Quelle muss alle Fragen haben; sonst zählte eine fehlende Antwort
    still als null gefundene Teile."""
    alle = {f["id"] for f in fragen}
    for name, antworten in zip(namen, quellen):
        for weg in dict.fromkeys(z["weg"] for z in antworten):
            fehlen = alle - {z["id"] for z in antworten if z["weg"] == weg}
            if fehlen:
                raise SystemExit(f"{name} unvollständig: {weg} ohne "
                                 f"{', '.join(sorted(fehlen))}")


def lade_lightrag(ordner, laeufe):
    """Die Antworten von LightRAG (ein Lauf), wenn es sie gibt; gleiche Fragen, Korpus."""
    pfad = ordner / "lightrag"
    if not (pfad / "antworten.jsonl").exists():
        return []
    kopf = json.loads((pfad / "kopf.json").read_text(encoding="utf-8"))
    for schluessel, wert in kopf["md5"].items():
        if wert != laeufe[0]["kopf"]["md5"][schluessel]:
            raise SystemExit(f"LightRAG nicht vergleichbar: md5 von {schluessel} anders")
    return lies_jsonl(pfad / "antworten.jsonl")


def mittel(werte):
    return sum(werte) / len(werte) if werte else 0.0


def tabelle(kopf, zeilen):
    linie = "|" + "|".join("---" for _ in kopf) + "|"
    return ["| " + " | ".join(kopf) + " |", linie] + [
        "| " + " | ".join(str(z) for z in zeile) + " |" for zeile in zeilen]


def spanne(ergebnis):
    d, unten, oben = ergebnis
    return f"{d:+.0f} [{unten:+.0f}, {oben:+.0f}]"


def zusammenfassen(ordner=MESSUNG, fragen=None):
    """Mehrheit 2 von 3 je Teil, Mittel, Bootstrap gegen Vektor 5 und 10, Kosten, Abbrüche,
    Fragen ohne Antwort, Messung A; schreibt zusammenfassung.md."""
    laeufe = lade_laeufe(ordner)
    lightrag = lade_lightrag(ordner, laeufe)
    fragen = fragen or fragen_b()
    sammel = [f for f in fragen if f["unterart"] != "fehlt"]
    fehlt = [f for f in fragen if f["unterart"] == "fehlt"]
    quellen = [lauf_["antworten"] for lauf_ in laeufe] + ([lightrag] if lightrag else [])
    pruefe_vollstaendig([lauf_["name"] for lauf_ in laeufe] + ["lightrag"], quellen, fragen)
    je_lauf = [{(z["id"], z["weg"]): z for z in a} for a in quellen]
    wege = list(dict.fromkeys(z["weg"] for a in quellen for z in a))
    gesamt = sum(len(f["teile"]) for f in sammel)

    def antworten(fid, weg):
        return [j[(fid, weg)] for j in je_lauf if (fid, weg) in j]

    je_frage = {weg: [sum(mehrheit([bewerte(z["antwort"], f["teile"])
                                    for z in antworten(f["id"], weg)]))
                      for f in sammel] for weg in wege}
    zeilen_b = []
    for weg in wege:
        mit_weg = [j for j in je_lauf if any(w == weg for _, w in j)]  # LightRAG: einer
        summen = [sum(sum(bewerte(j[(f["id"], weg)]["antwort"], f["teile"]))
                      for f in sammel if (f["id"], weg) in j) for j in mit_weg]
        alle = [z for f in fragen for z in antworten(f["id"], weg)]
        gegen = [spanne(bootstrap(je_frage[g], je_frage[weg]))
                 if g in je_frage and g != weg else "–" for g in ("vektor5", "vektor10")]
        menge = [z["tokens"] for z in alle]
        teile = [z["abschnitte"] for z in alle]  # LightRAG: keine Abschnitte, None
        zeilen_b.append([weg, f"{sum(je_frage[weg])} von {gesamt}", f"{mittel(summen):.1f}",
                         *gegen, f"{mittel([z['aufrufe'] for z in alle]):.1f}",
                         "–" if None in menge else f"{mittel(menge):.0f}",
                         f"{mittel([z['sekunden'] for z in alle]):.1f}",
                         "–" if None in teile else f"{mittel([len(t) for t in teile]):.1f}",
                         sum(sum(z["abbrueche"].values()) for z in alle)])
    text = ["# Messung 8.3: Zusammenfassung (automatisch erstellt)", "",
            f"{len(laeufe)} Läufe ({', '.join(lauf_['name'] for lauf_ in laeufe)}"
            f"{'; LightRAG einmal, eigene Umgebung' if lightrag else ''}); "
            f"{len(sammel)} Sammelfragen mit {gesamt} Teilen, "
            f"{len(fehlt)} Fragen ohne Antwort.",
            "Teile: je Teil gefunden in mehr als der Hälfte der Läufe. Δ: Summe der Teile, "
            "gepaarter Bootstrap über die Fragen, 95 %.", "",
            "## Messung B: Sammelfragen", ""]
    text += tabelle(["Weg", "Teile (Mehrheit)", "Mittel je Lauf", "Δ zu vektor5",
                     "Δ zu vektor10", "Aufrufe je Frage", "Tokens je Frage",
                     "Sekunden je Frage", "Abschnitte je Frage", "Abbrüche"], zeilen_b)

    arten = list(dict.fromkeys(f["unterart"] for f in sammel))
    zeilen_u = []
    for art in arten:
        index = [i for i, f in enumerate(sammel) if f["unterart"] == art]
        von = sum(len(sammel[i]["teile"]) for i in index)
        zeilen_u.append([f"{art} ({len(index)})"] + [
            f"{sum(je_frage[w][i] for i in index)}/{von}" for w in wege])
    text += ["", "## Je Unterart (Mehrheit, nur beschreibend)", ""]
    text += tabelle(["Unterart"] + wege, zeilen_u)

    zeilen_f = []
    for weg in wege:
        alle = [z for f in fehlt for z in antworten(f["id"], weg)]
        zeilen_f.append([weg, f"{sum(sagt_nicht_drin(z['antwort']) for z in alle)} von "
                              f"{len(alle)}"])
    text += ["", "## Fragen ohne Antwort", "",
             "Vorschlag per Muster, ob die Antwort sagt, dass nichts im Text steht "
             "(alle Läufe; von Hand geprüft in messung.md).", ""]
    text += tabelle(["Weg", "sagt „steht nicht drin“"], zeilen_f)

    wege_a = list(dict.fromkeys(w for lauf_ in laeufe for z in lauf_["suche"]
                                for w in z["gefunden"]))
    faelle = len(laeufe[0]["suche"])
    zeilen_a = []
    for weg in wege_a:
        je = [sum(z["gefunden"][weg] for z in lauf_["suche"]) for lauf_ in laeufe]
        menge = [z["geliefert"][weg] for lauf_ in laeufe for z in lauf_["suche"]]
        zeilen_a.append([weg, f"{mittel(je):.1f} von {faelle}", " / ".join(map(str, je)),
                         f"{mittel(menge):.1f}"])
    text += ["", "## Messung A: nur Suche (Fälle aus 7.5)", ""]
    text += tabelle(["Weg", "gefunden (Mittel)", "je Lauf", "Abschnitte im Mittel"],
                    zeilen_a)
    arten_a = list(dict.fromkeys(z["art"] for z in laeufe[0]["suche"]))
    zeilen_aa = []
    for art in arten_a:
        auswahl = [[z for z in lauf_["suche"] if z["art"] == art] for lauf_ in laeufe]
        zeilen_aa.append([f"{art} ({len(auswahl[0])})"] + [
            f"{mittel([sum(z['gefunden'][w] for z in a) for a in auswahl]):.1f}"
            for w in wege_a])
    text += ["", "Je Art (Mittel über die Läufe):", ""]
    text += tabelle(["Art"] + wege_a, zeilen_aa)

    zeilen_i = []
    for lauf_ in laeufe:
        i, g = lauf_["kopf"]["index"], lauf_["kopf"]["wissensgraph"]
        zeilen_i.append([lauf_["name"], *i["extraktion"].values(), *i["berichte"].values(),
                         i["embeddings"]["sekunden"], g["knoten"], g["kanten"],
                         g["communities"], g["verworfen"].get("ungültig", 0),
                         g["berichte_gescheitert"]])
    text += ["", "## Indexieren", "",
             "Embeddings: nur der Index der Vektorsuche, zum Vergleich. Ungültig: "
             "Extraktionen ohne brauchbares JSON.", ""]
    text += tabelle(["Lauf", "Extraktion s", "Aufrufe", "Tokens", "Reports s", "Aufrufe",
                     "Tokens", "Embeddings s", "Knoten", "Kanten", "Communities",
                     "ungültig", "Reports gescheitert"], zeilen_i)
    ergebnis = "\n".join(text) + "\n"
    (ordner / "zusammenfassung.md").write_text(ergebnis, encoding="utf-8")
    return ergebnis


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    befehle = parser.add_subparsers(dest="befehl", required=True)
    befehle.add_parser("lauf").add_argument("nummer", type=int)
    befehle.add_parser("korpus")
    befehle.add_parser("lightrag")
    befehle.add_parser("zusammenfassen")
    a = parser.parse_args()
    if a.befehl == "lauf":
        lauf(a.nummer)
    elif a.befehl == "korpus":
        schreibe_korpus()
    elif a.befehl == "lightrag":
        client = wg.verbinde()
        wg.antworte(client, "Der Himmel ist blau.", "Welche Farbe hat er?", wg.Kosten())
        lightrag_beantworten(client)
    else:
        print(zusammenfassen())


if __name__ == "__main__":
    main()
