"""Zeigt Einzelfälle aus antworten.jsonl: Frage, neue Antwort und Belege."""
import json
import sys
from pathlib import Path

from assistent import NICHT_DA

HIER = Path(__file__).parent


def main():
    art = sys.argv[1] if len(sys.argv) > 1 else "ähnlich"
    zeilen = (HIER / "antworten.jsonl").read_text(encoding="utf-8").splitlines()
    for e in map(json.loads, zeilen):
        if e["art"] == art and e["neu"] != NICHT_DA:
            print(e["frage"])
            print(f"  Antwort: {e['neu']}")
            for b in e["belege"]:
                print(f"  Beleg:   „{b}“")


if __name__ == "__main__":
    main()
