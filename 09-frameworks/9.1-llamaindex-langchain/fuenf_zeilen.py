"""Neu in 9.1: RAG in fünf Zeilen, wie im Einstieg der Doku, mit LlamaIndex und seinen
Standardwerten. Umgestellt ist nur, was ohne Cloud nötig ist: unser Modell und bge-m3."""
import argparse
import os
from pathlib import Path

from dotenv import load_dotenv
from huggingface_hub.constants import HF_HUB_CACHE
from llama_index.core import Settings, SimpleDirectoryReader, VectorStoreIndex
from llama_index.embeddings.huggingface import HuggingFaceEmbedding
from llama_index.llms.openai_like import OpenAILike

from mitschnitt import Mitschnitt, zeile

HANDBUCH = Path(__file__).parents[2] / "handbuch"
FRAGEN = ["Wann ist die Kernzeit?", "Wie lange dauert die Probezeit?",
          "Bei welchem Lieferanten soll ich bestellen?"]


def umstellen(http_client=None):
    """Statt der Cloud unser Modell, statt der Standard-Einbettung bge-m3. Sonst nichts."""
    load_dotenv()
    Settings.llm = OpenAILike(model=os.environ["LLM_MODEL"],
                              api_base=os.environ["LLM_BASE_URL"],
                              api_key=os.environ.get("LLM_API_KEY", "lokal"),
                              http_client=http_client)
    # cache_folder: sonst lädt LlamaIndex bge-m3 ein zweites Mal in einen eigenen Ordner
    Settings.embed_model = HuggingFaceEmbedding(model_name="BAAI/bge-m3",
                                                cache_folder=HF_HUB_CACHE)


def baue(ordner=HANDBUCH):
    """Die Zeilen aus der Doku. Zurück kommen der Index, um hineinzuschauen, und die
    Query Engine."""
    dokumente = SimpleDirectoryReader(ordner).load_data()
    index = VectorStoreIndex.from_documents(dokumente)
    return index, index.as_query_engine(similarity_top_k=3)


def antworte(qe, frage):
    """Die fünfte Zeile: fragen. Dazu die Dateien, aus denen die Stücke im Prompt kamen."""
    antwort = qe.query(frage)
    return str(antwort), [n.node.metadata["file_name"] for n in antwort.source_nodes]


def einblick(index, qe):
    """Was die fünf Zeilen still entschieden haben."""
    print(f"Stücke im Index: {len(index.docstore.docs)}")
    vorlage = qe.get_prompts()["response_synthesizer:text_qa_template"]
    print(f"Prompt-Vorlage:\n{vorlage.get_template()}")
    llm = Settings.llm
    print(f"Modell: is_chat_model {llm.is_chat_model}, temperature {llm.temperature}, "
          f"context_window {llm.context_window}\n")


def main():
    p = argparse.ArgumentParser(description="RAG in fünf Zeilen mit LlamaIndex")
    p.add_argument("fragen", nargs="*", default=FRAGEN)
    p.add_argument("--einblick", action="store_true",
                   help="Stücke, Prompt, Einstellungen und Anfragen zeigen")
    args = p.parse_args()
    mitschnitt = Mitschnitt()
    umstellen(mitschnitt.client())
    index, qe = baue()
    if args.einblick:
        einblick(index, qe)
    for frage in args.fragen:
        text, dateien = antworte(qe, frage)
        print(f"Frage: {frage}\nAntwort: {text}\nQuellen: {', '.join(dateien)}")
        for eintrag in mitschnitt.abholen() if args.einblick else []:
            print(f"  {zeile(eintrag)}")
        print()


if __name__ == "__main__":
    main()
