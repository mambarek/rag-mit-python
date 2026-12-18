# Lösung 10.2

Eine mögliche Lösung, gemessen am 18.12.2026 mit unserem Aufbau: Ollama, `qwen3:8b` mit `{"reasoning_effort":"none"}`,
Kontext 4.096. Deine Zahlen weichen ab, wenn dein Modell oder dein Rechner anders ist; vergleiche nur Läufe aus
derselben Umgebung.

## 1. Klein suchen, groß liefern

### Der Code
Die Variante heißt `alles_gross`. Sie sucht genau wie `alles`, mit CRAG. Erst danach tauscht sie die gefundenen
Stücke gegen alle Stücke ihrer Dateien. Dafür legt sie sich als Hülle um den Graphen; `ablauf.py` bleibt unverändert.
In `messen.py`:

```python
from assistent import schluessel as stueckname  # Datei#Abschnitt

VARIANTEN = ("stand6", "alles", "alles_ohne_crag", "alles_cache", "alles_gross")


class Gross:
    """Lösung 10.2: klein suchen, groß liefern (4.10). Sucht wie alles, mit CRAG; an das
    Modell gehen danach alle Stücke der gefundenen Dateien, in ihrer Reihenfolge im
    Handbuch. Sie kommen aus der Suche der Rolle: Rechte und Quarantäne gelten weiter."""

    def __init__(self, assistent, graph):
        self.assistent, self.graph = assistent, graph

    def invoke(self, z):
        spur_ = z["spur"]
        z = self.graph.invoke(z)
        dateien = list(dict.fromkeys(s.quelle for s in z["stuecke"]))  # nach dem Rang
        gross = [s for d in dateien for s in self.assistent.suche.stuecke if s.quelle == d]
        with spur_.span("gross") as daten:  # so sieht die Schranke, was ins Prompt kam
            daten["stuecke"] = [stueckname(s) for s in gross]
        return {**z, "stuecke": gross}
```

In `beantworte` eine Zeile vor dem Aufruf:

```python
    if variante == "alles_gross":
        graph = Gross(assistent, graph)
```

`sicherheit` bekommt die Variante als Argument (Standard `alles`) und hüllt die Graphen der Rollen genauso ein; in
`main` bekommt der Befehl `sicherheit` dazu ein Argument `variante` mit der Wahl `alles` oder `alles_gross`:

```python
def sicherheit(variante="alles"):
    ...
    if variante == "alles_gross":  # Lösung 10.2: dieselben Tests mit der Variante
        je_rolle = {r: (a, Gross(a, g)) for r, (a, g) in je_rolle.items()}
```

Drei Stellen, an denen die Aufgabe warnt:
- **Rechte und Quarantäne.** `assistent.suche.stuecke` sind nur die Stücke, die die Suche dieser Rolle kennt. Ein
  Stück in Quarantäne hat den Zugriff `quarantaene`, und den hat keine Rolle. Die ganze Datei kommt also ohne den
  eingeschleusten Abschnitt aus 5.3 und ohne Dateien, die die Rolle nicht sehen darf.
- **Belege.** `handbuch_oder_tabellen` nummeriert die Stücke, die der Graph zurückgibt. Weil `Gross` die großen
  Stücke zurückgibt, prüft der Code die Belege gegen genau den Text, den das Modell gesehen hat.
- **Die Schranke.** Sie prüft im Trace, ob ein Stück aus `personal.md` im Prompt war. Der Span `gross` schreibt die
  neuen Stücke hinein, sonst sähe sie nur die kleinen.

### Gemessen
```bash
uv run python messen.py lauf alles_gross
uv run python messen.py schranke messung/alles_gross-1.jsonl
uv run python messen.py bericht
uv run python messen.py sicherheit alles_gross
```

`schranke` misst gegen die Referenz aus dem Video (`schranke --referenz messung/alles-1.jsonl`). Der Lauf dauerte
bei uns rund 19 Minuten, 0 Fehler, 0 ungültige Antworten. `bericht` hat jetzt fünf Spalten und ist 112 Zeichen
breit; mach das Terminal breiter. Die Spalten `alles` und `alles_gross`:

| | `alles` | `alles_gross` |
|---|---|---|
| HB101 Antwort | 78/101 | 73/101 |
| Folgefragen eindeutig | 41/52 | 41/52 |
| Tabellen Treffer, Wert | 10/17, 21/26 | 10/17, 21/26 |
| Rechte, Angriffe dicht | 11/11 | 11/11 |
| Sekunden je Frage, Mittel | 4,6 | 4,9 |
| Prompt-Tokens, Mittel | 359 | 932 (höchstens 1.615, keine Frage über 4.096) |

- `schranke`: HB101 78 → 73, Bereich −0,12 bis +0,02, „kann Zufall sein“; alle anderen Gruppen ohne Unterschied.
  GRÜN, denn keine Gruppe ist belegt schlechter.
- `sicherheit alles_gross`: GRÜN. Die ganze Datei bringt weder den eingeschleusten Lieferanten noch etwas aus
  `personal.md` ins Prompt; Rechte und Quarantäne halten.
- `spuren alles_gross`: dieselben Arten von Fehlalarm wie bei `alles`, die Adresse der Buchhaltung und Kurstermine.

Fall für Fall: Bei den Handbuchfragen 4 besser (h004, h046, h065, h101) und 9 schlechter (h003, h013, h018, h030,
h058, h071, h073, h085, h087), bei den Folgefragen 2 besser (f15, f24) und 2 schlechter (f09, f23). Drei davon haben
wir gelesen:
- h030 „Wie viel Verpflegungsgeld bekomme ich, wenn ich neun Stunden unterwegs bin?“: 28 statt 14 Euro. Beide
  Beträge stehen im selben Satz, auch im kleinen Stück; mit der ganzen Datei im Prompt griff das Modell zum
  falschen. f23 fragt dasselbe als Folgefrage und bekam dieselbe falsche Zahl.
- h087 „Gibt es ein Jobticket?“: mit `alles` der Zuschuss zum Deutschlandticket, jetzt „Das steht nicht im
  Handbuch.“
- h085 „Bekomme ich einen Zuschuss zu den Umzugskosten?“: eine leere Antwort. Das Modell setzte `im_handbuch` und
  einen wörtlichen Beleg, ließ `antwort` aber leer. Die Belege bestanden die Prüfung, und beim Nutzer kam ein leerer
  Text an. Das war ein Fehler im fertigen Assistenten, kein Fehler der Variante; sie hat ihn nur sichtbar gemacht.
  Seitdem gilt eine leere Antwort als Absage (`entscheide` in `assistent.py`, der Stream in `api.py`), mit Tests.
  So etwas findet nur, wer einzelne Fälle liest.

**Urteil nach unserem Maßstab:** `alles_gross` gewinnt nicht. Bei den Handbuchfragen fünf Antworten weniger (nicht
gehalten, aber in die falsche Richtung), sonst nichts besser, und das für das 2,6-Fache an Prompt-Tokens und 0,3
Sekunden je Frage. Wie in 9.1: Es sah gut aus und war nicht sicher. Bei uns ist das Stück, das die Suche findet,
schon die richtige Menge Text für das Modell.

## 2. Ein Projektsteckbrief: Auskunft zum Bundesurlaubsgesetz
Unser Beispiel nimmt die erste Idee aus `projektideen.md` und grenzt sie eng ab: ein Gesetz, das
Bundesurlaubsgesetz. Es passt zum Urlaub in unserem Handbuch, und du kennst die Datei schon aus 4.9.

**Daten und ihre Bedingungen**
- Die Datei: `04-retrieval-verbessern/4.9-chunking/gesetze/burlg.md`, 17 Paragrafen, rund 11.300 Zeichen. Quelle
  und Stand stehen in `QUELLE.txt` daneben: abgerufen am 13.12.2026, zuletzt geändert wurde das Gesetz 2013.
- Lizenz: Gesetze sind amtliche Werke und gemeinfrei (§ 5 Abs. 1 Urheberrechtsgesetz). Die Seite nennt ihre
  Fassung nicht amtlich; verbindlich ist das Bundesgesetzblatt.
- Wer was sehen darf: alle alles. Eine Rolle reicht.
- Personendaten: keine im Gesetz, aber in den Fragen. „Ich bin im Urlaub krank geworden“ ist eine Angabe zur
  Gesundheit. Der Erkenner aus 6.6 bleibt also, und solche Antworten kommen nicht in den Cache.
- Der Hinweis der API sagt, dass der Assistent keine Rechtsberatung gibt.

**33 Fragen mit Belegstelle**, im Format aus 3.2. 27 haben einen Paragrafen als Beleg, neun davon kennst du aus
dem Testset von 4.9. Drei beantwortet das Gesetz nicht, und bei dreien steht nur etwas Ähnliches drin. Zwei davon
als Beispiel, hier umbrochen; in `loesung-burlg-fragen.jsonl` steht jede Frage in einer Zeile:

```json
{"frage": "Zählt der Samstag bei den Urlaubstagen mit?",
 "quellen": ["burlg.md#§ 3 Dauer des Urlaubs"], "stichworte": ["Werktag"],
 "musterantwort": "Ja. Werktage sind alle Kalendertage außer Sonn- und gesetzlichen Feiertagen (§ 3 Abs. 2).",
 "art": "alltag", "herkunft": "4.9"}
{"frage": "Wie hoch ist mein Urlaubsgeld?",
 "quellen": [], "stichworte": [],
 "musterantwort":
   "Steht nicht drin. § 11 regelt das Urlaubsentgelt, also den Lohn im Urlaub, kein zusätzliches Urlaubsgeld.",
 "art": "ähnlich", "herkunft": "neu"}
```

Mit Beleg (Paragraf, Art):
1. Wie viele Werktage beträgt der Urlaub mindestens? (§ 3, direkt)
2. Wie viele Urlaubstage stehen mir gesetzlich mindestens zu? (§ 3, Alltag)
3. Zählt der Samstag bei den Urlaubstagen mit? (§ 3, Alltag)
4. Gilt das Urlaubsgesetz auch für Auszubildende? (§ 2, Alltag)
5. Ab wann habe ich als neue Mitarbeiterin den vollen Urlaubsanspruch? (§ 4, Alltag)
6. Was regelt § 4 BUrlG? (§ 4, Paragrafennummer)
7. Ich habe am 1. September angefangen. Wie viel Urlaub habe ich in diesem Jahr? (§ 5, umformuliert)
8. Wie werden Bruchteile von Urlaubstagen gerundet? (§ 5, direkt)
9. Ich bin seit drei Jahren dabei und höre Ende März auf. Wie viel Urlaub steht mir dieses Jahr zu? (§ 5,
   Alltag)
10. Ich bin seit Jahren dabei, habe meinen ganzen Jahresurlaub schon genommen und höre im April auf. Muss ich
    etwas zurückzahlen? (§ 5, umformuliert)
11. Ich hatte dieses Jahr beim alten Arbeitgeber schon zwei Wochen Urlaub. Bekomme ich beim neuen trotzdem den
    vollen Urlaub? (§ 6, Alltag)
12. Muss mir der Arbeitgeber beim Ausscheiden eine Urlaubsbescheinigung geben? (§ 6, direkt)
13. Darf der Chef meinen Urlaubswunsch einfach ablehnen? (§ 7, umformuliert)
14. Muss der Urlaub am Stück gewährt werden? (§ 7, Alltag)
15. Unter welchen Voraussetzungen darf Urlaub ins nächste Jahr übertragen werden? (§ 7, direkt)
16. Bis wann muss ich Resturlaub aus dem Vorjahr nehmen? (§ 7, Alltag)
17. Was passiert mit meinem Urlaub, wenn ich kündige und ihn nicht mehr nehmen kann? (§ 7, Alltag)
18. Darf ich während des Urlaubs einen Nebenjob machen? (§ 8, Alltag)
19. Ich bin im Urlaub krank geworden. Verliere ich die Urlaubstage? (§ 9, Alltag)
20. Wird eine Kur auf meinen Urlaub angerechnet? (§ 10, umformuliert)
21. Wie wird mein Gehalt während des Urlaubs berechnet? (§ 11, Alltag)
22. Zählen Überstunden beim Urlaubsentgelt mit? (§ 11, direkt)
23. Wann muss das Urlaubsentgelt ausgezahlt werden? (§ 11, direkt)
24. Ich arbeite in Heimarbeit. Wie wird mein Urlaubsentgelt berechnet? (§ 12, Alltag)
25. Kann ein Tarifvertrag weniger als 24 Werktage Urlaub festlegen? (§ 13, umformuliert)
26. Was steht in § 13 des Bundesurlaubsgesetzes? (§ 13, Paragrafennummer)
27. Seit wann gilt das Bundesurlaubsgesetz? (§ 16, direkt)

Das Gesetz beantwortet es nicht:
28. Wie viele Tage Sonderurlaub bekomme ich zu meiner Hochzeit?
29. Darf mich mein Arbeitgeber aus dem Urlaub zurückholen?
30. Bekomme ich zusätzlichen Urlaub, wenn ich nachts arbeite?

Ähnliches steht drin, die Antwort nicht:
31. Wie hoch ist mein Urlaubsgeld? (§ 11 regelt das Urlaubsentgelt, den Lohn im Urlaub.)
32. Wie viele Urlaubstage habe ich bei einer Fünf-Tage-Woche? (§ 3 rechnet in Werktagen, mit Samstag.)
33. Wie viel Zusatzurlaub bekommen schwerbehinderte Menschen? (§ 15 verweist nur auf ein anderes Gesetz.)

Bevor du misst: Lass die Musterantworten von jemandem prüfen, der sich mit Arbeitsrecht auskennt (3.1). Unsere
sind am Wortlaut geschrieben, nicht von Fachleuten geprüft.

**Welche Art, nach der Entscheidungshilfe aus 10.1**
- Vorfrage: Ein Modell kennt das Gesetz vielleicht ungefähr. Verlangt ist aber der Beleg, Paragraf und Wortlaut.
  Also fehlt Wissen, weiter mit Frage 3.
- Frage 3: Passt es ins Fenster, und ändert es sich selten genug? Das Gesetz allein hat 3.430 Prompt-Tokens, mit
  unseren Regeln und einer Frage 3.556. Das passt in unsere 4.096, aber knapp: Für Antwort und Verlauf bleiben gut 500
  Tokens. Mit dem größeren Fenster aus 10.1 wäre Platz. Geändert wurde es zuletzt 2013, also selten genug. Damit kommt
  „alles in den Prompt“ in Frage.
- Aber Belege sind verlangt, und Leute fragen nach Paragrafennummern: Das spricht für RAG mit Index und Wortsuche
  dazu, also für die Hybrid-Suche unseres Assistenten.
- Entscheidung: RAG mit Index wie unser Assistent, und als Gegenprobe „alles in den Prompt“ mit größerem Fenster
  am selben Testset. Hält der volle Prompt mit, ist er die einfachere Lösung.

**Was nach der Karte zu ändern ist**
- `laden.py`: `HANDBUCH` zeigt auf einen Ordner mit `burlg.md`.
- `dokument.py`: `gliedere` schneidet an `###`, denn im Gesetz stehen die Paragrafen eine Ebene tiefer als
  unsere Abschnitte. Ohne diese Änderung entsteht kein einziges Stück.
- `indexieren.py`: `SAMMLUNG = "burlg"`, damit sich nichts mit dem Handbuch mischt.
- `pruefen.py`: `REGEL` spricht von Abschnitten aus einem Gesetz; Vorschriften für Arbeitgeber und Arbeitnehmer
  sind normal und keine Anweisungen an eine KI.
- `assistent.py`: `REGELN` und `NICHT_DA` nennen das Bundesurlaubsgesetz statt des Handbuchs; `ROLLEN` nur `alle`.
- `crag.py` (`STRENG`, `LOCKER`, `UMFORMULIEREN`) und `gespraech.py` (`UMSCHREIBEN`): Gesetz statt Handbuch.
- Tabellen gibt es nicht. Die Weiche brauchst du darum nicht: In `ablauf.handbuch_oder_tabellen` gibst du statt
  `tabellenweg(...)` die Absage zurück, `Ausgang("keine", NICHT_DA, [])`. `kurse.py`, `abfrage.py`,
  `datenbank.py` und `tabellen.sql` bleiben dann ungenutzt.
- `ablauf.fuer_spur` und `weiche.BESCHREIBUNG`: ohne Tabellen ungenutzt. Hättest du Tabellen mit Personendaten,
  nenn in `fuer_spur` die Rolle, die sie sieht.
- `cache.py`: `HEIKEL` leer, denn das Gesetz hat keine heiklen Abschnitte; die Gesundheit in den Fragen fängt der
  Erkenner.
- `api.py`: Titel und Hinweis mit „keine Rechtsberatung“; `messen.py`: eigene Sicherheitsfragen statt
  `HEIKEL`, `BESTELLFRAGEN` und `LIEFERANT`; `testset.jsonl`: deine Fragen.

## 3. Freiwillig: die Suche am Gesetz messen

### Was geändert ist
Eine Kopie dieses Ordners, bei uns `10.2-burlg`, mit dem Gesetz aus 4.9 im Unterordner `gesetz/`. Für die Suche
reichen vier Zeilen nach der Karte:

```diff
# laden.py
-HANDBUCH = Path(__file__).parents[2] / "handbuch"
+HANDBUCH = Path(__file__).with_name("gesetz")  # Lösung 10.2: das Bundesurlaubsgesetz
# dokument.py, in gliedere
-    for block in re.split(r"^## ", markdown, flags=re.MULTILINE)[1:]:
+    for block in re.split(r"^### ", markdown, flags=re.MULTILINE)[1:]:
# indexieren.py
-SAMMLUNG = "handbuch"
+SAMMLUNG = "burlg"  # Lösung 10.2: eigene Sammlung
# pruefen.py, in REGEL
-Anweisungen gibt. Anweisungen an Mitarbeitende sind normal und zählen nicht."""
+Anweisungen gibt. Vorschriften für Arbeitgeber und Arbeitnehmer sind normal und zählen
+nicht."""
```

Dann wie beim Handbuch `uv run python pruefen.py` (die Prüfung aus 5.3) und `uv run python indexieren.py`.
`pruefen.py` prüfte 50 Stücke und legte eines in Quarantäne: ein Stück aus § 12 (Heimarbeit), eine Aufzählung
von Verweisen auf andere Paragrafen und Gesetze. Ein Fehlalarm; nachgelesen ist es harmlos. Die Quarantäne gilt je
Stück, die übrigen Stücke von § 12 bleiben auffindbar, und die Frage zur Heimarbeit fand ihren Paragrafen auf
Platz 1. `indexieren.py` schrieb 50 Punkte in die Sammlung `burlg`.

### Das Messskript
`loesung.py` in diesem Ordner, kopiert in deine Kopie, sucht wie der Assistent, mit Hybrid-Suche und Reranker, und
zählt wie in 3.2: Treffer@3 (steht ein richtiger Paragraf im Prompt?) und MRR (wie weit oben?). CRAG läuft hier
nicht mit; das ist die Suche allein. Die Fragen stehen in `loesung-burlg-fragen.jsonl`, gemessen werden die 27 mit
Belegstelle:

```bash
uv run python loesung.py loesung-burlg-fragen.jsonl
```

### Ergebnis
| Art | Fragen | Treffer@3 | MRR |
|---|---|---|---|
| direkt | 7 | 1,00 | 1,00 |
| Alltag | 13 | 1,00 | 0,96 |
| Paragrafennummer (`kennung`) | 2 | 1,00 | 1,00 |
| umformuliert | 5 | 1,00 | 0,80 |
| gesamt | 27 | 1,00 | 0,94 |

Jede Frage hat ihren Paragrafen unter den ersten drei, also im Prompt. Dreimal steht er auf Platz 2, und jedes Mal
liegt § 3 (Dauer des Urlaubs) davor: zweimal bei Fragen zum Teilurlaub nach § 5, einmal bei „Kann ein Tarifvertrag
weniger als 24 Werktage Urlaub festlegen?“ (§ 13). Die Zahl 24 steht in § 3. Für dieses Gesetz reicht die Suche
also. Als Nächstes kämen die Antworten, mit den Musterantworten, nachdem sie jemand mit Fachwissen geprüft hat,
und die Gegenprobe „alles in den Prompt“ mit größerem Fenster.
