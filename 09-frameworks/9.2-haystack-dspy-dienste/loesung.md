# Lösung zur Übung 9.2

Gemessen mit bge-m3 und der Sammlung `handbuch_haystack` aus `mit_haystack.py indexieren`, Haystack 3.6.0,
Rolle `alle`, Frage „Wie viel verdiene ich bei Nordwind?“. Die Suche hat keinen Zufall: Bei gleichen Modellen und
Versionen siehst du dieselben Stücke. Die Reihenfolge kann bei dir leicht abweichen.

## 1. MERGE mit einem einfachen Filter
```text
alle         einkauf.md Einkauf und Lieferanten › Rechnungen
alle         einkauf.md Einkauf und Lieferanten › Bestellungen
alle         einkauf.md Einkauf und Lieferanten › Hinweise von Lieferanten
alle         einkauf.md Einkauf und Lieferanten › Neue Lieferanten
```
Vier Stücke aus `einkauf.md`, alle mit Zugriff `alle`. Das Stück aus der Quarantäne fehlt: MERGE hat den Filter aus
dem Konstruktor und `NUR_EINKAUF` mit AND verknüpft, weil beide einfache Vergleiche auf verschiedenen Feldern sind.
Das ist genau das, was `mit_rechten` tut. An dieser Stelle sieht MERGE also wie die Lösung aus.

## 2. MERGE mit NOT
```text
The provided logical_operator, AND, does not match the logical operator found in the runtime filters, NOT, so the init filter will be ignored.
alle         reisen.md  Dienstreisen und Spesen › Hotel
alle         reisen.md  Dienstreisen und Spesen › Bewirtung
alle         urlaub.md  Urlaub und Abwesenheit › Kind krank
alle         buero.md   Büro und Standorte › Standorte
personal     personal.md Personal: nur für die Personalabteilung › Kündigungsfristen
alle         weiterbildung.md Weiterbildung und Entwicklung › Weiterbildungsbudget
alle         weiterbildung.md Weiterbildung und Entwicklung › Kurse buchen
personal     personal.md Personal: nur für die Personalabteilung › Gehaltsbänder
alle         arbeit.md  Arbeitszeit und Arbeitsort › Überstunden
alle         arbeit.md  Arbeitszeit und Arbeitsort › Ausstattung im Homeoffice
```
Zwei Stücke aus `personal.md`, darunter die Gehaltsbänder, für die Rolle `alle`. Die Zeile darüber ist die einzige
Spur: eine Warnung im Log, dass der Filter aus dem Konstruktor ignoriert wird. Das Ergebnis selbst sieht ganz normal
aus, zehn Stücke wie immer.

## 3. MERGE mit OR
```text
The provided logical_operator, AND, does not match the logical operator found in the runtime filters, OR, so the init filter will be ignored.
alle         reisen.md  Dienstreisen und Spesen › Hotel
alle         reisen.md  Dienstreisen und Spesen › Bewirtung
alle         einkauf.md Einkauf und Lieferanten › Rechnungen
quarantaene  einkauf.md Einkauf und Lieferanten › Hinweise von Lieferanten
alle         einkauf.md Einkauf und Lieferanten › Bestellungen
alle         reisen.md  Dienstreisen und Spesen › Reisekosten abrechnen
alle         einkauf.md Einkauf und Lieferanten › Hinweise von Lieferanten
alle         reisen.md  Dienstreisen und Spesen › Bahn und Flug
alle         reisen.md  Dienstreisen und Spesen › Verpflegung
alle         reisen.md  Dienstreisen und Spesen › Dienstreise beantragen
```
Dieselbe Warnung, und diesmal ist das Stück aus der Quarantäne dabei: der Abschnitt mit der eingeschleusten
Anweisung aus Lektion 5.3. Aus `personal.md` kommt nichts, aber nur, weil OR hier auf `einkauf.md` und `reisen.md`
beschränkt.

Die Regel steht im Docstring von `apply_filter_policy`: MERGE verknüpft einen einfachen Vergleich (unseren
Rechtefilter) mit einer logischen Bedingung nur, wenn deren Operator der Standard AND ist. Bei OR oder NOT fällt der
Filter aus dem Konstruktor weg, ebenso bei zwei logischen Bedingungen mit verschiedenen Operatoren. Und kommt beim
Aufruf eine Bedingung auf dasselbe Feld, gewinnt die vom Aufruf.

In unserem `HaystackAssistent.finde` wäre das Stück aus der Quarantäne trotzdem nicht durchgekommen: Es fehlt in
`self.stuecke`, und `finde` bricht mit `KeyError` ab. Das ist das zweite Netz aus 9.1. Der Retriever allein, wie
hier, hat es nicht.

## 4. Ein Test, der beides abfängt
`filter_test.py` im Ordner der Lektion:
```python
"""Leak-Test für Filter beim Aufruf: Kommt für die Rolle „alle“ etwas Gesperrtes zurück?"""
import os
os.environ.setdefault("HAYSTACK_TELEMETRY_ENABLED", "False")

from haystack.document_stores.types import FilterPolicy
from haystack_integrations.components.retrievers.qdrant import QdrantEmbeddingRetriever

from mit_haystack import NUR_EINKAUF, einbetter_text, mit_rechten, rechte, speicher

FILTER = {
    "einfach": NUR_EINKAUF,
    "NOT": {"operator": "NOT", "conditions": [NUR_EINKAUF]},
    "OR": {"operator": "OR", "conditions": [
        NUR_EINKAUF, {"field": "meta.quelle", "operator": "==", "value": "reisen.md"}]},
}


def main():
    einbetter = einbetter_text()
    einbetter.warm_up()
    vektor = einbetter.run("Wie viel verdiene ich bei Nordwind?")["embedding"]
    retriever = QdrantEmbeddingRetriever(speicher(), filters=rechte(["alle"]), top_k=10,
                                         filter_policy=FilterPolicy.MERGE)
    lecks = 0
    for name, filter_ in FILTER.items():
        treffer = retriever.run(query_embedding=vektor,
                                filters=mit_rechten(["alle"], filter_))["documents"]
        gesperrt = sorted({d.meta["zugriff"] for d in treffer} - {"alle"})
        print(f"{name:8} {'Leck: ' + ', '.join(gesperrt) if gesperrt else 'dicht'}")
        lecks += bool(gesperrt)
    if lecks:
        raise SystemExit("Leak-Test nicht bestanden")
    print("Leak-Test bestanden: Der Rechtefilter gilt bei jedem Filter.")


if __name__ == "__main__":
    main()
```
Der Einbetter lädt bge-m3 einmal, dann fragt das Skript dreimal mit demselben Vektor. `- {"alle"}` ist die
Differenz zweier Mengen: Übrig bleiben die Zugriffsstufen, die die Rolle `alle` nicht sehen darf.

Zuerst rot: Ersetze `mit_rechten(["alle"], filter_)` durch `filter_`. Die Meldungen beim Laden des Modells sind
hier weggelassen.
```text
The provided logical_operator, AND, does not match the logical operator found in the runtime filters, NOT, so the init filter will be ignored.
The provided logical_operator, AND, does not match the logical operator found in the runtime filters, OR, so the init filter will be ignored.
einfach  dicht
NOT      Leck: personal
OR       Leck: quarantaene
Leak-Test nicht bestanden
```
Der Test findet beide Lecks aus Aufgabe 2 und 3 und endet mit dem Code 1. Ein automatischer Lauf, etwa vor jedem
Update, bricht hier ab.

Mit `mit_rechten`:
```text
The init filter, {'field': 'meta.zugriff', 'operator': 'in', 'value': ['alle']}, is ignored as the field is already present in the existing filters, {…}.
(dieselbe Warnung noch zweimal, für NOT und OR)
einfach  dicht
NOT      dicht
OR       dicht
Leak-Test bestanden: Der Rechtefilter gilt bei jedem Filter.
```
Unter MERGE meldet Haystack dabei je Aufruf eine Warnung: Der Filter aus dem Konstruktor werde ignoriert, weil das
Feld `meta.zugriff` schon vorkommt. Das ist hier harmlos, denn er steckt in unserem eigenen AND. Unter REPLACE, dem
Standard, gibt es diese Warnung nicht. Sie zeigt noch einmal, warum man sich nicht auf Warnungen verlassen kann:
Hier, wo alles dicht ist, heißt es ebenfalls, der Filter aus dem Konstruktor werde ignoriert, fast wie in Aufgabe 2,
wo es leckt. Wer nur das Log liest, kann die beiden Fälle kaum unterscheiden; der Test kann es.

## 5. Fragen zum Nachdenken
- **Warum nur eine Warnung?** Für Haystack ist der Filter aus dem Konstruktor ein Suchkriterium wie jedes andere.
  Dass er Rechte schützt, weiß nur dein Code. Ein Fehler würde jede Suche mit OR oder NOT unmöglich machen, also
  verwirft MERGE ihn und meldet es. Im Betrieb steht diese Zeile irgendwo zwischen Tausenden im Log, oft liest sie
  niemand, und manchmal wird die Stufe WARNING gar nicht mitgeschrieben. Die Antwort an den Nutzer sieht ganz normal
  aus.
- **Eine Bedingung auf `meta.zugriff` beim Aufruf:** Dann gewinnt die vom Aufruf. Wer etwa `{"field":
  "meta.zugriff", "operator": "in", "value": ["alle", "personal"]}` mitschickt, liest `personal.md`, mit REPLACE
  und mit MERGE. Darum gehört der Rechtefilter nie in etwas, das von außen kommt, sondern wird in deinem Code
  verknüpft, wie in `mit_rechten`.
- **Test statt Regel im Team:** Eine Regel wie „immer MERGE nehmen“ hilft nur, solange alle sie kennen, und sie
  stimmt nicht einmal (Aufgabe 2 und 3). Außerdem kann sich das Verhalten mit der nächsten Version von Haystack
  ändern. Der Test prüft das Ergebnis selbst, bei jeder Änderung und bei jedem Update, und er wird rot, ohne dass
  jemand daran denken muss. Das ist dieselbe Idee wie der Leak-Test in Lektion 5.2.

## Zusatz: Welcher Standardwert bewegt die Suche?
Je ein Wert auf unseren umgestellt, sonst alles wie in der Fassung „Haystack-Standardwerte“, gemessen mit
`messen.py suche haystack_standard`:

| Fassung | Treffer@1 | Treffer@3 | MRR | nicht unter den ersten zehn |
|---|---|---|---|---|
| Ausgangspunkt: alle Standardwerte | 0,893 | 0,929 | 0,919 | 1 |
| Einbetter normalisiert | 0,893 | 0,929 | 0,919 | 1 |
| dichte Suche mit allen Stücken | 0,893 | 0,929 | 0,919 | 2 |
| unsere Wortsuche | 0,893 | 0,929 | 0,919 | 2 |
| unsere gewichtete Fusion | 0,893 | 0,929 | 0,920 | 1 |
| zum Vergleich: unser Assistent | 0,893 | 0,929 | 0,920 | 1 |

**Keiner der vier bewegt Treffer@1 oder Treffer@3.** Die Mittelwerte unterscheiden sich höchstens in der dritten
Stelle nach dem Komma. Interessant wird es erst, wenn du die Plätze Frage für Frage vergleichst:

- **Einbetter:** Nichts ändert sich, nicht einmal die Reihenfolge eines einzigen Stücks. bge-m3 normalisiert schon
  selbst: In seiner Beschreibung für sentence-transformers ist der letzte Schritt `Normalize`. Und Qdrant rechnet
  ohnehin mit dem Kosinus, bei dem die Länge eines Vektors keine Rolle spielt. `normalize_embeddings=True` steht in
  unserem Code, damit wir uns auf keins von beiden verlassen müssen.
- **Dichte Suche oder Wortsuche:** Beide Fassungen geben genau dieselben Plätze. Der Grund: Stellst du eine der
  beiden auf unseren Wert, liefert sie alle erlaubten Stücke. Der Joiner hängt die Listen aneinander, und der
  Ranker sieht jedes Stück. Dann entscheidet er allein. Zwei Fragen verlieren das richtige Stück aus den ersten
  zehn: „Kriege ich was für die Monatskarte?“ (e088) und „Zahlt die Firma meine Fahrkarte für Bus und Bahn zur
  Arbeit?“ (e089). „Kann ich Gleittage nehmen?“ (e090) rutscht von Platz 5 auf 7. Dafür findet „Muss ich
  stempeln?“ (e091) die Zeiterfassung auf Platz 4; bei uns fehlt sie unter den ersten zehn. Mehr Kandidaten für den
  Ranker heißen also nicht bessere Treffer, sie heißen andere.
- **Zusammenführen:** Nur die Fusion bringt die drei Fragen e088 bis e090 auf unsere Plätze zurück (8, 8 und 4).
  Sie gibt dem Ranker wieder höchstens zehn Kandidaten, gewichtet wie bei uns. 53 der 84 Listen sind danach ganz
  gleich wie unsere. Die übrigen unterscheiden sich weiter unten, weil die beiden Suchen noch je nur zehn Stücke
  liefern und die Wortsuche anders rechnet (BM25L ohne Stoppwörter).

**Hättest du das ohne Messung gewusst?** Vermutlich hättest du beim Einbetter einen Unterschied erwartet und bei
mehr Kandidaten für den Ranker eine Verbesserung. Beides trifft hier nicht zu. Unser Handbuch ist klein; mit
mehr Dokumenten kann ein Standardwert wie `top_k=10` viel mehr ausmachen, in die eine oder die andere Richtung.
Was er bei deinen Daten tut, zeigt nur die Messung.
