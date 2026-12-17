# Lösung 10.1

Die Fälle haben nicht die eine richtige Antwort. Entscheidend ist, welche Frage der Entscheidungshilfe den Ausschlag
gibt und was du misst, bevor du dich festlegst.

## 1. Fünf Fälle

| Fall | entscheidet | nimm | miss |
|---|---|---|---|
| Bedienungsanleitungen, viele Geräte und Versionen | Frage 3: viel Wissen, viele ähnliche Abschnitte | RAG mit Index, Filter nach Gerät und Version vor der Suche (wie die Rechte in 5.2) | Testfragen je Version: kommt die Antwort aus der richtigen? |
| Kundenbriefe im Ton der Firma zusammenfassen | Vorfrage: Der Brief steht im Prompt, es fehlt kein Wissen | gar kein RAG; Verhalten mit Regeln und Beispielen im Prompt, Fine-Tuning erst, wenn das nicht reicht | Form und Ton an Beispielbriefen |
| Kantinenplan der Woche | Frage 3: eine Seite, alle dürfen alles, ändert sich einmal die Woche | alles in den Prompt, mit Cache; den Prompt jeden Montag neu bauen | ein paar Testfragen je Woche |
| Fehlercodes in Protokollen, die stündlich wachsen | Sonderfall genaue Wörter und schnell wechselnde Daten | Wortsuche zur Laufzeit über die Protokolle (wie in 7.5), kein Index, der hinterherläuft | findet die Suche den Code, und wie schnell |
| Ticket anlegen und einer Abteilung zuweisen | Frage 2: Die Schritte stehen fest | fester Ablauf: Das Modell füllt die Felder und wählt die Abteilung aus einer festen Liste, der Code fragt bei fehlenden Feldern nach und legt an; kein Agent | richtige Abteilung an Testfällen, Anteil der Rückfragen |

## 2. Die Rechnung mit 10 € am Tag

Mit den Annahmen aus dem Video (1.000 Fragen, 52 Antwort-Tokens, 1 € und 5 € je Million Tokens, Cache ein Zehntel)
kostet der `mal`-fache Bestand am Tag in Euro (27 Tokens sind die Frage, 260 rechnen die 52 Antwort-Tokens zum
fünffachen Preis in Prompt-Tokens um):
- ohne Cache: (mal × 3.094 + 27 + 260) / 1.000, also über 10 € ab dem **4-fachen** Bestand (12,66 €, rund 14 Seiten);
- mit Cache: (mal × 309,4 + 27 + 260) / 1.000, also über 10 € ab dem **32-fachen** Bestand (10,19 €, rund 112
  Seiten). Das sind dann rund 99.000 Tokens je Frage: für unser lokales Modell zu viel, in der Cloud für viele
  Fenster nicht;
- RAG bleibt bei rund 0,62 € am Tag, gleich wie groß der Bestand ist; mit dem Prüfschritt aus 7.4 bei 1,22 €
  (886 Prompt-Tokens über alle Aufrufe, dazu 15 Antwort-Tokens der Prüfschritte).

Zum Nachprüfen setz `GROESSEN = (1, 3, 4, 31, 32, 100)` und starte `einlesen.py --rechnung`. Der Cache verschiebt
die Grenze also weit nach hinten, aber er hebt sie nicht auf: Jede Frage liest den ganzen Bestand.

## 3. Die Messung

Unsere Werte aus dem ersten Lauf (der zweite wich höchstens 5 % ab):

| Fenster | Tokens | Lesen kalt | je 1.000 Tokens | mit Cache | ms/Token | Speicher |
|---|---|---|---|---|---|---|
| 4.096 | 2.960 | 6,5 s | 2,19 s | 0,10 s | 24,0 | 5,1 GB |
| 8.192 | 6.829 | 17,2 s | 2,51 s | 0,11 s | 26,5 | 5,8 GB |
| 16.384 | 14.086 | 43,3 s | 3,08 s | 0,14 s | 30,3 | 7,0 GB |
| 32.768 | 28.049 | 114,2 s | 4,07 s | 0,20 s | 37,3 | 9,5 GB |

- **Lesen:** Je 1.000 Tokens dauert es von Stufe zu Stufe länger, 2,2 → 2,5 → 3,1 → 4,1 s. Das Lesen wächst also
  schneller als die Länge, denn jedes Token schaut auf alle davor. Bei 28.000 Tokens wartest du fast zwei Minuten
  auf das erste Wort.
- **Schreiben:** Auch mit dem Anfang aus dem Cache wird es langsamer, 24 → 37 ms je Token. Jedes neue Token schaut
  ebenfalls auf alle davor.
- **Speicher:** 5,1 → 9,5 GB, also 4,4 GB für 28.672 Tokens mehr, rund 150 KB je Token. Das passt zu den rund 144 KB
  aus 2.5 (die GB-Werte sind gerundet). Bis 14.000 Tokens reichen 7 GB.

Bei dir sehen die Zahlen anders aus, die Richtung sollte dieselbe sein. Wenn du vergleichst, schreib dasselbe auf wie
wir:

**Messprotokoll:** Apple M1 Max mit 64 GB, macOS 27.2; Ollama 0.40.21 mit qwen3:8b; Flash Attention an;
Zwischenspeicher in f16; Ollama mit `OLLAMA_CONTEXT_LENGTH=4096` gestartet, das Fenster setzt jede Anfrage selbst
(`num_ctx`). Zwei Läufe, der zweite absteigend, in 6:25 Minuten; währenddessen rechnete sonst kein Modell.
