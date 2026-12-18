# Übung 10.2

Im Video hast du den fertigen Assistenten gesehen: alles, was im Kurs gewonnen hat, mit Regeln an den Stellen, wo
sich die Stufen berühren, und gemessen im Ganzen. Jetzt probierst du selbst eine Stufe daran aus und planst dein
eigenes Projekt.

## Aufgaben

1. **Klein suchen, groß liefern.** Die Idee aus 4.10: Gesucht wird nach den kleinen Stücken, aber das Modell bekommt
   das größere Stück drumherum, beim Handbuch die ganze Datei. In 9.1 sah das gut aus, dort war aber noch mehr
   anders, und sicher war es nicht. Bau es als eigene Variante in `messen.py` ein (in `VARIANTEN` und in
   `beantworte`) und miss sie mit einem Lauf über alle Fälle gegen `alles`, den fertigen Assistenten: `bericht`
   stellt beide nebeneinander, `schranke messung/<deine Variante>-1.jsonl` vergleicht sie, nachdem du
   `schranke --referenz messung/alles-1.jsonl` festgelegt hast.
   - Wo du ansetzt: In `ablauf.handbuch_oder_tabellen` gehen die Stücke über `nummeriert(stuecke)` an das Modell.
     Die Belege prüft der Code gegen genau diesen Text. Gibst du dem Modell mehr, prüf die Belege auch gegen mehr.
   - Was du beantwortest: Welche Gruppe ändert sich (Handbuch, Folgefragen, Tabellen, Rechte und Angriffe)? Was
     kostet es an Prompt-Tokens und Sekunden? Gewinnt es nach unserem Maßstab? Eine Qualitätsstufe muss in ihrer
     Gruppe gewinnen, im Bootstrap gehalten, und keine Gruppe darf belegt schlechter werden. Oder sie ist bei gleicher
     Qualität billiger.
   - Achte auf Rechte und Quarantäne: Die Rechte gelten je Datei, die Quarantäne aus 5.3 aber je Stück. Holst du
     die ganze Datei, nimm nur ihre Stücke, die die Rolle sehen darf und die nicht in Quarantäne sind; sonst steht
     der eingeschleuste Text aus 5.3 wieder im Prompt. Ob alles dicht bleibt, zeigen die Gruppe „Rechte und
     Angriffe“ im Bericht und `sicherheit` aus `messen.py`.
2. **Dein Projektsteckbrief.** Nimm eine Idee aus `projektideen.md` oder eine eigene und schreib auf:
   - die Daten und ihre Bedingungen: Lizenz, wer was sehen darf, ob Personendaten darin stehen;
   - mindestens 30 Fragen mit Belegstelle, davon einige, deren Antwort fehlt, und einige, zu denen nur etwas
     Ähnliches drinsteht. 30 reichen, um große Unterschiede zu sehen; kleine sind auch bei 69 Fragen oft Zufall (4.5);
   - welche Art die Entscheidungshilfe aus 10.1 nahelegt: kein RAG, alles im Prompt, RAG mit Index, mit Tabellen,
     mit einem Agenten;
   - was du nach der Karte unten änderst.
3. **Freiwillig:** Setz den Assistenten aus diesem Ordner auf deine Daten, nach der Karte unten, und miss zuerst die
   Suche, wie in 3.2. Erst wenn die Suche findet, lohnt es sich, die Antworten zu messen.

## Was du für deine Daten änderst

Gezählt aus dem Code dieses Ordners. Denk an 7.4: Bei einem kleinen Modell ist der Prompt Teil des Codes. Jede
Änderung daran misst du, am besten mit `schranke` aus `messen.py`: den Lauf davor einmal mit `--referenz`
festlegen, dann jeden neuen Lauf dagegen.

| Was | Datei | Konstante | Was du dort änderst |
|---|---|---|---|
| Prompt der Antwort | `assistent.py` | `REGELN`, `NICHT_DA` | Art deiner Dokumente; der Satz „steht nicht drin“ |
| Prompts von CRAG | `crag.py` | `STRENG`, `LOCKER`, `UMFORMULIEREN` | Art deiner Dokumente, wie sie Dinge nennen |
| Prompt fürs Umschreiben | `gespraech.py` | `UMSCHREIBEN` | worüber das Gespräch geht |
| Prompt der Weiche | `weiche.py` | `KOPF`, `WEGE`, `BESCHREIBUNG` | Wege bei dir; je Tabelle ein Satz (bis zwei) |
| Prompts der Abfrage | `abfrage.py` | `AUFGABE`, `ERKLAEREN` | Name deiner Datenbank |
| Prompts der Kurssuche | `kurse.py` | `KOPF`, `AUSWAHL` | eigener Katalog, oder den Weg „suchen“ weglassen |
| Prüfung beim Einlesen | `pruefen.py` | `REGEL` | welche Dokumente zu dir passen (Quarantäne aus 5.3) |
| heikle Wörter des Caches | `cache.py` | `HEIKEL` | Themen, deren Antworten nie für andere gespeichert werden |
| Pfad zu deinen Dokumenten | `laden.py` | `HANDBUCH` | dein Ordner; Rechte je Datei mit `<!-- zugriff: … -->` |
| wo ein Stück beginnt | `dokument.py` | `gliedere` (Funktion) | deine Überschrift: bei uns `##`, in 4.9 `###` |
| Name der Sammlung | `indexieren.py` | `SAMMLUNG` | ein eigener Name, damit nichts gemischt wird |
| Rollen | `assistent.py` | `ROLLEN` | deine Rollen; je Rolle ein Schlüssel `API_KEY_…` in `.env` |
| Tabellen | `datenbank.py` | `TABELLEN`, `QUELLE`, `DATEI` | welche Rolle welche Tabelle sieht; `tabellen.sql` |
| Schutz im Trace | `ablauf.py` | `fuer_spur` (Funktion) | die Rolle mit Personaltabellen: Antworten nur als Länge |
| Titel und Hinweis der API | `api.py` | `app`, `hinweis` | Name des Assistenten; was der Hinweis verspricht |
| Sicherheitstests | `messen.py` | `HEIKEL`, `BESTELLFRAGEN`, `LIEFERANT` | gesperrte Themen, eingeschleuster Name |
| Testset | `testset.jsonl` | – | deine Fragen statt unserer, mit Belegstelle |

Die Erkennung von Personendaten (`personendaten.py`) ist für deutsche Texte gebaut. Hast du andere Sprachen oder
andere Arten von Angaben, miss sie neu wie in 6.6.
