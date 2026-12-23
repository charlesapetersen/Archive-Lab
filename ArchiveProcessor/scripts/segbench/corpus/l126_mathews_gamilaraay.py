#!/usr/bin/env python3
"""Stage Mathews's 1903 print from ANU's scan and John Giacon's keyed edition."""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unicodedata
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image

from common import write_jsonl

STRATUM = "L126"
SOURCE = "mathews-gamilaraay-1903"
PAGES = (261, 262, 263, 264, 265, 266, 268, 269, 270, 271)
PDF_FIRST_ARTICLE_LEAF = 2
PRINT_FIRST_PAGE = 259
PDF_NAME = "MathewsRH1903Gamilaraay.pdf"
DOCX_NAME = "MathewsRH1903Gamilaraay2016-08-01.docx"
PDF_PIN = "78becb49d07a70dd44761865264e597feb8b42c44d722fea3d64fe879cc225f3"
DOCX_PIN = "f2eca7dd21727c4bc98ffa10096721616b974c9d0589f468dd03a6dd1baea8ef"
DEPOSIT = "https://datacommons.anu.edu.au/DataCommons/rest/records/anudc:6305/data/MathewsRH/"
ARTICLE = "https://doi.org/10.2307/2842812"
WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
PAGE_MARK = re.compile(r"(?:page\s+|p)?(2[5-8][0-9])(?:\s|$)")
HISTORICAL_TEXT = {WORD + "t": None, WORD + "br": "\n", WORD + "tab": "\t"}
EDITORIAL = re.compile(r"\[\[.*?\]\]", re.S)
EDITORIAL_MARKERS = re.compile(r"\[\[|\]\]|\b(?:jgn|zxz|lex)\b|\?{2,}", re.I)


def digest(data: bytes) -> str:
    return sha256(data).hexdigest()


def reference_pages(docx: Path) -> dict[int, str]:
    with ZipFile(docx) as archive:
        doc = ET.fromstring(archive.read("word/document.xml"))
    page = None
    body_by_page: dict[int, list[str]] = {}
    for paragraph in doc.find(WORD + "body"):
        if paragraph.tag != WORD + "p":
            if page in PAGES and paragraph.tag != WORD + "sectPr":
                raise ValueError(f"Unexpected body element on print page {page}")
            continue
        value = "".join(
            (node.text or "") if node.tag == WORD + "t" else HISTORICAL_TEXT[node.tag]
            for node in paragraph.iter()
            if node.tag in HISTORICAL_TEXT
        )
        style = paragraph.find(f"./{WORD}pPr/{WORD}pStyle")
        if style is not None and style.get(WORD + "val") == "Heading3":
            boundary = PAGE_MARK.match(value.strip())
            if boundary:
                page = int(boundary[1])
                if page in body_by_page:
                    raise ValueError(f"Repeated print-page marker {page}")
                body_by_page[page] = []
                continue
        if page is not None:
            body_by_page[page].append(value)

    result = {}
    for page in PAGES:
        if page not in body_by_page or page + 1 not in body_by_page:
            raise ValueError(f"Missing print-page boundary for {page}")
        marked = "\n".join(body_by_page[page])
        if marked.count("[[") != marked.count("]]"):
            raise ValueError(f"Unpaired editorial markup on print page {page}")
        original = EDITORIAL.sub("", marked)
        if EDITORIAL_MARKERS.search(original):
            raise ValueError(f"Unexpected editorial markup on print page {page}")
        lines = [" ".join(line.split()) for line in original.splitlines() if line.strip()]
        text = unicodedata.normalize("NFC", "\n".join(lines))
        if not text:
            raise ValueError(f"No keyed text for print page {page}")
        result[page] = text
    return result


def stage(inputs: Path, output: Path) -> None:
    pdf = inputs / PDF_NAME
    docx = inputs / DOCX_NAME
    for path, expected in ((pdf, PDF_PIN), (docx, DOCX_PIN)):
        if digest(path.read_bytes()) != expected:
            raise ValueError(f"{path.name} differs from the pinned ANU edition")
    references = reference_pages(docx)

    pages = output / "pages"
    pages.mkdir(parents=True)
    rows = []
    with TemporaryDirectory(prefix="mathews-pdfimages-") as temporary:
        for number, reference in references.items():
            leaf = PDF_FIRST_ARTICLE_LEAF + number - PRINT_FIRST_PAGE
            prefix = Path(temporary) / f"leaf-{leaf}"
            subprocess.run(
                ["pdfimages", "-f", str(leaf), "-l", str(leaf), "-png", str(pdf), str(prefix)],
                check=True,
            )
            extracted = list(prefix.parent.glob(f"{prefix.name}-*.png"))
            if len(extracted) != 1:
                raise ValueError(f"Expected one native image for PDF leaf {leaf}")
            page_id = f"p{number}"
            image = pages / f"{SOURCE}__{page_id}.png"
            shutil.move(extracted[0], image)
            with Image.open(image) as scan:
                width, height = scan.size
                scan.verify()
            truth = (reference + "\n").encode("utf-8")
            image.with_suffix(".txt").write_bytes(truth)
            rows.append({
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "source_page": number,
                "source_scan_sha256": PDF_PIN,
                "source_metadata_sha256": DOCX_PIN,
                "collection": "R. H. Mathews, Languages of the Kamilaroi and Other Aboriginal Tribes of New South Wales, 1903",
                "language": "Gamilaraay / Darkinyung / English",
                "script": "Latn",
                "era": "1903",
                "kind": "Printed grammar and wordlists",
                "item_url": ARTICLE,
                "image_url": f"{DEPOSIT}{PDF_NAME}#page={leaf}",
                "reference_url": DEPOSIT + DOCX_NAME,
                "licence": "1903 public-domain print. ANU Data Commons deposit CC BY-NC-SA 4.0.",
                "licence_permits_images": False,
                "publish_image": False,
                "convention": (
                    "Reference uses Giacon's original-orthography layer in published order, "
                    "with whitespace and Unicode NFC normalization. Scoring excludes running heads, "
                    "folios and the editor's explicitly marked interpretations."
                ),
                "contamination": "Public journal pages and keyed scholarly edition. Possible exposure in web crawls.",
                "width": width,
                "height": height,
                "image_sha256": digest(image.read_bytes()),
                "truth_sha256": digest(truth),
                "truth_chars": len(reference),
                "truth_lines": len(reference.splitlines()),
            })
    write_jsonl(output / "source-pairs.jsonl", rows)
    print(len(rows), "pages,", sum(row["truth_chars"] for row in rows), "characters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    stage(args.inputs, args.out)
