#!/usr/bin/env python3
"""Stage numbered Jing bao (The Crystal, April 1939) pages from Heidelberg ECPO's paired text and layout annotations."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
import math
from pathlib import Path
import re
from urllib.parse import unquote
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image

from extension_manifest import StagedPage, stage_stratum


COMMIT = "752d0aef78efe416045f21b976d36c2aeed00c3b"
ARCHIVE_SHA256 = "0068b5cf1a99749dc56b49b0cf812d03cd6399372c133523d16a9f5f4d09b839"
WORK_URL = "https://ecpo.cats.uni-heidelberg.de/ecpo/publishing-information.php?magid=1"
REFERENCE_ROOT = f"https://github.com/hcts-hra/ecpo-data/blob/{COMMIT}/"
SCAN_ROOT = (
    "https://ecpo.cats.uni-heidelberg.de/fcgi-bin/iipsrv.fcgi"
    "?IIIF=%252Fecpo%252Fimages%252Fjingbao%252F1939%252F04%252F"
)
SCAN_SIZE = (4832, 3424)
# The crop boundary keeps the numbered page and omits the fold-level
# adverts. The publisher's layout annotations provide a check on the cut.
PAGES = (
    ("3795_1939-04-21_0001+0004", 4, "verso", 2555),
    ("3795_1939-04-21_0005+0008", 8, "verso", 2549),
    ("3795_1939-04-21_0006+0007", 7, "recto", 2130),
    ("3796_1939-04-22_0002+0003", 2, "verso", 2521),
    ("3797_1939-04-23_0002+0003", 2, "verso", 2530),
    ("3798_1939-04-24_0002+0003", 2, "verso", 2540),
    ("3799_1939-04-25_0002+0003", 2, "verso", 2562),
    ("3800_1939-04-26_0006+0007", 6, "verso", 2552),
    ("3801_1939-04-27_0005+0008", 8, "verso", 2552),
    ("3803_1939-04-29_0005+0008", 8, "verso", 2548),
)
CJK = re.compile(r"[㐀-鿿豈-﫿\U00020000-\U0003ffff]")
UNRESOLVED_CHARACTER = re.compile(r"[\ue000-\uf8ff\ufffd□〓]")


def unresolved_comment(note: str) -> bool:
    # Adapt the publisher's tools/gt_extract.py comment classifier. Pages
    # with variants or commented-out transcription are excluded from this draw.
    note = note.strip()
    if re.search(r"start (recto|verso|middle)|^<div |half space|font-dependent|rotat", note, re.I):
        return False
    if re.search(r"variant|yitizi|unclear|illegib|missing", note, re.I):
        return True
    if re.search(r"[⿰-⿿]", note) and "\n" not in note:
        return False
    return note.startswith("content:") or bool(CJK.search(note) and not re.search(r"[A-Za-z]{3,}", note))


def extract_page(xml: bytes, number: int, side: str) -> str:
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    root = ET.fromstring(xml, parser)
    page, = root.findall(f'./div[@type="page"][@page="{side}"][@n="{number}"]')
    pieces = []

    def append(element: ET.Element) -> None:
        if element.tag is ET.Comment:
            if unresolved_comment(element.text or ""):
                raise ValueError(f"page {number}: unresolved publisher comment")
            return

        if element.tag in {"div", "p", "lb"}:
            pieces.append("\n")
        elif element.tag not in {"pb", "r"}:
            raise ValueError(f"page {number}: unsupported element {element.tag}")
        if element.text:
            pieces.append(element.text)
        for child in element:
            append(child)
            if child.tail:
                pieces.append(child.tail)
        if element.tag in {"div", "p"}:
            pieces.append("\n")

    append(page)
    lines = [re.sub(r"[ \t]+", " ", line).strip(" ") for line in "".join(pieces).splitlines()]
    text = "\n".join(line for line in lines if line)
    if len(text) < 1000 or UNRESOLVED_CHARACTER.search(text):
        raise ValueError(f"page {number}: insufficient or unresolved publisher text")
    return text


def check_crop(layout: dict, scan_stem: str, boundary: int, side: str) -> None:
    if len(layout["items"]) != layout["partOf"]["total"]:
        raise ValueError("incomplete layout annotation export")
    kept_regions = 0
    for annotation in layout["items"]:
        if not any(body.get("type") == "CategoryLabel" for body in annotation["body"]):
            continue
        for target in annotation["target"]:
            source = unquote(unquote(target["source"])).replace("+", "to")
            if f"/jb_{scan_stem}.tif/" not in source:
                raise ValueError("layout annotation indexes a different scan")
            svg = ET.fromstring(target["selector"]["value"])
            transform = re.fullmatch(r"matrix\(([^)]+)\)", svg.attrib["transform"])
            if transform is None:
                raise ValueError("expected an affine transform for the labelled region")
            a, _, c, _, e, _ = map(float, transform[1].split())
            shape, = svg
            if shape.tag == "polygon":
                points = (tuple(map(float, p.split(","))) for p in shape.attrib["points"].split())
                xs = [a * x + c * y + e for x, y in points]
            elif shape.tag == "circle":
                center = a * float(shape.get("cx", 0)) + c * float(shape.get("cy", 0)) + e
                radius = math.hypot(a, c) * float(shape.attrib["r"])
                xs = [center - radius, center + radius]
            else:
                raise ValueError(f"unknown labelled region shape {shape.tag}")
            if math.floor(min(xs)) < boundary <= math.ceil(max(xs)):
                raise ValueError(f"crop at {boundary} crosses a publisher-labelled region")
            kept_regions += int(min(xs) >= boundary if side == "verso" else max(xs) < boundary)
    if kept_regions < 15:
        raise ValueError("cropped page has too few labelled regions")


def stage(archive_path: Path, scans: Path, output: Path, stratum: str) -> None:
    archive_data = archive_path.read_bytes()
    if sha256(archive_data).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("expected the pinned ECPO commit archive")

    pages = []
    with ZipFile(BytesIO(archive_data)) as archive:
        prefix = f"ecpo-data-{COMMIT}/"
        members = set(archive.namelist())
        for stem, number, side, boundary in PAGES:
            scan_stem = stem.replace("+", "to")
            xml_member = f"jingbao-textGT/1939/04/jb_{stem}.xml"
            layout_root = "data/annotator_data/JB-visualGT/1939/04/jb_"
            # Where both exports exist the + filename contains the newer layout.
            layout_member = f"{layout_root}{stem}.json"
            if prefix + layout_member not in members:
                layout_member = f"{layout_root}{scan_stem}.json"
            xml = archive.read(prefix + xml_member)
            layout_data = archive.read(prefix + layout_member)
            check_crop(json.loads(layout_data), scan_stem, boundary, side)
            crop = (boundary, 0, *SCAN_SIZE) if side == "verso" else (0, 0, boundary, SCAN_SIZE[1])
            original = (scans / f"jb_{scan_stem}.jpg").read_bytes()
            crop_bytes = BytesIO()
            with Image.open(BytesIO(original)) as image:
                if image.format != "JPEG" or image.size != SCAN_SIZE:
                    raise ValueError(f"{scan_stem}: unexpected microfilm scan format or size")
                image.crop(crop).save(crop_bytes, format="PNG")
            pages.append(StagedPage(
                f"issue-{stem[:4]}-p{number:02}",
                crop_bytes.getvalue(),
                extract_page(xml, number, side),
                {
                    "source_page": number,
                    "source_scan_url": f"{SCAN_ROOT}jb_{scan_stem}.tif/full/full/0/default.jpg",
                    "source_scan_sha256": sha256(original).hexdigest(),
                    "source_crop_xyxy": list(crop),
                    "reference_url": REFERENCE_ROOT + xml_member.replace("+", "%2B"),
                    "source_xml_sha256": sha256(xml).hexdigest(),
                    "source_layout_url": REFERENCE_ROOT + layout_member.replace("+", "%2B"),
                    "source_layout_sha256": sha256(layout_data).hexdigest(),
                },
                suffix=".png",
            ))

    stage_stratum(
        output,
        pages,
        fields={
            "stratum": stratum,
            "source": "ecpo-jing-bao-1939-microfilm",
            "collection": "Jing bao (The Crystal), April 1939",
            "language": "Chinese",
            "script": "Hant",
            "era": "1939",
            "document_date": "1939-04",
            "kind": "Degraded historical lithographic newspaper on microfilm",
            "acquisition_medium": "microfilm",
            "item_url": WORK_URL,
            "licence": "ECPO transcription and layout annotations CC BY 4.0. Shanghai Library 1986 microfilm scans kept privately under ECPO reproduction terms.",
            "licence_permits_images": False,
            "convention": (
                "Transcribe the numbered newspaper page in the publisher's reading order, including "
                "its headers, margin text and advertisements. Preserve published spelling and punctuation. "
                "The cropped scan omits the neighboring page and fold-level advertising strip."
            ),
            "contamination": (
                "Acknowledged CHURRO-DS overlap: CHURRO-DS upstream includes Heidelberg ECPO's Jing bao "
                "(21 passage hits, 67 ecpo text-identifier hits; zero image-byte or held-out perceptual matches). "
                "This draw uses the original Heidelberg ECPO upstream deposit directly (never CHURRO-DS's cleaned bundle). "
                "Exclude CHURRO-DS-trained models (including CHURRO-3B) and any reader trained on this ECPO material."
            ),
            "source_archive_sha256": ARCHIVE_SHA256,
            "track": "breadth",
        },
        image_checks={"fmt": "PNG", "portrait": True, "min_side": 1800},
        min_pages=10,
    )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--scans", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", default="N173")
    args = parser.parse_args()
    stage(args.archive, args.scans, args.out, args.stratum)


if __name__ == "__main__":
    main()
