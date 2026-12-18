# Projektideen

Ideen für dein erstes eigenes Projekt, alle mit Daten, die man nutzen darf. Die ersten sechs kennst du aus dem Video.
Die Bedingungen haben wir am 16.12.2026 auf den Seiten selbst gelesen. Sie können sich ändern: Lies sie vor dem Start
selbst nach. Das ist keine Rechtsberatung.

Geschützte Daten, etwa Anleitungen von Herstellern, Bücher oder Dokumente deiner Firma, nutzt du nur für dich. Zeigen
und weitergeben nur mit Erlaubnis.

## So fängst du an
- Eng abgegrenzt: ein Thema, ein Bestand. Lieber ein kleiner Assistent, der gut misst, als ein großer, der alles will.
- Das Testset zuerst: Frage, Belegstelle und Antwort, dazu Fragen ohne Antwort im Bestand. Am besten prüft jemand vom
  Fach, ob die Antworten stimmen.
- Zuerst die Suche messen (3.2), dann die Antworten. Was die Suche nicht findet, kann das Modell nicht beantworten.
- Graph und Agent erst im zweiten Projekt, wenn du weißt, was dein einfacher Aufbau nicht schafft (7.5, 8.3, 10.1).

## 1. Auskunft zu einem Gesetz
- **Daten:** die Gesetze und Verordnungen des Bundes als XML, https://www.gesetze-im-internet.de/ (Liste aller
  Gesetze: https://www.gesetze-im-internet.de/gii-toc.xml). So kamen auch die Gesetze in 4.9 in den Kurs.
- **Bedingungen:** Gesetze sind als amtliche Werke gemeinfrei (§ 5 Urheberrechtsgesetz). Die Fassungen auf der Seite
  sind laut Seite nicht die amtlichen.
- **Aufbau:** ein Stück je Paragraf, mit Herkunftszeile (Gesetz › Paragraf); Hybrid-Suche, weil Leute nach
  Paragrafennummern fragen (4.3).
- **Testset:** 40 Fragen mit dem richtigen Paragrafen, dazu 10, die das Gesetz nicht beantwortet.

## 2. Eine Verordnung der EU
- **Daten:** die Rechtstexte der EU, https://eur-lex.europa.eu/, etwa die Datenschutz-Grundverordnung:
  https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **Bedingungen:** Wiederverwenden ist erlaubt, mit Quellenangabe (CC BY 4.0 nach dem Beschluss 2011/833/EU der
  Kommission).
- **Aufbau:** Artikel und Erwägungsgründe, also die Begründungen vor den Artikeln, als eigene Stücke; die Nummer des
  Artikels in der Herkunftszeile.
- **Testset:** Fragen mit dem richtigen Artikel, und Fragen, die über Querverweise gehen (Artikel A verweist auf B).

## 3. Die Doku eines Open-Source-Werkzeugs
- **Daten:** die Dokumentation eines Werkzeugs, das du selbst nutzt, meist im Repository des Werkzeugs.
- **Bedingungen:** meist eine offene Lizenz, etwa CC BY 4.0 für den Text. Steht in der Datei `LICENSE` oder am Fuß der
  Doku; Text und Code haben manchmal verschiedene.
- **Aufbau:** Struktur-Chunking nach Überschriften, Hybrid-Suche für Funktionsnamen, die Version als Feld im Index und
  ein Filter danach, wie die Rechte in 5.2.
- **Testset:** Fragen mit genauen Namen, je Version, denn dieselbe Frage hat je Version eine andere Antwort.

## 4. Deine eigenen Notizen
- **Daten:** deine Notizen, Mitschriften, Rezepte, was immer du sammelst.
- **Bedingungen:** Die Rechte hast du selbst. Mit einem lokalen Modell verlässt nichts deinen Rechner (1.4).
- **Aufbau:** RAG mit Index; bei wenigen Notizen vielleicht alles in den Prompt (10.1), am Testset gemessen.
- **Testset:** 30 Fragen, deren Antwort du kennst. Die sind schnell geschrieben.

## 5. Ein Verein
- **Daten:** die Hilfeseite des Vereins (passte in 10.1 noch in den Prompt), dazu die Protokolle der Sitzungen.
- **Bedingungen:** Die Rechte liegen beim Verein. In Protokollen stehen Namen und andere Personendaten: Kläre vorher,
  wer sie sehen darf und ob sie überhaupt in einen Assistenten dürfen.
- **Aufbau:** Rollen wie in 5.2 (Mitglieder sehen die Hilfeseite, der Vorstand auch die Protokolle), Datenschutz im
  Trace und im Cache wie in 6.6.
- **Testset:** echte Fragen der Mitglieder, dazu ein Rechtetest wie in 5.2: Fragen, die eine Rolle nicht beantwortet
  bekommen darf.

## 6. Offene Statistikdaten
- **Daten:** offene Verwaltungsdaten, gesammelt auf https://www.govdata.de/ (Tabellen von Bund, Ländern und
  Gemeinden).
- **Bedingungen:** Die Lizenz steht je Datensatz, oft die Datenlizenz Deutschland mit Namensnennung:
  https://www.govdata.de/dl-de/by-2-0
- **Aufbau:** Tabellen in SQLite, Abfragen mit SQL, nur lesend, wie in 8.2.
- **Testset:** Fragen mit einer Zahl als Sollwert, ausgerechnet mit deiner eigenen Abfrage.

## 7. Vorgänge im Parlament
- **Daten:** Drucksachen und Vorgänge des Bundestags über die Schnittstelle des Dokumentationssystems:
  https://dip.bundestag.de/
- **Bedingungen:** kostenlos, frei weiterzuverarbeiten, die Quelle nennen. Die Regeln der Schnittstelle stehen auf
  der Seite.
- **Aufbau:** Index mit Feldern für Wahlperiode, Art und Datum, und ein Filter danach.
- **Testset:** Fragen mit der richtigen Drucksache.

## 8. Die Python-Doku
- **Daten:** die Dokumentation von Python zum Herunterladen: https://docs.python.org/3/download.html
- **Bedingungen:** der Text unter der Lizenz der Python Software Foundation, Version 2, die Codebeispiele zusätzlich
  unter einer freien Lizenz ohne Bedingungen; beides steht auf https://docs.python.org/3/license.html
- **Aufbau:** Struktur-Chunking nach Überschriften, Hybrid-Suche für Namen wie `str.removeprefix`.
- **Testset:** 50 Fragen, viele mit genauen Bezeichnern.

## 9. Lebensmittel
- **Daten:** eine offene Datenbank mit Zutaten und Nährwerten: https://world.openfoodfacts.org/data
- **Bedingungen:** die Datenbank unter der Open Database License (ODbL): Quelle nennen, Änderungen an der Datenbank
  unter derselben Lizenz teilen.
- **Aufbau:** Tabellen mit SQL für Nährwerte, Text für Zutatenlisten, eine Weiche wie in 8.2.
- **Testset:** Filterfragen wie „Welche Müslis haben weniger als 10 g Zucker?“, mit dem Sollwert aus deiner Abfrage.

## 10. Ein Themengraph
- **Daten:** Fakten mit ihren Beziehungen aus https://www.wikidata.org/, dazu die Artikel aus
  https://de.wikipedia.org/
- **Bedingungen:** die Fakten gemeinfrei (CC0), die Artikel unter CC BY-SA 4.0: Quelle nennen, unter derselben Lizenz
  weitergeben.
- **Aufbau:** Graph plus Text. In 8.3 lohnte sich der Graph für unser Handbuch nicht; hier hast du Daten mit vielen
  Beziehungen, um es neu zu messen. Ein zweites Projekt.
- **Testset:** Fragen über zwei Schritte, etwa „In welchem Land liegt der Geburtsort von …?“.

## 11. Dein eigenes Code-Repository
- **Daten:** der Code eines Projekts, an dem du arbeitest.
- **Bedingungen:** Deinen eigenen Code darfst du nutzen. Code deiner Firma nur mit Erlaubnis, und mit einem Modell in
  der Cloud: Kläre vorher, was den Rechner verlässt.
- **Aufbau:** Hybrid-Suche für Namen von Funktionen und Klassen; oder eine Suche zur Laufzeit wie ein Agent mit grep
  (7.5, 10.1).
- **Testset:** Fragen wie „Wo wird X festgelegt?“ und „Wer ruft Y auf?“, mit Datei und Zeile als Beleg.
