# Übung 2.5

`fuelle` hört beim ersten Stück auf, das nicht mehr ins Budget passt. Dahinter könnte
aber noch ein kürzeres Stück passen. Schreibe
`fuelle_luecken(tokenizer, regeln, frage, treffer, grenze, rahmen)`: Sie überspringt ein
Stück, das nicht passt, und macht mit dem nächsten weiter. Die gewählten Stücke bleiben in
der Reihenfolge der Suche, und wie `fuelle` gibt sie die gewählten und die weggelassenen
Stücke zurück.

Vergleiche dann beide mit der langen Frage aus `zu-lang`, einmal mit einer Reserve von
1.500 und einmal mit 1.700 Tokens: Wie viele Stücke nimmt jede, und wie viele Tokens
bleiben bis zur Grenze frei? Überlege, warum der Unterschied so klein ist, und wann das
Überspringen mehr bringen würde.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
