"""Alle Läufe aus dem Protokoll als Tabelle."""
import json
from pathlib import Path

PROTOKOLL = Path(__file__).with_name("experimente.jsonl")


def lies_protokoll():
    """Alle Läufe, der älteste zuerst."""
    zeilen = PROTOKOLL.read_text(encoding="utf-8").splitlines()
    return [json.loads(z) for z in zeilen if z.strip()]


def main():
    print(f"{'Name':<16}{'Gewicht':>8}{'Kandidaten':>12}{'Treffer@1':>11}{'MRR':>7}"
          f"  Testset   Zeit")
    for lauf in lies_protokoll():
        e = lauf["einstellungen"]
        print(f"{lauf['name']:<16}{e['gewicht']:>8.1f}{e['kandidaten']:>12}"
              f"{lauf['treffer1']:>11.2f}{lauf['mrr']:>7.2f}"
              f"  {lauf['testset']}  {lauf['zeit']}")


if __name__ == "__main__":
    main()
