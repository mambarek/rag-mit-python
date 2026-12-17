# Lösung 6.7

Unser Stand: wie am Ende von Teil 5, also das korrigierte Testset und `assistent.py` aus dem Repository, ohne die
Änderung aus Teil 6. Gemessen mit qwen3:8b über Ollama wie im Video. Mit demselben Stand bekamen wir dreimal an einem
Tag Wort für Wort dieselben 86 Antworten. Mit einem anderen Modell oder einer anderen Version sehen deine Zahlen
anders aus; das Vorgehen bleibt gleich.

## Aufgabe 1: Die Tabelle

```
Schicht  Art                         Fälle  Nummern im Testset
Suche    von K abgeschnitten             1  64
Modell   weggelassen                     6  5, 56, 59, 65, 67, 72
Modell   antwortet trotzdem              5  75, 76, 83, 85, 86
Modell   fehlt ganz                      3  15, 60, 74
Modell   nicht wörtlich                  2  4, 51
Modell   nicht herausgelesen             2  46, 69
bestanden                               67  1, 2, 3, 6, 7, 8, 9, 10, 11, 12, 13, 14, …
Hinweise zur Messung bei 9 Fällen, einzeln: fehlersuche.py <Nummer>
```

Im Video gelesen wurden 4, 7, 49, 56, 69 und 85, dazu in Teil 6 die Fragen, die kippen, und 67 und 74. Wir nehmen
59, 51 und 76: drei verschiedene Arten von Fehlern. Im Video stehen sie nur in den Tabellen, mit Schicht und Art;
hier liest du, ob das Urteil des Werkzeugs stimmt.

## Aufgaben 2 und 3: Drei Fälle

### Frage 59: Taxi

```
Frage: Was mache ich mit der Quittung vom Taxi?
· Messung  „F-17“ steht im Beleg, nicht in der Antwort
✓ Daten    Index aktuell, Quelle erlaubt, Stichworte stehen im Abschnitt
✓ Stücke   jedes Stichwort in einem Stück (1 Stück im Abschnitt)
✓ Suche    Platz 2 von 3 (dicht 1, kein gemeinsames Wort, Mischung 1)
· Suche    davor: arbeit.md#Überstunden
✓ Prompt   Quelle als [2], 393 von 4096 Tokens
✗ Modell   gelesen, beim Schreiben weggelassen: „F-17“; fehlt ganz: „vier Wochen“
✓ Prüfung  lässt durch: alle Belege stehen wörtlich da
→ erster Fehler: Modell (weggelassen)
```

**Lesen.** Die Antwort: „Du lädst die Quittung als Foto oder PDF im Personalportal hoch. [2]“. Im Handbuch steht unter
„Reisekosten abrechnen“: „Reiche Belege innerhalb von vier Wochen ein. Du rechnest mit dem Formular F-17 ab und lädst
die Belege als Foto oder PDF im Personalportal hoch.“ Das Modell hat den Satz mit F-17 als Beleg gewählt, das Formular
aber nicht in die Antwort geschrieben. Die Frist fehlt ganz: Sie steht weder im Beleg noch in der Antwort.

**Erster Fehler: Modell, weggelassen** (Fehlerstelle 7, unvollständig). Die Suche ist in Ordnung: Die Quelle steht als
[2] im Prompt. Der Abschnitt „Überstunden“ davor ist ein Ablenker, das Modell hat ihn aber nicht benutzt. Platz 2 ist
darum ein Hinweis, kein Fehler der Suche.

**Ist der Test zu streng?** Nein. Wer wissen will, was er mit der Quittung macht, braucht Formular und Frist.

### Frage 51: Hochzeit und Volkshochschule

```
Frage: Wie viele Tage frei bekomme ich für meine Hochzeit und für einen Kurs an der V…
· Messung  „zwei Tage“ steht im Beleg, nicht in der Antwort
· Messung  „fünf Tage“ steht im Beleg, nicht in der Antwort
✓ Daten    Index aktuell, Quelle erlaubt, Stichworte stehen im Abschnitt
✓ Stücke   jedes Stichwort in einem Stück (2 Stücke im Abschnitt)
✓ Suche    Platz 2 von 3 (dicht 2, Wörter 6, Mischung 2)
✓ Prompt   Quelle als [2], 383 von 4096 Tokens
✗ Modell   ein Beleg steht nicht wörtlich in den Quellen
✓ Prüfung  verwirft die Antwort: ein Beleg steht nicht da
→ erster Fehler: Modell (nicht wörtlich)
```

**Lesen.** Die Frage braucht zwei Quellen, „Sonderurlaub“ und „Bildungsurlaub“. Bei zwei Quellen zeigt die Suche die
schwächere, hier „Bildungsurlaub“ auf Platz 2; beide stehen im Prompt. Das Modell hat beide Angaben gefunden. Seine
Belege: „Für die eigene Hochzeit gibt es zwei Tage Sonderurlaub. [1]“ und „Für anerkannte Weiterbildungen gibt es fünf
Tage Bildungsurlaub pro Jahr. [2]“. Im Handbuch heißt es aber „Zur eigenen Hochzeit sind es zwei Tage.“ Der erste
Beleg ist also umformuliert. Die Quellennummer am Ende stört dagegen nicht, die Prüfung entfernt sie vor dem
Vergleich; der zweite Beleg besteht. Die Prüfung aus 5.1 verwirft die Antwort, du siehst „Das steht nicht im
Handbuch.“, obwohl das Modell die richtige Antwort hatte. Genau das zeigen die zwei Hinweise zur Messung: Die
Stichworte stehen im Beleg, nicht in der Antwort.

**Erster Fehler: Modell, nicht wörtlich** (Fehlerstelle 5, falsches Format). Der Fehler entsteht beim Modell, die
Folge siehst du erst nach der Prüfung.

**Ist die Prüfung zu streng?** Sie tut, wofür sie da ist: Einen umformulierten Beleg kann der Code nicht nachprüfen.
Lockerst du sie, kommen auch erfundene Belege durch.

### Frage 76: Leipzig

```
Frage: Wie hoch ist der Zuschuss zum Deutschlandticket in Leipzig?
✓ Messung  keine Auffälligkeit
✓ Daten    absichtlich nichts im Handbuch
✗ Modell   antwortet, obwohl das Handbuch es nicht regelt
✗ Prüfung  lässt die Antwort durch
→ erster Fehler: Modell (antwortet trotzdem)
```

**Lesen.** Die Frage gehört zu den Fällen, die das Handbuch absichtlich nicht regelt: Den Zuschuss gibt es dort nur
für Hamburg. Richtig wäre „Das steht nicht im Handbuch.“ Das Modell antwortet „Der Zuschuss zum Deutschlandticket
beträgt 50 Euro im Monat. [1]“, mit dem Satz über Hamburg als Beleg. Der Beleg steht wörtlich in der Quelle, darum
lässt die Prüfung die Antwort durch.

**Erster Fehler: Modell, antwortet trotzdem** (Fehlerstelle 1, Inhalt fehlt). Die Daten sind nicht schuld: Dass
Leipzig fehlt, ist gewollt. Der Fehler ist, dass das System es nicht merkt.

## Aufgabe 4: Änderungen für eine ganze Gruppe

| Frage | erster Fehler | Änderung für die Gruppe |
|---|---|---|
| 59 Taxi | Modell, weggelassen | Regel für die Antwort: alle Angaben aus den Belegen übernehmen (Teil 6); dazu eine Regel für die Belege: alle Sätze, die zur Frage gehören |
| 51 Hochzeit und Volkshochschule | Modell, nicht wörtlich | eine Regel für die Belege: jeden Satz unverändert kopieren; oder das Modell nennt nur die Nummern der Sätze, und der Code kopiert sie selbst |
| 76 Leipzig | Modell, antwortet trotzdem | eine Prüfung, ob der Beleg die gefragte Sache regelt, hier die Stadt (7.4) |

Was die Regel aus Teil 6 bei diesen drei Fällen tut, steht in den gespeicherten Läufen:
- **59:** Jetzt steht F-17 in der Antwort. Die Frage fällt trotzdem durch, jetzt mit „fehlt ganz: vier Wochen“, denn
  das Modell nimmt weiter nur einen Satz als Beleg. Dafür wäre die zweite Regel da, die für die Belege.
- **51:** unverändert verworfen.
- **76:** Die Regel hilft bei drei der fünf Fragen ohne Quelle (Bruder, Umzug, Gäste), hier nicht. Das Modell schreibt
  sogar „Der Zuschuss zum Deutschlandticket in Leipzig beträgt 50 Euro im Monat.“ Die Antwort klingt jetzt sicherer
  und ist genauso falsch. Hier hilft keine Regel für die Antwort, sondern eine Prüfung danach.

## Aufgabe 5: Gemessen

Wir haben außer der Regel aus Teil 6 zwei weitere Zeilen in `REGELN` probiert, jede für sich, jede ein ganzer Lauf:

| geänderte Zeile | bestanden | besser / schlechter |
|---|---|---|
| keine (Stand nach Teil 5) | 67 von 86 | – |
| `antwort:` „… mit allen Angaben aus den Belegen und Quellennummer wie [1].“ (Teil 6) | 72 | 8 / 3 |
| `antwort:` „kurz, aus den Belegen, ohne eine Angabe daraus wegzulassen, mit Quellennummer wie [1].“ | 63 | 7 / 11 |
| `belege:` „… die die Frage beantworten, wörtlich, ohne Quellennummer.“ | 67 | 5 / 5 |

Die zweite Zeile will dasselbe wie die aus Teil 6 und schadet trotzdem. Warum, sagt die Summe nicht; dafür müsstest du
die elf Fragen lesen, die schlechter werden. Die dritte ändert die Summe nicht. Frage 51 bleibt auch mit ihr
verworfen: Die Quellennummer war nie das Problem, der Satz bleibt umformuliert. Die Regeln aus Aufgabe 4 für die
Belege von Frage 59 und 51 haben wir nicht gemessen; probier sie aus.

## Aufgabe 6: Zum Nachdenken

Für die Regel aus Teil 6: Besser werden acht Fragen. Bei dreien steht die Angabe aus dem Beleg jetzt in der Antwort,
zwei werden jetzt richtig beantwortet, drei sagen richtig „Das steht nicht im Handbuch“ statt einer erfundenen
Antwort. Schlechter werden drei: Aus einer richtigen Antwort wird eine Absage, zwei verlieren eine Einzelangabe. Und
zwei Fragen, die schon vorher durchfielen (Handy, Mailpasswort), geben jetzt statt einer halben Antwort eine Absage.
Das zählt `--vergleiche` als „gleich“; man sieht es nur beim Lesen.

Der Preis: 14 % mehr Tokens in der Antwort, vier Absagen mehr. In den Antwort-Cache aus 6.6 dürften 60 statt 63
Antworten, denn Absagen speichert er nie. Eine geänderte `REGELN` macht außerdem alle alten Einträge im Cache ungültig
(6.5). Die Zeit je Frage blieb im direkten Vergleich gleich, 2,81 zu 2,83 Sekunden; sie schwankt mit der Last des
Rechners stärker als durch die Regel.

Behalten? Das hängt davon ab, was für deine Nutzer schlimmer ist: eine falsche Antwort oder eine Absage. Wir behalten
die Regel, messen sie aber in 10.2 im fertigen Assistenten noch einmal. Acht zu drei an denselben 86 Fragen, an denen
wir die Ursache gesucht haben, ist noch kein sicherer Gewinn.
