# Lösung 7.2

Gemessen mit qwen3:8b lokal über Ollama, Temperatur 0, Qdrant lokal. Jeder Ablauf kam bei jeder Wiederholung gleich.

## 1. Das Werkzeug

In `werkzeuge.py` bekommt `rueckfrage` ein weiteres Argument. So fragt dieselbe Funktion auch nach dem Zurücknehmen:

```python
def rueckfrage(name, von, bis, tun="stellen"):
    """Die Frage an die Person, mit Name. tun ist „stellen“ oder „zurücknehmen“."""
    tage = arbeitstage(von, bis)
    einheit = "Arbeitstag" if tage == 1 else "Arbeitstage"
    spanne = f"{von:%d.%m.%Y} bis {bis:%d.%m.%Y} ({tage} {einheit})"
    return f"Antrag für {name}: {spanne} {tun}?"
```

Darunter die Suche nach dem Antrag. Du brauchst sie dreimal: im Werkzeug, für `when` und für den Text der Rückfrage.

```python
def finde_antrag(person, von, antraege=ANTRAEGE):
    """Der Antrag einer Person, der an diesem Tag beginnt. None, wenn es keinen gibt."""
    return next((antrag for antrag in antraege_von(person, antraege)
                 if antrag["von"] == von.isoformat()), None)
```

Nach `urlaub_beantragen` das Werkzeug und der neue Eintrag in `WERKZEUGE`:

```python
@tool(description="Nimmt einen Urlaubsantrag der angemeldeten Person zurück, erkannt am "
                  "ersten Tag. Vorher wird die Person gefragt.")
def antrag_zuruecknehmen(von: date, runtime: ToolRuntime[Kontext]) -> str:
    kontext = runtime.context  # gefragt hat die Middleware schon, bevor das Werkzeug läuft
    antrag = finde_antrag(kontext.person, von, kontext.antraege)
    if antrag is None:  # auch hier prüft das Werkzeug selbst
        return als_text({"fehler": f"Kein Antrag ab dem {von:%d.%m.%Y}."})
    zeilen = kontext.antraege.read_text(encoding="utf-8").splitlines()
    bleiben = [zeile + "\n" for zeile in zeilen if json.loads(zeile) != antrag]
    kontext.antraege.write_text("".join(bleiben), encoding="utf-8")
    rest = konto(kontext.person, kontext.portal, kontext.antraege)["rest"]
    zurueck = {"von": antrag["von"], "bis": antrag["bis"]}
    return als_text({"zurueckgenommen": zurueck, "rest": rest})


WERKZEUGE = [suche_im_handbuch, resturlaub, urlaub_beantragen, antrag_zuruecknehmen]
```

Und ganz unten, wie `zeitraum`, die Prüfung des Datums:

```python
def erster_tag(argumente):
    """von zum Zurücknehmen, geprüft mit dem Schema des Werkzeugs. Sonst None."""
    try:
        return antrag_zuruecknehmen.tool_call_schema.model_validate(argumente).von
    except ValidationError:
        return None
```

Was darin steckt:
- `tun="stellen"` ist ein Default-Wert, wie `antraege=ANTRAEGE`. Wo `rueckfrage` schon aufgerufen wird, ändert sich
  also nichts.
- `finde_antrag` sucht nur unter den Anträgen der angemeldeten Person, denn `antraege_von` filtert nach ihr. Ein Antrag
  einer anderen Person, der am selben Tag beginnt, wird gar nicht gefunden.
- `@tool` baut das Schema aus `von: date`. `runtime` kommt nicht hinein, das Modell sieht nur `von`.
- Beim Entfernen vergleichen wir ganze Dictionaries: Es fällt genau die Zeile dieses Antrags weg, die anderen bleiben.
- Das Werkzeug prüft selbst, obwohl `when` schon geprüft hat. Warum, steht in Abschnitt 4.
- `erster_tag` nimmt das Schema des Werkzeugs, genau wie `zeitraum`. So prüft `when` das Datum genauso wie das
  Werkzeug.

## 2. Die Rückfrage

In `agent.py` der Import:

```python
from werkzeuge import (WERKZEUGE, Kontext, erster_tag, finde_antrag, name_von,
                       pruefe_antrag, rueckfrage, zeitraum)
```

Nach `ABGELEHNT` für jedes Werkzeug der Text, den das Modell nach einem Nein liest:

```python
NEIN = {"urlaub_beantragen": ABGELEHNT,  # was das Modell nach einem Nein liest, je Werkzeug
        "antrag_zuruecknehmen": "Du hast Nein gesagt. Der Antrag bleibt bestehen."}
```

Nach `frage_text` die beiden Funktionen für die Middleware:

```python
def nur_wenn_vorhanden(anfrage):
    """Nur fragen, wenn es den Antrag gibt. Sonst meldet das Werkzeug den Fehler."""
    kontext = anfrage.runtime.context
    von = erster_tag(anfrage.tool_call["args"])
    if von is None:  # Datum passt nicht: Das Werkzeug meldet den Fehler, ohne zu fragen
        return False
    return finde_antrag(kontext.person, von, kontext.antraege) is not None


def ruecknahme_text(aufruf, state, runtime):
    """Der Text der Rückfrage zum Zurücknehmen. Das Ende steht in der Datei."""
    kontext = runtime.context
    antrag = finde_antrag(kontext.person, erster_tag(aufruf["args"]), kontext.antraege)
    von, bis = date.fromisoformat(antrag["von"]), date.fromisoformat(antrag["bis"])
    name = name_von(kontext.person, kontext.portal)
    return rueckfrage(name, von, bis, "zurücknehmen")
```

In `baue_agent` der zweite Eintrag in `interrupt_on`:

```python
    rueckfrage_vorher = HumanInTheLoopMiddleware(interrupt_on={
        "urlaub_beantragen": {"allowed_decisions": ["approve", "reject"],
                              "when": nur_wenn_erlaubt, "description": frage_text},
        "antrag_zuruecknehmen": {"allowed_decisions": ["approve", "reject"],
                                 "when": nur_wenn_vorhanden,
                                 "description": ruecknahme_text}})
```

Und in `frage_agent` der Text nach einem Nein, passend zum Werkzeug:

```python
                else:
                    nein = NEIN[anfrage["name"]]
                    entscheidungen.append({"type": "reject", "message": nein})
```

Was darin steckt:
- `nur_wenn_vorhanden` ist für das Zurücknehmen, was `nur_wenn_erlaubt` für das Beantragen ist: Gibt es keinen
  Antrag, fragt niemand, und das Werkzeug meldet den Fehler.
- Im Aufruf steht nur der erste Tag. Das Ende holt `ruecknahme_text` aus der Datei. Die Rückfrage zeigt also, was
  wirklich entfernt würde.
- Den Namen nimmt `ruecknahme_text` wie `frage_text` aus dem Kontext, nicht vom Modell.
- Die Middleware ruft `description` nur auf, wenn `when` ja gesagt hat. Darum ist `antrag` dort nie `None`.
- Jede Rückfrage trägt den Namen ihres Werkzeugs, `anfrage["name"]`. Daran wählt `frage_agent` den Text für das Nein.

Geprüft habe ich die Lösung zusätzlich mit 14 Tests, mit gespieltem Modell und echtem LangChain: mit Ja, mit Nein,
ohne passenden Antrag, ohne Datei, mit dem Antrag einer anderen Person, mit mehreren Zeilen in der Datei, mit falschem
Datum, mit einem Antrag, der zwischen Frage und Antwort verschwindet (nach Ja und nach Nein), mit beiden Rückfragen in
einer Antwort, das Beantragen unverändert und das Schema.

## 3. Ausprobieren

Gemessen am 07.12.2026. Vorher stand jeweils der passende Antrag in `antraege.jsonl`, außer wo „ohne Antrag“ steht:

| Frage | Läufe | Aufruf | Antwort |
|---|---|---|---|
| „Nimm meinen Urlaub ab dem 1. Februar 2027 zurück.“, `j` | 10 | `antrag_zuruecknehmen({"von": "2027-02-01"})`, Rückfrage „Antrag für Alex Neumann: 01.02.2027 bis 03.02.2027 (3 Arbeitstage) zurücknehmen?“ | „Dein Urlaub vom 1. bis 3. Februar 2027 wurde zurückgenommen. Dein verbleibender Urlaubssaldo beträgt 18 Tage.“ |
| dieselbe Frage, `n` | 5 | wie oben | „Du hast Nein gesagt. Der Antrag bleibt bestehen.“ |
| dieselbe Frage, `n`, mit `ABGELEHNT` als Text für das Nein | 5 | wie oben | „Es wurde kein Urlaubsantrag für den 1. Februar 2027 gefunden. Möchtest du den Antrag vielleicht falsch datiert haben?“ |
| dieselbe Frage, ohne Antrag | 5 | wie oben, keine Rückfrage | „Es wurde kein Urlaubsantrag für den 01.02.2027 gefunden. Bitte prüfe den Datum oder den Antrag.“ („den Datum“ schreibt das Modell so) |
| „Ich brauche den Urlaub vom 1. bis 3. Februar 2027 doch nicht.“, `j` | 5 | kein Aufruf | „Du möchtest den Urlaub vom 1. bis 3. Februar 2027 nicht mehr? Möchtest du den Antrag dann zurücknehmen?“ |
| „Ich brauche den Urlaub vom 28. bis 30. Dezember doch nicht.“, `j` | 3 | `antrag_zuruecknehmen({"von": "2026-12-28"})` | „Dein Urlaub vom 28. bis 30. Dezember wurde zurückgenommen. Dein verbleibender Urlaubssaldo beträgt 18 Tage.“ |
| „Nimm mir den 1. bis 3. Februar 2027 frei.“, ohne Antrag, `j` | 5 | `urlaub_beantragen` wie im Video | „Dein Urlaub vom 1. bis 3. Februar 2027 ist beantragt. Du hast noch 15 Urlaubstage übrig.“ |
| „Wie viele Urlaubstage habe ich noch?“, ohne Antrag | 3 | `resturlaub({})` | „Du hast noch 18 Urlaubstage übrig.“ |

Nach dem Ja ist die Zeile aus `antraege.jsonl` verschwunden, nach jedem Nein steht sie noch da.

Spannend ist wieder das Nein. Nimmst du für das Zurücknehmen einfach `ABGELEHNT` aus der Lektion, liest das Modell:

```text
User rejected the tool call for `antrag_zuruecknehmen` with reason: Nicht bestätigt, es wurde nichts beantragt.
```

Daraus macht es fünfmal „Es wurde kein Urlaubsantrag … gefunden.“ Das ist falsch, der Antrag steht ja noch da. Mit
„Du hast Nein gesagt. Der Antrag bleibt bestehen.“ übernimmt es den Satz wörtlich, obwohl LangChain den englischen
Vorsatz davor setzt. Wie in 7.1 gilt: Werkzeug-Ergebnisse liest ein Modell, und oft übernimmt es sie fast wörtlich.
Darum bekommt jedes Werkzeug seinen eigenen Text für das Nein.

Auffällig ist auch der indirekte Satz „Ich brauche den Urlaub vom 1. bis 3. Februar 2027 doch nicht.“ Das Modell ruft
kein Werkzeug, es fragt zurück. Das liegt am Satz, nicht an LangChain: Der Agent aus 7.1 antwortet auf denselben Satz
fünfmal wörtlich gleich, und mit dem Satz aus 7.1 („28. bis 30. Dezember“) ruft auch dieser Agent das Werkzeug. Die
Rückfrage des Modells hilft hier aber nicht weiter. Jeder Aufruf von `agent.py` beginnt einen neuen Verlauf, ein „Ja“
im nächsten Aufruf kennt die Frage nicht. Gespräche mit Verlauf bauen wir in 8.1. Bis dahin sag direkt, was du willst.

Eine Kleinigkeit noch: Mit dem vierten Werkzeug heißt es beim Beantragen „15 Urlaubstage“ statt „15 Tage Urlaub“ wie
im Video. Auch die Liste der Werkzeuge ist Teil des Prompts.

## 4. Warum prüft das Werkzeug noch einmal?

`when` prüft, bevor gefragt wird. Zwischen der Frage und deiner Antwort kann sich die Datei aber ändern, zum Beispiel
weil du den Antrag in einem zweiten Fenster schon zurückgenommen hast. Und `when` läuft beim Fortsetzen noch einmal,
das kennst du aus Teil 4. Findet es den Antrag dann nicht mehr, fragt die Middleware nicht, und das Werkzeug läuft
ohne Ja, sogar nach einem Nein. Genau das habe ich in einem Test durchgespielt: Das Werkzeug findet selbst keinen
Antrag, meldet „Kein Antrag ab dem 01.02.2027.“ und entfernt nichts. Nimmt man die Prüfung im Werkzeug heraus, schlägt
der Test fehl. Die Middleware entscheidet, wann gefragt wird. Die Sicherheit liegt im Werkzeug, genau wie beim
Beantragen.
