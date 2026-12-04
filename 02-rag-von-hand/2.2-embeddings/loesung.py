"""Musterlösung 2.2: schwache Treffer aussortieren."""


def ueber_schwelle(treffer, minimum):
    """treffer: Liste aus (Ähnlichkeit, Text)."""
    return [(wert, text) for wert, text in treffer if wert >= minimum]


if __name__ == "__main__":
    beispiel = [(0.693, "Urlaub"), (0.514, "Homeoffice"), (0.497, "Spesen")]
    print(ueber_schwelle(beispiel, 0.6))
