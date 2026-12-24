#!/usr/bin/env python3
"""Stage L154: 23 pages of two Faroese periodicals, Várskot (1904) and Dúgvan (1941).

Source: github.com/AnnikaSimonsen/FaroeseOCR at a pinned commit (ABBYY output proofread by a
native speaker, plus page PDFs). Truth is fixed line ranges of the proofread files; nothing
is authored or corrected here.
"""
from __future__ import annotations

import argparse
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

import common as corpus

STRATUM = "L154"
REPO_URL = "https://github.com/AnnikaSimonsen/FaroeseOCR"
COMMIT = "09435e4855f004992eae585ac53824a59e4de295"

# (source, title, year, city, country, truth file, PDF, first non-blank line of each page + end)
WORKS = (
    ("fo-varskot-1904", "Várskot, nr. 1", "1904", "Copenhagen", "Denmark",
     "Varskot/c1904", "Varskot/varskot1904.pdf", (0, 29, 86, 139, 213)),
    ("fo-dugvan-1941", "Dúgvan, 1941, nr. 1", "1941", "Tórshavn", "Faroe Islands",
     "Dugvan/c1941", "Dugvan/dugvan1941.pdf",
     (0, 29, 57, 85, 123, 147, 176, 214, 248, 274, 312, 350, 388, 414, 443, 480, 515, 543, 566, 588)),
)

CONVENTION = (
    "Single printed page in Faroese, one or two columns (left column first). Text as printed, "
    "including running heads, page numbers where transcribed and line-end hyphens. NFC, spaces "
    "collapsed, blank lines dropped; spelling and punctuation kept as in the proofread file."
)
CONTAMINATION = (
    "Truth is ABBYY FineReader output proofread by one native speaker; residual errors remain "
    "(e.g. zero for Ø in F0ROYAR) and one printed page number is absent from the file. "
    "The V4ldeLund/Faroese-Historical-Print-OCR repackaging was NOT used for truth: it carries "
    "later model-assisted edits; only its page split was compared. CHURRO-DS: no passage or image match."
)
LICENCE = (
    "No licence file or statement in AnnikaSimonsen/FaroeseOCR; page scans are from timarit.is. "
    "Sealed extension holdout (publish_image: false); no redistribution."
)


def stage(clone: Path, out_dir: Path) -> list[dict]:
    head = subprocess.run(
        ["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    if head != COMMIT:
        raise SystemExit(f"clone is at {head}, expected {COMMIT}")
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for source, title, year, city, country, text_file, pdf, starts in WORKS:
        raw = (clone / text_file).read_text(encoding="utf-8-sig")
        lines = [" ".join(unicodedata.normalize("NFC", ln).split()) for ln in raw.splitlines()]
        lines = [ln for ln in lines if ln]
        if len(lines) != starts[-1]:
            raise SystemExit(f"{text_file}: {len(lines)} lines, expected {starts[-1]}")
        work_dir = out_dir / "extract" / source
        work_dir.mkdir(parents=True, exist_ok=True)
        subprocess.run(["pdfimages", "-j", str(clone / pdf), str(work_dir / "p")], check=True)
        images = sorted(work_dir.glob("p-*.jpg"))
        if len(images) != len(starts) - 1:
            raise SystemExit(f"{pdf}: {len(images)} page images, expected {len(starts) - 1}")
        for number, image in enumerate(images, 1):
            pid = f"p{number:02d}"
            text = "\n".join(lines[starts[number - 1]:starts[number]]) + "\n"
            dst_img = pages_dir / f"{source}__{pid}.jpg"
            image.replace(dst_img)
            dst_txt = pages_dir / f"{source}__{pid}.txt"
            dst_txt.write_text(text, encoding="utf-8")
            with Image.open(dst_img) as im:
                width, height = im.size
            rows.append({
                "stratum": STRATUM,
                "track": "breadth",
                "source": source,
                "page_id": pid,
                "source_page": str(number),
                "source_filename": pdf,
                "collection": f"{title}; AnnikaSimonsen/FaroeseOCR",
                "language": "Faroese",
                "script": "Latn",
                "era": year,
                "era_bucket": "1900_present",
                "document_date": year,
                "publication_city": city,
                "publication_country": country,
                "kind": "Faroese periodical page (letterpress)",
                "item_url": f"{REPO_URL}/tree/{COMMIT}/{text_file.split('/')[0]}",
                "image_url": f"{REPO_URL}/blob/{COMMIT}/{pdf}#page={number}",
                "reference_url": f"{REPO_URL}/blob/{COMMIT}/{text_file}",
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
        work_dir.rmdir()
    (out_dir / "extract").rmdir()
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
