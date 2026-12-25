#!/usr/bin/env python3
"""Stage N357 — DIY History Social Justice 20th-century archival ephemera (12 pages, Cat 7).

Source: University of Iowa Libraries Special Collections & Archives — DIY History
(Social Justice & War correspondence/ephemera), redistributed in original page size via
Teklia/ATR-benchmark (https://huggingface.co/datasets/Teklia/ATR-benchmark, test split).

Selected 12 cohesive 20th-century archival ephemera / mixed print+handwriting / typescript
pages (1919–1988, 1500x2600 up to 3150x4600 px, resized to max 2048 px long edge JPEG q88
for storage; publish_image=false):
  - diy_06 (row 101): 1919-01-27 handwritten letter with pencil marginal date
  - diy_07 (row 102): 1943-12-31 Army Air Base Pocatello illustrated letterhead + pencil MS
  - diy_08 (row 103): c.1946–49 League of Women Voters carbon/typescript report
  - diy_09 (row 104): 1964-07-09 newspaper clipping ("Not Afraid in Mississippi") w/ MS mark
  - diy_10 (row 105): 1969-05-09 declassified FBI typed memo w/ redactions & FOIA margin notes
  - diy_11 (row 106): 1970-06-26 underground feminist paper ("Ain't I a Woman?") w/ MS sigs
  - diy_12 (row 107): 1970-11-01 handwritten church service flyer/announcement
  - diy_13 (row 108): c.1960s–70s handwritten Chicano essay on lined paper (EN + ES footer)
  - diy_14 (row 109): 1978-08-01 Children's Defense Fund letterhead typed letter w/ MS "Copy" & sig
  - diy_15 (row 110): 1988-04-21 State of Iowa pre-printed MEMORANDUM form filled in by hand
  - diy_16 (row 111): WWI Stars and Stripes newspaper clipping w/ display ad
  - diy_17 (row 112): 1969-03-16 spiral-notebook LULAC / Grape Boycott meeting notes w/ marginalia
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import unicodedata
from pathlib import Path

from PIL import Image

STRATUM = "N357"
SOURCE = "diy-social-justice-ephemera"
HF_URL = "https://huggingface.co/datasets/Teklia/ATR-benchmark"
UPSTREAM_URL = "https://diyhistory.lib.uiowa.edu/"
LICENCE = (
    "University of Iowa Libraries DIY History (via Teklia/ATR-benchmark test split; "
    "research evaluation, publish_image=false)"
)
MAX_LONG_EDGE = 2048
JPEG_QUALITY = 88

CONVENTION = (
    "Original-script English (minor Spanish closing on diy_13) Unicode NFC as published "
    "by University of Iowa Libraries DIY History volunteer transcriptions via Teklia/ATR-benchmark. "
    "Original spelling, punctuation, capitalization, and bracketed archival notations "
    "(e.g. [Won't be long?], [ ], [Drawn image...], [actuate signature]) retained verbatim."
)
CONTAMINATION = (
    "Independent University of Iowa Libraries DIY History collection (not in CHURRO-DS; "
    "note Teklia/ATR-benchmark separately contains Churro-* subsets, none of which are "
    "selected here). Audited via pinned churro_audit_stream.py."
)

# (diy_id, date_label, kind, has_mixed_print_hw, doc_type)
SELECTION = [
    ("diy_06", "1919-01-27", "handwritten letter with pencil marginal date", False, "handwriting"),
    ("diy_07", "1943-12-31", "printed Army Air Base letterhead with pencil handwriting", True, "mixed"),
    ("diy_08", "c.1946–1949", "League of Women Voters typescript report", False, "type"),
    ("diy_09", "1964-07-09", "newspaper clipping with handwritten annotation", True, "mixed"),
    ("diy_10", "1969-05-09", "declassified FBI typed memorandum with redactions and handwritten FOIA notes", True, "mixed"),
    ("diy_11", "1970-06-26", "underground newspaper page with handwritten signatures and subscription box", True, "mixed"),
    ("diy_12", "1970-11-01", "handwritten interracial church service flyer", False, "handwriting"),
    ("diy_13", "c.1960s–1970s", "handwritten Chicano essay on lined notebook paper (EN/ES)", False, "handwriting"),
    ("diy_14", "1978-08-01", "Children's Defense Fund typed letter on letterhead with handwritten Copy and signature", True, "mixed"),
    ("diy_15", "1988-04-21", "State of Iowa pre-printed MEMORANDUM form filled in by hand", True, "mixed"),
    ("diy_16", "1918–1919", "WWI Stars and Stripes newspaper clipping with display ad", False, "type"),
    ("diy_17", "1969-03-16", "spiral-notebook LULAC Grape Boycott meeting notes with marginalia", False, "handwriting"),
]


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def encode_jpeg(src_bytes: bytes) -> tuple[bytes, int, int]:
    with Image.open(io.BytesIO(src_bytes)) as im:
        im = im.convert("RGB")
        w, h = im.size
        long_edge = max(w, h)
        if long_edge > MAX_LONG_EDGE:
            scale = MAX_LONG_EDGE / float(long_edge)
            w = max(1, int(round(w * scale)))
            h = max(1, int(round(h * scale)))
            im = im.resize((w, h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        return buf.getvalue(), w, h


def stage(raw_dir: Path, out_dir: Path) -> list[dict]:
    meta_map = {}
    meta_file = raw_dir / "meta.json"
    if meta_file.exists():
        for entry in json.loads(meta_file.read_text(encoding="utf-8")):
            meta_map[entry["id"]] = entry

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    for diy_id, doc_date, kind, mixed, doc_type in SELECTION:
        src_img = raw_dir / "images" / f"{diy_id}.jpg"
        src_txt = raw_dir / "gt" / f"{diy_id}.txt"
        raw_img_bytes = src_img.read_bytes()
        jpg_bytes, w, h = encode_jpeg(raw_img_bytes)

        text = unicodedata.normalize("NFC", src_txt.read_text(encoding="utf-8")).strip()
        for ch in text:
            cp = ord(ch)
            if cp == 0xFFFD or (0xE000 <= cp <= 0xF8FF):
                raise ValueError(f"{diy_id}: forbidden codepoint U+{cp:04X}")
        txt_bytes = (text + "\n").encode("utf-8")

        page_id = diy_id
        stem = f"{SOURCE}__{page_id}"
        (pages_dir / f"{stem}.jpg").write_bytes(jpg_bytes)
        (pages_dir / f"{stem}.txt").write_bytes(txt_bytes)

        row_idx = meta_map.get(diy_id, {}).get("row_idx")
        rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "source_page": f"test[{row_idx}] ({diy_id})" if row_idx is not None else diy_id,
            "source_work": f"DIY History — Social Justice ({doc_date}, {kind})",
            "collection": "University of Iowa Libraries DIY History (via Teklia/ATR-benchmark)",
            "era": "1900_present",
            "document_date": doc_date,
            "kind": kind,
            "doc_type": doc_type,
            "publication_city": "Iowa City",
            "publication_country": "United States",
            "language": "English",
            "script": "Latn",
            "medium": "mixed_ephemera" if mixed else doc_type,
            "image": f"pages/{stem}.jpg",
            "truth": f"pages/{stem}.txt",
            "image_sha256": sha256_bytes(jpg_bytes),
            "truth_sha256": sha256_bytes(txt_bytes),
            "source_raw_sha256": sha256_bytes(raw_img_bytes),
            "image_url": HF_URL,
            "edition_url": UPSTREAM_URL,
            "item_url": HF_URL,
            "reference_url": HF_URL,
            "width": w,
            "height": h,
            "truth_chars": len(text),
            "truth_lines": len(text.splitlines()),
            "licence": LICENCE,
            "publish_image": False,
            "licence_permits_images": False,
            "gt_origin": "external-human-unreviewed",
            "has_mixed_print_hw": mixed,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
        })

    manifest_path = out_dir / "source-pairs.jsonl"
    manifest_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages -> {out_dir}")
    print(
        f"Total chars: {sum(r['truth_chars'] for r in rows)}, "
        f"lines: {sum(r['truth_lines'] for r in rows)}, "
        f"bytes: {sum((out_dir / r['image']).stat().st_size for r in rows):,}"
    )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--raw",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging-diy-social-justice",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging-diy-social-justice/stage-v1",
    )
    args = parser.parse_args()
    stage(args.raw, args.out)


if __name__ == "__main__":
    main()
