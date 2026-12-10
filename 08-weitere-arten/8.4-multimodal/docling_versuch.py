# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["docling==2.158.0", "python-dotenv==1.2.4"]
# ///
"""Neu in 8.4: Docling als Praxiswerkzeug. Es liest eine Seite als Bild (Layout, OCR,
Tabellen) und lässt Bilder auf der Seite vom Vision-Modell in Ollama beschreiben.

Eigene Umgebung wie LightRAG in 8.3: Die Kopfzeilen oben nennen das Paket (PEP 723). Beim
ersten Aufruf lädt Docling seine Modelle für Layout und OCR herunter.

  uv run docling_versuch.py                          # B1 und B3, rund eine halbe Minute
  uv run docling_versuch.py bilder/b2_tabelle.png
"""
import argparse
import os
import time
import warnings
from pathlib import Path

from dotenv import load_dotenv

ORDNER = Path(__file__).parent
VORGABE = ("bilder/b1_formular.png", "bilder/b3_diagramm.png")
AUFTRAG = ("Beschreibe dieses Bild in zwei Sätzen. Ist es ein Diagramm, nenne danach jeden "
           "abgelesenen Wert in einer eigenen Zeile in der Form „Beschriftung: Wert“.")


def vlm_modell():
    load_dotenv()
    return os.environ.get("VLM_MODEL", "qwen3-vl:8b-instruct")


def adresse():
    """Derselbe Server wie in multimodal.py: LLM_BASE_URL, ohne Angabe Ollama."""
    load_dotenv()
    basis = os.environ.get("LLM_BASE_URL", "http://localhost:11434/v1")
    return basis.rstrip("/") + "/chat/completions"


def optionen():
    """OCR auf Deutsch; jedes Bild, das Docling auf der Seite findet, geht an Ollama.
    enable_remote_services erlaubt Docling, einen Dienst über das Netz zu rufen."""
    from docling.datamodel.pipeline_options import (OcrAutoOptions, PdfPipelineOptions,
                                                    PictureDescriptionApiOptions)

    werte = PdfPipelineOptions()
    werte.do_ocr = True
    werte.ocr_options = OcrAutoOptions(lang=["de"])
    werte.do_picture_description = True
    werte.enable_remote_services = True
    werte.generate_picture_images = True
    werte.images_scale = 2
    werte.picture_description_options = PictureDescriptionApiOptions(
        url=adresse(), params={"model": vlm_modell(), "temperature": 0, "max_tokens": 500},
        prompt=AUFTRAG, timeout=180)
    return werte


def ohne_fremde_warnungen():
    """Zwei Warnungen aus Paketen, die Docling nutzt, mit dem vollen Pfad auf deinem
    Rechner. Für uns ohne Bedeutung, darum aus; alle anderen Warnungen bleiben."""
    warnings.filterwarnings("ignore", category=SyntaxWarning)
    warnings.filterwarnings("ignore", message="Using padding='same'", category=UserWarning)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("dateien", nargs="*", default=VORGABE)
    args = parser.parse_args()
    ohne_fremde_warnungen()
    from docling.datamodel.base_models import InputFormat
    from docling.document_converter import DocumentConverter, ImageFormatOption

    umwandler = DocumentConverter(
        format_options={InputFormat.IMAGE: ImageFormatOption(pipeline_options=optionen())})
    for datei in args.dateien:
        beginn = time.perf_counter()
        dokument = umwandler.convert(ORDNER / datei).document
        print(f"== {datei}: {time.perf_counter() - beginn:.1f} s, "
              f"{len(dokument.pictures)} Bild(er) erkannt")
        print(dokument.export_to_markdown())


if __name__ == "__main__":
    main()
