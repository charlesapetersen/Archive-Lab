#!/usr/bin/env python3
"""Stage the proofread interior pages of the Gates chapter from UVic's 1598 Stow."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import re
from subprocess import run
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from extension_manifest import StagedPage, stage_stratum
from extract_tei import parse_tei_pages


ITEM_URL = "https://mapoflondon.uvic.ca/stow_1598_gates.htm"
REFERENCE_URL = "https://mapoflondon.uvic.ca/xml/original/stow_1598_gates.xml"
SCAN_ROOT = "https://hcmc.uvic.ca/stow/1598/"
REFERENCE_SHA256 = "eb4cd787d3cb41797ac4aceb934abf6a83c17329c3863264bf006fc6a7c185c9"
TEI = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
SPREAD_WIDTH, HEIGHT = 5880, 4080
# Preserve both page faces and their outer margins while dividing at the gutter.
# Boundaries are multiples of JPEG's 16-pixel chroma block for lossless cropping.
CUTS = {"021": 3008, "022": 3008, "023": 3008, "024": 3008, "025": 3008, "026": 3008}
LEAVES = ("C5v", "C6r", "C6v", "C7r", "C7v", "C8r", "D1r", "D1v", "D2r", "D2v")


def normalize_markup(root: ET.Element) -> None:
    """Put printed margin blocks after the same page's body using their source order."""
    glyphs = {
        "#" + char.attrib[XML_ID]: char.findtext(f"{TEI}mapping[@type='standard']")
        for char in root.findall(f".//{TEI}charDecl/{TEI}char")
    }
    body = root.find(f".//{TEI}body")
    margins = []

    def walk(parent: ET.Element) -> None:
        children = []
        for child in parent:
            if child.tag == TEI + "pb":
                children.extend(margins)
                margins.clear()
            if child.tag == TEI + "label" and child.get("place", "").startswith("margin-"):
                if children:
                    previous = children[-1]
                    previous.tail = (previous.tail or "") + (child.tail or "")
                else:
                    parent.text = (parent.text or "") + (child.tail or "")
                child.tail = None
                child.tag = TEI + "ab"
                margins.append(child)
                continue
            if child.tag == TEI + "fw":
                child.tag = TEI + "ab"
            if child.tag == TEI + "g":
                glyph = glyphs.get(child.attrib["ref"])
                if not glyph:
                    raise ValueError(f"missing publisher standard mapping for {child.attrib['ref']}")
                child.text = glyph
            walk(child)
            children.append(child)
        parent[:] = children

    if body is None:
        raise ValueError("expected a TEI body")
    walk(body)
    body.extend(margins)
    for element in body.iter():
        if element.text:
            element.text = re.sub(r"\s+", " ", element.text)
        if element.tail:
            element.tail = re.sub(r"\s+", " ", element.tail)


def stage(xml_path: Path, scans: Path, output: Path, stratum: str) -> None:
    xml = xml_path.read_bytes()
    if sha256(xml).hexdigest() != REFERENCE_SHA256:
        raise ValueError("expected the pinned proofread UVic Gates chapter")
    root = ET.fromstring(xml)
    normalize_markup(root)
    with TemporaryDirectory() as temp:
        normalized = Path(temp) / xml_path.name
        ET.ElementTree(root).write(normalized, encoding="utf-8")
        by_leaf = {page["n"]: page for page in parse_tei_pages(normalized, strip_supplied=True)}

    pages = []
    for leaf in LEAVES:
        page = by_leaf[leaf]
        series, frame = page["facs"].split("|")
        if series != "molstow:1598":
            raise ValueError(f"{leaf}: expected a facsimile of the same 1598 witness")
        name = f"DA680_S87_1598_Stow_{frame}.jpg"
        original = (scans / name).read_bytes()
        edge = CUTS[frame]
        left, right = (0, edge) if leaf.endswith("v") else (edge, SPREAD_WIDTH)
        crop = f"{right-left}x{HEIGHT}+{left}+0"
        result = run(["jpegtran", "-copy", "all", "-crop", crop],
                     input=original, capture_output=True, check=True)
        pages.append(StagedPage(
            leaf,
            result.stdout,
            "\n".join(page["lines"]),
            {
                "source_page": leaf,
                "source_scan_url": SCAN_ROOT + name,
                "source_scan_sha256": sha256(original).hexdigest(),
                "source_crop_xyxy": [left, 0, right, HEIGHT],
                "reference_url": REFERENCE_URL,
                "source_xml_sha256": REFERENCE_SHA256,
            },
        ))

    stage_stratum(
        output,
        pages,
        fields={
            "stratum": stratum,
            "source": "uvic-stow-1598-gates",
            "collection": "John Stow, A Survey of London (1598), Gates of this City",
            "language": "English",
            "script": "Latn",
            "era": "1598",
            "document_date": "1598",
            "kind": "Early modern blackletter print with printed marginalia",
            "item_url": ITEM_URL,
            "licence": "UVic Libraries first-state facsimiles retained privately. MoEML v7.0 scholarly edition, CC BY-SA 4.0.",
            "licence_permits_images": False,
            "convention": (
                "Read the single printed page in source order, including running heads, folios, "
                "signatures and catchwords. Read the printed margin labels after the main text in "
                "their source order. Keep long s, printed punctuation and line breaks. Omit editorial notes."
            ),
            "contamination": "Public early printed work and scholarly edition; exclude readers trained on this MoEML copy or the audited alignments.",
            "track": "breadth",
        },
        image_checks={"portrait": True, "min_side": 2600},
        min_pages=10,
    )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--xml", type=Path, required=True)
    parser.add_argument("--scans", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.xml, args.scans, args.out, args.stratum)


if __name__ == "__main__":
    main()
