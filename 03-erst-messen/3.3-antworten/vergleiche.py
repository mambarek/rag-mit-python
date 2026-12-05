"""Vergleicht zwei Richterläufe über dieselben Antworten: Mittelwerte, gekippte Urteile."""
import json
import sys
from pathlib import Path


def lies(pfad):
    return [json.loads(z) for z in Path(pfad).read_text(encoding="utf-8").splitlines()]


def main():
    if len(sys.argv) != 3:
        sys.exit("Aufruf: uv run python vergleiche.py alt.jsonl neu.jsonl")
    alt, neu = lies(sys.argv[1]), lies(sys.argv[2])
    for name, lauf in (("alt", alt), ("neu", neu)):
        k = sum(e["korrekt"] for e in lauf) / len(lauf)
        v = sum(e["vollstaendig"] for e in lauf) / len(lauf)
        print(f"{name}: korrekt {k:.2f}  vollständig {v:.2f}")

    besser, schlechter = [], []
    for nr, (a, n) in enumerate(zip(alt, neu), 1):
        diff = (n["korrekt"] + n["vollstaendig"]) - (a["korrekt"] + a["vollstaendig"])
        if diff:
            (besser if diff > 0 else schlechter).append(nr)
    print(f"besser: {len(besser)}  schlechter: {len(schlechter)}  "
          f"gleich: {len(alt) - len(besser) - len(schlechter)}")
    print("besser bei Nr.", *besser)
    print("schlechter bei Nr.", *schlechter)


if __name__ == "__main__":
    main()
