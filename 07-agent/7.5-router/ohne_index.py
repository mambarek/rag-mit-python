"""Neu in 7.5: Suche ohne Index. Ein Agent sucht Wörter, liest Abschnitte zur Laufzeit."""
import argparse
import json
import os

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware
from langchain_core.messages import AIMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from openai import OpenAI

from assistent import K, NICHT_DA, ROLLEN, Assistent, nummeriert
from crag import melde
from dokument import lade
from spur import Spur

MAX_AUFRUFE = 8  # Modellaufrufe des Agenten, danach endet er ohne Fehler
GRENZE = "Model call limits exceeded"  # so beginnt die Nachricht der Middleware am Ende
BEISPIEL = "Wofür brauche ich das Formular F-17?"

# Wie in 7.4 zählt jedes Zeichen, auch jeder Zeilenumbruch.
REGELN = """Du suchst im Handbuch der Nordwind GmbH die Abschnitte, die eine Frage \
beantworten.
Es gibt keinen Suchindex. Mit suche_woerter findest du Abschnitte, in denen eines von \
mehreren Wörtern
vorkommt; Wortanfänge reichen, "parkpl" findet Parkplatz und Parkplätze. Findest du \
nichts, probiere
andere Wörter, so wie ein Handbuch die Sache nennen würde. Lies die passenden Abschnitte \
mit
lies_abschnitt, höchstens drei, bevor du fertig bist. Dann antworte mit: fertig"""


class OhneIndex(Assistent):
    """entscheide aus 6.3 wie gehabt, aber ohne Qdrant, bge-m3 und Reranker."""

    def __init__(self, rolle="alle"):  # ersetzt __init__ aus 6.3: kein Index
        load_dotenv()
        self.client = OpenAI(base_url=os.environ["LLM_BASE_URL"],
                             api_key=os.environ.get("LLM_API_KEY", "lokal"))
        # Rechte wie 5.2, Quarantäne wie 5.3: nur, was die Rolle lesen darf
        self.stuecke = [s for s in lade() if s.zugriff in ROLLEN[rolle]]


def modell():
    """Das Sprachmodell für den Agenten, wie in 7.2."""
    return ChatOpenAI(model=os.environ["LLM_MODEL"], base_url=os.environ["LLM_BASE_URL"],
                      api_key=os.environ.get("LLM_API_KEY", "lokal"), temperature=0,
                      extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")))


def nach_abschnitten(stuecke):
    """Herkunft -> ihre Stücke. Ein Abschnitt kann aus mehreren Stücken bestehen."""
    abschnitte = {}
    for s in stuecke:
        abschnitte.setdefault(s.herkunft, []).append(s)
    return abschnitte


def werkzeuge(abschnitte):
    """Die zwei Werkzeuge des Agenten: Wörter suchen wie grep -i, Abschnitt lesen."""

    @tool
    def suche_woerter(woerter: str) -> str:
        """Sucht Wörter im Handbuch, durch Leerzeichen getrennt, Groß- und Kleinschreibung
        egal, Wortanfänge reichen. Liefert Abschnitte, sortiert nach der Zahl der Wörter."""
        teile = [w.lower() for w in woerter.split() if len(w) > 2]
        zahl = {}
        for herkunft, liste in abschnitte.items():
            # wie grep in der Datei: die Überschriften gehören dazu
            text = " ".join([herkunft] + [s.text for s in liste]).lower()
            zahl[herkunft] = sum(w in text for w in teile)
        treffer = sorted((h for h in zahl if zahl[h]), key=lambda h: -zahl[h])[:8]
        return "\n".join(f"{h} ({zahl[h]} Wörter)" for h in treffer) or "Keine Treffer."

    @tool
    def lies_abschnitt(herkunft: str) -> str:
        """Liest einen Abschnitt ganz. herkunft wie in den Treffern,
        etwa „Kapitel › Abschnitt“."""
        liste = abschnitte.get(herkunft.strip())
        if not liste:
            return "Diesen Abschnitt gibt es nicht."
        return "\n\n".join(s.text for s in liste)

    return [suche_woerter, lies_abschnitt]


def gelesen_aus(abschnitte, aufrufe):
    """Die gelesenen Stücke in der Reihenfolge der Aufrufe, jedes einmal. Wir lesen sie aus
    den Aufrufen ab, denn mehrere Aufrufe einer Antwort laufen gleichzeitig."""
    gelesen = []
    for name, argumente in aufrufe:
        if name == "lies_abschnitt":
            for s in abschnitte.get(str(argumente.get("herkunft", "")).strip(), []):
                if s not in gelesen:
                    gelesen.append(s)
    return gelesen


def finde_ohne_index(assistent, frage, spur=None):
    """Der Agent sucht und liest. Die ersten K gelesenen Stücke gehen weiter wie in 7.4."""
    spur = spur or Spur()
    abschnitte = nach_abschnitten(assistent.stuecke)
    with spur.span("agent") as daten:
        grenze = ModelCallLimitMiddleware(run_limit=MAX_AUFRUFE, exit_behavior="end")
        agent = create_agent(modell(), werkzeuge(abschnitte), system_prompt=REGELN,
                             middleware=[grenze])
        ergebnis = agent.invoke({"messages": [{"role": "user", "content": frage}]})
        antworten = [m for m in ergebnis["messages"] if isinstance(m, AIMessage)]
        # Greift die Grenze, hängt die Middleware eine Nachricht an: kein Modellaufruf
        am_ende = bool(antworten) and str(antworten[-1].content).startswith(GRENZE)
        aufrufe = [(c["name"], c["args"]) for m in antworten for c in m.tool_calls]
        gelesen = gelesen_aus(abschnitte, aufrufe)
        daten.update(werkzeuge=aufrufe, gelesen=[s.herkunft for s in gelesen])
    for name, argumente in aufrufe:
        melde(f"{name}: {', '.join(map(str, argumente.values()))}")
    info = {"gelesen": len(gelesen), "aufrufe": len(antworten) - (1 if am_ende else 0),
            "grenze": am_ende, "werkzeuge": aufrufe}
    return gelesen[:K], info


def beantworte(assistent, frage, spur=None):
    """Wie bei den anderen Varianten: Text, Stücke und was unterwegs geschah."""
    stuecke, info = finde_ohne_index(assistent, frage, spur)
    if not stuecke:
        melde("nichts gelesen")
        return NICHT_DA, [], info  # ohne Quellen fragen wir das Modell nicht
    text, _ = assistent.entscheide(frage, nummeriert(stuecke), spur)
    return text, stuecke, info


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("frage", nargs="*")
    parser.add_argument("--rolle", choices=ROLLEN, default="alle")
    args = parser.parse_args()
    frage = " ".join(args.frage) or BEISPIEL
    text, stuecke, info = beantworte(OhneIndex(args.rolle), frage)
    print(f"Antwort: {text}")
    for n, s in enumerate(stuecke, 1):
        print(f"[{n}] {s.herkunft}")
    print(f"Stücke gelesen: {info['gelesen']}, "
          f"Modellaufrufe des Agenten: {info['aufrufe']}")


if __name__ == "__main__":
    main()
