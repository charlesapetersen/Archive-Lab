#!/usr/bin/env python3
"""Stage 20 handwritten Yucatec Maya Caste War letter sides (1847-1857) from Bolles & Poot Tuz."""
import argparse
from pathlib import Path
import subprocess

import common
import extension_manifest as ext

STRATUM = "L81"
SOURCE = "bolles-caste-war-maya"
PDF_URL = "https://www.davidsbooks.org/Tratados.pdf"
EDITION_URL = "http://www.davidsbooks.org/Tratados.pdf"
WORK_URL = "https://www.davidsbooks.org/"
PDF_SHA256 = "4dfc58f145f7794cadcf5e5b707be68740f1912761d6d1644fc621fe8ca77a5c"

# Selected 20 complete, single-image handwritten Yucatec Maya sides without
# ellipsis lacunae or bracketed reconstructions. Pages 261-275 are the 15
# consecutive lined-paper leaves of the unique Berendt manuscript copy of
# Letter 79 (Jan 24, 1850; original whereabouts unknown). Pages 93, 112, 430,
# 431, and 450 are AGEY/BVY original Caste War letters (1847-1857).
SELECTED_PAGES = (
    (93, "doc023_p01", {"doc_id": "23", "date": "1847-11-28", "archive": "AGEY"}),
    (112, "doc028_p01", {"doc_id": "28", "date": "1848-04-28", "archive": "AGEY"}),
    *((p, f"doc079_p{p - 260:02d}", {"doc_id": "79", "date": "1850-01-24", "archive": "UPenn Berendt-Brinton"})
      for p in range(261, 276)),
    (430, "doc116_p01", {"doc_id": "116", "date": "1852-02-09", "archive": "AGEY"}),
    (431, "doc116_p02", {"doc_id": "116", "date": "1852-02-09", "archive": "AGEY"}),
    (450, "doc124_p01", {"doc_id": "124", "date": "1857-08-26", "archive": "BVY/AGEY"}),
)


def extract_page_truth(pdf: Path, pdf_page: int) -> str:
    """Extract the line-for-line paleographic transcription for one PDF page."""
    raw = subprocess.check_output(
        ["pdftotext", "-f", str(pdf_page), "-l", str(pdf_page), str(pdf), "-"]
    ).decode("utf-8", errors="replace")
    lines = [line.strip() for line in raw.splitlines()]
    while lines and not lines[-1]:
        lines.pop()

    if pdf_page == 93:
        if not (lines[0].startswith("23.") and "(agey)" in lines[1]):
            raise ValueError(f"Unexpected header on page {pdf_page}: {lines[:3]}")
        body = lines[2:]
    elif pdf_page == 112:
        if not (lines[0].startswith("28.") and "(agey)" in lines[1]):
            raise ValueError(f"Unexpected header on page {pdf_page}: {lines[:3]}")
        body = lines[2:]
    elif pdf_page == 430:
        if not (lines[0].startswith("116.") and "(agey)" in lines[0]):
            raise ValueError(f"Unexpected header on page {pdf_page}: {lines[:2]}")
        body = lines[1:]
    elif pdf_page == 431:
        body = lines
    elif pdf_page == 450:
        if not (lines[0].startswith("124.") and "(bvy)" in lines[1]):
            raise ValueError(f"Unexpected header on page {pdf_page}: {lines[:3]}")
        body = lines[2:]
    elif pdf_page == 261:
        if not (lines[0].startswith("79.") and "1850" in lines[1]):
            raise ValueError(f"Unexpected header on page {pdf_page}: {lines[:3]}")
        foot = next(i for i, line in enumerate(lines) if line == "144")
        body = [line.replace("ti t144 tzolah", "ti t tzolah") for line in lines[2:foot]]
    elif pdf_page == 262:
        foot = next(i for i, line in enumerate(lines) if line == "145")
        body = [line.replace("kechuc145", "kechuc") for line in lines[:foot]]
    elif 263 <= pdf_page <= 275:
        body = lines
    else:
        raise ValueError(f"Unexpected page {pdf_page}")

    cleaned = [" ".join(line.split()) for line in body]
    cleaned = [line for line in cleaned if line]
    if not cleaned:
        raise ValueError(f"Empty transcription on page {pdf_page}")
    return "\n".join(cleaned)


def stage(pdf: Path, output: Path, *, verify: bool = False):
    if common.sha256(pdf) != PDF_SHA256:
        raise ValueError("Expected the pinned Tratados.pdf bytes")
    pages = []
    for pdf_page, page_id, meta in SELECTED_PAGES:
        jpegs = common.pdf_extract_jpegs(pdf, pdf_page, count=1)
        truth = extract_page_truth(pdf, pdf_page)
        pages.append(ext.StagedPage(
            page_id,
            jpegs[0],
            truth,
            {"source_page": pdf_page, **meta},
            suffix=".jpg",
        ))
    return ext.stage_stratum(output, pages, fields={
        "stratum": STRATUM,
        "source": SOURCE,
        "collection": "Caste War Literature (Bolles & Poot Tuz, 2020-2026), Yucatec Maya letters 1847-1857",
        "track": "breadth",
        "language": "Yucatec Maya",
        "script": "Latn",
        "era": "1847-1857",
        "kind": "Handwritten correspondence",
        "item_url": WORK_URL,
        "work_url": WORK_URL,
        "edition_url": EDITION_URL,
        "reference_url": PDF_URL,
        "source_pdf_sha256": PDF_SHA256,
        "publication_city": "Tihosuco",
        "publication_country": "Mexico",
        "licence": (
            "19th-century historical manuscripts held at AGEY, BVY, and the UPenn "
            "Berendt-Brinton Linguistic Collection. Facsimile compilation and transcription "
            "by David Bolles and Antonia Poot Tuz (davidsbooks.org). "
            "Private evaluation, publish_image=false."
        ),
        "convention": (
            "Extract the publisher's embedded JPEG scan losslessly for each complete single-page "
            "manuscript side (pdfimages -all). Extract the adjacent line-for-line paleographic "
            "transcription preserving colonial/19th-century Maya orthographic characters "
            "(including U+0254, U+0127, U+01BA), original line breaks, and punctuation in NFC; "
            "strip PDF document headings, inline footnote markers (144, 145), and footnote text. "
            "Segmented/reconstructed editions and pages with ellipsis lacunae or omitted lines "
            "(e.g. pp. 240, 443-444, 448) are excluded."
        ),
        "contamination": (
            "The compilation PDF is publicly hosted at davidsbooks.org; some original manuscripts "
            "are also digitized at AGEY/BVY and Princeton University Library (other Caste War letters). "
            "No named OCR/HTR training release containing these pages was found. Proprietary model "
            "exposure is unknown."
        ),
    }, image_checks={"fmt": "JPEG", "min_side": 600, "portrait": True}, verify=verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    stage(args.pdf, args.output, verify=args.verify)
