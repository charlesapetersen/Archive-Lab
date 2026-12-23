#!/usr/bin/env python3
"""N145: Qinghai Tibetan News scanned from microfilm (Divergent Discourses ground truth, Zenodo 17802925).

Single title, one holding (Staatsbibliothek zu Berlin, Zsn 128163 MR). Divergent Discourses' corpus paper
(RET 74) reports that this microfilm edition is of inferior quality with overexposed sections. Truth is the
project's PAGE-XML, read unchanged. N103 drew other pages of the same dataset; they are excluded here.
"""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import zipfile

from PIL import Image

import extension_manifest as ext
import n103_divergent_tibetan_newspapers as n103

STRATUM = "N145"
SOURCE = "qinghai-tibetan-news-microfilm"
FILM = "SB_Zsn128163MR"
MAX_PAGES = 20
N103_FILENAME_MARKS = ("_1965_12_01_",)
# Visual coverage check: visible untranscribed text on these pages; their truth is never edited.
EXCLUDE_FILENAMES = {
    "0828_QTN_1965_12_29_002_SB_Zsn128163MR.png",  # running header not transcribed
    "0829_QTN_1965_12_29_003_SB_Zsn128163MR.png",  # text beside an overlapping sheet not transcribed
}

CONVENTION = (
    "Full newspaper page of Qinghai Tibetan News (mtsho sngon bod yig gsar 'gyur) photographed from a "
    "microfilm positive: high contrast, film-frame edges and overexposed areas as scanned. Ground truth is "
    "the Divergent Discourses Transkribus PAGE-XML (TextLine Unicode in XML order), NFC, U+00A0 mapped to "
    "space, blank lines dropped; Chinese text and punctuation kept as transcribed. Selection: at least 10 "
    "lines, 1,000 to 12,000 characters, at least 90% Tibetan codepoints, no Latin letters or placeholder "
    "marks; a fixed draw by SHA-256 of the file name. Published image bytes are not re-encoded."
)
CONTAMINATION = (
    "Pinned CHURRO-DS cbeaba69 audit (see n145-qtn-microfilm-churro-audit.json). Pages are disjoint from "
    "N103, which drew three other pages of this title. Exclude any Divergent Discourses "
    "HTR_Tibetan_Generic_0_1 checkpoint trained or tuned on Zenodo 17802925."
)


def eligible(text: str, lines: list[str]) -> bool:
    if len(lines) < 10 or not 1000 <= len(text) <= 12000:
        return False
    if any(("A" <= c <= "Z") or ("a" <= c <= "z") or c in "□■�[]{}<>" for c in text):
        return False
    return sum("ༀ" <= c <= "࿿" for c in text) / len(text) >= 0.90


def candidates(archive: zipfile.ZipFile) -> list[dict]:
    """Eligible pages in file-name order, one per image and per scanned frame."""
    found, images, frames = [], set(), set()
    prefix = f"{n103.ZIP_INNER_DIR}/page/"
    for xml_path in sorted(n for n in archive.namelist() if n.startswith(prefix) and n.endswith(".xml")):
        if "_QTN_" not in xml_path or FILM not in xml_path:
            continue
        _, _, image_name, _, lines = n103.extract_page_text(archive.read(xml_path))
        if not image_name or image_name in EXCLUDE_FILENAMES or any(m in image_name for m in N103_FILENAME_MARKS):
            continue
        text = "\n".join(lines)
        if not eligible(text, lines):
            continue
        image = archive.read(f"{n103.ZIP_INNER_DIR}/{image_name}")
        digest = hashlib.sha256(image).hexdigest()
        # The dataset repeats some frames under a second running number.
        frame = image_name.split("_", 1)[1]
        with Image.open(io.BytesIO(image)) as picture:
            if min(picture.size) < 1500:
                continue
        if digest in images or frame in frames:
            continue
        images.add(digest)
        frames.add(frame)
        found.append({"image_name": image_name, "xml_path": xml_path, "image": image, "text": text,
                      "lines": len(lines)})
    return found


def draw(found: list[dict]) -> list[dict]:
    ranked = sorted(found, key=lambda r: hashlib.sha256(r["image_name"].encode()).hexdigest())
    return sorted(ranked[:MAX_PAGES], key=lambda r: r["image_name"])


def stage(zip_path: Path, out_dir: Path) -> list[dict]:
    if zip_path.stat().st_size != n103.EXPECTED_SIZE or n103.md5_file(zip_path) != n103.EXPECTED_MD5:
        raise ValueError("source zip does not match the pinned Zenodo 17802925 file")
    with zipfile.ZipFile(zip_path) as archive:
        found = candidates(archive)
    pages = []
    for record in draw(found):
        name = record["image_name"]
        suffix = Path(name).suffix.lower().replace(".jpeg", ".jpg")
        pages.append(ext.StagedPage(
            Path(name).stem.split("_", 1)[0], record["image"], record["text"],
            {
                "source_filename": name,
                "source_xml": record["xml_path"],
                "item_url": f"{n103.ITEM_URL}?page={name}",
                "document_date": name.split("_")[1],
                "truth_lines": record["lines"],
            },
            suffix=suffix,
        ))
    print(f"{len(found)} eligible pages")
    return ext.stage_stratum(out_dir, pages, fields={
        "stratum": STRATUM,
        "track": "breadth",
        "source": SOURCE,
        "collection": "Qinghai Tibetan News, microfilm Zsn 128163 MR (Divergent Discourses ground truth)",
        "language": "Tibetan",
        "iso_639_3": "bod",
        "script": "Tibt",
        "era": "Mid-20th century (1952–1965 Tibetan movable-type newspaper)",
        "era_bucket": "1900_plus",
        "kind": "Degraded microfilm newspaper (Tibetan movable type)",
        "modality": "print",
        "reference_url": f"https://doi.org/{n103.DOI}",
        "licence": n103.LICENCE,
        "licence_permits_images": True,
        "convention": CONVENTION,
        "contamination": CONTAMINATION,
    }, image_checks={"fmt": None, "min_side": 1500}, min_pages=10)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    stage(args.zip, args.out)


if __name__ == "__main__":
    main()
