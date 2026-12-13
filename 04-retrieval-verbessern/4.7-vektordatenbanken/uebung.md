# Übung 4.7

Alle Aufgaben laufen im Ordner der Lektion. Die Pakete holst du mit `uv sync --extra vektordatenbanken`. Nur
Aufgabe 3 braucht Postgres: Starte es in diesem Ordner mit `docker compose up -d`.

## Aufgabe 1: IVF mit acht Listen

Im Video hatte IVF vier Listen. Mit zwei davon stand Treffer@1 wieder bei 0,87, das Urteil sagte „kann Zufall sein“,
und zwei Fragen haben ihr Stück ganz verloren. Wie ist das bei acht Listen?

1. Teile die 47 Stücke in acht Listen und durchsuche nacheinander 1, 2, 3, 4 und 8 davon.
2. Wie viele Fragen verlieren jeweils ihr Stück (Spalte `ohne`), und was sagt das Urteil?
3. Bei manchen Zeilen passen `ohne` und das Urteil nicht zusammen. Warum?

Tipp: `uv run python mit_faiss.py --listen 8 --nprobe 1 2 3 4 8`. Die Warnung von FAISS über zu wenige
Trainingspunkte kennst du aus dem Video. Wie k-means die Listen teilt, kann bei dir etwas anders ausfallen, dann
weichen auch deine Zahlen ab.

## Aufgabe 2: HNSW auf Recall 0,99 einstellen

Im Video hatte HNSW bei `efSearch 32` einen Recall@10 von 0,977 und bei `efSearch 64` von 0,998.

1. Such den kleinsten `efSearch`, mit dem der Recall@10 bei den 100.000 automatisch erzeugten Vektoren mindestens
   0,99 erreicht. Es reicht, in Achterschritten zu suchen.
2. Wie viel schneller als exakt ist die Suche dann?

Tipp: `uv run python tempo.py hnsw --werte 40 48 56` baut den Graphen einmal und misst alle drei Werte. Der Bau
dauert einige Sekunden; deine Zeiten hängen von deinem Rechner ab, der Recall nicht.

## Aufgabe 3: Nur erlaubte Quellen

Im Video hat ein Filter alle Stücke aus `personal.md` ausgeschlossen. In einem echten Assistenten ist es meist
umgekehrt: Wer fragt, darf nur bestimmte Quellen sehen, alles andere ist gesperrt.

1. Schreib für Postgres eine Abfrage, die nur Stücke aus einer Liste erlaubter Quellen sucht, zum Beispiel
   `urlaub.md` und `arbeit.md`, und die drei ähnlichsten zur Frage aus dem Video zurückgibt.
2. Mach dasselbe in Chroma.
3. Vergleiche: Kommen in beiden dieselben Stücke mit derselben Ähnlichkeit?

Tipp: In SQL prüft `quelle = ANY(%(quellen)s)`, ob die Quelle in einer Liste steht; psycopg macht aus einer
Python-List ein Array. Schreib die Quellen nicht selbst in den SQL-Text, sondern gib sie als Parameter mit, wie im
Video. In Chroma heißt der passende Filter `{"quelle": {"$in": [...]}}`. Die Tabelle `stuecke` und die Collection
`handbuch` legen `mit_pgvector.py messen` und `mit_chroma.py messen` an.

## Aufgabe 4: Chroma ohne Kosinus

Ohne Einstellung rechnet Chroma mit l2, dem quadrierten Abstand im Raum. Was ändert das bei unseren Vektoren?

1. Ändere in `mit_chroma.py` in der Funktion `fuelle` den Wert `"cosine"` in `"l2"` und starte
   `uv run python mit_chroma.py messen`.
2. Ändern sich die Plätze? Und wie hängt die Distanz in der letzten Zeile mit der aus dem Video zusammen?
3. Stell danach wieder `"cosine"` ein und starte `messen` noch einmal.

Tipp: Unsere Vektoren haben alle die Länge eins (2.2). Die letzte Zeile rechnet weiter mit „1 - Ähnlichkeit“; sie
stimmt bei l2 nicht mehr, und genau das ist der Hinweis.

Die Musterlösung steht in [loesung.md](loesung.md). Versuch es zuerst selbst.
