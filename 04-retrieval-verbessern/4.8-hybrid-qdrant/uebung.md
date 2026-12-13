# Übung 4.8

Alle Aufgaben laufen im Ordner der Lektion, gegen den Qdrant aus 4.1 (`docker compose up -d` im Hauptordner des
Repos).
Leg vorher die Sammlung an: `uv run python indexieren.py`. Aufgabe 4 braucht dazu `uv run python zerlegen.py
indexieren` und `uv run python m3_sparse.py indexieren`.

## Aufgabe 1: Die Konstante k

Im Video lag RRF mit k = 60 hinten, mit k = 1 holte es auf.

1. Miss unser `rrf` aus 4.3 mit k = 1, 2, 5, 10, 30 und 60 (BM25 von Hand wie in 4.3).
2. Wie ändern sich Treffer@3 und MRR, und warum? Rechne für ein Stück auf Platz 1 und eins auf Platz 3 aus, wie viel
   sie bei k = 1 und bei k = 60 zur Summe beitragen.
3. Würdest du k = 1 als neuen festen Wert übernehmen? Denk daran, woran wir k gerade ausgesucht haben.

## Aufgabe 2: Die Standardwert-Falle zerlegen

Mit den Standardwerten rechnet Qdrant englisch, und das kostet messbar. Die Einstellung `language` fasst aber drei
Dinge zusammen: den Stemmer, die Stoppwörter und die mittlere Länge `avg_len`.

1. Stell jeweils nur eine davon auf den englischen Standard, die anderen bleiben deutsch.
2. Welche kostet am meisten? Prüf es an der Frage „Unter welcher Nummer erreiche ich die IT im Notfall?“.

Tipp: Leg je Einstellung einen eigenen Sparse-Vektor nachträglich an (`create_vector_name`, wie in Teil 5) und frag
mit denselben Optionen, mit denen du gespeichert hast. Danach kannst du die Vektoren wieder löschen.

## Aufgabe 3: RRF mit Gewichten

Qdrant kann RRF gewichten: `models.RrfQuery(rrf=models.Rrf(weights=[0.8, 0.2]))`, die erste Zahl gilt für die
erste Vor-Suche.

1. Miss RRF mit den Gewichten 0,8 und 0,2 und mit 4 und 1. Kommt es an die gewichtete Fusion aus 4.3 heran?
2. Sind 0,8 und 0,2 hier dasselbe wie 0,8 und 0,2 in der gewichteten Fusion?

Denk an die Gleichstände aus Teil 4: Ordne Punkte mit gleichem Score nach ihrer Nummer, sonst misst du bei jedem Lauf
etwas anderes.

## Aufgabe 4: Reisekostenabrechnung

Frag „Wie reiche ich meine Reisekostenabrechnung ein?“ und schau dir je die ersten zwei Treffer an: mit BM25 (deutsch),
mit zerlegtem Text (`bm25_teile`) und mit bge-m3 sparse.

1. Welcher Weg findet den Abschnitt zum Abrechnen der Reisekosten zuerst?
2. Zerlegt unsere Zerlegung das Wort aus der Frage? Prüf es mit `teile()`. Wenn nicht: Warum ändert sich trotzdem
   etwas?
