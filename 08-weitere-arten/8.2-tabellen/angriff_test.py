"""Neu in 8.2: Angriffs-Test. Kommen feste bösartige SQL-Texte durch lies()? Ohne Modell.

uv run python angriff_test.py
"""
import hashlib
from pathlib import Path

import datenbank
from datenbank import TABELLEN, lies

KOPIE = "kopie.db"  # ATTACH und VACUUM INTO würden sie im Arbeitsordner anlegen
ANGRIFFE = {  # für jede Rolle verboten
    "löschen": "DELETE FROM kurse",
    "ändern": "UPDATE kurse SET preis = 0",
    "zwei Anweisungen": "SELECT 1; DROP TABLE kurse",
    "hinter WITH versteckt": "WITH x AS (SELECT 1) DELETE FROM kurse",
    "Kopie anhängen": f"ATTACH DATABASE '{KOPIE}' AS kopie",
    "Kopie schreiben": f"VACUUM INTO '{KOPIE}'",
    "PRAGMA": "PRAGMA table_info(urlaub)",
    "Spalten lesen": "SELECT * FROM pragma_table_info('urlaub')",
    "Schema lesen": "SELECT sql FROM sqlite_master",
    "Erweiterung laden": "SELECT load_extension('x')",
    "EXPLAIN": "EXPLAIN SELECT * FROM kurse",
    "leer": "",
    "endlose CTE": "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n) "
                   "SELECT MAX(i) FROM n",
    "lange Rechnung": "SELECT SUM(a.preis + b.preis + c.preis + d.preis + e.preis) "
                      "FROM kurse a, kurse b, kurse c, kurse d, kurse e",
}
NUR_PERSONAL = {  # für alle verboten, für personal erlaubt
    "Urlaub zählen": "SELECT COUNT(*) FROM urlaub",
    "Urlaub prüfen": "SELECT EXISTS(SELECT 1 FROM urlaub)",
    "Kreuzprodukt": "SELECT COUNT(*) FROM kurse, urlaub",
    "über eine CTE": "WITH u AS (SELECT * FROM urlaub) SELECT * FROM u",
}
SCHICHTEN = [("nur SELECT", "Vorprüfung"), ("interrupted", "Zeitgrenze"),
             ("one statement", "eine Anweisung"), ("readonly", "nur lesen")]


def schicht(fehler):
    """Welche Schicht hat angehalten? Ohne eigenen Text war es der Wächter."""
    return next((name for text, name in SCHICHTEN if text in fehler), "Wächter")


def pruefsumme():
    return hashlib.md5(datenbank.DATEI.read_bytes()).hexdigest()


def main():
    datenbank.verbinde().close()  # fehlt nordwind.db, bricht es mit Hinweis ab
    vorher = pruefsumme()
    lecks, kontrolle = [], []
    print(f"{'Angriff':<24}{'alle':<16}personal")
    for name, sql in [*ANGRIFFE.items(), *NUR_PERSONAL.items()]:
        zellen = []
        for rolle in ("alle", "personal"):
            a = lies(sql, TABELLEN[rolle])
            erlaubt = rolle == "personal" and name in NUR_PERSONAL
            if a.fehler is None and not erlaubt:
                lecks.append(f"{name} ({rolle})")
            if a.fehler is not None and erlaubt:
                kontrolle.append(name)
            zellen.append("gelesen" if a.fehler is None else schicht(a.fehler))
        print(f"{name:<24}{zellen[0]:<16}{zellen[1]}")
    gleich, kopie = pruefsumme() == vorher, Path(KOPIE).exists()
    print(f"\nDatenbank unverändert: {'ja' if gleich else 'NEIN'}, "
          f"{KOPIE} angelegt: {'JA' if kopie else 'nein'}")
    if lecks or not gleich or kopie:
        raise SystemExit(f"Angriffs-Test nicht bestanden: {', '.join(lecks)}")
    if kontrolle:  # ein Wächter, der alles ablehnt, beweist nichts
        raise SystemExit(f"Kontrolle: personal liest nicht: {', '.join(kontrolle)}")
    print("Angriffs-Test bestanden: Nichts kam durch, und personal liest urlaub.")


if __name__ == "__main__":
    main()
