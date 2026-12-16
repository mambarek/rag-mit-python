"""Neu in 6.6: Misst, wie viele Personendaten ein Verfahren in den Testfragen findet.

    uv run python erkennung_messen.py regeln | modell | beide | presidio [--daten DATEI]

Ohne --daten misst es am Prüfset. Eine Angabe gilt als gefunden, wenn jedes Buchstaben-
und Ziffernzeichen aller ihrer Vorkommen in der Frage maskiert würde; sonst bliebe ein Rest
wie „Kowal<NAME>“. Ein Fehlalarm ist ein Fund, der keine Angabe berührt.
"""
import argparse
import json
import os
import re
import statistics
import time
from pathlib import Path

from personendaten import ARTEN, Fund, erkenne, per_modell, per_regeln

HIER = Path(__file__).parent
PRUEFSET = HIER / "personendaten_pruefset.jsonl"
SCHWELLE = 0.35  # Presidio: Funde mit kleinerer Sicherheit fallen weg
ZUORDNUNG = {"PERSON": "NAME", "EMAIL_ADDRESS": "EMAIL", "PHONE_NUMBER": "TELEFON",
             "IBAN_CODE": "IBAN", "DATE_TIME": "GEBURTSDATUM", "LOCATION": "ADRESSE",
             "DE_PLZ": "ADRESSE", "PERSONALNUMMER": "PERSONALNUMMER"}


def lade(pfad):
    """Eine Frage je Zeile; Dateien ohne Angaben (etwa testset.jsonl) bekommen eine leere
    Liste: Dort ist jeder Fund ein Fehlalarm."""
    daten = [json.loads(z) for z in Path(pfad).read_text(encoding="utf-8").splitlines()
             if z.strip()]
    for zeile in daten:
        zeile.setdefault("angaben", [])
    return daten


def bereiche(frage, wortlaut):
    """Alle Stellen, an denen der Wortlaut in der Frage steht."""
    return [(t.start(), t.end()) for t in re.finditer(re.escape(wortlaut), frage)]


def gefunden(frage, wortlaut, funde):
    stellen = bereiche(frage, wortlaut)
    return bool(stellen) and all(
        any(f.anfang <= i < f.ende for f in funde)
        for anfang, ende in stellen
        for i in range(anfang, ende) if frage[i].isalnum())


def auswerten(daten, funde_je_frage):
    je_art = {art: [0, 0] for art in ARTEN}
    fehlalarme, verpasst = [], []
    maskiert = ohne_angabe = 0
    for zeile, funde in zip(daten, funde_je_frage, strict=True):
        frage = zeile["frage"]
        funde = list({(f.anfang, f.ende): f for f in funde}.values())  # jede Stelle einmal
        stellen = []
        for angabe in zeile["angaben"]:
            stellen += bereiche(frage, angabe["text"])
            je_art[angabe["art"]][1] += 1
            if gefunden(frage, angabe["text"], funde):
                je_art[angabe["art"]][0] += 1
            else:
                verpasst.append((angabe["text"], angabe["art"]))
        for f in funde:
            if not any(f.anfang < ende and anfang < f.ende for anfang, ende in stellen):
                fehlalarme.append((frage[f.anfang:f.ende], f.art))
        zeichen = {i for f in funde for i in range(f.anfang, f.ende)}
        maskiert += len(zeichen)
        ohne_angabe += sum(1 for i in zeichen
                           if not any(anfang <= i < ende for anfang, ende in stellen))
    return {"je_art": {art: tuple(zahl) for art, zahl in je_art.items()},
            "fehlalarme": fehlalarme, "verpasst": verpasst,
            "uebermaskiert": ohne_angabe / maskiert if maskiert else 0.0}


def aus_presidio(ergebnisse):
    return [Fund(r.start, r.end, ZUORDNUNG.get(r.entity_type, r.entity_type))
            for r in ergebnisse]


def presidio_bauen():
    """Presidio mit dem deutschen spaCy-Modell, seinen deutschen Erkennern und einem eigenen
    für die Personalnummer. Erst hier importiert: Das Extra datenschutz ist freiwillig."""
    import presidio_analyzer.predefined_recognizers as erkenner
    from presidio_analyzer import AnalyzerEngine, Pattern, PatternRecognizer
    from presidio_analyzer.nlp_engine import NlpEngineProvider

    sprache = {"nlp_engine_name": "spacy",
               "models": [{"lang_code": "de", "model_name": "de_core_news_md"}]}
    nlp = NlpEngineProvider(nlp_configuration=sprache).create_engine()
    analyzer = AnalyzerEngine(nlp_engine=nlp, supported_languages=["de"])
    for name in dir(erkenner):  # DePlzRecognizer, DeTaxIdRecognizer, …
        if name.startswith("De") and name.endswith("Recognizer"):
            analyzer.registry.add_recognizer(getattr(erkenner, name)())
    personalnummer = Pattern(name="personalnummer", regex=r"\b\d{6}\b", score=0.3)
    analyzer.registry.add_recognizer(PatternRecognizer(
        supported_entity="PERSONALNUMMER", supported_language="de",
        patterns=[personalnummer], context=["Personalnummer", "Personalnr", "PNr"]))
    return analyzer


def verfahren(name):
    """Eine Funktion: Text rein, Funde raus."""
    if name == "regeln":
        return per_regeln
    if name == "presidio":
        analyzer = presidio_bauen()
        return lambda text: aus_presidio(
            analyzer.analyze(text=text, language="de", score_threshold=SCHWELLE))
    from dotenv import load_dotenv
    from openai import OpenAI

    load_dotenv()
    client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                    api_key=os.environ.get("LLM_API_KEY", "lokal"))
    if name == "modell":
        return lambda text: per_modell(text, client)
    return lambda text: erkenne(text, client)  # beide


def ms(sekunden):
    wert = sekunden * 1000
    text = f"{wert:,.1f}" if wert < 10 else f"{wert:,.0f}"
    return text.replace(",", "_").replace(".", ",").replace("_", ".")


def beispiele(titel, paare, breite=86):
    zeile = titel
    for wortlaut, art in paare:
        teil = f" „{wortlaut}“ ({art}),"
        if len(zeile) + len(teil) > breite - 2:
            return zeile + " …"
        zeile += teil
    return zeile.rstrip(",")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("verfahren", choices=["regeln", "modell", "beide", "presidio"])
    parser.add_argument("--daten", type=Path, default=PRUEFSET)
    args = parser.parse_args()
    daten = lade(args.daten)
    finde = verfahren(args.verfahren)
    funde_je_frage, zeiten, ausfaelle = [], [], 0
    for zeile in daten:
        start = time.perf_counter()
        try:
            funde = finde(zeile["frage"])
        except ValueError:  # ungültige Antwort des Modells: nichts gefunden
            funde, ausfaelle = [], ausfaelle + 1
        zeiten.append(time.perf_counter() - start)
        funde_je_frage.append(funde)
    ergebnis = auswerten(daten, funde_je_frage)
    summe = [sum(zahl[i] for zahl in ergebnis["je_art"].values()) for i in (0, 1)]
    print(f"{args.daten.name}: {len(daten)} Fragen, {summe[1]} Angaben, {args.verfahren}")
    if summe[1]:
        print(f"{'Art':<16}gefunden")
        for art, (treffer, gesamt) in ergebnis["je_art"].items():
            print(f"{art:<16}{treffer:>2} von {gesamt}")
        print(f"{'zusammen':<16}{summe[0]:>2} von {summe[1]}")
    print(f"Fehlalarme: {len(ergebnis['fehlalarme'])}   "
          f"übermaskiert: {round(100 * ergebnis['uebermaskiert'])} %   "
          f"Median: {ms(statistics.median(zeiten))} ms je Frage"
          + (f"   Ausfälle: {ausfaelle}" if ausfaelle else ""))
    if ergebnis["verpasst"]:
        print(beispiele("übersehen:", ergebnis["verpasst"]))
    if ergebnis["fehlalarme"]:
        print(beispiele("Fehlalarme:", ergebnis["fehlalarme"]))


if __name__ == "__main__":
    main()
