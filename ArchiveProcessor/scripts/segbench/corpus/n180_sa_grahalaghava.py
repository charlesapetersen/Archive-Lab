#!/usr/bin/env python3
"""Stage 20 pages of the Grahalaghava with commentaries (Bombay, 1924) from Maheshwari et al. 2022."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess

import extension_manifest as ext

STRATUM = "N180"
SOURCE = "maheshwari-2022-grahalaghava"
REPO_URL = "https://github.com/ayushbits/pe-ocr-sanskrit"
COMMIT = "07f6f502f2302f0974a4b3e404f00e3f4bc1a2f0"
FOLDERS = ("GG1", "GG2", "GG3")
FIRST_BODY_SCAN = 13  # earlier scans are dedication, title, colophon, preface and contents
# Every eligible scan absent from CHURRO-DS (release cbeaba69) by image SHA-256 and by postocr page name.
DRAW = (
    ("GG1", 25), ("GG1", 26), ("GG1", 88), ("GG1", 90), ("GG2", 137), ("GG2", 141), ("GG2", 144),
    ("GG2", 150), ("GG2", 152), ("GG2", 159), ("GG2", 163), ("GG2", 188), ("GG2", 193), ("GG2",
    197), ("GG3", 238), ("GG3", 269), ("GG3", 282), ("GG3", 292), ("GG3", 298), ("GG3", 299),
)


def rejection(scan: int, text: str, has_image: bool):
    """Script-only eligibility rule; no model output or scan comparison is involved."""
    chars = [c for c in text if not c.isspace()]
    if scan < FIRST_BODY_SCAN:
        return "front matter"
    if not has_image:
        return "no image"
    if len(chars) < 500:
        return "short"
    if re.search(r"[A-Za-z]{2,}", text):
        return "Latin run"
    if sum(c.isdigit() for c in chars) / len(chars) > 0.30:
        return "table-dominated"
    return None


def read_truth(path: Path) -> str:
    """The published page text, line by line, with runs of spaces collapsed and blank lines dropped."""
    lines = (" ".join(line.split()) for line in path.read_text(encoding="utf-8-sig").splitlines())
    return "\n".join(line for line in lines if line)


def stage(clone: Path, output: Path, *, verify: bool = False):
    head = subprocess.check_output(["git", "-C", str(clone), "rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(["git", "-C", str(clone), "status", "--porcelain", "--",
                                     "OCR-Images-Annotation"], text=True).strip()
    if head != COMMIT or dirty:
        raise ValueError(f"Expected an unmodified clone at {COMMIT}")
    root = clone / "OCR-Images-Annotation"
    pages = []
    for folder, scan in DRAW:
        path = root / folder / f"page-{scan:03d}.txt"
        reason = rejection(scan, path.read_text(encoding="utf-8-sig"), path.with_suffix(".jpeg").is_file())
        if reason:
            raise ValueError(f"{folder}/{path.name}: {reason}")
        url = f"{REPO_URL}/blob/{COMMIT}/OCR-Images-Annotation/{folder}/{path.name}"
        pages.append(ext.StagedPage(f"{folder.lower()}-p{scan:03d}", path.with_suffix(".jpeg").read_bytes(),
                                    read_truth(path), {"source_page": scan, "reference_url": url}))
    return ext.stage_stratum(output, pages, fields={
        "stratum": STRATUM,
        "source": SOURCE,
        "collection": "Grahalaghava of Ganesha Daivajna with commentaries (Bombay, Shri Venkateshvar Press, 1924)",
        "track": "depth",
        "language": "Sanskrit",
        "script": "Deva",
        "era": "1924",
        "kind": "Printed astronomical treatise with layered commentaries",
        "item_url": REPO_URL,
        "work_url": REPO_URL,
        "edition_url": REPO_URL,
        "publication_city": "Bombay",
        "publication_country": "India",
        "licence": (
            "Scans and corrected text from github.com/ayushbits/pe-ocr-sanskrit; the repository states no "
            "licence. 1924 Indian printing. Private evaluation, publish_image=false."
        ),
        "convention": (
            "Image: the deposited page JPEG, unchanged. Truth: the dataset's expert-corrected page text, NFC, "
            "UTF-8 byte order mark removed, runs of spaces collapsed and blank lines dropped; line breaks, "
            "running heads, page numbers, punctuation and tables kept as published. Front matter and pages "
            "under 500 non-space characters, with a multi-letter Latin run, or over 30% digits are excluded; the draw "
            "is every remaining scan that CHURRO-DS does not hold."
        ),
        "contamination": (
            "CHURRO-DS uses this deposit (postocr). The drawn pages are absent from it, but other pages of the "
            "same book are in it, so CHURRO-trained models are excluded from scoring this stratum. Public scans of this printing are on the Internet Archive. Proprietary model exposure "
            "is unknown."
        ),
    }, image_checks={"fmt": "JPEG", "min_side": 600, "portrait": True}, verify=verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--clone", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    stage(args.clone, args.output, verify=args.verify)
