"""Musterlösung 3.3: eigene Handnoten mit den Noten des Richters vergleichen."""
import json
import sys
from pathlib import Path

HIER = Path(__file__).parent


def lies(pfad):
    return [json.loads(z) for z in Path(pfad).read_text(encoding="utf-8").splitlines() if z.strip()]


def main():
    hand = lies(sys.argv[1] if len(sys.argv) > 1 else HIER / "loesung-handnoten.jsonl")
    richter = lies(HIER / "beispiel" / "urteile.jsonl")

    abweichungen = []
    print(f"{'Nr.':>4} {'Hand':>7} {'Richter':>8}")
    for h in hand:
        r = richter[h["nr"] - 1]  # Nummer = Zeile im Testset
        diff = max(abs(h["korrekt"] - r["korrekt"]), abs(h["vollstaendig"] - r["vollstaendig"]))
        zeichen = "  <- lesen" if diff >= 2 else ""
        print(f"{h['nr']:>4} {h['korrekt']:>3} {h['vollstaendig']:>3} "
              f"{r['korrekt']:>4} {r['vollstaendig']:>3}{zeichen}")
        if diff >= 2:
            abweichungen.append(h["nr"])
    print(f"\nAbweichung um 2 oder mehr: {len(abweichungen)} von {len(hand)} (Nr. {abweichungen})")


if __name__ == "__main__":
    main()
