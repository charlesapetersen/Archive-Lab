#!/usr/bin/env python3
"""Stage 10 manuscript pages of the Yucatec Maya Xiu family papers (1643-1788), transcribed by David Bolles."""
import argparse
from html import unescape
from io import BytesIO
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

import common
import extension_manifest as ext

STRATUM = "L157"
SOURCE = "bolles-xiu-chronicles"
EDITION_URL = "https://davidsbooks.org/www/Xiu%20Chronicles.pdf"
PDF_SHA256 = "4c8e33d157648dad5414a2ee938fd699d7d0a4efc3b41f8ccfaa19f635c63ee7"

# PDF page -> vertical band of the facsimile, in 1250ths, holding exactly the transcribed Maya (None: whole page).
PAGES = {29: (690, 1250), 31: None, 33: None, 35: None, 47: (638, 1100), 58: None,
         98: (0, 1160), 102: (70, 960), 110: (255, 1250), 112: (470, 1250)}
# The editor's bracketed completions of letters absent from the manuscript, and one footnote marker.
COMPLETIONS = {31: ("[or]", "[a]"), 33: ("[lal]",)}
FOOTNOTE_MARKERS = {112: "56"}
WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')


def extract_page_truth(pdf: Path, page: int) -> str:
    """The as-is transcription in the right-hand column, rebuilt line by line with superscripts in place."""
    raw = subprocess.check_output(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), str(pdf), "-"])
    words = [(float(x0), float(y0), float(x1), float(y1), unescape(text))
             for x0, y0, x1, y1, text in WORD.findall(raw.decode("utf-8"))]
    marker = FOOTNOTE_MARKERS.get(page)
    if marker:
        # The marker's second occurrence opens the footnote below the transcript.
        _, footnote_top = sorted(w[1] for w in words if w[4] == marker)
        words = [w for w in words if w[1] < footnote_top and w[4] != marker]
    words = [w for w in words if w[0] >= 500]
    lines = []
    for word in sorted((w for w in words if w[3] - w[1] >= 9), key=lambda w: (w[1] + w[3], w[0])):
        centre = (word[1] + word[3]) / 2
        if not lines or centre - lines[-1][0] > 5:
            lines.append((centre, []))
        lines[-1][1].append(word)
    for word in (w for w in words if w[3] - w[1] < 9):
        min(lines, key=lambda line: abs(line[0] - (word[1] + word[3]) / 2))[1].append(word)
    out = []
    for _, line in lines:
        text, right = "", None
        for x0, _, x1, _, value in sorted(line):
            text += value if right is None or x0 - right < 1 else f" {value}"
            right = x1
        out.append(text)
    body = "\n".join(out)
    for completion in COMPLETIONS.get(page, ()):
        if body.count(completion) != 1:
            raise ValueError(f"Page {page}: expected one {completion}")
        body = body.replace(completion, "")
    if not body or re.search(r"[\[\]…]|\.\.\.|\betc\b", body):
        raise ValueError(f"Empty or editorially marked transcription on page {page}")
    return unicodedata.normalize("NFC", body)


def facsimile_png(pdf: Path, page: int) -> bytes:
    """The embedded manuscript JPEG, cut to the transcribed band and stored losslessly."""
    with Image.open(BytesIO(common.pdf_extract_jpegs(pdf, page, count=1)[0])) as scan:
        image = scan
        if PAGES[page]:
            top, bottom = (round(scan.height * y / 1250) for y in PAGES[page])
            image = scan.crop((0, top, scan.width, bottom))
        out = BytesIO()
        image.save(out, "PNG")
    return out.getvalue()


def stage(pdf: Path, output: Path, *, verify: bool = False):
    if common.sha256(pdf) != PDF_SHA256:
        raise ValueError("Expected the pinned Bolles PDF bytes")
    pages = [ext.StagedPage(f"pdf{n:03d}", facsimile_png(pdf, n), extract_page_truth(pdf, n),
                            {"source_page": n}, suffix=".png") for n in PAGES]
    return ext.stage_stratum(output, pages, fields={
        "stratum": STRATUM,
        "source": SOURCE,
        "collection": "Xiu Chronicles (Xiu family land and nobility papers, Peabody Museum), transcribed by David Bolles",
        "track": "breadth",
        "language": "Yucatec Maya",
        "script": "Latn",
        "era": "1643-1788",
        "kind": "Handwritten Maya legal records and petitions",
        "item_url": EDITION_URL,
        "work_url": EDITION_URL,
        "edition_url": EDITION_URL,
        "reference_url": EDITION_URL,
        "source_pdf_sha256": PDF_SHA256,
        "publication_city": "Oxkutzcab",
        "publication_country": "Mexico",
        "licence": (
            "Manuscript held by the Peabody Museum, Harvard; facsimile and transcription from David Bolles's "
            "self-published PDF, copyrighted. Private evaluation, publish_image=false."
        ),
        "convention": (
            "Facsimile: the embedded grayscale JPEG of the manuscript page, saved as PNG; six pages are cut to "
            "the horizontal band holding the transcribed Maya (Spanish annotations outside it). Truth: the "
            "editor's as-is transcription, rebuilt from PDF word boxes with superscripts in line, NFC, original "
            "spelling and line breaks; three bracketed editorial completions and one footnote marker removed. "
            "Pages with gaps or abbreviated name lists are excluded."
        ),
        "contamination": (
            "The PDF is openly online at davidsbooks.org; family records, not scripture or a canonical text. "
            "No OCR/HTR training release containing these pages was found. Proprietary model exposure is unknown."
        ),
    }, image_checks={"fmt": "PNG", "min_side": 300}, verify=verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    stage(args.pdf, args.output, verify=args.verify)
