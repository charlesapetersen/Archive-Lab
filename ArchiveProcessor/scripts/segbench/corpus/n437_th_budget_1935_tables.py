#!/usr/bin/env python3
"""Deterministic extractor & stager for N437: Thai Annual Budget Act B.E. 2478 (1935/1936 CE) tables.

Source:
  *ประชุมกฎหมายที่ตราขึ้นในรัชกาลที่ ๘ พ.ศ. ๒๔๗๗* (*Collected Laws Enacted in the Reign of
  King Rama VIII, B.E. 2477*), Bamrungnukulkij Printing House, Bangkok, 1935 (B.E. 2478).
  Wikimedia Commons (Public Domain):
  `File:กม ร ๘ - ๒๔๗๗.pdf` (141 pp., 2,786,362 B, SHA-1 `1644c9f9bdf4eeb2268011ccb56166841e3c110b`,
  SHA-256 `2fc750e66fa6d4e4c37d7f43cac1cb1835a65238c1bf6a7dafe6e9c00f6a3188`, publish_image=false).

Ground truth:
  Thai Wikisource ProofreadPage quality level 3 (human-proofread) verbatim text &
  wikitable rows for all 13 consecutive pages (PDF pp. 126–138, printed pp. 122–134)
  of the Annual Budget Act B.E. 2478 (*พระราชบัญญัติงบประมาณประจำปี พุทธศักราช ๒๔๗๘*):
  hierarchical line-item national expenditure ledger (royal household, public debt,
  parliament, ministries, departments, salaries/operating/capital expenses), revenue
  schedule (duties, taxes, fees, miscellaneous), and special treasury expenditure table
  with Thai numerals (๑, ๒, ๓, ...) and currency units (บาท).

First Thai (`Thai`) financial budget ledger / tabular cluster for
`tier4:tables-ledgers` (ArchiveOCR-Index Cat 3).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from html import unescape
from pathlib import Path

from PIL import Image

DEFAULT_CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-3-th-budget-1935"
    )
)
DEFAULT_STAGE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-3-th-budget-1935/stage_N437"
    )
)

STRATUM = "N437"
SOURCE = "th-budget-1935-tables"
CLUSTER_ID = "th-budget-1935-tables"
WORK_TITLE = (
    "ประชุมกฎหมายที่ตราขึ้นในรัชกาลที่ ๘ พ.ศ. ๒๔๗๗ — "
    "พระราชบัญญัติงบประมาณประจำปี พุทธศักราช ๒๔๗๘ "
    "(Thai Annual Budget Act B.E. 2478 / 1935 CE)"
)
COMMONS_FILE = "กม ร ๘ - ๒๔๗๗.pdf"
COMMONS_SHA1 = "1644c9f9bdf4eeb2268011ccb56166841e3c110b"
ITEM_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:%E0%B8%81%E0%B8%A1_%E0%B8%A3_%E0%B9%98_-_%E0%B9%92%E0%B9%94%E0%B9%97%E0%B9%97.pdf"
)
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/1/12/"
    "%E0%B8%81%E0%B8%A1_%E0%B8%A3_%E0%B9%98_-_%E0%B9%92%E0%B9%94%E0%B9%97%E0%B9%97.pdf"
)

# All 13 consecutive q=3 proofread pages of the Annual Budget Act B.E. 2478 tables
SELECTED_PAGES: list[int] = list(range(126, 139))

NOINCLUDE_RE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
SECTION_RE = re.compile(r"<section\s+(?:begin|end)=[^>]*/>", re.I)
QUALITY_RE = re.compile(r'<pagequality\s+level="(\d)"')
WS_RE = re.compile(r"[ \t\u00a0\u2009\u202f]+")
KM_SECTION_RE = re.compile(r"\{\{กม\|ม\|([^{}|]+)\}\}")
NOP_RE = re.compile(r"\{\{มปกต?\}\}")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_cell_attr(cell: str) -> str:
    if "|" in cell:
        left, right = cell.split("|", 1)
        if re.match(r"^(?:style|width|align|valign|colspan|rowspan|class)\s*=", left.strip(), re.I):
            return right.strip()
    return cell.strip()


def clean_inline(text: str) -> str:
    text = unescape(text)
    text = KM_SECTION_RE.sub(lambda m: f"มาตรา {m.group(1)} ", text)
    text = NOP_RE.sub("", text)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = WS_RE.sub(" ", text).strip()
    return unicodedata.normalize("NFC", text)


def parse_wikitext_to_text_and_tables(raw: str, page_num: int) -> tuple[str, list[dict]]:
    m = QUALITY_RE.search(raw)
    if not m or int(m.group(1)) < 3:
        raise ValueError(f"Page {page_num} is not ProofreadPage quality >= 3: {m}")

    body = NOINCLUDE_RE.sub("", raw)
    body = SECTION_RE.sub("", body)
    body = NOP_RE.sub("", body)

    lines_out: list[str] = []
    tables_out: list[dict] = []

    in_table = False
    cur_rows: list[list[str]] = []
    cur_cells: list[str] = []
    table_idx = 0

    def flush_row() -> None:
        nonlocal cur_cells
        if cur_cells:
            non_empty = [c for c in cur_cells if c]
            if non_empty:
                cur_rows.append(cur_cells)
                lines_out.append(" ".join(non_empty))
        cur_cells = []

    def flush_table() -> None:
        nonlocal cur_rows, in_table, table_idx
        flush_row()
        if cur_rows:
            table_idx += 1
            tables_out.append({
                "table_index": table_idx,
                "row_count": len(cur_rows),
                "col_count": max((len(r) for r in cur_rows), default=0),
                "rows": cur_rows,
            })
        cur_rows = []
        in_table = False

    # Handle continuation pages where <noinclude> opened the table and body starts with |-
    raw_lines = body.splitlines()
    for raw_line in raw_lines:
        s = raw_line.strip()
        if not s:
            continue
        if s.startswith("{|"):
            if in_table:
                flush_table()
            in_table = True
            cur_rows = []
            cur_cells = []
            continue
        if s.startswith("|}"):
            flush_table()
            continue
        if s.startswith("|-"):
            if not in_table:
                in_table = True
            flush_row()
            continue
        if in_table and s.startswith("|"):
            # Split inline || cells if present
            cell_part = s[1:]
            parts = cell_part.split("||")
            for part in parts:
                c = clean_inline(strip_cell_attr(part))
                cur_cells.append(c)
            continue
        # Non-table prose line
        if in_table:
            flush_table()
        cleaned = clean_inline(s)
        if cleaned:
            lines_out.append(cleaned)

    if in_table:
        flush_table()

    out = unicodedata.normalize("NFC", "\n".join(lines_out)) + "\n"
    for bad in ("{{", "}}", "<", ">", "[[", "]]", "{|", "|}"):
        if bad in out:
            raise ValueError(f"Leftover markup {bad!r} on page {page_num}: {out[:250]!r}")
    return out, tables_out


def render_pdf_page(pdf_path: Path, page_num: int, out_jpg: Path, dpi: int = 200) -> tuple[int, int]:
    with tempfile.TemporaryDirectory() as td:
        prefix = Path(td) / "pg"
        subprocess.run(
            ["pdftoppm", "-png", "-r", str(dpi), "-f", str(page_num), "-l", str(page_num), str(pdf_path), str(prefix)],
            check=True,
            capture_output=True,
        )
        pngs = list(Path(td).glob("pg-*.png"))
        if len(pngs) != 1:
            raise RuntimeError(f"Expected 1 rendered PNG for page {page_num}, got {pngs}")
        with Image.open(pngs[0]) as im:
            im = im.convert("L")
            w, h = im.size
            im.save(out_jpg, format="JPEG", quality=92, optimize=True)
            return w, h


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()

    pdf_path = args.cache_dir / "source.pdf"
    gt_json_path = args.cache_dir / "pages_gt.json"
    if not pdf_path.is_file() or not gt_json_path.is_file():
        raise FileNotFoundError(f"Missing cache files in {args.cache_dir}")

    pdf_sha = sha256_file(pdf_path)
    gt_json_sha = sha256_file(gt_json_path)
    script_sha = sha256_file(Path(__file__))
    raw_pages = json.loads(gt_json_path.read_text(encoding="utf-8"))

    if args.stage_dir.exists():
        shutil.rmtree(args.stage_dir)
    pages_dir = args.stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    source_pairs: list[dict] = []
    all_tables: dict[str, list[dict]] = {}
    total_chars = 0
    total_lines = 0
    thai_chars = 0
    total_tables = 0
    total_rows = 0
    total_cells = 0

    for num in SELECTED_PAGES:
        pg = raw_pages[str(num)]
        gt_text, tables = parse_wikitext_to_text_and_tables(pg["wikitext"], num)
        pid = f"p{num:03d}"
        stem = f"{SOURCE}__{pid}"
        img_path = pages_dir / f"{stem}.jpg"
        gt_path = pages_dir / f"{stem}.txt"

        w, h = render_pdf_page(pdf_path, num, img_path, dpi=200)
        gt_bytes = gt_text.encode("utf-8")
        gt_path.write_bytes(gt_bytes)
        img_sha = sha256_file(img_path)
        truth_sha = sha256_bytes(gt_bytes)

        n_chars = len(gt_text)
        n_lines = len([ln for ln in gt_text.splitlines() if ln.strip()])
        n_thai = len(re.findall(r"[\u0E00-\u0E7F]", gt_text))
        n_rows = sum(t["row_count"] for t in tables)
        n_cells = sum(len([c for c in r if c]) for t in tables for r in t["rows"])

        total_chars += n_chars
        total_lines += n_lines
        thai_chars += n_thai
        total_tables += len(tables)
        total_rows += n_rows
        total_cells += n_cells
        all_tables[pid] = tables

        title_enc = pg["title"].replace(" ", "_")
        printed_page = num - 4  # PDF p.126 = printed p.122
        source_pairs.append({
            "stratum": STRATUM,
            "cluster_id": CLUSTER_ID,
            "source": SOURCE,
            "page_id": pid,
            "source_page": num,
            "printed_page": str(printed_page),
            "source_reference": f"{pg['title']} (PDF p.{num}, printed p.{printed_page})",
            "source_metadata_sha256": gt_json_sha,
            "source_archive_sha256": pdf_sha,
            "collection": WORK_TITLE,
            "language": "Thai",
            "script": "Thai",
            "era": "Mid-20th century (1935)",
            "document_date": "1935",
            "document_type": "financial budget ledger / tabular schedule",
            "publication_city": "Bangkok",
            "publication_country": "Thailand",
            "kind": "Printed national financial budget ledger and revenue/expenditure schedules (Thai numerals)",
            "item_url": f"{ITEM_URL}#page={num}",
            "image_url": IMAGE_URL,
            "reference_url": f"https://th.wikisource.org/wiki/{title_enc}",
            "reference_quality": pg["quality"],
            "licence": (
                "1935 scan: public domain in Thailand and the United States "
                f"(Wikimedia Commons File:{COMMONS_FILE}). "
                "Transcription: Thai Wikisource, CC BY-SA 4.0."
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "convention": (
                "Thai Wikisource q=3 human-proofread text parsed from wikitables in row reading order "
                "(cells joined by single space; empty spacing columns skipped; structural markup and "
                "running page numbers excluded). Verbatim published reference text in NFC Unicode; "
                "original Thai numerals preserved. Structured table cells saved in tables.json."
            ),
            "contamination": (
                "Public Wikisource text; a general model may have seen it. CHURRO-DS "
                "overlap audit run at freeze; readers trained on Thai Wikisource pages "
                "need a membership check before scoring."
            ),
            "width": w,
            "height": h,
            "image_sha256": img_sha,
            "truth_sha256": truth_sha,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "thai_chars": n_thai,
            "table_count": len(tables),
            "table_row_count": n_rows,
            "table_cell_count": n_cells,
            "extraction_script_sha256": script_sha,
            "gt_quality": "wikisource-proofread-level-3",
        })

    tables_path = args.stage_dir / "tables.json"
    tables_path.write_text(
        json.dumps({
            "stratum": STRATUM,
            "source": SOURCE,
            "total_tables": total_tables,
            "total_rows": total_rows,
            "total_non_empty_cells": total_cells,
            "pages": all_tables,
        }, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    pairs_path = args.stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n",
        encoding="utf-8",
    )

    digest_input = "\n".join(
        f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in source_pairs
    ).encode("utf-8")
    draw_digest = sha256_bytes(digest_input)

    print(json.dumps({
        "stratum": STRATUM,
        "pages": len(source_pairs),
        "total_chars": total_chars,
        "thai_chars": thai_chars,
        "thai_share": round(thai_chars / max(total_chars, 1), 4),
        "total_lines": total_lines,
        "total_tables": total_tables,
        "total_rows": total_rows,
        "total_non_empty_cells": total_cells,
        "source_pdf_sha256": pdf_sha,
        "tables_json_sha256": sha256_file(tables_path),
        "source_pairs_sha256": sha256_file(pairs_path),
        "draw_digest": draw_digest,
        "stage_dir": str(args.stage_dir),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
