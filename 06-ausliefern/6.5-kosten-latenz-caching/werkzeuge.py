"""Neu in 6.5 (freiwillig, Teil 8): fertige Caches aus LangChain. Braucht das Extra
frameworks (uv sync --extra frameworks). Jeder Lauf beginnt mit leeren Caches.

uv run python werkzeuge.py llm          set_llm_cache mit InMemoryCache und SQLiteCache
uv run python werkzeuge.py embeddings   CacheBackedEmbeddings: Einbettungen auf der Platte
"""
import argparse
import json
import os
import shutil
import time
import warnings
from pathlib import Path

from dotenv import load_dotenv

from cache_messen import kuerze
from laden import HANDBUCH
from zeit import dezimal

ORDNER = Path(__file__).with_name("werkzeuge_cache")  # git-ignoriert
FRAGE = "Wie viele Urlaubstage sind in Deutschland üblich? Ein Satz."
VERSUCHE = (("erste Frage", FRAGE), ("gleiche Frage", FRAGE),
            ("doppeltes Leerzeichen", FRAGE.replace("? ", "?  ")))


def absaetze(text):
    return [a.strip() for a in text.split("\n\n") if a.strip()]


def erster_satz(warnung):
    """Eine Warnung ohne Pfad und ohne Link: nur ihr erster Satz."""
    return f"Warnung: {str(warnung.message).split('. ')[0]}"


def llm_caches(args):
    """Der PromptCache in fertig: Schlüssel aus Prompt und allen Einstellungen."""
    with warnings.catch_warnings(record=True) as gemeldet:
        warnings.simplefilter("always")
        from langchain_community.cache import SQLiteCache
    for warnung in gemeldet:
        print(erster_satz(warnung))  # das Paket wird abgelöst
    # Eine Warnung aus dem Inneren des Pakets, nicht aus unserem Code:
    warnings.filterwarnings("ignore", message="The default value of `allowed_objects`")
    from langchain_core.caches import InMemoryCache
    from langchain_core.globals import set_llm_cache
    from langchain_openai import ChatOpenAI

    load_dotenv()
    ORDNER.mkdir(exist_ok=True)
    datenbank = ORDNER / "llm.db"
    datenbank.unlink(missing_ok=True)
    llm = ChatOpenAI(base_url=os.environ["LLM_BASE_URL"], model=os.environ["LLM_MODEL"],
                     api_key=os.environ.get("LLM_API_KEY", "lokal"), temperature=0,
                     extra_body=json.loads(os.environ.get("LLM_EXTRA_BODY", "{}")))
    for name, cache in (("InMemoryCache", InMemoryCache()),
                        ("SQLiteCache", SQLiteCache(database_path=str(datenbank)))):
        set_llm_cache(cache)
        print(f"{name}:")
        for was, frage in VERSUCHE[:3 if name == "InMemoryCache" else 2]:
            start = time.perf_counter()
            llm.invoke(frage)
            print(f"  {was:22} {dezimal(time.perf_counter() - start, 3):>7} s")
    set_llm_cache(None)


def embeddings(args):
    """Einbettungen auf der Platte: Derselbe Text wird nur einmal eingebettet."""
    from langchain_classic.embeddings import CacheBackedEmbeddings
    from langchain_classic.storage import LocalFileStore
    from langchain_huggingface import HuggingFaceEmbeddings

    ablage = ORDNER / "einbettungen"
    shutil.rmtree(ablage, ignore_errors=True)
    basis = HuggingFaceEmbeddings(model_name="BAAI/bge-m3",
                                  encode_kwargs={"normalize_embeddings": True})
    einbettung = CacheBackedEmbeddings.from_bytes_store(
        basis, LocalFileStore(str(ablage)), namespace="bge-m3", key_encoder="sha256")
    texte = absaetze((HANDBUCH / "urlaub.md").read_text(encoding="utf-8"))
    for runde in (1, 2):
        start = time.perf_counter()
        einbettung.embed_documents(texte)
        dauer = dezimal(time.perf_counter() - start, 3)
        print(f"Runde {runde}: {len(texte)} Absätze in {dauer} s")
    start = time.perf_counter()
    for _ in range(2):
        einbettung.embed_query("Wie viele Urlaubstage habe ich?")
    dauer = dezimal(time.perf_counter() - start, 3)
    print(kuerze(f"Zweimal dieselbe Frage: {dauer} s, denn Fragen speichert er nicht"))
    print(f"Dateien im Cache: {len(list(ablage.iterdir()))}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("befehl", choices=("llm", "embeddings"))
    args = parser.parse_args()
    {"llm": llm_caches, "embeddings": embeddings}[args.befehl](args)


if __name__ == "__main__":
    main()
