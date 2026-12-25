#!/usr/bin/env python3
"""Deterministic builder for N308 — Dumitru Nistor, WWI Romanian cursive diary (1914–1918).

Slices 14 clean, illustration-free, single-page, pure Romanian Latin-script cursive diary pages
from Story 106191 (*Dumitru Nistor prizonier de război în Japonia*, Europeana 1914–1918
contribution 6191; original held by Biblioteca Județeană "Octavian Goga" Cluj; CC BY-SA 3.0):
  - Scans: full-resolution native RGB JPEGs (~1190×1600 px) from Europeana 1914–1918 S3
    (`https://europeana1914-1918.s3.amazonaws.com/attachments/<id>/6191.<id>.original.jpg`).
  - Ground truth: 2017 human manual transcriptions (`TranscriptionSource == "manual"`,
    `CompletionStatus.Name == "Review"`) from Transcribathon.eu (`get_story_items.php`),
    predating the 2025 Transkribus Processing API run by 8 years.

Ground-truth extraction:
  - Parses `Transcription.Text` HTML deterministically: converts `<br>`/`</p>` to newlines,
    strips inline formatting tags (`<span>`, `<em>`, `<strong>`, etc.) with EMPTY string
    (avoiding spurious intra-word spaces around accented characters like `tòte`, `corònă`),
    decodes HTML entities, normalizes NBSP to space, collapses horizontal whitespace, drops
    blank lines, and applies NFC Unicode normalization.
  - Preserves all historical/dialectal spellings and diacritics (`ò`, `ḑ`, `î`, `â`, `ă`,
    `ș`, `ț`, etc.) verbatim for independent ground truth.
  - Fills Tier 1.b slot `ro-hw-latn-19c-20c` (Late 19c–20c Romanian Latin-script cursive
    correspondence & drafts).

Exposure note:
  - Gordea et al. (2026, IDCC2026, `doi:10.5281/zenodo.18890949`) tested Transkribus
    Titan I bis on the first chapter of Dumitru Nistor's diary (starting CER ~15.26%).
    No open fine-tuned Latin-script Romanian model is released.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import unicodedata
from pathlib import Path
from typing import Any

from PIL import Image

STRATUM = "N308"
SOURCE_ID = "europeana-nistor-6191"
EUROPEANA_ID = "/2020601/https___1914_1918_europeana_eu_contributions_6191"
STORY_ID = 106191
LICENSE = "CC BY-SA 3.0 (http://creativecommons.org/licenses/by-sa/3.0/)"

# 14 visually inspected, illustration-free, single-page, manual Review items.
SELECTED_ITEMS: list[tuple[int, int]] = [
    (13, 1070082),
    (16, 1070085),
    (19, 1070088),
    (25, 1070094),
    (28, 1070097),
    (31, 1070100),
    (37, 1070108),
    (40, 1070114),
    (43, 1070118),
    (121, 1070196),
    (127, 1070202),
    (133, 1070208),
    (145, 1070220),
    (151, 1070226),
]

DEFAULT_CACHE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/ro-nistor-probe"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def html_to_clean_lines(raw_html: str) -> str:
    if not raw_html:
        return ""
    s = re.sub(r"<br\s*/?>", "\n", raw_html, flags=re.I)
    s = re.sub(r"</p\s*>", "\n", s, flags=re.I)
    s = re.sub(r"</div\s*>", "\n", s, flags=re.I)
    # Strip inline tags with empty string so e.g. t<span>ò</span>te stays tòte.
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s).replace("\xa0", " ")
    s = unicodedata.normalize("NFC", s)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in s.splitlines()]
    lines = [ln for ln in lines if ln]
    return "\n".join(lines) + ("\n" if lines else "")


def build_stage(cache_dir: Path, out_dir: Path, stratum: str = STRATUM) -> dict[str, Any]:
    items_dir = cache_dir / "items_106191"
    imgs_dir = cache_dir / "imgs_106191"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, Any]] = []
    digest_h = hashlib.sha256()
    total_chars = 0
    total_lines = 0

    for ord_idx, item_id in SELECTED_ITEMS:
        meta_path = items_dir / f"{item_id}.json"
        img_src = imgs_dir / f"ord{ord_idx:03d}_{item_id}.jpg"
        assert meta_path.exists(), f"Missing item JSON: {meta_path}"
        assert img_src.exists(), f"Missing page image: {img_src}"

        data = json.loads(json.loads(meta_path.read_text(encoding="utf-8"))).get("data", {})
        assert data.get("OrderIndex") == ord_idx, f"{item_id}: OrderIndex mismatch {data.get('OrderIndex')} != {ord_idx}"
        assert data.get("TranscriptionSource") == "manual", f"{item_id}: not manual ({data.get('TranscriptionSource')})"
        status = (data.get("CompletionStatus") or {}).get("Name")
        assert status == "Review", f"{item_id}: status {status!r} != 'Review'"

        tr = data.get("Transcription") or {}
        raw_html = tr.get("Text") or ""
        text = html_to_clean_lines(raw_html)
        assert len(text.strip()) >= 800, f"{item_id}: unexpectedly short text ({len(text)})"

        page_id = f"p{ord_idx:03d}"
        stem = f"{SOURCE_ID}__{page_id}"
        img_dst = pages_dir / f"{stem}.jpg"
        txt_dst = pages_dir / f"{stem}.txt"

        shutil.copy2(img_src, img_dst)
        txt_dst.write_text(text, encoding="utf-8")

        with Image.open(img_dst) as im:
            w, h = im.size

        img_sha = sha256_file(img_dst)
        txt_sha = sha256_file(txt_dst)
        n_chars = len(text.strip())
        n_lines = len(text.strip().splitlines())
        total_chars += n_chars
        total_lines += n_lines
        digest_h.update(f"{page_id}:{img_sha}:{txt_sha}\n".encode("utf-8"))

        rows.append(
            {
                "stratum": stratum,
                "source": SOURCE_ID,
                "page_id": page_id,
                "language": "Romanian",
                "script": "Latn",
                "era": "1914-1918",
                "kind": "Early 20th-century Romanian Latin-script cursive diary",
                "collection": "Europeana 1914-1918 contribution 6191 (Biblioteca Județeană Octavian Goga Cluj; Transcribathon.eu Story 106191)",
                "item_url": f"https://www.europeana.eu/item/2020601/https___1914_1918_europeana_eu_contributions_6191",
                "reference_url": f"https://europeana.transcribathon.eu/documents/item/{item_id}/",
                "reference_title": f"Dumitru Nistor prizonier de război în Japonia (item {item_id}, order {ord_idx})",
                "licence": LICENSE,
                "licence_permits_images": True,
                "convention": "2017 human manual diplomatic transcription (Transcribathon.eu, TranscriptionSource='manual', CompletionStatus='Review', 10 volunteers). Preserves historical/dialectal spellings and diacritics (ò, ḑ, î, â, ă, ș, ț) verbatim; inline HTML tags stripped with empty string to avoid spurious intra-word spaces. Conservatively Tier 2.",
                "contamination": "Verified clean via pinned CHURRO-DS cbeaba69 streaming audit (0/911 passage hits, 0/99,491 image SHA-256 hits, 0/32,760 held-out perceptual matches, 0 duplicates). Exposure note: Gordea et al. (2026, doi:10.5281/zenodo.18890949) tested Transkribus Titan I bis on chapter 1 (starting CER ~15.26%); no open fine-tuned Latin-script Romanian model released.",
                "gt_origin": "external-human-unreviewed",
                "image": f"pages/{stem}.jpg",
                "truth": f"pages/{stem}.txt",
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "width": w,
                "height": h,
                "truth_chars": n_chars,
                "truth_lines": n_lines,
                "order_index": ord_idx,
                "item_id": item_id,
                "story_id": STORY_ID,
                "europeana_id": EUROPEANA_ID,
                "image_url": data.get("edm:WebResource", ""),
                "transcription_source": data.get("TranscriptionSource"),
                "completion_status": status,
                "transcription_timestamp": tr.get("Timestamp", ""),
                "transcription_user_id": tr.get("UserId"),
                "publish_image": False,
            }
        )

    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
    )
    draw_digest = digest_h.hexdigest()
    summary = {
        "stratum": stratum,
        "pages": len(rows),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "mean_chars": round(total_chars / len(rows), 1),
        "draw_digest": draw_digest,
        "out_dir": str(out_dir),
    }
    print(json.dumps(summary, ensure_ascii=False))
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--stratum", default=STRATUM)
    args = ap.parse_args()
    build_stage(args.cache_dir, args.out_dir, args.stratum)


if __name__ == "__main__":
    main()
