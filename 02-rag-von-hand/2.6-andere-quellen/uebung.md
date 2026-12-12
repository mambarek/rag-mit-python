# Übung 2.6

`ohne_doppelte` findet nur Texte, die Wort für Wort gleich sind. Die Verpflegungspauschale
steht aber dreimal mit anderem Text da: im PDF als flache Tabelle, in der Word-Datei und in
der Schnittstelle als Sätze mit Spaltennamen. Derselbe Inhalt, drei Abschnitte.

Schreibe `fast_gleich(a, b, schwelle)`: Sie vergleicht zwei Texte mit
`difflib.SequenceMatcher` aus der Standardbibliothek (Groß- und Kleinschreibung zählen
nicht, `ratio()` liefert einen Wert von 0 bis 1). Schreibe dazu
`fast_doppelte(abschnitte, schwelle)`: Sie liefert alle Paare, deren Ähnlichkeit die
Schwelle erreicht, die ähnlichsten zuerst.

Probiere sie an `lade_alle` aus `quellen.py` mit den Schwellen 0,9, 0,85 und 0,7. Welche
Paare findet sie jeweils, und welche davon sind wirklich derselbe Inhalt? Welche Schwelle
würdest du nehmen, und welche der drei Verpflegungs-Fassungen würdest du behalten?

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
