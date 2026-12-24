#!/usr/bin/env python3
"""Stage 36 manuscript sides of the Eastern Tenek 'Conversacion' (early 18th c.), Hurch & Melendez 2020."""
import argparse
from io import BytesIO
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageChops

import common
import extension_manifest as ext

STRATUM = "L140"
SOURCE = "hurch-melendez-tenek-conversacion"
EDITION_URL = "https://www.digitaliapublishing.com/a/70139/conversacion-en-lengua-huasteca"
PDF_SHA256 = "6a0d4a008f341ba200bd1d2b497e7f96abcdfd03250baa2faba6b95a1588bb50"

# Every transcription page without brackets, ellipses or footnote text or markers; the facsimile is the facing page p-1.
TEXT_PAGES = (69, 73, 77, 85, 93, 101, 105, 109, 113, 121, 129, 133, 137, 141, 145, 149, 153,
              161, 169, 181, 193, 201, 205, 213, 217, 221, 233, 237, 241, 245, 249, 253, 261, 265, 269, 281)


def extract_page_truth(pdf: Path, page: int) -> str:
    """The edition's diplomatic transcription, row by row, without its page number, line numbers or footer."""
    raw = subprocess.check_output(["pdftotext", "-f", str(page), "-l", str(page), "-layout", str(pdf), "-"])
    lines = [line for line in raw.decode("utf-8").splitlines() if line.strip()]
    if not (lines[0].strip() == str(page) and lines[-1].startswith("Hurch_Conversacion.indb")):
        raise ValueError(f"Unexpected header or footer on page {page}")
    body = []
    for line in lines[1:-1]:
        if set(line.strip()) == {"_"}:
            continue
        line = re.sub(r"^ {0,20}\d{1,2} {3,}", "", line)
        body.append(" ".join(line.split()))
    if not body or re.search(r"[\[\]…]|\.\.\.|[^\W\d]1\b", "\n".join(body)):
        raise ValueError(f"Empty or editorially marked transcription on page {page}")
    return "\n".join(body)


def facsimile_png(pdf: Path, page: int) -> bytes:
    """The embedded CMYK JPEG of the facsimile, converted to RGB and stored losslessly."""
    with Image.open(BytesIO(common.pdf_extract_jpegs(pdf, page, count=1)[0])) as scan:
        if scan.mode != "CMYK":
            raise ValueError(f"Page {page}: expected a CMYK facsimile, found {scan.mode}")
        out = BytesIO()
        # The embedded CMYK JPEG is stored inverted.
        ImageChops.invert(scan).convert("RGB").save(out, "PNG")
    return out.getvalue()


def stage(pdf: Path, output: Path, *, verify: bool = False):
    if common.sha256(pdf) != PDF_SHA256:
        raise ValueError("Expected the pinned Hurch & Melendez ePDF bytes")
    pages = [ext.StagedPage(f"pdf{n - 1:03d}", facsimile_png(pdf, n - 1), extract_page_truth(pdf, n),
                            {"source_page": n - 1, "truth_page": n}, suffix=".png") for n in TEXT_PAGES]
    return ext.stage_stratum(output, pages, fields={
        "stratum": STRATUM,
        "source": SOURCE,
        "collection": "Conversacion en lengua huasteca (IAI Berlin, Y 2979 [8]), ed. Hurch and Melendez Guadarrama",
        "track": "breadth",
        "language": "Tének (Huastec) and Spanish",
        "script": "Latn",
        "era": "c. 1700-1730",
        "kind": "Handwritten bilingual phrasebook",
        "item_url": EDITION_URL,
        "work_url": EDITION_URL,
        "edition_url": EDITION_URL,
        "reference_url": EDITION_URL,
        "source_pdf_sha256": PDF_SHA256,
        "publication_city": "Huasteca",
        "publication_country": "Mexico",
        "licence": (
            "Manuscript held by the Ibero-Amerikanisches Institut, Berlin. Facsimile and transcription "
            "from B. Hurch and L. Melendez Guadarrama (eds.), Iberoamericana-Vervuert 2020, copyrighted "
            "edition. Private evaluation, publish_image=false."
        ),
        "convention": (
            "Facsimile: the embedded CMYK JPEG of each manuscript side, inverted to correct its storage, converted to RGB and saved as PNG. "
            "Truth: the editors' exact transcription on the facing page (pdftotext -layout), read row by row "
            "(Spanish then Tének), runs of spaces collapsed, NFC, original spelling and section headings "
            "kept; printed page number, margin line numbers, rules and typesetting footer removed. Pages "
            "with brackets, ellipses, footnotes or note markers are excluded."
        ),
        "contamination": (
            "Commercial scholarly ebook (2020) behind a publisher platform; the manuscript is in the IAI "
            "Berlin collection. No OCR/HTR training release containing these pages was found. Proprietary "
            "model exposure is unknown."
        ),
    }, image_checks={"fmt": "PNG", "min_side": 600, "portrait": True}, verify=verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    stage(args.pdf, args.output, verify=args.verify)
