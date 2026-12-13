"""Wörter zerlegen in OpenSearch: der eingebaute Zerleger mit Wortliste, deutsches BM25.

Freiwillig. Vorher im Ordner der Lektion: docker compose up -d
Aufruf: python mit_opensearch.py zeigen   (Index anlegen, drei Wörter zerlegen)
        python mit_opensearch.py messen   (BM25 ohne und mit Zerleger, 69 Fragen)
"""
import json
import os
import sys

import httpx
from dotenv import load_dotenv

from daten import einbettungstext, lies_testset
from dokument import lade
from messen import DARUEBER, kopf, platz, zeile
from zerlegen import BEISPIELE, wortschatz

INDEX = "handbuch"


def verbinde():
    load_dotenv()
    adresse = os.getenv("OPENSEARCH_URL", "http://127.0.0.1:9200")
    return httpx.Client(base_url=adresse, timeout=30)


def einstellungen(wortliste):
    """Zwei Analyzer für dasselbe Feld: deutsch, und deutsch mit dem Zerleger davor."""
    eigene_filter = {
        "zerlegen": {"type": "dictionary_decompounder", "word_list": wortliste,
                     "min_subword_size": 4, "only_longest_match": True},
        "stopp": {"type": "stop", "stopwords": "_german_"},
        "stamm": {"type": "stemmer", "language": "light_german"},
    }
    kette = ["lowercase", "stopp", "german_normalization", "stamm"]
    mit_zerlegen = ["lowercase", "zerlegen", *kette[1:]]  # erst klein, dann zerlegen
    analyzer = {"deutsch": {"tokenizer": "standard", "filter": kette},
                "zerlegt": {"tokenizer": "standard", "filter": mit_zerlegen}}
    return {
        "settings": {"number_of_shards": 1, "number_of_replicas": 0,
                     "analysis": {"filter": eigene_filter, "analyzer": analyzer}},
        "mappings": {"properties": {"text": {
            "type": "text", "analyzer": "deutsch",  # BM25 ist in OpenSearch der Standard
            "fields": {"zerlegt": {"type": "text", "analyzer": "zerlegt"}}}}},
    }


def bulk(texte):
    """Viele Stücke in einer Anfrage: je Stück eine Befehlszeile und eine Datenzeile."""
    zeilen = []
    for i, text in enumerate(texte):
        zeilen.append(json.dumps({"index": {"_id": str(i)}}))
        zeilen.append(json.dumps({"text": text}, ensure_ascii=False))
    return "\n".join(zeilen) + "\n"


def rangliste(hits, anzahl):
    """Nummern der Treffer in Reihenfolge; Stücke ohne Treffer kommen hinten an."""
    ids = [int(h["_id"]) for h in hits]
    return ids + [i for i in range(anzahl) if i not in ids]


def lege_an(client, texte, wortliste, index=INDEX):
    client.delete(f"/{index}")  # fängt frisch an; fehlt der Index, ist das kein Fehler
    client.put(f"/{index}", json=einstellungen(wortliste)).raise_for_status()
    client.post(f"/{index}/_bulk?refresh=true", content=bulk(texte).encode(),
                headers={"Content-Type": "application/x-ndjson"}).raise_for_status()


def zerlege(client, wort, index=INDEX):
    """Was der Zerleger aus einem Wort macht, ohne Stoppwörter und Stemmer."""
    antwort = client.post(f"/{index}/_analyze", json={
        "tokenizer": "standard", "filter": ["lowercase", "zerlegen"], "text": wort})
    return [t["token"] for t in antwort.json()["tokens"]]


def suche(client, frage, feld, anzahl, index=INDEX):
    antwort = client.post(f"/{index}/_search", json={
        "size": anzahl, "query": {"match": {feld: frage}}})
    return rangliste(antwort.json()["hits"]["hits"], anzahl)


def messen(client, stuecke, fragen, index=INDEX):
    """Platz des richtigen Stücks je Frage, ohne und mit Zerleger."""
    plaetze = {feld: [platz(suche(client, f["frage"], feld, len(stuecke), index), stuecke,
                            set(f["quellen"])) for f in fragen]
               for feld in ("text", "text.zerlegt")}
    return [kopf(DARUEBER), zeile("OpenSearch deutsch", plaetze["text"]),
            zeile("  + Zerleger", plaetze["text.zerlegt"], plaetze["text"])]


def main():
    befehl = (sys.argv[1:] or ["zeigen"])[0]
    client = verbinde()
    stuecke = lade()
    if befehl == "messen":
        for text in messen(client, stuecke, lies_testset()):
            print(text)
        return
    texte = [einbettungstext(s) for s in stuecke]
    wortliste = sorted(wortschatz(texte))  # dieselben 484 Wörter wie in zerlegen.py
    lege_an(client, texte, wortliste)
    print(f"Index {INDEX}: {len(texte)} Stücke, Wortliste mit {len(wortliste)} Wörtern")
    for wort in BEISPIELE:
        print(f"{wort:<22} -> {' + '.join(zerlege(client, wort)[1:]) or 'bleibt ganz'}")


if __name__ == "__main__":
    main()
