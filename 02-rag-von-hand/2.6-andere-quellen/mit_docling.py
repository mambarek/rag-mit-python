# /// script
# requires-python = ">=3.12"
# dependencies = ["docling==2.158.0", "numpy==2.5.5", "sentence-transformers==6.3.0"]
# ///
"""Optional (Lektion 2.6, Teil 5): dasselbe PDF mit Docling, gemessen mit derselben Suche.

Aufruf in diesem Ordner: uv run mit_docling.py
Der erste Start holt rund 1 GB Pakete und lädt danach die Modelle von Docling.
"""
import time

from quellen import BEISPIELE, drucke, markdown_stuecke, platz_eins, testfragen, zerlege


def umwandeln(pdf):
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    # Unser PDF hat echten Text: Texterkennung (OCR) braucht es nicht, das spart Zeit
    optionen = PdfPipelineOptions(do_ocr=False)
    umwandler = DocumentConverter(
        format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=optionen)})
    beginn = time.perf_counter()
    dokument = umwandler.convert(pdf).document
    dauer = time.perf_counter() - beginn
    print(f"Umwandlung: {dauer:.1f} s für {dokument.num_pages()} Seiten")
    return dokument.export_to_markdown()


def main():
    markdown = umwandeln(BEISPIELE / "handbuch.pdf")
    print("\nAusschnitt aus dem Markdown:\n")
    anfang = markdown.index("## Verpflegung")
    print(markdown[anfang:markdown.index("## Bewirtung")].strip())
    stuecke = [f"{a.titel}: {a.text}" for a in zerlege(markdown, "handbuch.pdf")]

    from sentence_transformers import SentenceTransformer

    modell = SentenceTransformer("BAAI/bge-m3")

    def embed(texte):
        return modell.encode(texte, normalize_embeddings=True)

    fragen = testfragen()
    print(f"\n{len(fragen)} Fragen, richtiges Stück auf Platz 1:")
    for name, liste in [("Docling", stuecke), ("Markdown-Dateien", markdown_stuecke())]:
        ergebnis = platz_eins(liste, fragen, embed)
        drucke(f"{name}: {ergebnis['platz_1']} ({len(liste)} Stücke)")


if __name__ == "__main__":
    main()
