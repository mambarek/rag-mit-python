"""Musterlösung 5.1: vier eigene ähnliche Fragen, alter und neuer Weg nebeneinander."""
from assistent import NICHT_DA, Assistent, nummeriert
from messen import alter_weg

FRAGEN = [  # Thema im Handbuch, Antwort nicht
    "Wie lange dauert das Mentoring für Werkstudenten?",
    "Wird die Fahrtzeit zu einem Kurs als Arbeitszeit gezählt?",
    "Wie lange dauert die Lieferung eines neuen Monitors?",
    "Wie oft muss ich mein Passwort ändern?",
]


def main():
    assistent = Assistent()
    for frage in FRAGEN:
        quellen = nummeriert(assistent.finde(frage))
        alt = alter_weg(assistent.client, frage, quellen)
        neu, a = assistent.entscheide(frage, quellen)
        print(frage)
        print(f"  alt:   {alt}")
        print(f"  neu:   {neu}")
        if neu != NICHT_DA:
            for b in a.belege:
                print(f"  Beleg: „{b}“")


if __name__ == "__main__":
    main()
