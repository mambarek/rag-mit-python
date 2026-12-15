"""Neu in 6.3: Zeigt einen Trace aus spuren.jsonl, jeden Span mit Dauer und Zeitbalken."""
import argparse
import json

from spur import SPUREN

BREITE = 40  # so viele Zeichen hat der Balken für die ganze Anfrage


def finde_spur(anfang):
    """Der jüngste Trace, dessen ID so beginnt; der Anfang reicht, wie bei Git."""
    for zeile in reversed(SPUREN.read_text(encoding="utf-8").splitlines()):
        spur = json.loads(zeile)
        if spur["trace_id"].startswith(anfang):
            return spur
    raise SystemExit(f"Kein Trace mit der ID {anfang}")


def balken(span, gesamt):
    """Punkte bis zum Beginn des Spans, dann ein Block je Stück seiner Dauer."""
    vorher = round(span["beginn_ms"] / gesamt * BREITE)
    dauer = max(1, round(span["dauer_ms"] / gesamt * BREITE))
    return "·" * vorher + "█" * dauer


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("id", nargs="?", default="", help="Trace-ID oder ihr Anfang")
    spur = finde_spur(parser.parse_args().id)
    print(f"Trace {spur['trace_id']}, Rolle {spur['rolle']}, {spur['zeit']}")
    print(f"Frage:   {spur['frage']}")
    print(f"Antwort: {spur['antwort']}")
    for span in spur["spans"]:
        name = "  " * span["tiefe"] + span["name"]
        print(f"{name:12}{span['dauer_ms']:7.0f} ms  {balken(span, spur['dauer_ms'])}")
        for key, wert in span["daten"].items():
            if isinstance(wert, list) and wert:  # zum Beispiel die gefundenen Stücke
                print(f"{'':14}{key}:")
                for eintrag in wert:
                    print(f"{'':16}- {eintrag}")
            else:
                print(f"{'':14}{key}: {wert!r}")  # !r zeigt Text in Anführungszeichen
    print(f"{'gesamt':12}{spur['dauer_ms']:7.0f} ms")


if __name__ == "__main__":
    main()
