"""Neu in 6.3: Zeigt einen Trace aus spuren.jsonl, jeden Span mit Dauer und Zeitbalken.

Neu in 6.6: Spans nach der Antwort (Erkennen, Cache) passen mit auf den Balken; eine Zeile
„danach“ sagt, wie lange sie liefen.

Neu in 6.7: die Kandidaten des Rerankers als Tabelle mit allen Rängen, dazu die Tokens
des Modells."""
import argparse
import json

from spur import SPUREN

BREITE = 40  # so viele Zeichen hat der Balken für die ganze Anfrage
SPALTEN = ("dicht", "woerter", "mischung", "reranker")  # Neu in 6.7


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


def zelle(rang_wert):
    """Neu in 6.7: Rang und Wert in einer Spalte, „–“ wo es keinen Rang gibt."""
    rang, wert = rang_wert
    wert = "" if wert is None else f"{wert:.2f}".replace(".", ",")
    return f"{'–' if rang is None else rang:>3} {wert:>6}"


def kandidaten_tabelle(span):
    """Neu in 6.7: je Kandidat eine Zeile, ein * an den Stücken im Prompt."""
    daten = span["daten"]
    im_prompt = len(daten["gefunden"])
    zeilen = [f"{'Platz':6}{'Stück':31}{'dicht':>10} {'Wörter':>10} {'Mischung':>10} "
              f"{'Reranker':>10}"]
    for platz, k in enumerate(daten["kandidaten"], 1):
        name = k["stueck"] if len(k["stueck"]) <= 30 else k["stueck"][:29] + "…"
        spalten = " ".join(zelle(k[s]) for s in SPALTEN)
        stern = "*" if platz <= im_prompt else " "
        zeilen.append(f"{stern}{platz:>2}   {name:31}{spalten}")
    return zeilen


def tokens(daten):
    """Neu in 6.7: eine Zeile für die Tokens; aus dem Prompt-Cache sind sie unbekannt."""
    if daten["prompt_tokens"] is None:
        return "Tokens: unbekannt (Antwort aus dem Prompt-Cache)"
    prompt, antwort = daten["prompt_tokens"], daten["completion_tokens"]
    return f"Tokens: {prompt} + {antwort} (Prompt + Antwort)"


def ende(spur):
    """Neu in 6.6: wann der letzte Span endet; das kann nach der Antwort sein."""
    return max([spur["dauer_ms"]] + [s["beginn_ms"] + s["dauer_ms"] for s in spur["spans"]])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("id", nargs="?", default="", help="Trace-ID oder ihr Anfang")
    spur = finde_spur(parser.parse_args().id)
    print(f"Trace {spur['trace_id']}, Rolle {spur['rolle']}, {spur['zeit']}")
    print(f"Frage:   {spur['frage']}")
    print(f"Antwort: {spur['antwort']}")
    for span in spur["spans"]:
        name = "  " * span["tiefe"] + span["name"]
        print(f"{name:12}{span['dauer_ms']:7.0f} ms  {balken(span, ende(spur))}")
        for key, wert in span["daten"].items():
            if key == "kandidaten":  # Neu in 6.7
                for zeile in kandidaten_tabelle(span):
                    print(f"{'':4}{zeile}")
            elif key == "prompt_tokens":  # Neu in 6.7
                print(f"{'':14}{tokens(span['daten'])}")
            elif key == "completion_tokens":
                continue  # steht schon in der Zeile mit den Tokens
            elif isinstance(wert, list) and wert:  # zum Beispiel die gefundenen Stücke
                print(f"{'':14}{key}:")
                for eintrag in wert:
                    print(f"{'':16}- {eintrag}")
            else:
                print(f"{'':14}{key}: {wert!r}")  # !r zeigt Text in Anführungszeichen
    print(f"{'gesamt':12}{spur['dauer_ms']:7.0f} ms")
    if ende(spur) > spur["dauer_ms"]:
        print(f"{'danach':12}{ende(spur) - spur['dauer_ms']:7.0f} ms  (nach der Antwort)")


if __name__ == "__main__":
    main()
