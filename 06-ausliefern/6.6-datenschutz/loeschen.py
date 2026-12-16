"""Neu in 6.6: Auskunft und Löschen. Sucht an den Orten, die das Skript kennt, und nennt
die übrigen.

    uv run python loeschen.py --anlass DS-2026-017             nur zählen (Inventur)
    uv run python loeschen.py --anlass DS-2026-017 --loeschen  löschen, neu zählen

Die Suchbegriffe fragt das Skript ab; als Argument stünden sie in der Historie des
Terminals.
Zum Löschen muss die API gestoppt sein.
"""
import argparse
import json
import socket
from datetime import datetime
from pathlib import Path

from indexieren import verbinde
from spur import oeffne, schreibe_neu

HIER = Path(__file__).parent
SPUREN = {"Spuren 6.6": HIER / "spuren.jsonl",  # die API aus 6.5 lief zuerst
          "Spuren 6.5": HIER.parent / "6.5-kosten-latenz-caching" / "spuren.jsonl"}
CACHE = "antwort_cache"
HANDBUCH = "handbuch"
PROTOKOLL = HIER / "loeschprotokoll.jsonl"
OFFEN = [  # Orte, die das Skript nicht erreicht: nennen statt verschweigen
    "Snapshots von Qdrant",
    "Backups von Qdrant und von spuren.jsonl",
    "Modellserver: der Prompt im Speicher, neuere Versionen auch auf der Platte",
    "Log des Servers: Adresse und Pfad, mit Zeitstempel des Betriebs dem Trace zuzuordnen",
    "Langfuse, falls genutzt (6.4)",
    "Spuren anderer Lektionen, etwa 6.3 und 6.4",
    "Caches anderer Werkzeuge, etwa werkzeuge_cache/ aus 6.5",
    "Historie des Terminals",
]


def begriffe(eingabe):
    return [b.strip() for b in eingabe.split(",") if b.strip()]


def trifft(text, begriffe):
    """Steht einer der Begriffe im Text? Ohne Unterschied von Groß und klein."""
    return any(b.casefold() in text.casefold() for b in begriffe)


def texte(wert):
    """Alle Texte eines Traces, ohne die Schlüssel: Sonst träfe „Grund“ jede Zeile."""
    if isinstance(wert, str):
        yield wert
    elif isinstance(wert, (list, dict)):
        for w in wert.values() if isinstance(wert, dict) else wert:
            yield from texte(w)


def trifft_zeile(zeile, begriffe):
    try:
        inhalt = " ".join(texte(json.loads(zeile)))
    except ValueError:
        inhalt = zeile  # unlesbar: im Zweifel die ganze Zeile durchsuchen
    return trifft(inhalt, begriffe)


def zeilen_mit(pfad, begriffe):
    if not pfad.exists():
        return 0
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    return sum(trifft_zeile(z, begriffe) for z in zeilen)


def spuren_ohne(pfad, begriffe):
    """Schreibt die Datei ohne die Traces mit einem Begriff neu. Gibt die Zahl zurück."""
    if not pfad.exists():
        return 0
    zeilen = pfad.read_text(encoding="utf-8").splitlines()
    bleiben = [z for z in zeilen if not trifft_zeile(z, begriffe)]
    schreibe_neu(pfad, bleiben)
    return len(zeilen) - len(bleiben)


def punkte_mit(client, sammlung, felder, begriffe):
    """Liest alle Punkte ohne Vektoren und zählt, in welchen ein Begriff steht."""
    if not client.collection_exists(sammlung):
        return 0
    zahl, weiter = 0, None
    while True:
        punkte, weiter = client.scroll(sammlung, limit=256, offset=weiter,
                                       with_payload=felder, with_vectors=False)
        zahl += sum(trifft(" ".join(str(p.payload.get(f, "")) for f in felder), begriffe)
                    for p in punkte)
        if weiter is None:
            return zahl


def inventur(client, begriffe):
    zahlen = {ort: zeilen_mit(pfad, begriffe) for ort, pfad in SPUREN.items()}
    zahlen["Antwort-Cache"] = punkte_mit(client, CACHE, ["frage", "antwort", "belege"],
                                         begriffe)
    zahlen["Handbuch (nur zählen)"] = punkte_mit(client, HANDBUCH, ["herkunft", "text"],
                                                 begriffe)
    return zahlen


def loesche(client, begriffe):
    """Spuren ohne die Treffer, den Cache ganz: Nur so ist der Text aus allen Dateien von
    Qdrant. Das Handbuch ändert man an der Quelle und gleicht ab wie in 6.2."""
    for pfad in SPUREN.values():
        spuren_ohne(pfad, begriffe)
    if client.collection_exists(CACHE):
        client.delete_collection(CACHE)  # die API legt sie beim nächsten Start neu an


def snapshots(client):
    zahl = len(client.list_full_snapshots())
    for sammlung in (CACHE, HANDBUCH):
        if client.collection_exists(sammlung):
            zahl += len(client.list_snapshots(sammlung))
    return zahl


def api_laeuft(port=8080):
    with socket.socket() as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def protokolliere(anlass, vorher, nachher, offen, jetzt=None):
    """Belegt die Löschung: wann, warum, wie viel an welchem Ort. Ohne die Suchbegriffe,
    sonst stünden die Daten gleich wieder in einer Datei."""
    zeit = (jetzt or datetime.now()).isoformat(timespec="seconds")
    eintrag = {"zeit": zeit, "anlass": anlass, "vorher": vorher, "nachher": nachher,
               "offen": offen}
    with oeffne(PROTOKOLL, "a") as datei:
        datei.write(json.dumps(eintrag, ensure_ascii=False) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--anlass", required=True, help="Zeichen der Anfrage")
    parser.add_argument("--loeschen", action="store_true")
    args = parser.parse_args()
    if args.loeschen and api_laeuft():
        raise SystemExit("Die API läuft noch (Port 8080). Erst stoppen, dann löschen.")
    suche = begriffe(input("Suchbegriffe, durch Komma getrennt: "))
    if not suche:
        raise SystemExit("Keine Suchbegriffe.")
    client = verbinde()
    vorher = inventur(client, suche)
    offen = [f"{OFFEN[0]}: {snapshots(client)}"] + OFFEN[1:]
    if not args.loeschen:
        print(f"{'Ort':<24}{'Treffer':>7}")
        for ort, zahl in vorher.items():
            print(f"{ort:<24}{zahl:>7}")
        return
    if api_laeuft():  # noch einmal: Sie könnte während der Eingabe gestartet worden sein
        raise SystemExit("Die API läuft noch (Port 8080). Erst stoppen, dann löschen.")
    loesche(client, suche)
    nachher = inventur(client, suche)
    print(f"{'Ort':<24}{'vorher':>7}{'nachher':>9}")
    for ort in vorher:
        print(f"{ort:<24}{vorher[ort]:>7}{nachher[ort]:>9}")
    print("Offen, bitte selbst prüfen:")
    for ort in offen:
        print(f"- {ort}")
    protokolliere(args.anlass, vorher, nachher, offen)
    print(f"Protokoll: {PROTOKOLL.name} (ohne Suchbegriffe)")


if __name__ == "__main__":
    main()
