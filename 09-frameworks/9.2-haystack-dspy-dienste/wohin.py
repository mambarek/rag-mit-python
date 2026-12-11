"""Neu in 9.2: Wohin wollen Haystack und DSPy, wenn man nichts einstellt?

Vier kleine Vorführungen, jede ein eigener Aufruf, denn die Variablen werden beim Import
gelesen. Läuft nur über die Netzwache: Sie lehnt jede Verbindung ab, nichts verlässt den
Rechner. Vorher im anderen Terminal: python netzwache.py --protokoll messung/netz.log

  python wohin.py telemetrie [--aus vorher|nachher]   Nutzungsdaten von Haystack
  python wohin.py generator [--attrappe]              ein Generator ohne Angaben
  python wohin.py zeichnen [--verdeckt]               Pipeline.draw
  python wohin.py preisliste [--aus]                  die Preisliste von DSPy
"""
import argparse
import logging
import os
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

HIER = Path(__file__).parent
LOKAL = {"localhost", "127.0.0.1", "::1"}


def wirksam(umgebung, art):
    """Wie Python selbst: Steht die kleine Schreibweise da, gilt sie, auch leer."""
    klein = f"{art}_proxy"
    return umgebung[klein] if klein in umgebung else umgebung.get(klein.upper(), "")


def ueber_die_wache(umgebung=os.environ):
    """Geht jede Verbindung nach außen über einen Proxy auf diesem Rechner?"""
    for art in ("https", "http"):  # für beide Arten muss ein Proxy wirken
        if not wirksam(umgebung, art):
            return False
    for name in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy",
                 "ALL_PROXY", "all_proxy"):
        wert = umgebung.get(name)  # jede gesetzte muss auf diesen Rechner zeigen
        if wert and "://" not in wert:
            wert = f"http://{wert}"  # auch „127.0.0.1:8899“ ohne http://
        if wert and urlsplit(wert).hostname not in LOKAL:
            return False
    for name in ("NO_PROXY", "no_proxy"):  # Ausnahmen nur für diesen Rechner
        ausnahmen = {a.strip() for a in umgebung.get(name, "").split(",")} - {""}
        if not ausnahmen <= LOKAL:
            return False
    return True


def gruss_pipeline():
    """Die kleinste Pipeline: eine Component, die grüßt. Haystack wird erst hier geladen."""
    from haystack import Pipeline, component

    @component
    class Gruss:
        @component.output_types(text=str)
        def run(self, name: str):
            return {"text": f"Hallo {name}"}

    pipeline = Pipeline()
    pipeline.add_component("gruss", Gruss())
    return pipeline


def telemetrie(heim, aus):
    os.environ["HOME"] = str(heim)  # ein eigenes Home: ~/.haystack landet hier
    os.environ["USERPROFILE"] = str(heim)  # dasselbe unter Windows
    if aus == "vorher":
        os.environ["HAYSTACK_TELEMETRY_ENABLED"] = "False"
    pipeline = gruss_pipeline()  # hier liest Haystack die Variable
    if aus == "nachher":
        os.environ["HAYSTACK_TELEMETRY_ENABLED"] = "False"
    from haystack.telemetry import _telemetry
    print("Telemetrie", "an" if _telemetry.telemetry is not None else "aus")
    print(pipeline.run({"gruss": {"name": "Nordwind"}})["gruss"]["text"])
    datei = heim / ".haystack" / "config.yaml"
    zeige = f"{heim.name}/.haystack/config.yaml"
    if datei.exists():
        felder = [z.split(":")[0] for z in datei.read_text(encoding="utf-8").splitlines()]
        print(f"{zeige}: da, enthält {', '.join(felder)}")
    else:
        print(f"{zeige}: nicht da")


def generator(attrappe):
    os.environ["HAYSTACK_TELEMETRY_ENABLED"] = "False"  # hier geht es nur um den Generator
    for name in [n for n in os.environ if n.startswith("OPENAI_")]:
        del os.environ[name]  # auf jedem Rechner gleich: kein Schlüssel, keine Adresse
    from haystack.components.generators.chat import OpenAIChatGenerator
    from haystack.dataclasses import ChatMessage
    from haystack.utils import Secret
    frage = [ChatMessage.from_user("Wann ist die Kernzeit?")]
    if not attrappe:
        generator_ = OpenAIChatGenerator()  # geht: den Schlüssel sucht er erst beim Aufruf
        try:
            generator_.run(frage)
        except ValueError:  # die Meldung nennt den Namen der Variable des Anbieters
            print("ValueError beim ersten Aufruf: kein Schlüssel gesetzt")
        return
    generator_ = OpenAIChatGenerator(api_key=Secret.from_token("attrappe"))
    start = time.perf_counter()
    try:
        generator_.run(frage)
    except Exception as fehler:  # über die Netzwache kommt nie eine Antwort
        print(f"{type(fehler).__name__} nach {time.perf_counter() - start:.0f} s")


def zeichnen(verdeckt):
    os.environ["HAYSTACK_TELEMETRY_ENABLED"] = "False"
    pipeline = gruss_pipeline()
    if verdeckt:  # die Warnungen nennen die Adresse des Dienstes
        logging.getLogger().setLevel(logging.ERROR)
        logging.getLogger("haystack").setLevel(logging.ERROR)
    try:
        with tempfile.TemporaryDirectory() as ordner:
            pipeline.draw(path=Path(ordner) / "pipeline.png")
    except Exception as fehler:
        print(type(fehler).__name__ if verdeckt else f"{type(fehler).__name__}: {fehler}")


def preisliste(aus):
    if aus:
        os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    from dspy.clients.model_metadata import source_info
    quelle = source_info()  # lädt die Liste beim ersten Aufruf
    if quelle["source"] == "remote":
        print("Preisliste: aus dem Netz")
    else:
        grund = quelle["fallback_reason"] or "Variable gesetzt"
        print(f"Preisliste: eingebaute Kopie, Grund: {grund}")


def main():
    teil = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    unter = teil.add_subparsers(dest="befehl", required=True)
    t = unter.add_parser("telemetrie")
    t.add_argument("--heim", type=Path, default=HIER / "heim")
    t.add_argument("--aus", choices=["vorher", "nachher"])
    unter.add_parser("generator").add_argument("--attrappe", action="store_true")
    unter.add_parser("zeichnen").add_argument("--verdeckt", action="store_true")
    unter.add_parser("preisliste").add_argument("--aus", action="store_true")
    args = teil.parse_args()
    if not ueber_die_wache():  # vor jedem Import von Haystack und DSPy
        raise SystemExit("Erst die Netzwache starten und HTTPS_PROXY und HTTP_PROXY "
                         "auf sie setzen (README).")
    if args.befehl == "telemetrie":
        args.heim.mkdir(parents=True, exist_ok=True)
        telemetrie(args.heim.resolve(), args.aus)
    elif args.befehl == "generator":
        generator(args.attrappe)
    elif args.befehl == "zeichnen":
        zeichnen(args.verdeckt)
    else:
        preisliste(args.aus)
    sys.stdout.flush()


if __name__ == "__main__":
    main()
