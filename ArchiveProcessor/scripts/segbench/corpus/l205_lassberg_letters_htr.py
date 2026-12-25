#!/usr/bin/env python3
"""Stage 18 19th-century German Kurrent letter pages from `dh-unibe/lassberg-letters-htr`.

Source:
  - Hugging Face dataset: `dh-unibe/lassberg-letters-htr` (University of Bern, Digital Humanities)
  - File: `data/test-00000-of-00001.parquet` (`Common-32` document-level evaluation split)
  - Pinned SHA-256: `e8b01c33c7f5cd6e0c8d7026739c58cfd1ebd1cc6d8cec1dc852f95ff3e0f99c`
  - Dataset licence: CC-BY-4.0. Images originate from 10 Swiss and German holding archives
    (including Staatsarchiv Basel-Stadt, Kantonsbibliothek Vadiana, UB Freiburg, Kantonsbibliothek
    Aargau, etc.); conservatively recorded as `publish_image: false` and
    `licence_permits_images: false` while attributing both the dataset and holding archives.

Fixed non-text selection rule:
  - Draw only from the document-level `test` split (`Common-32`).
  - Keep pages with `width >= 1700` px (excludes low-res 785-1296 px scans).
  - Cap at 4 pages per letter (`doc_id`) for balanced multi-writer diversity.
  - Yields 18 full manuscript pages across 9 distinct letters/hands.

Requires `pyarrow` and `Pillow` (e.g. `segbench/torch-env.sh`).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import unicodedata

import pyarrow.parquet as pq

HF_REPO = "dh-unibe/lassberg-letters-htr"
HF_WEB = f"https://huggingface.co/datasets/{HF_REPO}"
PARQUET_REL = "data/test-00000-of-00001.parquet"
PARQUET_URL = f"{HF_WEB}/resolve/main/{PARQUET_REL}"
EXPECTED_PARQUET_SHA256 = "e8b01c33c7f5cd6e0c8d7026739c58cfd1ebd1cc6d8cec1dc852f95ff3e0f99c"

STRATUM = "L205"
SOURCE = "dh-unibe-lassberg-letters-htr"
MIN_WIDTH = 1700
MAX_PAGES_PER_DOC = 4

LICENCE = (
    "CC-BY-4.0 dataset compilation (dh-unibe/lassberg-letters-htr, University of Bern); "
    "manuscript scans credited to holding archives (Staatsarchiv des Kantons Basel-Stadt, "
    "Kantonsbibliothek Vadiana, Staatsarchiv Thurgau, Badische Landesbibliothek, "
    "Universitätsbibliothek Freiburg, Fürstlich Fürstenbergisches Archiv, "
    "Kantonsbibliothek Appenzell Ausserrhoden, Staatsarchiv Aargau, Goethe- und Schiller-Archiv, "
    "Studienbibliothek Winterthur). Conservatively held as publish_image=false."
)

CONVENTION = (
    "Full single-page scan of a 19th-century German handwritten letter (predominantly Kurrent "
    "with occasional Lateinschrift headers/names) from the correspondence of Joseph Freiherr von "
    "Laßberg (1770-1855). Transcribe all lines in reading order preserving historical spelling, "
    "punctuation, and end-of-line break markers (`¬` U+00AC) in NFC Unicode."
)

CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus (audited via freeze_stratum.py). Exclude any model "
    "fine-tuned on `dh-unibe/lassberg-letters-htr` or the Laßberg correspondence Transkribus "
    "project from scoring on L205."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def slugify(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).strip("_")


def normalize_truth(text: str) -> str:
    lines = [line.strip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    lines = [line for line in lines if line]
    return unicodedata.normalize("NFC", "\n".join(lines) + "\n")


def stage(parquet_path: Path, out_dir: Path, stratum: str = STRATUM) -> list[dict]:
    got_sha = sha256_file(parquet_path)
    if got_sha != EXPECTED_PARQUET_SHA256:
        raise ValueError(
            f"Parquet SHA-256 mismatch: got {got_sha}, expected {EXPECTED_PARQUET_SHA256}"
        )

    table = pq.read_table(parquet_path)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    doc_counts: dict[str, int] = defaultdict(int)
    rows: list[dict] = []

    for i in range(table.num_rows):
        width = int(table["width"][i].as_py())
        height = int(table["height"][i].as_py())
        doc_id = str(table["doc_id"][i].as_py())
        page_num = str(table["page_id"][i].as_py())

        if width < MIN_WIDTH:
            continue
        if doc_counts[doc_id] >= MAX_PAGES_PER_DOC:
            continue
        doc_counts[doc_id] += 1

        img_bytes = table["image"][i].as_py()["bytes"]
        if img_bytes.startswith(b"\x89PNG"):
            ext = ".png"
        elif img_bytes.startswith(b"\xff\xd8\xff"):
            ext = ".jpg"
        else:
            raise ValueError(f"Row {i} ({doc_id} p{page_num}): unexpected image magic {img_bytes[:8]!r}")

        truth = normalize_truth(str(table["text_cleaned"][i].as_py()))
        if not truth.strip():
            raise ValueError(f"Row {i} ({doc_id} p{page_num}): empty truth text")

        page_id = f"{slugify(doc_id)}-p{page_num}"
        img_name = f"{SOURCE}__{page_id}{ext}"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_path = pages_dir / img_name
        txt_path = pages_dir / txt_name

        img_bytes_out = img_bytes
        txt_bytes_out = truth.encode("utf-8")
        img_path.write_bytes(img_bytes_out)
        txt_path.write_bytes(txt_bytes_out)

        rows.append(
            {
                "stratum": stratum,
                "source": SOURCE,
                "track": "breadth",
                "page_id": page_id,
                "source_page_id": f"{doc_id}/{page_num}",
                "source_page_index": i,
                "source_page": len(rows) + 1,
                "source_split": "test",
                "source_parquet_sha256": EXPECTED_PARQUET_SHA256,
                "doc_id": doc_id,
                "language": "German",
                "iso_639_3": "deu",
                "script": "Latn",
                "kind": "Handwritten 19th-century German Kurrent personal correspondence (multi-writer letters)",
                "collection": "Laßberg 19th-Century German Letters HTR Dataset (Common-32 test split)",
                "document_date": "1805-1855",
                "era": "1805-1855 (19th-century German Kurrent personal letters)",
                "publication_city": "Meersburg / Basel / Freiburg",
                "publication_country": "Germany / Switzerland",
                "image_url": PARQUET_URL,
                "item_url": HF_WEB,
                "reference_url": f"{HF_WEB}/blob/main/README.md",
                "licence": LICENCE,
                "licence_permits_images": False,
                "publish_image": False,
                "image_credit": "dh-unibe/lassberg-letters-htr (CC-BY-4.0) / Swiss & German holding archives",
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": width,
                "height": height,
                "image_sha256": sha256_bytes(img_bytes_out),
                "truth_sha256": sha256_bytes(txt_bytes_out),
                "truth_chars": len(truth),
                "truth_lines": len(truth.splitlines()),
            }
        )

    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
    )
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(
        f"Staged {stratum} ({SOURCE}): {len(rows)} pages, {len(doc_counts)} letters, "
        f"{total_lines} lines, {total_chars} chars -> {out_dir}"
    )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--parquet", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stratum", default=STRATUM)
    args = ap.parse_args()
    stage(args.parquet, args.out, stratum=args.stratum)


if __name__ == "__main__":
    main()
