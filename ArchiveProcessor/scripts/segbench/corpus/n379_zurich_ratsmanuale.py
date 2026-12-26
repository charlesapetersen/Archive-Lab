#!/usr/bin/env python3
"""Deterministic extractor and stager for N379: Zürcher Ratsmanuale (StAZH B II, 1571–1776).

Source: staatsarchiv-zh/image-text_zh-ratsmanuale_xvi-xviii (CC0 1.0, official test split)
Pinned HF revision: 9dd2d12a6909699b75b74faa566e169072e4c7f6
Archive: Staatsarchiv des Kantons Zürich (StAZH), series B II (Ratsmanuale)
Stratum: N379 (Tier 1.a German slot de-hw-swiss-chancery-15c-18c)

Selects 12 clean, 0-unclear, 0-gap, 0-PUA double-page Protokoll openings across
12 distinct volumes spanning 1571–1776 (16c–18c Swiss Early New High German
Kanzleischrift / Kurrent council minutes). Writes lossless original JPEG bytes
and NFC-normalized PAGE-XML ReadingOrder diplomatic transcripts.

Requires pyarrow + Pillow (e.g. /Users/cp1/Library/Caches/ArchiveSuiteRehearsal/torch-env/bin/python3).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import pathlib
import re
import sys
import unicodedata
import xml.etree.ElementTree as ET

import pyarrow.parquet as pq
from PIL import Image

STRATUM = "N379"
DATASET_ID = "staatsarchiv-zh/image-text_zh-ratsmanuale_xvi-xviii"
HF_REV = "9dd2d12a6909699b75b74faa566e169072e4c7f6"
SOURCE_SLUG = "stazh-ratsmanuale-bii-test"
PAGE_NS = {"p": "http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15"}

TARGETS: list[tuple[str, str]] = [
    ("B_II_0157", "B_II_0157_d13631752_p0012"),
    ("B_II_0236", "B_II_0236_p0006"),
    ("B_II_0289", "B_II_0289_p0015"),
    ("B_II_0304", "B_II_0304_p0029"),
    ("B_II_0322", "B_II_0322_p0007"),
    ("B_II_0359", "B_II_0359_p0003"),
    ("B_II_0846", "B_II_0846_p0059"),
    ("B_II_0848", "B_II_0848_p0017"),
    ("B_II_0862", "B_II_0862_p0012"),
    ("B_II_0866", "B_II_0866_p0024"),
    ("B_II_0895", "B_II_0895_p0030"),
    ("B_II_0974", "B_II_0974_p0007"),
]

_RO_INDEX_RE = re.compile(r"readingOrder\s*\{\s*index\s*:\s*(\d+)\s*;?\s*\}")
_UNCLEAR_RE = re.compile(r"unclear\s*\{")
_GAP_RE = re.compile(r"gap\s*\{")
_XML_TAG_RE = re.compile(r"<[^>]+>")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def extract_page_text(xml_content: str) -> tuple[str, int]:
    """Extract diplomatic text in PAGE-XML ReadingOrder, NFC-normalized."""
    if _UNCLEAR_RE.search(xml_content):
        raise ValueError("unexpected unclear tag in PAGE XML")
    if _GAP_RE.search(xml_content):
        raise ValueError("unexpected gap tag in PAGE XML")

    root = ET.fromstring(xml_content)
    regions_by_id: dict[str, ET.Element] = {}
    for tr in root.findall(".//p:TextRegion", PAGE_NS):
        rid = tr.attrib.get("id", "")
        regions_by_id[rid] = tr

    ordered_ids: list[str] = []
    ro_refs = root.findall(".//p:ReadingOrder//p:RegionRefIndexed", PAGE_NS)
    if ro_refs:
        ro_pairs = sorted(
            ((int(el.attrib["index"]), el.attrib["regionRef"]) for el in ro_refs),
            key=lambda pair: pair[0],
        )
        for _, ref in ro_pairs:
            if ref in regions_by_id and ref not in ordered_ids:
                ordered_ids.append(ref)
    for rid in regions_by_id:
        if rid not in ordered_ids:
            ordered_ids.append(rid)

    lines: list[str] = []
    for rid in ordered_ids:
        tr = regions_by_id[rid]
        tl_els = tr.findall("./p:TextLine", PAGE_NS)

        def line_key(pair: tuple[int, ET.Element]) -> tuple[int, int]:
            idx, el = pair
            custom = el.attrib.get("custom", "")
            m = _RO_INDEX_RE.search(custom)
            return (int(m.group(1)) if m else idx, idx)

        for _, tl in sorted(enumerate(tl_els), key=line_key):
            u = tl.find("./p:TextEquiv/p:Unicode", PAGE_NS)
            if u is not None and u.text:
                s = unicodedata.normalize("NFC", u.text.strip())
                if s:
                    lines.append(s)

    text = unicodedata.normalize("NFC", "\n".join(lines))
    for ch in text:
        cp = ord(ch)
        if 0xE000 <= cp <= 0xF8FF:
            raise ValueError(f"PUA character U+{cp:04X} found in transcript")
    if _XML_TAG_RE.search(text):
        raise ValueError("leaked XML/HTML tag found in transcript")
    return text, len(lines)


def era_bucket(year: int) -> str:
    if year < 1600:
        return "1500_1599"
    if year < 1700:
        return "1600_1699"
    if year < 1800:
        return "1700_1799"
    return "1800_1899"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True, type=pathlib.Path)
    ap.add_argument("--out-dir", required=True, type=pathlib.Path)
    ap.add_argument("--gt-integrity-dir", required=True, type=pathlib.Path)
    args = ap.parse_args()

    sys.path.insert(0, str(args.gt_integrity_dir))
    import gt_integrity  # type: ignore

    pages_dir = args.out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    target_by_vol: dict[str, str] = dict(TARGETS)
    source_pairs: list[dict] = []
    manifest_rows: list[dict] = []
    digest_items: dict[str, bytes] = {}

    for vol, filename in TARGETS:
        pq_path = args.raw_dir / f"{vol}.parquet"
        if not pq_path.exists():
            raise FileNotFoundError(f"Missing parquet file: {pq_path}")
        t = pq.read_table(pq_path)
        row_idx = None
        for i in range(t.num_rows):
            if t.column("filename")[i].as_py() == filename:
                row_idx = i
                break
        if row_idx is None:
            raise KeyError(f"Filename {filename} not found in {pq_path}")

        row = {c: t.column(c)[row_idx].as_py() for c in t.column_names if c != "image"}
        img_bytes: bytes = t.column("image")[row_idx].as_py()["bytes"]
        im = Image.open(io.BytesIO(img_bytes))
        w, h = im.size
        text, n_lines = extract_page_text(row["xml_content"])
        txt_bytes = text.encode("utf-8")

        page_id = f"{STRATUM}-{filename}"
        img_rel = f"pages/{page_id}.jpg"
        txt_rel = f"pages/{page_id}.txt"
        (args.out_dir / img_rel).write_bytes(img_bytes)
        (args.out_dir / txt_rel).write_bytes(txt_bytes)

        img_sha = sha256_bytes(img_bytes)
        txt_sha = sha256_bytes(txt_bytes)
        pq_sha = sha256_bytes(pq_path.read_bytes())
        year = int(row["year"])
        ref_url = (
            f"https://huggingface.co/datasets/{DATASET_ID}/resolve/{HF_REV}/"
            f"data/test/{vol}/0000.parquet#{filename}"
        )

        digest_items[page_id] = txt_bytes
        source_pairs.append({
            "source": SOURCE_SLUG,
            "page_id": page_id,
            "filename": filename,
            "volume": vol,
            "signature": row["signature"],
            "year": year,
            "status": row["status"],
            "image_series": row["image_series"],
            "parquet_sha256": pq_sha,
            "image_file": img_rel,
            "image_sha256": img_sha,
            "width": w,
            "height": h,
            "truth_file": txt_rel,
            "truth_sha256": txt_sha,
            "truth_lines": n_lines,
            "truth_chars": len(text),
            "reference_url": ref_url,
        })

        manifest_rows.append({
            "collection": "Zürcher Ratsmanuale (StAZH B II, 1514–1798; Hugging Face staatsarchiv-zh)",
            "contamination": (
                "Official volume-stratified test split of staatsarchiv-zh/image-text_zh-ratsmanuale_xvi-xviii "
                f"(rev {HF_REV}, published 2026-12-17). Verified via pinned CHURRO-DS cbeaba69 audit "
                "(107 shards / 99,491 rows, 23,382 German records, fast index, 209.31 MB peak RSS): "
                "0 metadata hits, 0 text hits, 0/1,281 passage hits, 0/99,491 exact image SHA-256 hits, "
                "0/28,080 held-out perceptual matches, 0/66 intradraw matches, 0 manifest duplicates."
            ),
            "convention": (
                "Original double-page greyscale JPEG scans (2,856–3,320 x 3,920–4,898 px; 10 microfilm, 2 older scan) "
                "as exported from Transkribus (fileType=orig). Line-level PAGE-XML TextLine/TextEquiv/Unicode extracted "
                "in explicit ReadingOrder, NFC-normalized. Diplomatic Swiss Early New High German preserving original "
                "orthography, combining superscripts (uͦ, eͤ, m̅, n̄), abbreviations, and line-end continuation sign (¬). "
                "Selected 12 Protokoll openings with 0 unclear tags, 0 gap tags, 0 PUA chars, and 0 leaked markup."
            ),
            "data_source": (
                f"Staatsarchiv des Kantons Zürich ({row['signature']}, {year}; {row['volume_title']}). "
                f"Extracted deterministically by n379_zurich_ratsmanuale.py from {DATASET_ID}@{HF_REV}."
            ),
            "document_date": str(year),
            "document_type": "Swiss German chancery council minutes (Zürcher Ratsmanuale, double-page Protokoll openings)",
            "era": f"{year} (16c–18c Swiss Early New High German council minutes)",
            "era_bucket": era_bucket(year),
            "height": h,
            "image_series": row["image_series"],
            "image_sha256": img_sha,
            "image_url": ref_url,
            "item_url": ref_url,
            "kind": "Handwritten 16c–18c Swiss German chancery council minutes (StAZH B II Ratsmanuale)",
            "language": "German",
            "licence": "CC0 1.0 (Public Domain council minutes, scans, and StAZH Transkribus GT/FINAL transcriptions)",
            "licence_permits_images": True,
            "page_id": page_id,
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Latn",
            "signature": row["signature"],
            "source": SOURCE_SLUG,
            "stratum": STRATUM,
            "transkribus_status": row["status"],
            "truth_chars": len(text),
            "truth_lines": n_lines,
            "truth_sha256": txt_sha,
            "width": w,
        })

    # Write JSONL files
    sp_path = args.out_dir / "source-pairs.jsonl"
    sp_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n", encoding="utf-8")
    mr_path = args.out_dir / "manifest-rows.jsonl"
    mr_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in manifest_rows) + "\n", encoding="utf-8")

    # Compute draw_digest using gt_integrity.draw_digest if available
    draw_digest = gt_integrity.draw_digest(manifest_rows) if hasattr(gt_integrity, "draw_digest") else ""
    summary = {
        "stratum": STRATUM,
        "dataset_id": DATASET_ID,
        "hf_revision": HF_REV,
        "source": SOURCE_SLUG,
        "pages": len(manifest_rows),
        "total_lines": sum(r["truth_lines"] for r in manifest_rows),
        "total_chars": sum(r["truth_chars"] for r in manifest_rows),
        "years": sorted(int(r["document_date"]) for r in manifest_rows),
        "volumes": len({r["volume"] for r in source_pairs}),
        "gt_integrity_draw_digest": draw_digest,
        "script_sha256": sha256_bytes(pathlib.Path(__file__).read_bytes()),
    }
    (args.out_dir / "stage-summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
