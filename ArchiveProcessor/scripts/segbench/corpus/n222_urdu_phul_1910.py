#!/usr/bin/env python3
"""Stage N222: thirty interior pages of the Urdu children's weekly Phul (Lahore, 1910).

Source: github.com/jugaadcolab/TrainingData at a pinned commit, image + ALTO pairs made
by hand in eScriptorium. Truth is the ALTO String CONTENT; nothing is authored or corrected here.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

import common as corpus

STRATUM = "N222"
SOURCE = "ur-phul-lahore-1910"
REPO_URL = "https://github.com/jugaadcolab/TrainingData"
COMMIT = "5fd3b7cef3659d22cd01dd72d347e15b1c2a799f"
ROOT = "ur/baseline/phul_1910"
ISSUES = (1, 3, 5, 7, 9, 11, 13, 15, 17, 19)
PER_ISSUE = 3
SEED = "W52-N222-phul-1910"
COVER_MIN_WIDTH = 3000
HEADER_MAX_CENTRE = 0.14
COLUMN_GAP = 300

CONVENTION = (
    "Single interior page of a two-column calligraphed (katib) Urdu lithograph, 1910. "
    "Manual line transcription from the ALTO String CONTENT. Order: running head "
    "(single-line blocks centred in the top 14% of the page) right to left, then the "
    "remaining blocks in ALTO order, side-by-side blocks right column first, lines "
    "in ALTO order. NFC, runs of spaces collapsed, empty lines dropped; spelling, "
    "punctuation, typos and date signs kept as transcribed."
)
CONTAMINATION = (
    "The transcriber's Kraken models (urATR_best_17-2-23 recognition, urSEG_best "
    "segmentation) were trained on this repository: exclude them and derivatives from "
    "scoring. CHURRO-DS pre-check and full audit: no passage, identifier or image match. "
    "A traditional truthfulness tale retold on one or more pages may be known to general "
    "models in other wordings; web search found no electronic text of Phul 1910."
)
LICENCE = (
    "No licence file or statement in jugaadcolab/TrainingData. 1910 periodical; scans "
    "carry the Mushfiq Khwaja Library and Research Centre (Karachi) scale card. Sealed "
    "extension holdout (publish_image: false); no redistribution."
)


def local(tag: str) -> str:
    return tag.split("}")[-1]


def box(block: ET.Element) -> tuple[float, float, float]:
    """(centre x, top, bottom); eScriptorium's region-less blocks carry no box, so use their lines'."""
    items = [block] if block.get("VPOS") else [e for e in block if local(e.tag) == "TextLine"]
    left = min(float(e.get("HPOS")) for e in items)
    right = max(float(e.get("HPOS")) + float(e.get("WIDTH")) for e in items)
    top = min(float(e.get("VPOS")) for e in items)
    bottom = max(float(e.get("VPOS")) + float(e.get("HEIGHT")) for e in items)
    return (left + right) / 2, top, bottom


def left_column_first(first: tuple, second: tuple) -> bool:
    """Side-by-side blocks annotated left before right."""
    overlap = min(first[2], second[2]) - max(first[1], second[1])
    shorter = min(first[2] - first[1], second[2] - second[1])
    return overlap > 0.5 * shorter and second[0] > first[0] + COLUMN_GAP


def extract_text(xml_path: Path) -> str:
    root = ET.parse(xml_path).getroot()
    page = next(e for e in root.iter() if local(e.tag) == "Page")
    height = float(page.get("HEIGHT"))
    head: list[tuple[float, list[str]]] = []
    body: list[tuple[tuple[float, float, float], list[str]]] = []
    for block in root.iter():
        if local(block.tag) != "TextBlock":
            continue
        lines = [
            " ".join(s.get("CONTENT", "") for s in line if local(s.tag) == "String")
            for line in block
            if local(line.tag) == "TextLine"
        ]
        if not lines:
            continue
        centre, top, bottom = box(block)
        if len(lines) == 1 and (top + bottom) / 2 / height <= HEADER_MAX_CENTRE:
            head.append((centre, lines))
        else:
            body.append(((centre, top, bottom), lines))
    for i in range(len(body) - 1):
        if left_column_first(body[i][0], body[i + 1][0]):
            body[i], body[i + 1] = body[i + 1], body[i]
    ordered = [ln for _, lines in sorted(head, key=lambda h: -h[0]) for ln in lines]
    ordered += [ln for _, lines in body for ln in lines]
    out = [re.sub(r"\s+", " ", unicodedata.normalize("NFC", ln)).strip() for ln in ordered]
    return "\n".join(ln for ln in out if ln) + "\n"


def eligible(xml_path: Path) -> bool:
    """Interior pages with every line transcribed."""
    root = ET.parse(xml_path).getroot()
    page = next(e for e in root.iter() if local(e.tag) == "Page")
    if float(page.get("WIDTH")) >= COVER_MIN_WIDTH:
        return False
    return all(
        any(s.get("CONTENT", "").strip() for s in line if local(s.tag) == "String")
        for line in root.iter()
        if local(line.tag) == "TextLine"
    )


def select(clone: Path) -> list[tuple[int, Path]]:
    picked: list[tuple[int, Path]] = []
    for issue in ISSUES:
        xmls = [x for x in (clone / ROOT / f"phul_vol2_issue{issue}").glob("*.xml") if eligible(x)]
        xmls.sort(key=lambda x: hashlib.sha256(f"{SEED}:{x.name}".encode()).hexdigest())
        picked += [(issue, x) for x in sorted(xmls[:PER_ISSUE], key=lambda x: x.name)]
    return picked


def stage(clone: Path, out_dir: Path) -> list[dict]:
    head = subprocess.run(
        ["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    if head != COMMIT:
        raise SystemExit(f"clone is at {head}, expected {COMMIT}")
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for issue, xml_path in select(clone):
        src_img = xml_path.with_suffix(".jpg")
        leaf = re.search(r"0_(\d+)_(\d+)_0$", xml_path.stem)
        pid = f"i{issue:02d}-{int(leaf.group(1)):02d}-{int(leaf.group(2)):02d}"
        text = extract_text(xml_path)
        dst_img = pages_dir / f"{SOURCE}__{pid}.jpg"
        shutil.copyfile(src_img, dst_img)
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        dst_txt.write_text(text, encoding="utf-8")
        with Image.open(dst_img) as im:
            width, height = im.size
        rel = xml_path.relative_to(clone).as_posix()
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": pid,
            "source_filename": src_img.relative_to(clone).as_posix(),
            "collection": "Phul (Lahore), vol. 2, 1910, weekly children's paper; jugaadcolab/TrainingData",
            "language": "Urdu",
            "script": "Aran",
            "era": "1910",
            "era_bucket": "1900_present",
            "document_date": "1910",
            "publication_city": "Lahore",
            "publication_country": "Pakistan",
            "kind": "Two-column calligraphed Urdu children's weekly (lithograph)",
            "item_url": f"{REPO_URL}/tree/{COMMIT}/{ROOT}",
            "image_url": f"{REPO_URL}/raw/{COMMIT}/{src_img.relative_to(clone).as_posix()}",
            "reference_url": f"{REPO_URL}/blob/{COMMIT}/{rel}",
            "licence": LICENCE,
            "licence_permits_images": False,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(text.splitlines()),
            "truth_chars": len(text),
            "image_sha256": corpus.sha256(dst_img),
            "truth_sha256": corpus.sha256(dst_txt),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_lines'] for r in rows)} lines, "
          f"{sum(r['truth_chars'] for r in rows)} chars -> {out_dir}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clone", type=Path, required=True, help="clone of the source repo at the pinned commit")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    stage(args.clone, args.out)


if __name__ == "__main__":
    main()
