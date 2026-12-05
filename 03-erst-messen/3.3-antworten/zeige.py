"""Zeigt einzelne Urteile lesbar an: Frage, Antwort, Musterantwort, Noten und Begründung."""
import json
import sys
import textwrap
from pathlib import Path


def zeige(nr, e):
    print(f"Nr. {nr} ({e['art']}): {e['frage']}")
    for name, text in (("Antwort", e["antwort"]), ("Muster", e["musterantwort"])):
        print(textwrap.fill(text, 90, initial_indent=f"  {name}: ", subsequent_indent=" " * 11))
    print(f"  Richter: korrekt {e['korrekt']}, vollständig {e['vollstaendig']}, "
          f"Stichworte {e['stichworte_anteil']:.0%}")
    print(textwrap.fill(e["begruendung"], 90, initial_indent="  Begründung: ",
                        subsequent_indent="  "))
    print()


def main():
    if len(sys.argv) < 3:
        sys.exit("Aufruf: uv run python zeige.py urteile.jsonl 27 62")
    eintraege = Path(sys.argv[1]).read_text(encoding="utf-8").splitlines()
    for nr in map(int, sys.argv[2:]):  # Nummer = Zeile im Testset
        zeige(nr, json.loads(eintraege[nr - 1]))


if __name__ == "__main__":
    main()
