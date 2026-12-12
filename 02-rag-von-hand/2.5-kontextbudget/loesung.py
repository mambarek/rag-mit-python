# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy==2.5.5", "sentence-transformers==6.3.0", "openai==3.62.2",
#                 "python-dotenv==1.2.4", "tokenizers==0.23.3"]
# ///
"""Musterlösung 2.5: zu große Stücke überspringen statt aufhören.

Start in diesem Ordner: uv run loesung.py
"""
from budget import (AUSFUEHRLICH, LANGE_FRAGE, RESERVE, abschnitte, baue_prompt, fenster,
                    fuelle, lade_embed, lade_tokenizer, miss_rahmen, prompt_tokens, punkt,
                    suche, verbinden)


def fuelle_luecken(tokenizer, regeln, frage, treffer, grenze, rahmen):
    """Wie fuelle, aber ein Stück, das nicht passt, wird übersprungen."""
    gewaehlt, weggelassen = [], []
    for t in treffer:
        prompt = baue_prompt(frage, gewaehlt + [t])
        if prompt_tokens(tokenizer, regeln, prompt, rahmen) > grenze:
            weggelassen.append(t)
        else:
            gewaehlt.append(t)
    return gewaehlt, weggelassen


if __name__ == "__main__":
    tok, ab = lade_tokenizer(), abschnitte()
    treffer = suche(LANGE_FRAGE, ab, lade_embed(), k=len(ab))
    rahmen = miss_rahmen(verbinden(), tok, AUSFUEHRLICH)
    groesse = fenster()
    for reserve in (RESERVE, 1700):
        grenze = groesse - reserve
        for name, verfahren in (("fuelle", fuelle), ("fuelle_luecken", fuelle_luecken)):
            gewaehlt, _ = verfahren(tok, AUSFUEHRLICH, LANGE_FRAGE, treffer, grenze, rahmen)
            prompt = baue_prompt(LANGE_FRAGE, gewaehlt)
            gelesen = prompt_tokens(tok, AUSFUEHRLICH, prompt, rahmen)
            print(f"Reserve {punkt(reserve)}, {name:<15}{len(gewaehlt):>3} Stücke, "
                  f"Prompt {punkt(gelesen)} Tokens, {grenze - gelesen} bis zur Grenze frei")
