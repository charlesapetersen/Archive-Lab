#!/usr/bin/env python3
"""Stage the 22 numbered Yupik pages of the 1972 Kulusiinkut reader."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET

import common
import extension_manifest as ext

STRATUM = "L78"
ARCHIVE_ID = "SY970B1972d"
CATALOGUE = f"https://www.uaf.edu/anla/record.php?identifier={ARCHIVE_ID}"
SCAN_URL = "https://drive.google.com/file/d/1Ivu8mXkPy2MRuq70SK28hQqy0gpJqWHX/view"
EDITION_URL = "https://akuzipik.info/books/Kulusiinkut/"
REFERENCE_URL = (
    "https://raw.githubusercontent.com/SaintLawrenceIslandYupik/digital_corpus/"
    "3646ccb0835c8aecadb1fa58b2c926d82b7319e9/tei/early_readers/02_Kulusiinkut.tei.xml"
)
PDF_SHA256 = "1a091bfb3340248afc0ab1f44db63e02b4c30887a96488b6e0909f2eacb22cc1"
TEI_SHA256 = "e58e72e75df047ff3db245d1a60a59b4611d7e55e62d74ea6cc5072380b3a820"
PAGES = tuple(range(1, 23))


def page_texts(tei):
    edition = ET.parse(tei).getroot()
    if edition.findtext(".//{*}idno[@type='ANLA']") != ARCHIVE_ID:
        raise ValueError("Unexpected archive identifier")
    body, = edition.findall("./{*}text/{*}body")
    if body.get("{http://www.w3.org/XML/1998/namespace}lang") != "ess-us":
        raise ValueError("Expected the original Yupik body")
    page_divs = body.findall("./{*}div[@type='page']")
    if [p.get("n") for p in page_divs] != [str(n) for n in PAGES]:
        raise ValueError("Unexpected page sequence")
    for number, page in zip(PAGES, page_divs):
        paragraph, = page.findall("./{*}p")
        graphic, = paragraph.findall("./{*}graphic")
        if graphic.get("url") != f"{ARCHIVE_ID}-p{number:04d}.png":
            raise ValueError(f"Unexpected image identifier for page {number}")
        yield number, " ".join("".join(paragraph.itertext()).split())


def stage(pdf, tei, output, *, verify=False):
    if common.sha256(pdf) != PDF_SHA256 or common.sha256(tei) != TEI_SHA256:
        raise ValueError("Expected the pinned source PDF and TEI bytes")
    texts = list(page_texts(tei))
    pages = []
    with tempfile.TemporaryDirectory(prefix="w52-kulusiinkut-") as render:
        prefix = Path(render) / "page"
        # Printed p. 1 starts on PDF leaf 5, after the four unnumbered pages.
        subprocess.run(
            ["pdftoppm", "-f", "5", "-l", "26", "-r", "150", "-gray", "-png",
             str(pdf), str(prefix)],
            check=True,
        )
        for number, truth in texts:
            leaf = number + 4
            pages.append(ext.StagedPage(
                f"p{number:02d}", prefix.with_name(f"page-{leaf:02d}.png").read_bytes(),
                truth, {"source_page": leaf, "printed_page": number}, suffix=".png",
            ))
    return ext.stage_stratum(output, pages, fields={
        "stratum": STRATUM,
        "source": "akuzipik-kulusiinkut",
        "collection": f"Kulusiinkut (1972), ANLA {ARCHIVE_ID}",
        "track": "breadth",
        "language": "St. Lawrence Island Yupik",
        "script": "Latn",
        "era": "1972",
        "kind": "Illustrated elementary print",
        "item_url": CATALOGUE,
        "work_url": EDITION_URL,
        "edition_url": SCAN_URL,
        "reference_url": REFERENCE_URL,
        "source_pdf_sha256": PDF_SHA256,
        "source_reference_sha256": TEI_SHA256,
        "publication_city": "Fairbanks",
        "publication_country": "United States",
        "licence": (
            "1972 print edition. Scan access through the Akuzipigelta project. "
            "Digital TEI released under CC BY-NC 4.0 and project access terms. "
            "Private evaluation, publish_image=false."
        ),
        "convention": (
            "Render the complete original printed body sides at 150 dpi. Extract the "
            "published Yupik paragraph for each numbered side. Preserve the edition's "
            "characters and punctuation with NFC and normalize whitespace. Printed folio "
            "numbers, front matter and the separate English text are outside the reference."
        ),
        "contamination": (
            "A digital edition and this title are present in the public Akuzipik text corpus. "
            "Proprietary model exposure is unknown. Exclude any reader trained on these "
            "images or on this title's Akuzipik corpus text."
        ),
    }, image_checks={"fmt": "PNG", "min_side": 1000, "portrait": True}, verify=verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--tei", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    stage(args.pdf, args.tei, args.out, verify=args.verify)
