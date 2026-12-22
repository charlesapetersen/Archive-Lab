#!/usr/bin/env python3
"""Stage original JPEGs and diplomatic page text from the IMP Glavar edition."""
from __future__ import annotations

import argparse
from hashlib import file_digest
from pathlib import Path
from unicodedata import normalize
import xml.etree.ElementTree as ET

import common
import extension_manifest as ext


TEI = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
EDITION = "https://nl.ijs.si/imp/wikivir/dl/WIKI00527-1776.html"
TRANSCRIPT = "https://nl.ijs.si/imp/dl/xml/WIKI00527-1776.xml"
FACSIMILE = "https://nl.ijs.si/imp/wikivir/facs/WIKI00527/WIKI00527.pdf"
TRANSCRIPT_SHA256 = "9381e102336ae675c5cc97ee4319cafea7082fdd8b15914f70449a4757be664b"
FACSIMILE_SHA256 = "0f2e49159f6c6240b4c63103fdc00baefd5d25260d46d53301c1c96e8b8cf2c2"
SOURCE_PAGES = 105
TEXT_CONTAINERS = {TEI + name for name in ("body", "div", "head", "p")}


def diplomatic_pages(root: ET.Element) -> list[tuple[int, str, str]]:
    """Split in document order at the edition's numbered, image-linked page breaks."""
    body = root.find(f"{TEI}text/{TEI}body")
    facsimile = root.find(f"{TEI}facsimile")
    if body is None or facsimile is None:
        raise ValueError("Expected IMP body and facsimile sections")
    sources = {}
    for surface in facsimile.findall(f"{TEI}surface"):
        graphic = surface.find(f"{TEI}graphic[@n='orig']")
        source_id = surface.get(XML_ID)
        if graphic is None or not source_id or source_id in sources:
            raise ValueError("Expected one original image per unique surface")
        sources[source_id] = graphic.get("url", "").replace("http://", "https://", 1)

    pages: list[tuple[int, str, list[str]]] = []
    fragments: list[str] = []

    def visit(node: ET.Element) -> None:
        nonlocal fragments
        if node.tag == TEI + "pb":
            if len(node) or (node.text or "").strip() or (not pages and "".join(fragments).strip()):
                raise ValueError("Unexpected text at an IMP page marker")
            number = len(pages) + 1
            source_id = f"WIKI00527-{number:03d}"
            url = FACSIMILE.removesuffix("WIKI00527.pdf") + source_id + ".jpg"
            if node.get("n") != str(number) or node.get("facs") != "#" + source_id or sources.get(source_id) != url:
                raise ValueError("Page marker and original scan disagree")
            fragments = []
            pages.append((number, url, fragments))
        elif node.tag == TEI + "choice":
            if (
                [child.tag for child in node] != [TEI + "sic", TEI + "corr"]
                or (node.text or "").strip()
                or any(len(child) or (child.tail or "").strip() for child in node)
            ):
                raise ValueError("Unexpected editorial choice in IMP text")
            fragments.append(node[0].text or "")
        elif node.tag == TEI + "lb":
            if node.attrib or len(node) or (node.text or "").strip():
                raise ValueError("Unexpected IMP line-break markup")
            fragments.append(" ")
        elif node.tag in TEXT_CONTAINERS:
            fragments.append(node.text or "")
            for child in node:
                visit(child)
                fragments.append(child.tail or "")
            if node.tag in (TEI + "p", TEI + "head"):
                fragments.append(" ")
        else:
            raise ValueError(f"Unexpected text markup {node.tag}")

    visit(body)
    if len(pages) != SOURCE_PAGES or len(sources) != SOURCE_PAGES:
        raise ValueError("Expected the 105-page manuscript")
    return [(number, url, normalize("NFC", " ".join("".join(parts).split()))) for number, url, parts in pages]


def stage(transcript: Path, facsimile: Path, output: Path, stratum: str) -> list[dict]:
    for path, expected in ((transcript, TRANSCRIPT_SHA256), (facsimile, FACSIMILE_SHA256)):
        with path.open("rb") as source:
            if file_digest(source, "sha256").hexdigest() != expected:
                raise ValueError(f"Unexpected bytes for IMP source {path.name}")

    eligible = [page for page in diplomatic_pages(ET.parse(transcript).getroot()) if len(page[2]) >= 1000]
    pages = []
    for number, url, truth in ext.even_sample(eligible, 40):
        (jpeg,) = common.pdf_extract_jpegs(facsimile, number)
        pages.append(ext.StagedPage(f"p{number:03d}", jpeg, truth, {
            "source_page": number,
            "image_url": url,
            "reference_url": TRANSCRIPT,
            "source_pdf_sha256": FACSIMILE_SHA256,
        }))
    return ext.stage_stratum(output, pages, fields={
        "stratum": stratum,
        "source": "imp-sl-glavar",
        "collection": "Pogovor o čebelnih rojih, SI AS 1073 I/23r",
        "track": "breadth",
        "language": "Slovenian",
        "script": "Latn",
        "era": "1776",
        "document_date": "1776",
        "document_type": "technical manuscript",
        "kind": "Bohorič-alphabet Slovenian technical handwriting",
        "item_url": EDITION,
        "licence": "Historical manuscript in the public domain. IMP TEI transcription CC BY-SA 4.0. Evaluation only.",
        "licence_permits_images": False,
        "convention": (
            "Simon Atelšek's diplomatic text in the IMP page order, including paragraph headings "
            "that the edition places before their associated paragraphs. Preserve original spelling "
            "and the original reading at the edition's correction. Collapse whitespace and apply NFC."
        ),
        "contamination": (
            "The IMP/Wikivir diplomatic text and later editorial editions are public. "
            "Opaque pretraining exposure is unknown. Exclude any reader trained on this witness."
        ),
    }, image_checks={"min_side": 800, "portrait": True})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("transcript", type=Path)
    parser.add_argument("facsimile", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("stratum", help="Extension stratum ID for the staged draw")
    args = parser.parse_args()
    stage(args.transcript, args.facsimile, args.output, args.stratum)


if __name__ == "__main__":
    main()
