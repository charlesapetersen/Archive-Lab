#!/usr/bin/env python3
"""Stage N225: thirty openings of a brush-written Nôm manuscript of Đại Nam quốc sử diễn ca.

Source: Aerbote88/nom-ocr-data, pinned revision. Truth is the dataset's `raw_text`
column (NFC only, empty lines dropped); nothing is authored or corrected here.
"""
from __future__ import annotations

import argparse
import hashlib
import unicodedata
from io import BytesIO
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image

import common as corpus

STRATUM = "N225"
SOURCE = "vi-nom-dai-nam-quoc-su-ms"
HF_WEB = "https://huggingface.co/datasets/Aerbote88/nom-ocr-data"
REVISION = "e1a8556de738a7d3262152429594b036fc854996"
PARQUET_URL = f"{HF_WEB}/resolve/{REVISION}/pages/train-00000-of-00001.parquet"
PARQUET_SHA256 = "88d74e66a9d54e9fd2bd77e0617d8ca1cceceb313896669993ec82d927007dc6"
SLUG = "ai-nam-quoc-su-dien-ca-moq436rw"
TITLE = "Đại Nam quốc sử diễn ca (大南國史演歌), brush manuscript"
SEED = "W52-N225-dai-nam-quoc-su"
DRAW = 30
# Title page, the one page with a commentary column, and the short last page.
SKIP_PAGES = {1, 27, 71}
MAX_UNCERTAIN = 2

LICENCE = (
    "CC-BY-4.0 annotations (credit: Albert Errickson, Digitizing Vietnam project); page "
    "images from the Han-Nom collection digitized by the Vietnamese Nom Preservation "
    "Foundation / Columbia University Libraries, redistributed with permission. Sealed "
    "extension holdout (publish_image: false)."
)
CONVENTION = (
    "Brush-written Nôm manuscript opening in two registers of lục bát verse. Columns "
    "right to left, one transcribed line per column segment, in the order of the "
    "dataset's raw_text; NFC; red punctuation marks not transcribed. Glyphs not yet in "
    "Unicode are kept as the source's private-use code points."
)
CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus. Annotations were human-corrected from first-pass "
    "Kandianguji and Nôm Na Việt OCR candidates: exclude those and any model trained on "
    "Aerbote88/nom-ocr-data from scoring. The poem is widely reprinted in Latin-script "
    "Vietnamese; no Nôm-character electronic text of this manuscript was found."
)


def is_pua(ch: str) -> bool:
    return 0xE000 <= ord(ch) <= 0xF8FF or ord(ch) >= 0xF0000


def eligible(row: dict) -> bool:
    return (
        row["slug"] == SLUG
        and row["page"] not in SKIP_PAGES
        and sum(c["uncertain"] for c in row["chars"]) <= MAX_UNCERTAIN
        and all(c["text"] for c in row["chars"])
    )


def stage(parquet: Path, out_dir: Path) -> list[dict]:
    if corpus.sha256(parquet) != PARQUET_SHA256:
        raise SystemExit("parquet SHA-256 does not match the pinned revision")
    pool = [r for r in pq.read_table(parquet).to_pylist() if eligible(r)]
    pool.sort(key=lambda r: hashlib.sha256(f"{SEED}:{r['page']}".encode()).hexdigest())
    drawn = sorted(pool[:DRAW], key=lambda r: r["page"])
    if len(drawn) != DRAW:
        raise SystemExit(f"only {len(drawn)} eligible pages")
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []
    for row in drawn:
        pid = f"p{row['page']:03d}"
        lines = [unicodedata.normalize("NFC", ln.strip()) for ln in row["raw_text"].splitlines()]
        text = "\n".join(ln for ln in lines if ln) + "\n"
        data = row["image"]["bytes"]
        with Image.open(BytesIO(data)) as im:
            ext = {"JPEG": "jpg", "PNG": "png"}[im.format]
            width, height = im.size
        dst_img = pages_dir / f"{SOURCE}__{pid}.{ext}"
        dst_img.write_bytes(data)
        dst_txt = pages_dir / f"{SOURCE}__{pid}.txt"
        dst_txt.write_text(text, encoding="utf-8")
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": row["page"],
            "source_slug": SLUG,
            "source_parquet_sha256": PARQUET_SHA256,
            "collection": f"Digitizing Vietnam Nôm OCR Corpus: {TITLE}",
            "language": "Vietnamese (Chữ Nôm)",
            "iso_639_3": "vie",
            "script": "Hani",
            "era": "Undated manuscript of a mid-19th-century verse history",
            "era_bucket": "1750_1900",
            "document_date": "undated (text composed mid-19th century)",
            "publication_country": "Vietnam",
            "kind": "Brush-written regular-script Nôm manuscript, two registers",
            "item_url": f"{HF_WEB}?document={SLUG}",
            "image_url": f"{PARQUET_URL}?document={SLUG}",
            "reference_url": f"{HF_WEB}/blob/{REVISION}/README.md?document={SLUG}",
            "licence": LICENCE,
            "licence_permits_images": False,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(text.splitlines()),
            "truth_chars": len(text),
            "truth_private_use_chars": sum(map(is_pua, text)),
            "truth_uncertain_chars": sum(c["uncertain"] for c in row["chars"]),
            "image_sha256": corpus.sha256(dst_img),
            "truth_sha256": corpus.sha256(dst_txt),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(
        f"Staged {len(rows)} of {len(pool)} eligible pages, "
        f"{sum(r['truth_lines'] for r in rows)} lines, {sum(r['truth_chars'] for r in rows)} chars, "
        f"{sum(r['truth_private_use_chars'] for r in rows)} private-use, "
        f"{sum(r['truth_uncertain_chars'] for r in rows)} uncertain"
    )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parquet", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    stage(args.parquet, args.out)


if __name__ == "__main__":
    main()
