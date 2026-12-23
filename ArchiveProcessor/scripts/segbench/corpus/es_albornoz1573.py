#!/usr/bin/env python3
"""Stage the School of Salamanca's reviewed W0017 edition and matched facsimiles."""

import argparse
from dataclasses import dataclass, field
from hashlib import sha256
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

import extension_manifest as ext

SOURCE = "salamanca-w0017-albornoz1573"
DOI = "https://doi.org/10.5281/zenodo.4046299"
TEI_URL = "https://raw.githubusercontent.com/digicademy/svsal-tei/704430b31725e9187958e39c9c9bba4bdee155df/W0017.xml"
TEI_SHA256 = "190dce1ae425fc6a091489549e609cc650522a9985be273c75746d83e3284469"
SCAN_ROOT = "https://facs.salamanca.school/W0017"
SCAN_MANIFEST = "https://facs.salamanca.school/iiif/presentation/W0017/manifest"
TEI_NS = {"t": "http://www.tei-c.org/ns/1.0"}
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
DIPLOMATIC = {"abbr", "sic", "orig"}
CONVENTION = (
    "Diplomatic branches of the approved W0017 XML, including long s, original abbreviations and "
    "original printing errors. Uses the edition's Unicode glyph mappings. Main text in TEI page "
    "and column order, followed by that page's transcribed marginal notes. Retains source line "
    "breaks and encoded printed hyphens. Folio labels are recorded as provenance metadata."
)
OVERLAP = (
    "Original human-approved TEI and direct project scans. Public scholarly editions and alternate "
    "scans exist. Exclude the School of Salamanca abbreviation and boundary specialists "
    "(mpilhlt/byt5-salamanca-abbr, mpilhlt/canine-salamanca-boundary-classifier) and models "
    "trained on the mpilhlt/salamanca-abbr corpus."
)


@dataclass
class Page:
    scan: str
    folio: str
    xml_id: str
    text: list[str] = field(default_factory=list)
    margins: list[str] = field(default_factory=list)
    excluded: bool = False

    def reference(self):
        text = "\n".join(("".join(self.text), *self.margins))
        lines = [" ".join(line.split()) for line in text.splitlines()]
        return unicodedata.normalize("NFC", "\n".join(line for line in lines if line))


def unicode_glyphs(root):
    glyphs = {}
    for glyph in root.findall(".//t:charDecl/t:char", TEI_NS):
        for kind in ("precomposed", "composed"):
            mapped = glyph.find(f"t:mapping[@type='{kind}']", TEI_NS)
            if mapped is not None and mapped.text and all(
                unicodedata.category(char) != "Co" for char in mapped.text
            ):
                glyphs["#" + glyph.attrib[XML_ID]] = mapped.text
                break
    return glyphs


def extract_pages(tei_path):
    data = tei_path.read_bytes()
    if sha256(data).hexdigest() != TEI_SHA256:
        raise ValueError("W0017 edition digest mismatch")
    root = ET.fromstring(data)
    glyphs = unicode_glyphs(root)
    pages = []
    split_margins = set()
    current = None

    def emit(text, margin):
        if text and current is not None:
            target = current.text if margin is None else margin
            target.append(re.sub(r"\s+", " ", text))

    def walk(node, margin=None):
        nonlocal current
        name = node.tag.split("}")[-1]
        if name == "pb":
            if margin is not None:
                split_margins.add(node.attrib["sameAs"].removeprefix("#"))
                current.excluded = True
                return
            scan = node.attrib["facs"].removeprefix("facs:")
            if not re.fullmatch(r"W0017-\d{4}", scan):
                raise ValueError(f"Unexpected facsimile ID {scan}")
            if current and node.get("rendition") == "#hyphen":
                current.text.append("-")
            current = Page(scan, node.attrib["n"], node.attrib[XML_ID],
                           excluded=node.get("type") == "blank")
            pages.append(current)
            return
        if name == "choice":
            variants = [child for child in node if child.tag.split("}")[-1] in DIPLOMATIC]
            if len(variants) != 1:
                raise ValueError("Expected one diplomatic branch in W0017 <choice>")
            walk(variants[0], margin)
            return
        if name == "g":
            glyph = glyphs.get(node.attrib["ref"])
            if glyph is None:
                current.excluded = True
            else:
                emit(glyph, margin)
            return
        if name in {"unclear", "gap", "damage"}:
            if current:
                current.excluded = True
            return
        if name == "figure":
            if current and any(child.tag.split("}")[-1] != "figDesc" for child in node):
                current.excluded = True
            return
        if name == "space" and (node.get("dim") == "horizontal" or node.get("rendition") == "#h-gap"):
            emit(" ", margin)
            return
        if name in {"lb", "cb"} and current:
            target = current.text if margin is None else margin
            target.append("-\n" if node.get("rendition") == "#hyphen" else "\n")
        if name == "note" and current:
            if margin is not None:
                raise ValueError("Unexpected nested note")
            note = []
            if node.get("n"):
                emit(node.attrib["n"] + " ", note)
            emit(node.text, note)
            for child in node:
                walk(child, note)
                emit(child.tail, note)
            current.margins.append("".join(note))
            return

        emit(node.text, margin)
        for child in node:
            walk(child, margin)
            emit(child.tail, margin)
        if name in {"p", "head"} and current:
            target = current.text if margin is None else margin
            target.append("\n")

    walk(root.find("t:text/t:body", TEI_NS))
    if len({page.scan for page in pages}) != len(pages):
        raise ValueError("Facsimile ID reused in main text")
    return [page for page in pages if not page.excluded and page.xml_id not in split_margins]


def eligible(page):
    text = page.reference()
    return (
        30 <= int(page.scan.split("-")[1]) <= 350
        and len(text) >= 2200
        and "ſ" in text
        and all(unicodedata.category(char) != "Co" and char != "\ufffd" for char in text)
    )


def registered_scans(manifest_path):
    manifest = json.loads(manifest_path.read_bytes())
    canvases = manifest["sequences"][0]["canvases"]
    scans = {}
    for canvas in canvases:
        service = canvas["images"][0]["resource"]["service"]["@id"]
        scan = service.rsplit("!", 1)[-1]
        if scan in scans or not re.fullmatch(r"W0017-\d{4}", scan):
            raise ValueError("Unexpected or duplicate scan ID in the W0017 manifest")
        scans[scan] = canvas
    return scans


def staged_page(page, images, scans):
    path = images / f"{page.scan}.jpg"
    canvas = scans[page.scan]
    with Image.open(path) as image:
        if image.size != (canvas["width"], canvas["height"]):
            raise ValueError(f"{page.scan}: facsimile dimensions differ from the publisher manifest")
    return ext.StagedPage(
        f"albornoz1573-{page.scan.lower()}",
        path.read_bytes(),
        page.reference(),
        {
            "item_url": f"{SCAN_ROOT}/{path.name}",
            "reference_url": TEI_URL,
            "reference_source_sha256": TEI_SHA256,
            "tei_page_id": page.xml_id,
            "printed_folio": page.folio,
            "facsimile_id": page.scan,
            "iiif_canvas": canvas["@id"],
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tei", type=Path)
    parser.add_argument("--fetch-list", action="store_true")
    parser.add_argument("--images", type=Path)
    parser.add_argument("--scan-manifest", type=Path)
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--stratum")
    args = parser.parse_args()

    pages = ext.even_sample([page for page in extract_pages(args.tei) if eligible(page)], 20)
    if args.fetch_list:
        for page in pages:
            print(f"{SCAN_ROOT}/{page.scan}.jpg")
        return
    if not (args.images and args.scan_manifest and args.stage and args.stratum):
        parser.error("staging requires --images, --scan-manifest, --stage and --stratum")

    scans = registered_scans(args.scan_manifest)
    rows = [staged_page(page, args.images, scans) for page in pages]
    ext.stage_stratum(args.stage, rows, fields={
        "stratum": args.stratum,
        "source": SOURCE,
        "work_id": "albornoz-arte-de-los-contractos",
        "edition_id": "albornoz-arte-de-los-contractos-valencia-huete-1573",
        "collection": "Bartolomé de Albornoz, Arte de los contractos (Valencia: Pedro de Huete, 1573)",
        "language": "Spanish",
        "script": "Latn",
        "era": "1573 (Early Modern)",
        "kind": "Golden Age two-column printed commercial-law treatise",
        "licence": "Edition CC BY 4.0. Historical facsimiles supplied by the School of Salamanca, sealed holdout.",
        "edition_url": DOI,
        "facsimile_manifest_url": SCAN_MANIFEST,
        "facsimile_manifest_sha256": sha256(args.scan_manifest.read_bytes()).hexdigest(),
        "publication_city": "Valencia",
        "publication_country": "Spain",
        "convention": CONVENTION,
        "contamination": OVERLAP,
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 1000})


if __name__ == "__main__":
    main()
