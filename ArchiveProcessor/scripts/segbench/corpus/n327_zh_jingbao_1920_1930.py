#!/usr/bin/env python3
"""Stage N327: Jing bao (The Crystal, April 1920 & April 1930) microfilm pages from Heidelberg ECPO.

Fills tier4:degraded-microfilm (ArchiveOCR-Index Cat 2) and adds a second Hani microfilm cluster
(alongside N173, April 1939) using completely distinct earlier decades/issues (issues 130–137 from
April 1920 and issues 1328 & 1330 from April 1930).

Sources:
  - Text & layout annotations: hcts-hra/ecpo-data at pinned commit
    752d0aef78efe416045f21b976d36c2aeed00c3b (CC BY 4.0 blind double-keyed TEI XML + JB-visualGT).
  - Microfilm scans: Heidelberg ECPO IIIF server (Shanghai Library 1986 microfilm; held out,
    publish_image: false under ECPO reproduction terms).

Determinism:
  - Reads pinned XML & JB-visualGT JSON directly from the cloned ecpo-data repo (commit verified).
  - Verifies every crop boundary crosses zero publisher-labelled regions (JB-visualGT).
  - Crops full-resolution microfilm spread JPEGs and saves lossless RGB PNG (optimize=False,
    compress_level=6).
  - Whitespace normalization matches N173 / publisher tools/gt_extract.py.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import pathlib
import re
import xml.etree.ElementTree as ET
from urllib.parse import unquote

from PIL import Image

from extension_manifest import StagedPage, stage_stratum

STRATUM = "N327"
COMMIT = "752d0aef78efe416045f21b976d36c2aeed00c3b"
WORK_URL = "https://ecpo.cats.uni-heidelberg.de/ecpo/publishing-information.php?magid=1"
REFERENCE_ROOT = f"https://github.com/hcts-hra/ecpo-data/blob/{COMMIT}/"
SCAN_ROOT = (
    "https://ecpo.cats.uni-heidelberg.de/fcgi-bin/iipsrv.fcgi"
    "?IIIF=%252Fecpo%252Fimages%252Fjingbao%252F"
)

DEFAULT_REPO = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-cand-ecpo"
DEFAULT_SCANS = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-cand-ecpo/scans"
DEFAULT_STAGE = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-cand-ecpo/stage"

# (year, stem, page_number, side, crop_boundary_x, expected_spread_size)
PAGES = (
    ("1920", "0130_1920-04-06_0002+0003", 3, "recto", 2465, (4864, 3456)),
    ("1920", "0131_1920-04-09_0002+0003", 3, "recto", 2433, (4864, 3456)),
    ("1920", "0132_1920-04-12_0002+0003", 2, "verso", 2457, (4864, 3456)),
    ("1920", "0132_1920-04-12_0002+0003", 3, "recto", 2457, (4864, 3456)),
    ("1920", "0134_1920-04-18_0002+0003", 2, "verso", 2418, (4864, 3456)),
    ("1920", "0136_1920-04-24_0002+0003", 2, "verso", 2443, (4864, 3456)),
    ("1920", "0136_1920-04-24_0002+0003", 3, "recto", 2443, (4864, 3456)),
    ("1920", "0137_1920-04-27_0002+0003", 3, "recto", 2458, (4864, 3456)),
    ("1930", "1328_1930-04-18_0002+0003", 3, "recto", 2293, (4784, 3392)),
    ("1930", "1330_1930-04-24_0002+0003", 3, "recto", 2465, (4784, 3392)),
)

CJK = re.compile(r"[\u3400-\u9fff\uf900-\ufaff\U00020000-\U0003ffff]")
UNRESOLVED_CHARACTER = re.compile(r"[\ue000-\uf8ff\ufffd□〓]")


def unresolved_comment(note: str) -> bool:
    note = note.strip()
    if re.search(r"start (recto|verso|middle)|^<div |half space|font-dependent|rotat", note, re.I):
        return False
    if re.search(r"variant|yitizi|unclear|illegib|missing", note, re.I):
        return True
    if re.search(r"[\u2ff0-\u2fff]", note) and "\n" not in note:
        return False
    return note.startswith("content:") or bool(CJK.search(note) and not re.search(r"[A-Za-z]{3,}", note))


def extract_page(xml: bytes, number: int, side: str) -> str:
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    root = ET.fromstring(xml, parser)
    page, = root.findall(f'./div[@type="page"][@page="{side}"][@n="{number}"]')
    pieces: list[str] = []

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


def check_crop(layout: dict, scan_stem: str, boundary: int, side: str) -> int:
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
    return kept_regions


def stage(repo: pathlib.Path, scans: pathlib.Path, output: pathlib.Path, stratum: str) -> None:
    import io

    pages = []
    for yr, stem, number, side, boundary, expected_size in PAGES:
        scan_stem = stem.replace("+", "to")
        xml_path = repo / f"jingbao-textGT/{yr}/04/jb_{stem}.xml"
        j1 = repo / f"data/annotator_data/JB-visualGT/{yr}/04/jb_{stem}.json"
        j2 = repo / f"data/annotator_data/JB-visualGT/{yr}/04/jb_{scan_stem}.json"
        layout_path = j1 if j1.exists() else j2
        xml = xml_path.read_bytes()
        layout_data = layout_path.read_bytes()
        check_crop(json.loads(layout_data), scan_stem, boundary, side)
        crop = (boundary, 0, *expected_size) if side == "verso" else (0, 0, boundary, expected_size[1])
        original = (scans / f"jb_{scan_stem}.jpg").read_bytes()
        crop_bytes = io.BytesIO()
        with Image.open(io.BytesIO(original)) as image:
            if image.format != "JPEG" or image.size != expected_size:
                raise ValueError(f"{scan_stem}: unexpected microfilm scan format or size {image.size}")
            image.crop(crop).convert("RGB").save(crop_bytes, format="PNG", optimize=False, compress_level=6)
        text = extract_page(xml, number, side)
        date = stem.split("_")[1]
        issue = stem[:4]
        pages.append(
            StagedPage(
                f"issue-{issue}-p{number:02}",
                crop_bytes.getvalue(),
                text,
                {
                    "source_page": number,
                    "source_scan_url": f"{SCAN_ROOT}{yr}%252F04%252Fjb_{scan_stem}.tif/full/max/0/default.jpg",
                    "item_url": f"https://github.com/hcts-hra/ecpo-data/tree/{COMMIT}/jingbao-textGT/{yr}/04",
                    "source_scan_sha256": hashlib.sha256(original).hexdigest(),
                    "source_crop_xyxy": list(crop),
                    "reference_url": f"{REFERENCE_ROOT}jingbao-textGT/{yr}/04/jb_{stem}.xml".replace("+", "%2B"),
                    "source_xml_sha256": hashlib.sha256(xml).hexdigest(),
                    "source_layout_url": f"{REFERENCE_ROOT}data/annotator_data/JB-visualGT/{yr}/04/{layout_path.name}".replace("+", "%2B"),
                    "source_layout_sha256": hashlib.sha256(layout_data).hexdigest(),
                    "period_detail": f"Shanghai, {date} (issue {issue})",
                },
                suffix=".png",
            )
        )
    stage_stratum(
        output,
        pages,
        fields={
            "stratum": stratum,
            "source": "ecpo-jing-bao-1920-1930-microfilm",
            "collection": "Jing bao (The Crystal), April 1920 & April 1930",
            "language": "Chinese",
            "script": "Hant",
            "era": "1920–1930",
            "document_date": "1920-04 / 1930-04",
            "kind": "Degraded historical lithographic newspaper on microfilm",
            "acquisition_medium": "microfilm",
            "licence": "ECPO transcription and layout annotations CC BY 4.0. Shanghai Library 1986 microfilm scans kept privately under ECPO reproduction terms.",
            "licence_permits_images": False,
            "publish_image": False,
            "ground_truth_kind": "external-human-verified",
            "convention": (
                "Cropped single numbered newspaper page from Jing bao (The Crystal, Shanghai, April 1920 "
                "& April 1930) digitized from Shanghai Library 1986 microfilm by Heidelberg ECPO. "
                "Ground truth is the publisher's blind double-keyed TEI XML (CC BY 4.0); ASCII spaces "
                "collapsed/stripped while preserving fullwidth U+3000 vertical indentation. "
                "Pages with unresolved variant, unclear, or editorial comments and PUA gaiji are excluded. "
                "See N327-churro-audit.json for overlap status."
            ),
            "contamination": (
                "Acknowledged CHURRO-DS overlap: CHURRO-DS upstream includes Heidelberg ECPO's Jing bao "
                "(79 passage hits, 66 ecpo metadata hits; zero image-byte or held-out perceptual matches). "
                "This draw uses the original Heidelberg ECPO upstream deposit directly (never CHURRO-DS's "
                "cleaned bundle). Exclude CHURRO-DS-trained models (including CHURRO-3B) and any reader "
                "trained on this ECPO material. See N327-churro-audit.json."
            ),
            "source_commit": COMMIT,
            "track": "breadth",
        },
        image_checks={"fmt": "PNG", "portrait": True, "min_side": 1800},
        min_pages=10,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=pathlib.Path, default=DEFAULT_REPO)
    parser.add_argument("--scans", type=pathlib.Path, default=DEFAULT_SCANS)
    parser.add_argument("--output", type=pathlib.Path, default=DEFAULT_STAGE)
    parser.add_argument("--stratum", default=STRATUM)
    args = parser.parse_args()
    stage(args.repo, args.scans, args.output, args.stratum)


if __name__ == "__main__":
    main()
