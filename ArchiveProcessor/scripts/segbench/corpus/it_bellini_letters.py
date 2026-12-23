#!/usr/bin/env python3
"""Stage scholarly Bellini correspondence from pinned TEI and Deep Zoom facsimiles."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import xml.etree.ElementTree as ET

from PIL import Image

import extension_manifest as ext

TEI = "{http://www.tei-c.org/ns/1.0}"
XML = "{http://www.w3.org/XML/1998/namespace}"
DZI = "{http://schemas.microsoft.com/deepzoom/2009}"
EDITION = "https://bellinicorrespondence.cnr.it/evt/build/"
REFERENCE = EDITION + "data/BelliniCorrespondence.xml"
COLLECTION = "Bellini Digital Correspondence (CNR Edizioni, 2023)"
BUNDLE_SHA256 = "ae783b4416de9a14f8430b1d7d0137ad6b62ba21bb515b00ea42a0082f743fb9"
SIDES = (
    "LL1.1_fol_1v",
    "LL1.4_fol_1r",
    "LL1.5_fol_1r",
    "LL1.5_fol_1v",
    "LL1.6_fol_1v",
    "LL1.8_fol_1v",
    "LL1.11_fol_1v",
    "LL1.11_fol_2r",
    "LL1.13.II_fol_1v",
    "LL1.16_fol_1r",
)
CONVENTION = (
    "Publisher's diplomatic Italian, preserving original forms, abbreviations and "
    "transcribed authorial additions and deletions in XML order. Normalized spacing "
    "and NFC. Excludes editorial footnotes, alternate readings and typographic styling."
)


def events(node):
    tag = node.tag.removeprefix(TEI)
    if tag in {"note", "gloss", "ptr", "label"}:
        return
    if tag == "choice":
        original = [child for child in node
                    if child.tag in {TEI + "orig", TEI + "abbr", TEI + "sic"}]
        if len(original) != 1:
            yield "unsupported", tag
        else:
            yield from events(original[0])
        return
    if tag in {"pb", "lb"}:
        yield tag, node
    elif (
        tag in {"g", "gap", "retrace", "supplied", "unclear"}
        or node.get(XML + "lang") not in (None, "it")
        or (tag == "div" and node.get("type") in {"destination", "extratext", "sent"})
    ):
        yield "unsupported", tag
    if node.text:
        yield "text", node.text
    for child in node:
        yield from events(child)
        if child.tail:
            yield "text", child.tail


def edition_pages(doc):
    surfaces = {}
    for surface in doc.iter(TEI + "surface"):
        page_id = surface.attrib["corresp"].removeprefix("#")
        if page_id in surfaces:
            raise ValueError(f"Duplicate facsimile link on {page_id}")
        surfaces[page_id] = surface

    pages = {}
    for letter in doc.iter(TEI + "text"):
        body = letter.find(TEI + "body")
        if body.get(XML + "lang") != "it":
            continue
        side = None
        for kind, value in events(body):
            if kind == "pb":
                side = value.attrib[XML + "id"]
                if side in pages:
                    raise ValueError(f"Duplicate page boundary on {side}")
                pages[side] = (letter.attrib[XML + "id"], value, [])
            elif side is not None:
                pages[side][2].append((kind, value))

    for side in SIDES:
        letter, boundary, content = pages[side]
        surface = surfaces[side]
        graphic = surface.find(TEI + "graphic").attrib["url"]
        if graphic != boundary.attrib["facs"]:
            raise ValueError(f"Facsimile mismatch on {side}")
        zones = {zone.attrib[XML + "id"] for zone in surface.findall(TEI + "zone")
                 if zone.get("rendition") == "line"}
        line_ids, lines = [], []
        for kind, value in content:
            if kind == "unsupported":
                raise ValueError(f"Unsupported TEI markup on {side}: {value}")
            if kind == "lb":
                line_ids.append(value.get("facs", "").removeprefix("#"))
                lines.append("")
            elif lines:
                lines[-1] += value
            elif value.strip():
                raise ValueError(f"Unlinked text at the start of {side}")
        linked = [(ref, " ".join(text.split())) for ref, text in zip(line_ids, lines)
                  if ref or text.strip()]
        if len(linked) < 10 or len(linked) != len(zones) or {ref for ref, _ in linked} != zones:
            raise ValueError(f"Line zone mismatch on {side}")
        if any(not text for _, text in linked):
            raise ValueError(f"Empty linked line on {side}")
        yield side, letter, graphic, "\n".join(text for _, text in linked)


def read_input(root, relative_path, bundle):
    data = (root / relative_path).read_bytes()
    bundle.update(relative_path.as_posix().encode("ascii") + b"\0" + sha256(data).digest())
    return data


def assemble(root, side, bundle):
    descriptor = read_input(root, Path(f"{side}.dzi"), bundle)
    image_info = ET.fromstring(descriptor)
    size = image_info.find(DZI + "Size")
    width, height = (int(size.attrib[key]) for key in ("Width", "Height"))
    tile_size = int(image_info.attrib["TileSize"])
    overlap = int(image_info.attrib["Overlap"])
    fmt = image_info.attrib["Format"]
    level = (max(width, height) - 1).bit_length()
    while max(width, height) > 1800:
        width, height = (width + 1) // 2, (height + 1) // 2
        level -= 1

    canvas = Image.new("RGB", (width, height))
    for row, top in enumerate(range(0, height, tile_size)):
        for col, left in enumerate(range(0, width, tile_size)):
            core_w = min(tile_size, width - left)
            core_h = min(tile_size, height - top)
            x_margin, y_margin = min(overlap, left), min(overlap, top)
            right = min(overlap, width - left - core_w)
            bottom = min(overlap, height - top - core_h)
            path = Path(side) / str(level) / f"{col}_{row}.{fmt}"
            tile_bytes = read_input(root, path, bundle)
            with Image.open(BytesIO(tile_bytes)) as tile:
                if tile.size != (x_margin + core_w + right, y_margin + core_h + bottom):
                    raise ValueError(f"Incorrect tile geometry: {path}")
                canvas.paste(tile.crop((x_margin, y_margin, x_margin + core_w, y_margin + core_h)),
                             (left, top))
    output = BytesIO()
    canvas.save(output, "PNG")
    return output.getvalue(), sha256(descriptor).hexdigest(), level


def stage(source_dir, stage_dir, stratum):
    bundle = sha256()
    xml = read_input(source_dir, Path("BelliniCorrespondence.xml"), bundle)
    pages = []
    for side, letter, graphic, text in edition_pages(ET.fromstring(xml)):
        image, descriptor_sha256, level = assemble(source_dir, side, bundle)
        page_id = side.lower().replace(".", "-").replace("_", "-")
        pages.append(ext.StagedPage(page_id, image, text, {
            "collection": f"{COLLECTION} · {letter}",
            "item_url": EDITION + graphic,
            "reference_page_id": side,
            "reference_url": REFERENCE,
            "reference_source_sha256": sha256(xml).hexdigest(),
            "facsimile_id": f"{graphic} level {level}",
            "facsimile_descriptor_sha256": descriptor_sha256,
        }, suffix=".png"))
    if bundle.hexdigest() != BUNDLE_SHA256:
        raise ValueError(f"Bellini source bytes do not match the bundle pin: {bundle.hexdigest()}")

    return ext.stage_stratum(stage_dir, pages, fields={
        "stratum": stratum,
        "source": "cnr-bellini-correspondence",
        "work_id": "bellini-catania-autograph-letters",
        "edition_id": "bellini-digital-correspondence-cnr-2023",
        "edition_url": EDITION,
        "language": "Italian",
        "script": "Latn",
        "era": "19th century",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Autograph private correspondence in Italian",
        "licence": "Facsimiles held by Museo civico Belliniano, Comune di Catania. "
                   "The catalogue lists CC BY-NC 4.0 for the XML deposit. Both kept private.",
        "convention": CONVENTION,
        "contamination": "Public digital scholarly edition based on the 2017 critical edition. "
                         "Unknown exposure in opaque pretraining. Exclude any reader trained on these letters.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "PNG", "min_side": 550})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.source_dir, args.stage, args.stratum)
