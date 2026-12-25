#!/usr/bin/env python3
"""Stage N319: Braj Bhasha early 20th-c. letterpress verse (Rahim Kavitavali, 1926).

Source:
  Abdul Rahim Khan-i-Khana (Rahim, 1556-1627), Rahim-Kavitavali, edited by
  Surendranath Tiwari. Lucknow: Naval Kishore Press, 1926.
  Digitized scan on Wikimedia Commons: File:रहीम-कवितावली.djvu (Public domain).
  Independent double-validated (q=4) human transcription on Hindi Wikisource:
  https://hi.wikisource.org/wiki/विषयसूची:रहीम-कवितावली.djvu

12 crisp, spread-out doha verse pages (DjVu pp. 55, 56, 57, 60, 62, 65, 67, 74,
76, 78, 80, 81; printed pp. 4-30), avoiding DjVu p. 69 (single-line page) and
later Barvai/Sanskrit sections. Secular courtly/ethical poetry (niti & sringara),
non-scriptural.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import unicodedata

from PIL import Image

STRATUM = "N319"
SOURCE = "rahim-kavitavali-1926"
SELECTED_PAGES = [55, 56, 57, 60, 62, 65, 67, 74, 76, 78, 80, 81]
DEFAULT_RAW = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/braj-rahim-1926/raw"
DEFAULT_STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/braj-rahim-1926/stage"
DEV_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def dev_num(n: int) -> str:
    return str(n).translate(DEV_DIGITS)


def strip_templates(text: str) -> str:
    """Unwrap simple Wikisource wrapper templates while preserving inner text."""
    text = re.sub(r"\{\{\*\*\*\|[^}]*\}\}", "× × × × ×", text)
    text = re.sub(r"\{\{right\|([^|{}]*)(?:\|[^{}]*)?\}\}", r"\1", text, flags=re.I)
    # Iteratively unwrap {{block center|...}}, {{c|...}}, {{larger|...}}, etc.
    for _ in range(6):
        prev = text
        text = re.sub(
            r"\{\{(?:[Bb]lock\s+cent(?:er|re)|[Cc]|larger|smaller|Outdent|gap)\|([^{}]*)\}\}",
            r"\1",
            text,
        )
        if text == prev:
            break
    # Remove any leftover bare templates such as {{rule}} or {{smallrefs}}
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    return text


def parse_wikisource_page(wiki: str) -> str:
    """Extract clean page text: verse body followed by printed bottom footnotes."""
    # Remove <noinclude>...</noinclude> headers/footers
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wiki, flags=re.S)
    # Extract <ref>...</ref> footnotes in order of appearance
    refs: list[str] = []

    def _collect_ref(match: re.Match[str]) -> str:
        inner = match.group(1)
        inner = inner.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
        inner = strip_templates(inner)
        inner = inner.replace("&nbsp;", " ")
        inner = re.sub(r"'{2,3}", "", inner)
        inner = "\n".join(re.sub(r"\s+", " ", ln).strip() for ln in inner.splitlines() if ln.strip())
        if inner:
            refs.append(inner)
        return ""

    body = re.sub(r"<ref[^>]*>(.*?)</ref>", _collect_ref, body, flags=re.S)
    # Clean poem / HTML / template markup from body
    body = body.replace("</poem>", "").replace("<poem>", "")
    body = body.replace("<br>", "\n").replace("<br/>", "\n").replace("<br />", "\n")
    body = body.replace("&nbsp;", " ")
    body = strip_templates(body)
    body = re.sub(r"'{2,3}", "", body)

    lines = [re.sub(r"\s+", " ", ln).strip() for ln in body.splitlines()]
    lines = [ln for ln in lines if ln]

    out_lines = list(lines)
    if refs:
        out_lines.append("")
        for r in refs:
            out_lines.extend(r.splitlines())

    text = "\n".join(out_lines) + "\n"
    text = unicodedata.normalize("NFC", text)
    return text


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for p in SELECTED_PAGES:
        wiki_path = raw_dir / f"p{p:02d}.wiki"
        img_path = raw_dir / f"p{p:02d}.jpg"
        if not wiki_path.is_file():
            raise FileNotFoundError(f"missing wikitext: {wiki_path}")
        if not img_path.is_file():
            raise FileNotFoundError(f"missing image: {img_path}")

        wiki_raw = wiki_path.read_text(encoding="utf-8")
        if 'pagequality level="4"' not in wiki_raw:
            raise ValueError(f"page {p} is not Wikisource q=4 validated")

        truth_text = parse_wikisource_page(wiki_raw)
        if not truth_text.strip():
            raise ValueError(f"empty text parsed for page {p}")
        for bad in ("{{", "}}", "<ref", "<poem", "<noinclude"):
            if bad in truth_text:
                raise ValueError(f"unstripped markup {bad!r} in page {p}")

        page_id = f"p{p:02d}"
        stem = f"{SOURCE}__{page_id}"
        out_img = pages_dir / f"{stem}.jpg"
        out_txt = pages_dir / f"{stem}.txt"

        img_bytes = img_path.read_bytes()
        truth_bytes = truth_text.encode("utf-8")
        out_img.write_bytes(img_bytes)
        out_txt.write_bytes(truth_bytes)

        with Image.open(out_img) as im:
            width, height = im.size

        img_sha = sha256_bytes(img_bytes)
        txt_sha = sha256_bytes(truth_bytes)
        ref_url = f"https://hi.wikisource.org/wiki/पृष्ठ:रहीम-कवितावली.djvu/{dev_num(p)}"
        img_url = f"https://commons.wikimedia.org/wiki/File:रहीम-कवितावली.djvu#page={p}"

        rows.append({
            "collection": (
                "Wikimedia Commons / Hindi Wikisource — Abdul Rahim Khan-i-Khana (Rahim), "
                "Rahim-Kavitavali, ed. Surendranath Tiwari (Lucknow: Naval Kishore Press, 1926; "
                "Wikisource ProofreadPage q=4 double-validated edition)"
            ),
            "contamination": (
                "Clean of CHURRO-DS cbeaba69 (107 shards / 99,491 rows; 0 Braj records, "
                "0 metadata hits, 0 text identifier hits, 0 passage hits across 225 anchors, "
                "0 image SHA-256 hits, 0 intradraw matches across 66 pairs [0 borderline], "
                "0 held-out perceptual matches across 28,080 pairs [1 borderline]; 70.28 MB peak RSS). "
                "Audit: execution-plans/items/W52.bench-expand-slices/n319-braj-rahim-1926-churro-audit.json."
            ),
            "convention": (
                "12 clean, spread-out Braj Bhasha doha couplet letterpress pages (DjVu pp. "
                "55, 56, 57, 60, 62, 65, 67, 74, 76, 78, 80, 81; printed pp. 4-30) with "
                "grayscale JPEG scans (960px wide from Commons DjVu). Ground truth extracted "
                "deterministically by n319_braj_rahim_1926.py from Hindi Wikisource q=4 "
                "double-validated pages: running headers (<noinclude>{{rh|...}}</noinclude>) "
                "stripped, main verse couplets preserved top-to-bottom followed by printed "
                "bottom footnotes (<ref>...</ref>) in order of appearance, NFC-normalized. "
                "Non-scriptural secular ethical/courtly poetry (Check 1 pass)."
            ),
            "document_date": "1926",
            "document_type": "Printed Braj Bhasha verse anthology (doha couplets with footnotes)",
            "era": "1926 print edition (early 20th-century Lucknow letterpress, Braj Bhasha verse)",
            "era_bucket": "1900_1950",
            "height": height,
            "image_sha256": img_sha,
            "image_url": img_url,
            "item_url": "https://hi.wikisource.org/wiki/विषयसूची:रहीम-कवितावली.djvu",
            "kind": "20th-century printed book (Braj Bhasha Devanagari letterpress verse, 1926)",
            "language": "Braj Bhasha",
            "licence": "Public domain (1926 print; Wikimedia Commons PD tag; hi.wikisource q=4 text CC BY-SA 4.0)",
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": p - 51,
            "publication_city": "Lucknow",
            "publication_country": "India",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Deva",
            "source": SOURCE,
            "source_filename": f"File:रहीम-कवितावली.djvu#page={p}",
            "stratum": STRATUM,
            "track": "breadth",
            "truth_chars": len(truth_text),
            "truth_lines": len(truth_text.splitlines()),
            "truth_sha256": txt_sha,
            "width": width,
            "work_url": "https://hi.wikisource.org/wiki/विषयसूची:रहीम-कवितावली.djvu",
        })

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages into {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    build_stage(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
