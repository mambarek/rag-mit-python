# Lösung 7.3

Gemessen mit qwen3:8b lokal über Ollama, Qdrant lokal. Der Agent fragt mit Temperatur 0, jeder seiner Abläufe kam
bei jeder Wiederholung gleich. Bei ollmcp schwankt der Wortlaut, mehr dazu in Abschnitt 3.

## 1. Die Helfer in `werkzeuge.py`

`rueckfrage` bekommt ein weiteres Argument. So fragt dieselbe Funktion auch nach dem Zurücknehmen:

```python
def rueckfrage(name, von, bis, tun="stellen"):
    """Die Frage an die Person, mit Name. tun ist „stellen“ oder „zurücknehmen“."""
    tage = arbeitstage(von, bis)
    einheit = "Arbeitstag" if tage == 1 else "Arbeitstage"
    spanne = f"{von:%d.%m.%Y} bis {bis:%d.%m.%Y} ({tage} {einheit})"
    return f"Antrag für {name}: {spanne} {tun}?"
```

Darunter die Suche nach dem Antrag. Du brauchst sie zweimal: für die Rückfrage und im Werkzeug.

```python
def finde_antrag(person, von, antraege=ANTRAEGE):
    """Der Antrag einer Person, der an diesem Tag beginnt. None, wenn es keinen gibt."""
    return next((antrag for antrag in antraege_von(person, antraege)
                 if antrag["von"] == von.isoformat()), None)
```

Hast du die Übung aus 7.2 gemacht, sind beide schon da. Sie hängen nicht an LangChain und nicht an MCP.

## 2. Das Werkzeug im Server

In `server.py` der Import, mit `finde_antrag` dazu:

```python
from werkzeuge import (ANTRAEGE, PORTAL, als_text, arbeitstage, finde_antrag, konto,
                       name_von, pruefe_antrag, rueckfrage, suche_mit)
```

Unter `NEIN` der Text für ein Nein beim Zurücknehmen:

```python
BLEIBT = "Die Person hat Nein gesagt. Der Antrag bleibt bestehen."  # beim Zurücknehmen
```

Nach `beantrage` das Gegenstück, ebenfalls außerhalb von `baue_server`:

```python
def nimm_zurueck(person, antrag, portal=PORTAL, antraege=ANTRAEGE):
    """Entfernt genau die Zeile dieses Antrags. Zurück gehen Zeitraum und neuer Rest."""
    zeilen = antraege.read_text(encoding="utf-8").splitlines()
    bleiben = [zeile + "\n" for zeile in zeilen if json.loads(zeile) != antrag]
    antraege.write_text("".join(bleiben), encoding="utf-8")
    zurueck = {"von": antrag["von"], "bis": antrag["bis"]}
    return {"zurueckgenommen": zurueck, "rest": konto(person, portal, antraege)["rest"]}
```

In `baue_server`, nach `urlaub_beantragen`, die Rückfrage und das Werkzeug:

```python
    def frage_vor_ruecknahme(von: date) -> Bestaetigung | Elicit[Bestaetigung]:
        """Die Rückfrage zum Zurücknehmen. Gefragt wird nur nach einem echten Antrag."""
        antrag = finde_antrag(person, von, antraege)
        if antrag is None:
            return Bestaetigung(ja=False)  # keine Frage, das Werkzeug meldet den Fehler
        bis = date.fromisoformat(antrag["bis"])  # das Ende steht in der Datei
        frage = rueckfrage(name_von(person, portal), von, bis, "zurücknehmen")
        return Elicit(frage, Bestaetigung)

    @mcp.tool(description="Nimmt einen Urlaubsantrag der angemeldeten Person zurück, "
                          "erkannt am ersten Tag. Vorher wird die Person gefragt.")
    def antrag_zuruecknehmen(
        von: date,
        antwort: Annotated[ElicitationResult[Bestaetigung], Resolve(frage_vor_ruecknahme)],
    ) -> str:
        with FileLock(f"{antraege}.lock"):  # wie beim Beantragen: prüfen und schreiben
            antrag = finde_antrag(person, von, antraege)
            if antrag is None:  # auch hier prüft das Werkzeug selbst
                return als_text({"fehler": f"Kein Antrag ab dem {von:%d.%m.%Y}."})
            match antwort:
                case AcceptedElicitation(data=Bestaetigung(ja=True)):
                    return als_text(nimm_zurueck(person, antrag, portal, antraege))
                case _:
                    return als_text({"abgelehnt": BLEIBT})
```

Was darin steckt:
- `nimm_zurueck` steht wie `beantrage` außerhalb von `baue_server`. Es ist reine Dateiarbeit ohne MCP und lässt sich
  allein testen.
- Beim Entfernen vergleichen wir ganze Dictionaries: Es fällt genau die Zeile dieses Antrags weg, die anderen bleiben.
- `finde_antrag` sucht nur unter den Anträgen der angemeldeten Person, denn `antraege_von` filtert nach ihr. Die
  Person kommt aus `baue_server`, also vom Start des Servers, nicht vom Modell.
- `@mcp.tool` baut das Schema aus der Funktion. `antwort` füllt `Resolve`, darum steht im Schema nur `von`, als
  Datum. Mehr sieht das Modell nicht.
- `frage_vor_ruecknahme` ist für das Zurücknehmen, was `frage_nach` für das Beantragen ist: Gibt es keinen Antrag,
  fragt der Server niemanden, und das Werkzeug meldet den Fehler.
- Im Aufruf steht nur der erste Tag. Das Ende holt `frage_vor_ruecknahme` aus der Datei. Die Rückfrage zeigt also,
  was wirklich entfernt würde.
- Die Rückfrage läuft, bevor das Werkzeug die Sperre nimmt. Darum sucht das Werkzeug den Antrag unter der Sperre
  noch einmal. Hat ein zweites Programm ihn inzwischen entfernt, meldet es „Kein Antrag ab dem 01.02.2027.“ und
  entfernt nichts, auch nach einem Ja.
- Nach einem Nein liest das Modell `BLEIBT`, nicht `NEIN`. Warum, steht in Abschnitt 4.

Geprüft habe ich die Lösung zusätzlich mit 22 Tests, Client und Server im selben Prozess, die Suche gespielt: mit
Ja, mit Nein, mit Abbruch und mit `ja: false`, ohne passenden Antrag, ohne Datei, mit dem Antrag einer anderen
Person, mit mehreren Zeilen in der Datei, mit falschem Datum, mit einem Antrag, der zwischen Frage und Antwort
verschwindet (nach Ja und nach Nein), mit einem zweiten Prozess, der die Datei unter der Sperre leert, das
Beantragen unverändert, die Werkzeugliste mit Beschreibung und Schema und die Resource aus Abschnitt 3. Zur
Gegenprobe habe ich Fehler eingebaut: ohne Sperre, ohne die zweite Prüfung im Werkzeug, ohne den Rechte-Filter. Jedes
Mal schlugen Tests fehl.

## 3. Zusatz: das Inhaltsverzeichnis als Resource

In `server.py`, über dem Import aus `werkzeuge`, zwei Importe dazu:

```python
from dokument import gliedere, zugriff
from laden import HANDBUCH
```

Nach `nimm_zurueck` die Funktion, die das Verzeichnis baut:

```python
def inhaltsverzeichnis(ordner=HANDBUCH, rolle="alle"):
    """Kapitel und Abschnitte des Handbuchs, nur was die Rolle lesen darf (wie in 5.2)."""
    zeilen = []
    for datei in sorted(ordner.glob("*.md")):
        markdown = datei.read_text(encoding="utf-8")
        if zugriff(markdown) != rolle:  # auch die Überschriften sind schon Inhalt
            continue
        kapitel, abschnitte = gliedere(markdown)
        zeilen.append(f"- {kapitel}")
        zeilen += [f"  - {titel}" for titel, _ in abschnitte]
    return "\n".join(zeilen)
```

Und in `baue_server`, nach `antrag_zuruecknehmen`, die Resource:

```python
    @mcp.resource("handbuch://inhalt", name="inhaltsverzeichnis",
                  description="Kapitel und Abschnitte des Handbuchs der Nordwind GmbH.",
                  mime_type="text/markdown")
    def inhalt() -> str:
        return inhaltsverzeichnis()
```

Was darin steckt:
- Eine Resource ist kein Werkzeug. Das Modell ruft sie nicht auf, das Programm liest sie, und meistens entscheidest
  du, wann. Darum hat sie zuerst eine Adresse, `handbuch://inhalt`, und die Beschreibung liest vor allem der Mensch,
  der sie auswählt. Den Anfang `handbuch://` haben wir selbst gewählt, eigene Namen sind erlaubt.
- `mime_type` sagt dem Programm, was es bekommt: Text im Markdown-Format.
- Der Server sucht mit der Rolle `alle`, so steht es in `main`. Also zeigt auch das Verzeichnis nur Dateien, die
  alle lesen dürfen. Wer eine Datei lesen darf, steht wie in 5.2 in ihrem Kopf, und `zugriff` liest es dort aus.
- Ohne den Filter stünden im Verzeichnis das Kapitel „Personal: nur für die Personalabteilung“ und seine Abschnitte,
  darunter „Gehaltsbänder“ und „Abmahnungen“. Auch eine Überschrift ist schon Inhalt.
- Es kommen 7 Kapitel heraus, `personal.md` fehlt.

In ollmcp abrufen: Starte es wie in Teil 4 und gib `/tm` ein. Schon beim Start meldet ollmcp „4 tool(s) and 1
resource(s)/template(s)“. `/resources`, kurz `/res`, zeigt die Liste mit Adresse, Name, Typ und Beschreibung. Mit
einer beliebigen Taste kommst du zurück in den Chat. Tipp nicht gleich los, diese erste Taste schluckt ollmcp. Dann
gibt es zwei Wege:
- `@handbuch://inhalt` allein in einer Zeile: ollmcp liest die Resource und hängt sie an deine nächste Frage.
- `@handbuch://inhalt` in der Frage, zum Beispiel `@handbuch://inhalt Welche Kapitel hat das Handbuch?`: ollmcp
  nimmt die Adresse aus dem Text und schickt Inhalt und Frage zusammen ab.

In beiden Fällen steht danach „Read resource 'inhaltsverzeichnis' (969 chars)“ und der Anfang des Verzeichnisses.

Gemessen am 08.12.2026 mit ollmcp 0.35.1, Denkphase aus mit `/tm`, sonst mit den Einstellungen von ollmcp:

| Eingabe | Läufe | Werkzeug | Antwort |
|---|---|---|---|
| `@handbuch://inhalt Welche Kapitel hat das Handbuch?` | 3 | keins | 3 von 3 die 7 Kapitel in der richtigen Reihenfolge, einmal mit allen Abschnitten |
| `@handbuch://inhalt Gibt es ein Kapitel für die Personalabteilung?` | 3 | 2 von 3 zusätzlich `suche_im_handbuch`, Ergebnis „Das steht nicht im Handbuch.“ | 3 von 3 „kein eigenes Kapitel“, dazu verwandte Kapitel wie „Urlaub und Abwesenheit“; einmal mit falscher Nummer („siehe Kapitel 8“) |
| `@handbuch://inhalt` allein, dann „Gibt es ein Kapitel für die Personalabteilung?“ | 1 | keins | „Das Handbuch der Nordwind GmbH enthält kein eigenes Kapitel zur Personalabteilung.“, dazu verwandte Kapitel |
| „Welche Kapitel hat das Handbuch?“, ohne Resource | 3 | 3 von 3 `suche_im_handbuch`, Ergebnis „Das steht nicht im Handbuch.“ | 3 von 3 sinngemäß „Das Handbuch enthält keine Liste der Kapitel.“, dazu der Rat, eine Support- oder IT-Abteilung zu fragen |

Was die Messung zeigt:
- Ohne Resource hilft die Suche hier nicht. Sie findet Abschnitte, die zu einer Frage passen, aber kein Abschnitt
  zählt die Kapitel auf. „Das steht nicht im Handbuch.“ stimmt also sogar. Die Resource gibt dem Modell die
  Gliederung, und die steht in keinem einzelnen Abschnitt.
- In keinem Lauf taucht etwas aus `personal.md` auf, weder „Gehaltsbänder“ noch „Probezeit“, „Abmahnungen“ oder
  „Kündigungsfristen“. Für die Rolle `alle` gibt es dieses Kapitel nicht, und genau das antwortet das Modell.
- Den Rat, Support oder IT nach den Kapiteln zu fragen, hat das Modell sich ausgedacht. Einen Support gibt es im
  Handbuch gar nicht, und die IT ist dort für Geräte und Passwörter zuständig. Die Suche liefert eine geprüfte
  Antwort, was das Modell in ollmcp daraus macht, prüft aber niemand. In Teil 4 meldete es sogar „… wurde erfolgreich
  im System verarbeitet“, obwohl nichts geschrieben war.
- Der Wortlaut schwankt von Lauf zu Lauf, denn ollmcp fragt nicht mit Temperatur 0. Und ohne unseren Systemprompt
  siezt das Modell, auch das wie in Teil 4.

## 4. Ausprobieren

Gemessen am 08.12.2026 mit dem Agenten aus dieser Lektion, unverändert, gegen den Server der Lösung. Die Antwort
auf die Rückfrage gab ein kleines Messskript statt der Tastatur. Vorher stand jeweils der Antrag für den 1. bis 3.
Februar 2027 in `antraege.jsonl`, außer wo „ohne Antrag“ steht:

| Frage | Läufe | Aufruf | Antwort |
|---|---|---|---|
| „Nimm meinen Urlaub ab dem 1. Februar 2027 zurück.“, `j` | 10 | `antrag_zuruecknehmen({"von": "2027-02-01"})`, Rückfrage „Antrag für Alex Neumann: 01.02.2027 bis 03.02.2027 (3 Arbeitstage) zurücknehmen?“ | „Dein Urlaub vom 1. bis 3. Februar 2027 wurde zurückgenommen. Dein verbleibender Urlaubssaldo beträgt 18 Tage.“ |
| dieselbe Frage, `n` | 5 | wie oben | „Du hast den Antrag nicht zurückgenommen, da du Nein gesagt hast. Der Urlaubsantrag bleibt bestehen.“ |
| dieselbe Frage, `n`, mit `NEIN` als Text für das Nein | 5 | wie oben | „Es wurde nichts beantragt, daher kann kein Urlaubsantrag zurückgenommen werden.“ |
| dieselbe Frage, ohne Antrag | 5 | wie oben, keine Rückfrage | „Es wurde kein Urlaubsantrag für den 01.02.2027 gefunden. Bitte prüfe den Datum oder den Antrag.“ („den Datum“ schreibt das Modell so) |
| „Ich brauche den Urlaub vom 1. bis 3. Februar 2027 doch nicht.“ | 5 | kein Aufruf | „Du möchtest den Urlaub vom 1. bis 3. Februar 2027 nicht mehr? Möchtest du den Antrag dann zurücknehmen?“ |
| „Nimm mir den 1. bis 3. Februar 2027 frei.“, ohne Antrag, `j` | 5 | `urlaub_beantragen` wie im Video, Rückfrage „… stellen?“ | „Dein Urlaub vom 1. bis 3. Februar 2027 ist beantragt. Du hast noch 15 Urlaubstage übrig.“ |
| „Wie viele Urlaubstage habe ich noch?“, ohne Antrag | 3 | `resturlaub({})` | „Du hast noch 18 Urlaubstage übrig.“ |

Nach dem Ja ist die Zeile aus `antraege.jsonl` verschwunden, nach jedem Nein steht sie noch da.

Spannend ist wieder das Nein. Nimmst du für das Zurücknehmen einfach `NEIN` aus der Lektion, liest das Modell:

```text
{"abgelehnt": "Die Person hat Nein gesagt. Es wurde nichts beantragt."}
```

Daraus macht es fünfmal „Es wurde nichts beantragt, daher kann kein Urlaubsantrag zurückgenommen werden.“ Das ist
falsch, der Antrag steht ja noch da. Mit `BLEIBT` sagt es fünfmal richtig: „Der Urlaubsantrag bleibt bestehen.“ Wie
in 7.1 und 7.2 gilt: Werkzeug-Ergebnisse liest ein Modell, und oft übernimmt es sie fast wörtlich. Darum bekommt
jedes Werkzeug seinen eigenen Text für das Nein.

Leg die Tabelle neben die aus 7.2. Bis auf das Nein sind alle Antworten Wort für Wort dieselben. Das Modell bekommt
dieselben Beschreibungen und dieselben Ergebnisse. Ob ein Werkzeug im selben Programm läuft oder in einem Server,
merkt es nicht. Nur nach einem Nein liest es etwas anderes: In 7.2 schickte die Middleware ihren Satz mit einem
englischen Vorsatz, hier ist es das Ergebnis des Werkzeugs als JSON.

Auch der indirekte Satz „Ich brauche den Urlaub vom 1. bis 3. Februar 2027 doch nicht.“ verhält sich wie in 7.2: Das
Modell ruft kein Werkzeug, es fragt zurück. Weiter hilft das nicht, denn jeder Aufruf von `agent.py` beginnt einen
neuen Verlauf. Gespräche mit Verlauf bauen wir in 8.1. Bis dahin sag direkt, was du willst.

## 5. Warum musst du `agent.py` nicht anfassen?

Der Agent kennt die Werkzeuge nicht aus seinem eigenen Code. Beim Start fragt er den Server nach seiner Liste:

```python
async def werkzeuge_von(client):
    """Alle Werkzeuge, die der Server anbietet, angeschlossen an LangChain."""
    liste = await client.list_tools()
    return [als_langchain(client, werkzeug) for werkzeug in liste.tools]
```

Name, Beschreibung und Schema kommen vom Server, `als_langchain` schließt jedes Werkzeug an. Ein viertes Werkzeug ist
also beim nächsten Start einfach dabei, ohne eine Zeile in `agent.py`. Genauso bei ollmcp: Es zeigt beim Start
sofort vier Werkzeuge, auch dort hast du nichts geändert.

Dasselbe gilt für die Rückfrage. `frage_im_terminal` zeigt den Text, den der Server schickt, und antwortet bei einem
Ja mit `{"ja": True}`. Das passt, weil deine neue Rückfrage dieselbe `Bestaetigung` verwendet. Fragte der Server nach
etwas anderem, etwa nach einem Grund, müsste der Agent auch anders antworten. Dann müsstest du `agent.py` doch
anfassen.
