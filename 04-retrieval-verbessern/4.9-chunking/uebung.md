# Übung 4.9

Alle Aufgaben laufen im Ordner der Lektion, gegen den Qdrant aus 4.1 (`docker compose up -d` im Hauptordner des
Repos). Die Messung legt die Sammlung `chunking` selbst an. Neue Varianten trägst du in `VARIANTEN` aus `messen.py`
ein (Name → Funktion, die einen Text zerlegt) und misst sie mit `Messung().miss(name)`. Die Ausgabe kommt aus
`tabelle()` und `urteilszeile()`.

## Aufgabe 1: Feste Länge 384

Im Video haben wir 256 und 512 Tokens gemessen, je mit 0, 10 und 20 % Überlappung.

1. Miss feste Länge 384 mit 0, 10 und 20 % Überlappung.
2. Schau auf „ohne“ (zerschnittene Belegsätze), MRR und Budget 2.100. Liegt 384 zwischen 256 und 512, oder fällt sie
   aus der Reihe?

## Aufgabe 2: Rekursiv ohne Satzebene

Unser `rekursiv()` teilt erst an Absätzen, dann an Zeilen, dann an Sätzen, zuletzt an Wörtern. Die Standardliste von
LangChain kennt keine Sätze: Absätze, Zeilen, Wörter.

1. Miss rekursiv 256 und 128, jeweils mit und ohne Satzebene (`trenner=("\n\n", "\n", " ")`).
2. Wie viele Belegsätze werden ohne Satzebene zerschnitten? Ab welcher Größe spielt die Satzebene bei unseren
   Gesetzen überhaupt eine Rolle, und warum?

## Aufgabe 3: Das Perzentil beim semantischen Zerlegen

Semantisch schneidet dort, wo der Abstand zwischen zwei Nachbarsätzen größer ist als das Perzentil.

1. Miss Perzentil 80, 90 und 95.
2. Vergleiche Stückzahl, Ø Tokens, MRR und Budget 2.100. Was gewinnst du mit weniger Schnitten, und was verlierst du?

## Aufgabe 4: Welcher Teil der Kopfzeile wirkt?

Die Kopfzeile bei Struktur hat drei Teile: Gesetz, Abschnitt, Paragraph mit Titel.

1. Schreib eine Variante, die nur „§ n Titel“ vor den Text setzt, ohne Gesetz und Abschnitt.
2. Miss sie zwischen Struktur ohne Kopfzeile und Struktur mit ganzer Kopfzeile. Welcher Teil bringt den Unterschied?
   Wie sicher ist das Urteil?

Die Lösung steht in `loesung.md`, der Code in `loesung.py`.
