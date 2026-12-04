"""Musterlösung 2.4: nur die zitierten Quellen zeigen, mit ihrer ursprünglichen Nummer."""
import re


def zitierte(antwort, quellen):
    klammern = re.findall(r"\[([\d,\s]+)\]", antwort)
    nummern = {int(n) for k in klammern for n in re.findall(r"\d+", k)}
    return [(n, q) for n, q in enumerate(quellen, 1) if n in nummern]


if __name__ == "__main__":
    print(zitierte("30 Tage [1].", ["urlaub.md", "arbeit.md"]))
