#!/usr/bin/env python3
"""Stage N307: Rajasthani (Dhundhari / State of Jeypore) two-column print dictionary (1898).

Source:
  George Macalister, A Dictionary of the Dialects Spoken in the State of Jeypore.
  1st ed. Allahabad: Printed at the Allahabad Mission Press, 1898.
  Digital Dictionaries of South Asia (DSAL), University of Chicago (updated March 2023).
  License: CC BY-NC-ND 2.0 (internal noncommercial evaluation; publish_image=false,
  licence_permits_images=false).

12 clean, spread-out two-column pages (printed pp. 2, 4, 5, 8, 10, 16, 19, 22, 25, 28, 30, 32)
avoiding pp. 13-14 where DSAL systematically mis-keyed the 19c Bombay/Calcutta Devanagari झ glyph
as भ्क. Strips DSAL's added Latin transliteration <b> tags inside <hw> so ground truth matches
only the Devanagari headwords + English glosses printed on each page.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import unicodedata

from PIL import Image

STRATUM = "N307"
SOURCE = "macalister-1898-jeypore"
SELECTED_PAGES = [2, 4, 5, 8, 10, 16, 19, 22, 25, 28, 30, 32]
DEFAULT_RAW = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/rajasthani-macalister-1898/raw"
DEFAULT_STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/rajasthani-macalister-1898/stage"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_dsal_page(html: str) -> list[str]:
    """Extract verbatim printed entries, stripping DSAL's added Latin transliteration."""
    divs = re.findall(r"<div>\s*(<hw>.*?</div>)", html, flags=re.S)
    entries: list[str] = []
    for d in divs:
        def _clean_hw(match: re.Match[str]) -> str:
            bs = re.findall(r"<b>(.*?)</b>", match.group(1), flags=re.S)
            kept = [b.strip() for b in bs if re.search(r"[\u0900-\u097f]", b)]
            return " ".join(kept)

        d_clean = re.sub(r"<hw>(.*?)</hw>", _clean_hw, d, flags=re.S)
        txt = re.sub(r"<[^>]+>", "", d_clean)
        txt = re.sub(r"\s+", " ", txt).strip()
        txt = re.sub(r"\s+,", ",", txt)
        txt = unicodedata.normalize("NFC", txt)
        if txt:
            entries.append(txt)
    return entries


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for p in SELECTED_PAGES:
        html_path = raw_dir / f"p{p:02d}.html"
        img_path = raw_dir / f"p{p:02d}.jpg"
        if not html_path.is_file():
            raise FileNotFoundError(f"missing HTML: {html_path}")
        if not img_path.is_file():
            raise FileNotFoundError(f"missing image: {img_path}")

        html = html_path.read_text(encoding="utf-8", errors="replace")
        lines = parse_dsal_page(html)
        if not lines:
            raise ValueError(f"parsed zero entries on page {p}")
        truth_text = "\n".join(lines) + "\n"
        truth_bytes = truth_text.encode("utf-8")

        if "भ्क" in truth_text:
            raise ValueError(f"page {p} contains known DSAL mis-keying 'भ्क' for 'झ'")

        page_id = f"p{p:02d}"
        stem = f"{SOURCE}__{page_id}"
        out_img = pages_dir / f"{stem}.jpg"
        out_txt = pages_dir / f"{stem}.txt"

        img_bytes = img_path.read_bytes()
        out_img.write_bytes(img_bytes)
        out_txt.write_bytes(truth_bytes)

        with Image.open(out_img) as im:
            width, height = im.size

        img_sha = sha256_bytes(img_bytes)
        txt_sha = sha256_bytes(truth_bytes)
        html_sha = sha256_bytes(html_path.read_bytes())

        ref_url = f"https://dsal.uchicago.edu/cgi-bin/app/macalister_query.py?page={p}"
        img_url = f"https://dsal.uchicago.edu/dictionaries/macalister/page_images/{p:02d}.jpg"

        rows.append({
            "collection": "Digital Dictionaries of South Asia (DSAL), University of Chicago — George Macalister, A Dictionary of the Dialects Spoken in the State of Jeypore (1st ed., Allahabad Mission Press, 1898; DSAL edition updated March 2023)",
            "contamination": (
                "Clean of CHURRO-DS cbeaba69 (107 shards / 99,491 rows; 0 Rajasthani records, "
                "0 metadata hits, 0 passage hits across 795 anchors, 0 image SHA-256 hits, "
                "0 intradraw matches across 66 pairs, 0 held-out perceptual matches across "
                "28,080 pairs [1 borderline]; 23 unrelated text hits; 84.45 MB peak RSS). "
                "Audit: execution-plans/items/W52.bench-expand-slices/n307-rajasthani-macalister-1898-churro-audit.json."
            ),
            "convention": (
                "12 spread-out, crisp two-column Rajasthani (Dhundhari / State of Jeypore dialects: "
                "Jaipur, Shekhawati, Chaurasi, Khairar, Torawati, Dangi) dictionary pages (printed pp. "
                "2, 4, 5, 8, 10, 16, 19, 22, 25, 28, 30, 32; 722 entries, ~25k chars) paired with 300-DPI "
                "grayscale JPEG page scans (1920x2551). Ground truth extracted deterministically by "
                "n307_rajasthani_macalister_1898.py from DSAL HTML, stripping DSAL's added non-Devanagari "
                "transliteration <b> tags inside <hw> so only printed Devanagari headwords and English "
                "glosses remain; NFC-normalized. Running page numbers and standalone Devanagari section "
                "headings omitted by DSAL. Pages 13-14 excluded after visual inspection caught DSAL "
                "systematically mis-keying 19c Bombay/Calcutta Devanagari झ as भ्क. First Rajasthani "
                "(Dhundhari) stratum in ArchiveOCRBench. Non-scriptural (Check 1 pass)."
            ),
            "document_date": "1898",
            "document_type": "Printed two-column Rajasthani (Dhundhari)–English dialect dictionary",
            "era": "1898 first edition (19th-century letterpress, two-column Devanagari–English dictionary)",
            "era_bucket": "1850_1900",
            "height": height,
            "image_sha256": img_sha,
            "image_url": img_url,
            "item_url": "https://dsal.uchicago.edu/dictionaries/macalister/",
            "kind": "19th-century printed book (two-column Rajasthani Devanagari dictionary, letterpress)",
            "language": "Rajasthani (Dhundhari)",
            "licence": "CC BY-NC-ND 2.0 (DSAL, University of Chicago) over 1898 Allahabad Mission Press print; internal noncommercial evaluation only (publish_image=false, licence_permits_images=false).",
            "licence_permits_images": False,
            "page_id": page_id,
            "printed_page": p,
            "publication_city": "Allahabad",
            "publication_country": "India",
            "publish_image": False,
            "reference_html_sha256": html_sha,
            "reference_url": ref_url,
            "script": "Deva",
            "source": SOURCE,
            "source_filename": f"page_images/{p:02d}.jpg",
            "stratum": STRATUM,
            "track": "breadth",
            "truth_chars": len(truth_text),
            "truth_lines": len(lines),
            "truth_sha256": txt_sha,
            "width": width,
            "work_url": "https://dsal.uchicago.edu/dictionaries/macalister/",
        })

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    print(f"Staged {len(rows)} pages for {STRATUM} at {stage_dir}")
    print(f"Total chars: {sum(r['truth_chars'] for r in rows)}, total lines: {sum(r['truth_lines'] for r in rows)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    parser.add_argument("--stage", type=Path, default=DEFAULT_STAGE)
    args = parser.parse_args()
    build_stage(args.raw, args.stage)


if __name__ == "__main__":
    main()
