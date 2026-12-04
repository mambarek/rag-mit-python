"""Musterlösung 2.3: Kennzahlen zu den Abschnittslängen."""


def statistik(texte):
    laengen = [len(t) for t in texte]
    if not laengen:
        return {"anzahl": 0, "mittel": 0, "laengster": 0}
    return {"anzahl": len(laengen), "mittel": round(sum(laengen) / len(laengen)),
            "laengster": max(laengen)}


if __name__ == "__main__":
    from pathlib import Path

    from laden import lade

    hier = Path(__file__).parent
    for grenze in (100, 200, 300):
        print(grenze, statistik([a.text for a in lade(hier / "handbuch", grenze)]))
