"""Ein Cross-Encoder von Hand: Frage und Text werden ein Paar, heraus kommt eine Zahl."""
import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

from dokument import lade
from indexieren import einbettungstext
from rerank import MODELL

FRAGE = "Ich ziehe um, krieg ich frei?"
ABSCHNITTE = ["Sonderurlaub", "Bestellungen", "Besuch"]  # richtig, dann hybrid 1 und 2


def main():
    tokenizer = AutoTokenizer.from_pretrained(MODELL)
    modell = AutoModelForSequenceClassification.from_pretrained(MODELL)
    modell.eval()  # nur anwenden, nicht trainieren
    stuecke = lade()
    for name in ABSCHNITTE:
        stueck = next(s for s in stuecke if s.herkunft.endswith(name))
        eingabe = tokenizer(FRAGE, einbettungstext(stueck), return_tensors="pt")
        if name == ABSCHNITTE[0]:
            print("Eingabe:", tokenizer.decode(eingabe["input_ids"][0])[:90], "…")
        with torch.no_grad():  # keine Gradienten: wir bewerten nur
            zahl = modell(**eingabe).logits[0, 0].item()
        print(f"{zahl:6.2f}  {stueck.herkunft}")


if __name__ == "__main__":
    main()
