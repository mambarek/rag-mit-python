"""Neu in 5.3, Exkurs: Ein Mensch gibt die Dateien frei, nachdem er sie gelesen hat."""
import hashlib
import json
from pathlib import Path

from laden import HANDBUCH

FREIGABE = Path(__file__).with_name("freigabe.json")


def pruefsumme(datei):
    """SHA-256 über den Inhalt: Ändert sich ein Zeichen, ändert sich die Prüfsumme."""
    return hashlib.sha256(datei.read_bytes()).hexdigest()


def main():
    frei = {datei.name: pruefsumme(datei) for datei in sorted(Path(HANDBUCH).glob("*.md"))}
    FREIGABE.write_text(json.dumps(frei, indent=2), encoding="utf-8")
    print(f"{len(frei)} Dateien freigegeben")


if __name__ == "__main__":
    main()
