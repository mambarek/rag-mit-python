# Lösung 6.1

## 1. Gleiche Frage, zwei Schlüssel

```
uv run python frage.py "Wann kann ich in ein höheres Gehaltsband wechseln?"
uv run python frage.py "Wann kann ich in ein höheres Gehaltsband wechseln?" --schluessel API_KEY_PERSONAL
```

Ergebnis bei mir (qwen3:8b lokal, Temperatur 0, zweimal gleich):

```
Quellen nach 0.3 s:
[1] Weiterbildung und Entwicklung › Mitarbeitergespräch
[2] Weiterbildung und Entwicklung › Mentoring
[3] Arbeitszeit und Arbeitsort › Überstunden
Antwort: Das steht nicht im Handbuch.
```

```
Quellen nach 0.3 s:
[1] Personal: nur für die Personalabteilung › Gehaltsbänder
[2] Weiterbildung und Entwicklung › Mitarbeitergespräch
[3] Weiterbildung und Entwicklung › Mentoring
Antwort: Ein Wechsel in ein höheres Gehaltsband ist einmal im Jahr möglich, jeweils zum 1. April [1].
Beleg:   „Die Gehälter folgen fünf Bändern von P1 bis P5. Ein Wechsel in ein höheres Band ist einmal im Jahr möglich, jeweils zum 1. April.“
```

Die Zeiten in der letzten Zeile schwanken etwas von Lauf zu Lauf.

Woran es liegt: Der Server schlägt in `rolle_aus` nach, zu welcher Rolle der Schlüssel gehört. Mit `API_KEY_ALLE`
sucht er nur in den Stücken der Rolle „alle“. Das Kapitel „Personal“ kommt in der Suche gar nicht vor, darum fehlt es
in den Quellen, und der Assistent sagt ehrlich, dass es nicht im Handbuch steht. Mit `API_KEY_PERSONAL` ist das
Kapitel dabei, wie in 5.2 mit `--rolle personal`. Der Unterschied: Die Rolle wählt jetzt nicht mehr, wer fragt. Wer
nur den Schlüssel für alle hat, kommt an die Gehaltsbänder nicht heran.

## 2. Die Seite `/docs`

Unter `http://localhost:8080/docs` zeigt FastAPI beide Endpoints, `/antwort` und `/stream`, mit den Feldern aus
`Anfrage` und `Ergebnis`. Rechts oben steht „Authorize“, weil `api.py` den Schlüssel mit `APIKeyHeader` liest. Dort
trägst du den Wert von `API_KEY_ALLE` ein, danach schickt die Seite ihn bei jeder Anfrage im Header `X-API-Key` mit.

Ohne Schlüssel antwortet der Server mit 401 und `{"detail": "Not authenticated"}`. Diesen Text schreibt FastAPI
selbst, unsere Funktion `rolle_aus` läuft gar nicht erst. Mit einem falschen Schlüssel kommt unser Text: 401 und
`{"detail": "Unbekannter Schlüssel"}`.

Die Seite lädt ihre Skripte aus dem Internet. Ohne Verbindung bleibt sie leer, die API selbst funktioniert trotzdem.

## 3. Felder in anderer Reihenfolge

`stream_antwort` prüft genau einmal, nämlich in dem Moment, in dem das Feld `antwort` zum ersten Mal auftaucht.
Schreibt das Modell `antwort` zuerst, liefert `from_json` an dieser Stelle zum Beispiel `{"antwort": ""}`: Es gibt
noch kein `im_handbuch` und keine Belege. `teil.get("im_handbuch")` ist `None`, `belegt([], quellen)` ist `False`,
also bricht `break` die Schleife ab. Der Nutzer bekommt „Das steht nicht im Handbuch.“ und kein Wort der
ungeprüften Antwort.

Ich habe das ohne Modell nachgespielt, mit einer erfundenen Ausgabe, die Zeichen für Zeichen hereinkommt:

| Reihenfolge der Felder | Was `/stream` schickt |
|---|---|
| belege, im_handbuch, antwort (wie im Schema) | die Antwort Stück für Stück, am Ende die Belege |
| antwort, belege, im_handbuch | „Das steht nicht im Handbuch.“ |
| belege, antwort, im_handbuch | „Das steht nicht im Handbuch.“ |

Sicher ist der Code also, weil er im Zweifel ablehnt, wie in 5.1. Aber es kostet etwas: Eine richtige Antwort
würde abgelehnt, nur weil die Felder anders geordnet sind. Darum ist es wichtig, dass das Modell sich an die
Reihenfolge im Schema hält. Bei uns tut es das: `messen.py` findet mit und ohne Stream dieselben Antworten, bei allen
86 Testfragen. Wechselst du das Modell oder den Server, lass `messen.py` wieder laufen.
