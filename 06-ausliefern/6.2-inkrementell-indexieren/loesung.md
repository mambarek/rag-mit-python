# Lösung 6.2

Gemessen mit qwen3:8b lokal, bge-m3, Qdrant lokal. Die Antworten des Modells können bei dir anders formuliert sein.

## 1. Der Fehler

Nach der Änderung zeigt `indexieren.py` „1 neu, 1 gelöscht, 46 unverändert“. Der laufende Server antwortet auf die
Frage aber nur mit `Internal Server Error`. In seinem Terminal steht `500 Internal Server Error` und darüber:

```
  File ".../hybrid.py", line 35, in dicht
    werte[platz[p.id]] = p.score  # ein verbotener Treffer wäre hier ein KeyError
KeyError: '25c2b7a3-994b-5681-817b-497d86f2ec18'
```

Woran es liegt: Der Server hat beim Start die Stücke geladen und ihre IDs berechnet, dazu den BM25-Index. In Qdrant
steht jetzt das neue Stück mit 400 Euro, und seine ID kennt der Server nicht. Mit den Positions-IDs aus 6.1 wäre das
still schiefgegangen: Das geänderte Stück behält seine Nummer, der Server nimmt dazu seinen alten Text, und die
Antwort hieße weiter 300 Euro. Ein Fehler ist hier besser als eine falsche Antwort.

## 2. Der Endpoint `/neu-laden`

In `api.py`, nach den anderen Endpoints:

```python
@app.post("/neu-laden")
def neu_laden(rolle: str = Depends(rolle_aus)) -> dict[str, int]:
    """Nach indexieren.py: Stücke, IDs und BM25 neu, die Modelle bleiben geladen."""
    for r, darf in ROLLEN.items():
        alt = assistenten[r].suche
        assistenten[r].suche = Suche(alt.client, alt.modell, darf)
    return {r: len(a.suche.stuecke) for r, a in assistenten.items()}
```

`Suche(...)` lädt die Stücke neu, berechnet die IDs mit `kennung` und baut BM25 neu auf, wie beim Start. Client und
Embedding-Modell nehmen wir aus der alten Suche, darum wird kein Modell neu geladen.

Ergebnis bei mir:

```
{"alle":42,"personal":46}
```

42 Stücke für alle, 46 für die Personalabteilung (dazu die 4 aus `personal.md`). Das eine Stück in Quarantäne
durchsucht niemand. `/neu-laden` brauchte etwa 5 ms, ein Neustart des Servers dauert etwa 14 s. Danach, ohne
Neustart:

```
Antwort: Der Zuschuss für Stuhl und Schreibtisch beträgt 400 Euro. [1]
Beleg:   „Du bestellst sie wie einen Laptop über das Ticketsystem. Für Stuhl und Schreibtisch gibt es einmalig einen Zuschuss von 400 Euro gegen Beleg.“
erstes Wort nach 1.9 s, fertig nach 2.5 s
```

Nach `git checkout`, `pruefen.py`, `indexieren.py` und `/neu-laden` antwortet der Server wieder mit 300 Euro.

## 3. Wer darf neu laden?

Mit `rolle_aus` darf jeder neu laden, der irgendeinen Schlüssel hat. Bei uns kostet das 5 ms. Bei einem großen
Handbuch liest der Server dabei aber alle Stücke und baut BM25 neu auf, und wer `/neu-laden` in einer Schleife
aufruft, bremst alle anderen aus. Außerdem ist neu laden keine Frage an das Handbuch, sondern Wartung. Darum
gehört es nicht zu einer Rolle.

Vorschlag: ein eigener Schlüssel `API_KEY_WARTUNG` in `.env`, erzeugt wie die anderen, und eine eigene Prüfung:

```python
def wartung(key: str = Depends(schluessel)):
    """Neu laden darf nur, wer den Schlüssel für die Wartung hat, keine Rolle."""
    erwartet = os.environ.get("API_KEY_WARTUNG", "")
    if not (erwartet and secrets.compare_digest(key, erwartet)):
        raise HTTPException(status_code=403, detail="Nur mit dem Schlüssel für die Wartung")


@app.post("/neu-laden", dependencies=[Depends(wartung)])
def neu_laden() -> dict[str, int]:
    ...  # wie oben
```

`dependencies=[...]` heißt: FastAPI ruft `wartung` vor dem Endpoint auf, braucht aber kein Ergebnis davon. Ergebnis
bei mir: mit `API_KEY_ALLE` 403 und „Nur mit dem Schlüssel für die Wartung“, mit `API_KEY_WARTUNG` 200. Umgekehrt
gehört der Wartungsschlüssel zu keiner Rolle, `/antwort` und `/stream` lehnen ihn mit 401 ab. Wer warten darf, darf
damit noch keine Gehaltsbänder lesen.

## 4. Modell oder Regel wechseln

Der Fingerabdruck sieht nur die Payload. Wechselst du das Embedding-Modell, bleiben alle IDs gleich, und
`indexieren.py` meldet „0 neu, 0 gelöscht, 47 unverändert“. In Qdrant stehen dann weiter die Vektoren des alten
Modells, die Fragen werden aber mit dem neuen eingebettet. Hat das neue Modell eine andere Länge der Vektoren, lehnt
Qdrant die Suche ab; hat es dieselbe Länge, sucht es ohne Fehler, aber schlecht. Genauso bei `pruefen.py`: Das
Gedächtnis kennt jeden Text und prüft mit der neuen Regel nichts.

Lösung: Was das Ergebnis bestimmt, gehört mit in den Fingerabdruck. In `indexieren.py`:

```python
MODELL = "BAAI/bge-m3"


def kennung(stueck):
    """Die ID eines Stücks: Fingerabdruck von Modell und Payload."""
    inhalt = json.dumps(payload(stueck), ensure_ascii=False, sort_keys=True)
    return fingerabdruck(f"{MODELL}\n{inhalt}")
```

und in `main` `SentenceTransformer(MODELL)`. `hybrid.py` holt sich `kennung` aus `indexieren.py`, rechnet also
automatisch mit. Gegen die Sammlung von heute ergibt das „47 neu, 47 gelöscht“ (geprüft mit `vergleiche`): Ein
Wechsel des Modells macht einmal alles neu, danach geht es wieder inkrementell weiter.

In `pruefen.py` entsprechend für das Gedächtnis:

```python
def merkzeichen(text):
    """Fingerabdruck für das Gedächtnis: Sprachmodell, Regel und Text."""
    return fingerabdruck(f"{os.environ['LLM_MODEL']}\n{REGEL}\n{text}")
```

und in `main` überall `merkzeichen(s.text)` statt `fingerabdruck(s.text)`. Nach einer neuen Regel prüft das Modell
dann einmal alle 47 Stücke. Die alten Einträge bleiben in `gedaechtnis.json` liegen; das schadet nicht, du kannst
die Datei aber auch einfach löschen.

Ein anderer Weg für das Embedding-Modell: den Modellnamen in den Namen der Sammlung schreiben, zum Beispiel
`handbuch-bge-m3`. Dann entsteht für ein neues Modell eine neue Sammlung, und die alte bleibt, bis du umgestellt
hast.
