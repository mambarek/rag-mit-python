"""Speicher sparen: weniger Zahlen (Matryoshka) und weniger Bit je Zahl (Quantisierung)."""
import sys

import numpy as np

from dokument import lade
from experiment import lies_testset, platz
from hybrid import rangliste
from indexieren import einbettungstext, indexiere, verbinde
from modelle import lade_embedding
from vergleiche import urteil

ZAHLEN = [1024, 512, 256, 128, 64]


def kuerze(vektoren, zahlen):
    """Matryoshka: die ersten Zahlen behalten und wieder auf Länge eins bringen."""
    teil = vektoren[:, :zahlen]
    return teil / np.linalg.norm(teil, axis=1, keepdims=True)


def als_int8(vektoren, stuecke):
    """Jede Zahl auf 256 Stufen; die Spanne je Stelle im Vektor kommt aus den Stücken."""
    unten, oben = stuecke.min(axis=0), stuecke.max(axis=0)
    stufe = (oben - unten) / 255
    return np.clip(np.round((vektoren - unten) / stufe) - 128, -128, 127).astype(np.int8)


def als_bits(vektoren):
    """Ein Bit je Zahl: 1, wenn sie größer als null ist; je acht Bit in ein Byte."""
    return np.packbits(vektoren > 0, axis=1)


def hamming(bits, frage):
    """Zahl der Bits, in denen sich jedes Stück von der Frage unterscheidet."""
    return np.unpackbits(bits ^ frage, axis=1).sum(axis=1)


def kennzahlen(plaetze):
    """Treffer@1 und MRR; ein Platz None (nicht gefunden) zählt null."""
    treffer1 = sum(p == 1 for p in plaetze) / len(plaetze)
    mrr = sum(1 / p for p in plaetze if p) / len(plaetze)
    return treffer1, mrr


def plaetze(werte, stuecke, fragen):
    """Werte je Frage und Stück (größer = ähnlicher) → Platz des richtigen Abschnitts."""
    return [platz(rangliste(w), stuecke, set(f["quellen"])) for w, f in zip(werte, fragen)]


def vektoren(name, stuecke, fragen):
    modell = lade_embedding(name)
    texte = [einbettungstext(s) for s in stuecke]
    s = modell.encode_document(texte, normalize_embeddings=True)
    f = modell.encode_query([x["frage"] for x in fragen], normalize_embeddings=True)
    return modell, s, f


def spalte(neu, alt=None):
    """Treffer@1, dazu das Urteil gegen alt (wie vergleiche.py); ohne alt nur die Zahl."""
    treffer1 = kennzahlen(neu)[0]
    if alt is None:
        return f"{treffer1:.2f}"
    return f"{treffer1:.2f} {urteil(alt, neu)[2]}"


def matryoshka(stuecke, fragen):
    vek, ergebnis = {}, {}  # je Modell: die Vektoren und je Länge die Plätze
    for name in ("bge-m3", "qwen3-0.6b"):
        _, s, f = vektoren(name, stuecke, fragen)
        vek[name] = s, f
        ergebnis[name] = {z: plaetze(kuerze(f, z) @ kuerze(s, z).T, stuecke, fragen)
                          for z in ZAHLEN}
    print(f"{'Zahlen':>6}{'Byte':>6}  {'bge-m3':<24}qwen3-0.6b    (Treffer@1, gegen 1024)")
    for z in ZAHLEN:
        # jede Länge gegen die volle; die Zeile 1024 ist selbst der Bezug
        spalten = [spalte(ergebnis[n][z], ergebnis[n][1024] if z < 1024 else None)
                   for n in ergebnis]
        print(f"{z:>6}{z * 4:>6}  {spalten[0]:<24}{spalten[1]}")
    s, f = vek["qwen3-0.6b"]
    roh = plaetze(f[:, :256] @ s[:, :256].T, stuecke, fragen)  # Länge jetzt unter 1
    print(f"qwen3-0.6b, 256 Zahlen, nicht neu normalisiert: "
          f"{spalte(roh, ergebnis['qwen3-0.6b'][256])}")


def quantisieren(stuecke, fragen):
    _, s, f = vektoren("bge-m3", stuecke, fragen)
    s8, f8 = als_int8(s, s), als_int8(f, s)  # Spanne nur aus den Stücken
    sb, fb = als_bits(s), als_bits(f)
    formen = [
        ("float32", s.nbytes // len(s), f @ s.T),
        ("int8", s8.nbytes // len(s), f8.astype(np.int32) @ s8.astype(np.int32).T),
        # ganze Zahlen: Gleichstand kommt oft vor, dann entscheidet die Sortierung
        ("binär (Hamming-Abstand)", sb.nbytes // len(s), [-hamming(sb, q) for q in fb]),
    ]
    print(f"{'bge-m3, 1024 Zahlen':<25}{'Byte':>5}  Treffer@1, gegen float32")
    voll = plaetze(formen[0][2], stuecke, fragen)  # float32 ist der Bezug
    for name, byte, werte in formen:
        neu = plaetze(werte, stuecke, fragen)
        print(f"{name:<25}{byte:>5}  {spalte(neu, None if name == 'float32' else voll)}")


def qdrant(stuecke, fragen):
    from qdrant_client import models

    modell, _, f = vektoren("bge-m3", stuecke, fragen)
    client, ziel = verbinde(), "handbuch-binaer"
    binaer = models.BinaryQuantization(  # PINNED: die kleinen fest im Arbeitsspeicher
        binary=models.BinaryQuantizationConfig(memory=models.Memory.PINNED))
    indexiere(client, modell, stuecke, ziel, binaer)  # die vollen kommen auf die Platte
    print(f"Sammlung „{ziel}“: {client.count(ziel).count} Punkte, binär quantisiert")
    arten = {
        "volle Vektoren": models.QuantizationSearchParams(ignore=True),
        "binär ohne Rescoring": models.QuantizationSearchParams(rescore=False),
        # Rescoring: doppelt so viele Kandidaten binär, dann mit den vollen neu ordnen
        "binär mit Rescoring": models.QuantizationSearchParams(rescore=True,
                                                               oversampling=2.0),
    }
    voll = None
    for art, quantisierung in arten.items():
        such = models.SearchParams(quantization=quantisierung)
        gefunden = []
        for frage, vektor in zip(fragen, f):
            punkte = client.query_points(ziel, query=vektor.tolist(), limit=10,
                                         search_params=such).points
            gefunden.append(platz([p.id for p in punkte], stuecke, set(frage["quellen"])))
        print(f"{art:<22}{spalte(gefunden, voll)}")
        voll = voll or gefunden
    client.delete_collection(ziel)  # nur zum Ausprobieren
    print(f"Sammlung „{ziel}“ wieder gelöscht")


def main():
    befehle = {"matryoshka": matryoshka, "quantisieren": quantisieren, "qdrant": qdrant}
    if len(sys.argv) != 2 or sys.argv[1] not in befehle:
        sys.exit("Aufruf: uv run python sparen.py matryoshka | quantisieren | qdrant")
    befehle[sys.argv[1]](lade(), lies_testset())


if __name__ == "__main__":
    main()
