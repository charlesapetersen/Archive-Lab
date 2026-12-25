#!/usr/bin/env python3
"""Deterministic pack builder for N287 — Pashto printed books (ACKU, 2002–2006).

Scarce-material fallback specimen stratum (5 complete human-keyed pages) for
Tier 2 Top-40 #39 gap `tier2:ps` (Pashto, exhausted 3/3 tries before fallback):

Source release:
  Han & Rychlik, Pashto-Dataset (pinned Git commit):
  https://github.com/yhan818/Pashto-Dataset/tree/d9be05c704ec43c20dbecec4968d69784452ae61
  Described in Information Technology and Libraries 40(1) (2021):
  https://doi.org/10.6017/ital.v40i1.12553

Pages included (all 5 non-Qur'an pages where every released line crop has a
keyed entry in the publisher XLSX sheet, visually confirmed full-page coverage):
  - azu_acku_bp173_4_ray62_1381-pg001..004 (4 pages, 1381 SH / 2002 CE)
  - azu_acku_bp189_5_bay29_pay23_1385-pg011 (1 page, 1385 SH / 2006 CE)

Processing:
  - Copies original lossless PNG bytes straight from the pinned GitHub release ZIP
    (verified SHA-256).
  - Parses each matching XLSX worksheet with stdlib xml.etree.ElementTree in
    row order, drops the header row and explicit NULL/Null noise crop rows,
    strips leading/trailing whitespace on each line, NFC-normalizes, joins with
    newlines, and appends a trailing newline. Zero LLM edits.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import pathlib
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from typing import Dict, List, Tuple

from PIL import Image

STRATUM_ID = "N287"
SOURCE_SLUG = "acku-pashto-dataset"
COMMIT_SHA = "d9be05c704ec43c20dbecec4968d69784452ae61"
ZIP_NAME = COMMIT_SHA
ZIP_SHA256 = "31d5d4f3ec5b5f88efdf547bba9599b0545ca61174873b88018d198115e84da9"
ZIP_URL = f"https://codeload.github.com/yhan818/Pashto-Dataset/zip/{COMMIT_SHA}"
REPO_URL = f"https://github.com/yhan818/Pashto-Dataset/tree/{COMMIT_SHA}"
PAPER_URL = "https://doi.org/10.6017/ital.v40i1.12553"
ZIP_PREFIX = f"Pashto-Dataset-{COMMIT_SHA}/"

# (page_id, zip_rel_stem, era, source_page_label, kind)
PAGES: List[Tuple[str, str, str, int, str]] = [
    (
        "bp173-pg001",
        "azu_acku_bp173_4_ray62_1381/azu_acku_bp173_4_ray62_1381-pg001",
        "2002",
        1,
        "2002 Pashto printed monograph foreword page (ACKU bp173_4_ray62_1381, printed p. 1)",
    ),
    (
        "bp173-pg002",
        "azu_acku_bp173_4_ray62_1381/azu_acku_bp173_4_ray62_1381-pg002",
        "2002",
        2,
        "2002 Pashto printed monograph foreword page with Arabic quotation (ACKU bp173_4_ray62_1381, printed p. 2)",
    ),
    (
        "bp173-pg003",
        "azu_acku_bp173_4_ray62_1381/azu_acku_bp173_4_ray62_1381-pg003",
        "2002",
        3,
        "2002 Pashto printed monograph foreword page (ACKU bp173_4_ray62_1381, printed p. 3)",
    ),
    (
        "bp173-pg004",
        "azu_acku_bp173_4_ray62_1381/azu_acku_bp173_4_ray62_1381-pg004",
        "2002",
        4,
        "2002 Pashto printed monograph foreword closing page with signature and date 1381/9-18 (ACKU bp173_4_ray62_1381, printed p. 4)",
    ),
    (
        "bp189-pg011",
        "azu_acku_bp189_5_bay29_pay23_1385/azu_acku_bp189_5_bay29_pay23_1385-pg011",
        "2006",
        11,
        "2006 Pashto printed monograph page on Bayazid Roshan / Halnama (ACKU bp189_5_bay29_pay23_1385, printed p. 5)",
    ),
]

XML_NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
XML_T_TAG = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_xlsx_lines(xlsx_bytes: bytes) -> Tuple[List[str], int]:
    """Return (kept_lines, skipped_null_count) from sheet1.xml in row order."""
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes)) as zf:
        shared: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in root.findall("s:si", XML_NS):
                shared.append("".join(t.text or "" for t in si.iter(XML_T_TAG)))
        root = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        lines: List[str] = []
        skipped_null = 0
        for row in root.findall(".//s:sheetData/s:row", XML_NS):
            rnum = int(row.attrib.get("r", "0"))
            if rnum == 1:
                continue  # header row
            vals: Dict[str, str] = {}
            for c in row.findall("s:c", XML_NS):
                ref = c.attrib.get("r", "")
                m = re.match(r"([A-Z]+)", ref)
                if not m:
                    continue
                col = m.group(1)
                t = c.attrib.get("t", "")
                v = c.find("s:v", XML_NS)
                if t == "s" and v is not None and v.text is not None:
                    vals[col] = shared[int(v.text)]
                elif t == "inlineStr":
                    is_el = c.find("s:is", XML_NS)
                    vals[col] = (
                        "".join(x.text or "" for x in is_el.iter(XML_T_TAG))
                        if is_el is not None
                        else ""
                    )
                elif v is not None and v.text is not None:
                    vals[col] = v.text
            b = vals.get("B", "").strip()
            if not b or b.lower() == "null":
                if b.lower() == "null":
                    skipped_null += 1
                continue
            b = unicodedata.normalize("NFC", b)
            lines.append(b)
    return lines, skipped_null


def build(zip_path: pathlib.Path, out_dir: pathlib.Path) -> None:
    raw = zip_path.read_bytes()
    actual_sha = sha256_bytes(raw)
    if actual_sha != ZIP_SHA256:
        raise SystemExit(
            f"ZIP SHA-256 mismatch for {zip_path}: got {actual_sha}, expected {ZIP_SHA256}"
        )

    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_rows: List[dict] = []
    source_pairs_rows: List[dict] = []
    meta_pages: List[dict] = []
    pair_hashes: List[str] = []

    with zipfile.ZipFile(io.BytesIO(raw)) as zf:
        for page_id, rel_stem, era, source_page, kind in PAGES:
            png_bytes = zf.read(f"{ZIP_PREFIX}{rel_stem}.png")
            xlsx_bytes = zf.read(f"{ZIP_PREFIX}{rel_stem}.xlsx")

            with Image.open(io.BytesIO(png_bytes)) as im:
                width, height = im.size
                im.load()

            lines, skipped_null = read_xlsx_lines(xlsx_bytes)
            if not lines:
                raise SystemExit(f"No ground-truth lines parsed for {page_id}")
            text = "\n".join(lines) + "\n"
            txt_bytes = text.encode("utf-8")

            img_name = f"{SOURCE_SLUG}__{page_id}.png"
            txt_name = f"{SOURCE_SLUG}__{page_id}.txt"
            (out_dir / img_name).write_bytes(png_bytes)
            (out_dir / txt_name).write_bytes(txt_bytes)

            img_sha = sha256_bytes(png_bytes)
            txt_sha = sha256_bytes(txt_bytes)
            pair_hashes.append(sha256_bytes(f"{page_id}:{img_sha}:{txt_sha}".encode("utf-8")))

            source_pairs_rows.append(
                {
                    "source": SOURCE_SLUG,
                    "page_id": page_id,
                    "image_sha256": img_sha,
                    "text": text,
                    "truth_sha256": txt_sha,
                }
            )
            row = {
                "collection": (
                    "Han & Rychlik Pashto-Dataset (Afghanistan Centre at Kabul University "
                    "digitized monographs, bp173_4_ray62_1381 [2002] and bp189_5_bay29_pay23_1385 [2006])"
                ),
                "contamination": (
                    "Public GitHub dataset (2021, pinned commit d9be05c704ec) accompanying "
                    "ITAL 40(1) paper; general web training exposure is unknown; not duplicated in CHURRO-DS"
                ),
                "convention": (
                    "Manual line-by-line Pashto transcription by Han & Rychlik (2021) parsed "
                    "deterministically from publisher XLSX sheets in row order; header row and "
                    "explicit NULL/Null noise crop rows omitted; lines stripped of outer spaces, "
                    "NFC-normalized, joined with LF; original printed page numbers preserved; "
                    "zero LLM edits"
                ),
                "era": era,
                "height": height,
                "image_sha256": img_sha,
                "image_url": ZIP_URL,
                "item_url": REPO_URL,
                "kind": kind,
                "language": "Pashto",
                "licence": (
                    "Public GitHub research dataset (no explicit SPDX license file in repository); "
                    "citation via Han & Rychlik, ITAL 40(1) (2021), doi:10.6017/ital.v40i1.12553"
                ),
                "licence_permits_images": False,
                "page_id": page_id,
                "publish_image": False,
                "reference_url": PAPER_URL,
                "script": "Arab",
                "source": SOURCE_SLUG,
                "source_metadata_sha256": ZIP_SHA256,
                "source_page": source_page,
                "stratum": STRATUM_ID,
                "truth_chars": len(text.rstrip("\n")),
                "truth_lines": len(lines),
                "truth_sha256": txt_sha,
                "width": width,
            }
            manifest_rows.append(row)
            meta_pages.append(
                {
                    "page_id": page_id,
                    "rel_stem": rel_stem,
                    "era": era,
                    "width": width,
                    "height": height,
                    "image_sha256": img_sha,
                    "xlsx_sha256": sha256_bytes(xlsx_bytes),
                    "truth_lines": len(lines),
                    "skipped_null_rows": skipped_null,
                    "truth_chars": row["truth_chars"],
                    "truth_sha256": txt_sha,
                }
            )

    (out_dir / "source-pairs.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs_rows) + "\n",
        encoding="utf-8",
    )
    (out_dir / "manifest-ext-v1.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in manifest_rows) + "\n",
        encoding="utf-8",
    )
    source_pairs_sha = sha256_bytes("\n".join(pair_hashes).encode("utf-8"))
    meta = {
        "stratum": STRATUM_ID,
        "source": SOURCE_SLUG,
        "slot_id": "tier2:ps",
        "scarce_fallback": True,
        "zip_sha256": ZIP_SHA256,
        "commit_sha": COMMIT_SHA,
        "source_pairs_sha256": source_pairs_sha,
        "page_count": len(manifest_rows),
        "total_truth_lines": sum(r["truth_lines"] for r in manifest_rows),
        "total_truth_chars": sum(r["truth_chars"] for r in manifest_rows),
        "pages": meta_pages,
    }
    (out_dir / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        f"Built {STRATUM_ID} ({len(manifest_rows)} pages, "
        f"{meta['total_truth_lines']} lines, {meta['total_truth_chars']} chars) -> {out_dir}\n"
        f"source_pairs_sha256: {source_pairs_sha}"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zip-path", type=pathlib.Path, required=True)
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    build(args.zip_path, args.out_dir)


if __name__ == "__main__":
    main()
