# Lösung 7.1

Gemessen mit qwen3:8b lokal über Ollama, Temperatur 0, Qdrant lokal. Jeder Ablauf kam bei jeder Wiederholung gleich.

## 1. Das Werkzeug

In `werkzeuge.py` nach `AntragArgumente` das Modell für das Argument:

```python
class RuecknahmeArgumente(BaseModel):
    model_config = ConfigDict(extra="forbid")
    von: date  # ein Antrag ist am ersten Tag erkennbar, er überschneidet sich mit keinem
```

In `WERKZEUGE` als vierter Eintrag:

```python
    beschreibe("antrag_zuruecknehmen", "Nimmt einen Urlaubsantrag der angemeldeten Person "
               "zurück, erkannt am ersten Tag. Vorher wird die Person gefragt.",
               RuecknahmeArgumente),
```

Im Dictionary von `aufrufen`:

```python
                     "urlaub_beantragen": (self.urlaub_beantragen, AntragArgumente),
                     "antrag_zuruecknehmen": (self.antrag_zuruecknehmen,
                                              RuecknahmeArgumente)}
```

Und im `Werkzeugkasten` nach `urlaub_beantragen` die Methode:

```python
    def antrag_zuruecknehmen(self, von):
        """Erst prüfen, dann fragen. Entfernt wird nur nach einem Ja."""
        antrag = next((a for a in antraege_von(self.person, self.antraege)
                       if a["von"] == von.isoformat()), None)  # None, wenn keiner passt
        if antrag is None:
            return {"fehler": f"Kein Antrag ab dem {von:%d.%m.%Y}."}
        bis = date.fromisoformat(antrag["bis"])
        if not self.bestaetige(f"Antrag {von:%d.%m.%Y} bis {bis:%d.%m.%Y} zurücknehmen?"):
            return {"abgelehnt": "Du hast Nein gesagt. Der Antrag bleibt bestehen."}
        zeilen = self.antraege.read_text(encoding="utf-8").splitlines()
        bleiben = [zeile + "\n" for zeile in zeilen if json.loads(zeile) != antrag]
        self.antraege.write_text("".join(bleiben), encoding="utf-8")
        rest = konto(self.person, self.portal, self.antraege)["rest"]
        zurueck = {"von": antrag["von"], "bis": antrag["bis"]}
        return {"zurueckgenommen": zurueck, "rest": rest}
```

`agent.py` bleibt, wie es ist: Es schickt `WERKZEUGE` mit, also kennt das Modell das neue Werkzeug sofort.

Was darin steckt:
- `next` holt das erste Element aus dem Generator. Passt keiner, gibt es den Default zurück, hier `None`.
- `antraege_von` filtert nach der angemeldeten Person. Ein Antrag einer anderen Person, der am selben Tag beginnt,
  wird also gar nicht gefunden.
- Die Rückfrage baut unser Code aus dem gefundenen Antrag, nicht aus einem Text des Modells.
- Beim Entfernen vergleichen wir ganze Dictionaries: Es fällt genau die Zeile dieses Antrags weg, die Anträge der
  anderen bleiben. `write_text` schreibt die Datei danach neu.

Geprüft habe ich die Lösung zusätzlich mit sieben Tests: mit Ja, mit Nein, ohne passenden Antrag, mit dem Antrag einer
anderen Person, mit mehreren Zeilen in der Datei und das Schema ohne Argument `person`.

## 2. Ausprobieren

Gemessen am 07.12.2026, mit einem Antrag vom 28. bis 30.12.2026 in `antraege.jsonl`:

| Frage | Läufe | Aufruf | Antwort |
|---|---|---|---|
| „Nimm meinen Urlaub ab dem 28. Dezember zurück.“, `j` | 10 | `antrag_zuruecknehmen({"von":"2026-12-28"})` | „Dein Urlaub vom 28. bis 30. Dezember wurde zurückgenommen. Dein verbleibender Urlaubssaldo beträgt 18 Tage.“ |
| dieselbe Frage, `n` | 5 | wie oben | „Dein Antrag bleibt bestehen, da du Nein gesagt hast.“ |
| „Ich brauche den Urlaub vom 28. bis 30. Dezember doch nicht.“, `j` | 5 | wie oben | wie bei der ersten Frage |
| „Nimm meinen Urlaub ab dem 28. Dezember zurück.“, ohne Antrag in der Datei | 5 | wie oben, keine Rückfrage | „Es gibt keinen Urlaubsantrag ab dem 28. Dezember. Möchtest du einen anderen Antrag zurücknehmen?“ |
| „Nimm mir den 28. bis 30. Dezember frei.“, mit vier Werkzeugen | 5 | `urlaub_beantragen` wie im Video | „Dein Urlaub vom 28. bis 30. Dezember ist beantragt. Du hast noch 15 Tage Urlaub übrig.“ |

Nach dem Ja ist die Zeile aus `antraege.jsonl` verschwunden, nach dem Nein steht sie noch da.

Spannend ist das Nein. Mein erster Text dafür war „Nicht bestätigt, der Antrag bleibt.“ Daraus hat das Modell
fünfmal gemacht: „Der Antrag bleibt nicht bestätigt. Du kannst den Urlaub nicht zurücknehmen. Bitte prüfe, ob der
Antrag bereits genehmigt wurde.“ Das ist falsch, der Urlaub ließe sich sehr wohl zurücknehmen. Mit „Du hast Nein
gesagt. Der Antrag bleibt bestehen.“ stimmt die Antwort. Merk dir: Werkzeug-Ergebnisse liest ein Modell, und oft
übernimmt es sie fast wörtlich. Schreib sie eindeutig, am besten so, wie die Antwort klingen soll.

## 3. Warum reicht die Beschreibung nicht?

Die Beschreibung ist eine Bitte an das Modell. Ob es sich daran hält, ist nicht sicher. In Teil 3 hat es sogar eine
klare Anweisung im Systemprompt übergangen. Und aus 5.3 weißt du, dass ein Text im Handbuch versuchen kann, das
Modell zu steuern. Darum hat unser Werkzeug gar kein Argument `person`, und `antraege_von` filtert im Code. So kann
das Modell fremde Anträge weder sehen noch zurücknehmen, egal was es sich wünscht. Sicherheit gehört in den Code,
genau wie die Person, die Regeln und die Rückfrage im Video.
