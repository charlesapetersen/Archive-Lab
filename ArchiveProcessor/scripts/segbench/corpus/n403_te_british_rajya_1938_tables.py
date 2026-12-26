#!/usr/bin/env python3
"""Deterministic extractor & stager for N403: British Rajyatantrayugamu (1938) Telugu tables.

Source:
  Digavalli Venkata Sivarao (దిగవల్లి వేంకటశివరావు),
  *భారతదేశమున బ్రిటిష్ రాజ్యతంత్రయుగము అను బ్రిటిష్ ఇండియా చరిత్ర*
  (*British Rajyatantrayugamu anu British India Charitra* —
  History of British India 1600–1937), published 1938-09-28.
  Public Domain (PD-India) scan on Wikimedia Commons:
  `File:బ్రిటిష్ రాజ్యతంత్రయుగము అను బ్రిటిష్ ఇండియా చరిత్ర దిగవల్లి వేంకటశివరావు.pdf`
  (812 pp., 383,188,868 B, SHA-1 1c3789e471c6f0be4a8f39604528f2d6a31e472f).
  Per-page 1280x2095 JPEG renders fetched directly via Wikimedia Commons
  `imageinfo` thumbnail API (`page<N>-1280px`).

Ground truth:
  Telugu Wikisource ProofreadPage q=4 (validated — double-proofread by
  independent human contributors) structured financial, economic, demographic,
  and civil-service salary register wikitables.

First Telugu (Telu) historical printed tabular cluster for
tier4:tables-ledgers (ArchiveOCR-Index Cat 3).
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import unicodedata
from pathlib import Path

from PIL import Image

CACHE_DIR = Path(
    os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/w52-te-british-rajya-1938")
)
WS_DIR = CACHE_DIR / "wikisource"
RENDERS_DIR = CACHE_DIR / "renders_hires"
STAGE_DIR = CACHE_DIR / "stage_N403"

STRATUM = "N403"
SOURCE_KEY = "te-british-rajya-1938-tables"
COMMONS_FILE = (
    "బ్రిటిష్ రాజ్యతంత్రయుగము అను బ్రిటిష్ ఇండియా చరిత్ర "
    "దిగవల్లి వేంకటశివరావు.pdf"
)
SOURCE_PDF_SHA1 = "1c3789e471c6f0be4a8f39604528f2d6a31e472f"
SOURCE_PDF_BYTES = 383188868
WORK_URL = (
    "https://te.wikisource.org/wiki/"
    "సూచిక:బ్రిటిష్_రాజ్యతంత్రయుగము_అను_బ్రిటిష్_ఇండియా_చరిత్ర_"
    "దిగవల్లి_వేంకటశివరావు.pdf"
)
COMMONS_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:బ్రిటిష్_రాజ్యతంత్రయుగము_అను_బ్రిటిష్_ఇండియా_చరిత్ర_"
    "దిగవల్లి_వేంకటశివరావు.pdf"
)

# 12 visually inspected, unclipped, crisp 1280x2095, q=4 (validated /
# double-proofread on te.wikisource.org) Telugu 1938 financial, economic,
# demographic, and civil-service salary register table pages.
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (574, "84", "Economic drain & remittances breakdown (2 tables, 303.90 crore Rs total)"),
    (575, "85", "Per-capita annual income estimates 1870–1931 (Naoroji, Curzon, Digby, Visvesvaraya)"),
    (577, "87", "International income comparison 1900–1924 & per-capita tax burden 1871–1933 (2 tables)"),
    (633, "143", "Provincial ministers' expenditure 1921–1930 & primary education outlay 1897–1927 (2 tables)"),
    (635, "145", "Education/medical outlay growth 1922–1929 & agricultural vs industrial income (2 tables)"),
    (639, "149", "European vs Indian senior civil-service counts, 1929 & 1933 (2 tables)"),
    (751, "261", "United Kingdom revenue, population & cabinet salaries comparison (Rs-Annas-Pies + fractions)"),
    (773, "283", "Madras Presidency civil-service salary register nos. 13–26"),
    (774, "284", "Madras Presidency civil-service salary register nos. 27–41"),
    (775, "285", "Madras Presidency civil-service salary register nos. 41(a)–60"),
    (777, "287", "Madras Presidency civil-service salary register nos. 77–96"),
    (778, "288", "Madras Presidency civil-service salary register nos. 97–109"),
]

FORBIDDEN_TOKENS = ("<", ">", "{{", "}}", "{|", "|}", "'''", "''", "[[", "]]")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_inline(text: str, refs: list[str] | None = None) -> str:
    # Extract <ref>...</ref> footnotes if collector provided
    def _ref_sub(m: re.Match[str]) -> str:
        if refs is not None:
            fn = clean_inline(m.group(1), refs=None)
            if fn:
                refs.append(fn)
        return ""

    text = re.sub(r"<ref[^>]*>(.*?)</ref>", _ref_sub, text, flags=re.S | re.I)
    text = re.sub(r"<ref[^/]*/>", "", text, flags=re.I)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"</?p[^>]*>", " ", text, flags=re.I)
    text = re.sub(r"<[^>]+>", "", text)
    # Handle {{p|fs125|ac}} style prefix templates FIRST before generic unwrap
    text = re.sub(r"\{\{p\|[^}|]+(?:\|[^}|]+)*\}\}", "", text)
    # Strip ProofreadPage/Telugu Wikisource formatting templates while keeping text
    for _ in range(4):
        text = re.sub(r"\{\{(?:c|center|smaller|larger|sc|b|i)\|([^{}]*)\}\}", r"\1", text)
    text = re.sub(r"\{\{[^{}]*\}\}", "", text)
    text = re.sub(r"'''?", "", text)
    text = html.unescape(text)
    text = text.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
    text = re.sub(r"[ \t\r\n]+", " ", text).strip()
    return unicodedata.normalize("NFC", text)


def parse_wikitable(block: str, refs: list[str]) -> list[list[str]]:
    inner = block[2:-2]  # strip {| and |}
    raw_rows = re.split(r"(?m)^\|-[^\n]*$", inner)
    rows: list[list[str]] = []
    for raw_row in raw_rows:
        raw_row = raw_row.strip()
        if not raw_row:
            continue
        # Skip table attributes/captions lines before first cell
        lines = [ln for ln in raw_row.splitlines() if ln.strip()]
        cell_lines = [ln for ln in lines if ln.lstrip().startswith(("|", "!"))]
        if not cell_lines:
            continue
        # Combine multi-line cells cleanly
        row_cells: list[str] = []
        for ln in cell_lines:
            s = ln.lstrip()
            if s.startswith("|-") or s.startswith("|+"):
                continue
            sep = "!!" if s.startswith("!") else "||"
            body = s[1:].strip()
            parts = body.split(sep)
            for part in parts:
                # Drop leading cell attribute prefix like `style="..." | val`
                if "|" in part and not re.search(r"[\u0C00-\u0C7F]", part.split("|", 1)[0]):
                    part = part.split("|", 1)[1]
                row_cells.append(clean_inline(part, refs=refs))
        if not row_cells:
            continue
        # Drop completely empty placeholder rows (e.g. `!  !!  !!`)
        if all(c == "" for c in row_cells):
            continue
        rows.append(row_cells)
    return rows


def extract_page(wikitext: str) -> tuple[str, list[dict], list[str]]:
    refs: list[str] = []
    # Strip <noinclude>...</noinclude> headers/footers and <includeonly> wrappers
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S | re.I)
    body = re.sub(r"</?includeonly>", "", body, flags=re.I)

    out_lines: list[str] = []
    tables: list[dict] = []

    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", body, flags=re.S):
        pre = body[pos : m.start()]
        for para in re.split(r"\n\s*\n", pre):
            txt = clean_inline(para, refs=refs)
            if txt:
                out_lines.append(txt)
        rows = parse_wikitable(m.group(0), refs=refs)
        if rows:
            tables.append({"table_index": len(tables) + 1, "rows": rows})
            for row in rows:
                out_lines.append(" | ".join(c for c in row))
        pos = m.end()

    post = body[pos:]
    for para in re.split(r"\n\s*\n", post):
        txt = clean_inline(para, refs=refs)
        if txt:
            out_lines.append(txt)

    # Append collected footnotes cleanly at bottom (matching printed page)
    for fn in refs:
        out_lines.append(fn)

    full_text = unicodedata.normalize("NFC", "\n".join(out_lines) + "\n")
    for tok in FORBIDDEN_TOKENS:
        if tok in full_text:
            raise AssertionError(f"Leaked markup token {tok!r} in text: {full_text[:300]}")
    return full_text, tables, refs


def main() -> None:
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)

    tables_sidecar: dict[str, list[dict]] = {}
    page_records: list[dict] = []
    total_tables = 0
    total_rows = 0
    total_cells = 0
    total_chars = 0
    total_lines = 0

    for pdf_page, printed_page, desc in SELECTED_PAGES:
        ws_path = WS_DIR / f"page_{pdf_page}.json"
        img_src = RENDERS_DIR / f"page_{pdf_page}.jpg"
        assert ws_path.exists(), f"Missing cached wikitext: {ws_path}"
        assert img_src.exists(), f"Missing hi-res render: {img_src}"

        ws = json.loads(ws_path.read_text(encoding="utf-8"))
        wikitext = ws["wikitext"]
        qmatch = re.search(r'level="(\d)"', wikitext)
        qlevel = int(qmatch.group(1)) if qmatch else 0
        assert qlevel == 4, f"Expected q=4 on p.{pdf_page}, got {qlevel}"

        text, tables, _refs = extract_page(wikitext)
        assert len(tables) >= 1, f"No tables extracted on p.{pdf_page}"

        page_id = f"{STRATUM}-p{pdf_page:03d}"
        img_dst = STAGE_DIR / f"{page_id}.jpg"
        txt_dst = STAGE_DIR / f"{page_id}.txt"

        shutil.copy2(img_src, img_dst)
        txt_dst.write_text(text, encoding="utf-8")

        with Image.open(img_dst) as im:
            width, height = im.size

        img_sha = sha256_file(img_dst)
        txt_bytes = text.encode("utf-8")
        txt_sha = sha256_bytes(txt_bytes)

        t_count = len(tables)
        r_count = sum(len(t["rows"]) for t in tables)
        c_count = sum(len(r) for t in tables for r in t["rows"])
        n_lines = len(text.splitlines())
        n_chars = len(text.rstrip("\n"))

        tables_sidecar[page_id] = tables
        total_tables += t_count
        total_rows += r_count
        total_cells += c_count
        total_chars += n_chars
        total_lines += n_lines

        ref_url = (
            "https://te.wikisource.org/wiki/"
            + ws["title"].replace(" ", "_")
        )
        page_records.append(
            {
                "page_id": page_id,
                "pdf_page": pdf_page,
                "printed_page": printed_page,
                "description": desc,
                "width": width,
                "height": height,
                "image_file": img_dst.name,
                "image_sha256": img_sha,
                "truth_file": txt_dst.name,
                "truth_sha256": txt_sha,
                "truth_chars": n_chars,
                "truth_lines": n_lines,
                "table_count": t_count,
                "table_rows_total": r_count,
                "table_cells_total": c_count,
                "ws_qlevel": qlevel,
                "ws_revid": ws["revid"],
                "ws_user": ws["user"],
                "reference_url": ref_url,
            }
        )
        print(
            f"{page_id} (printed {printed_page:>3}): {width}x{height} "
            f"tbl={t_count} rows={r_count:2d} cells={c_count:3d} "
            f"chars={n_chars:4d} lines={n_lines:2d} rev={ws['revid']}"
        )

    tables_json_path = STAGE_DIR / "tables.json"
    tables_json_bytes = (
        json.dumps(tables_sidecar, ensure_ascii=False, indent=2) + "\n"
    ).encode("utf-8")
    tables_json_path.write_bytes(tables_json_bytes)
    tables_json_sha = sha256_bytes(tables_json_bytes)

    summary = {
        "stratum": STRATUM,
        "source": SOURCE_KEY,
        "pages": len(page_records),
        "tables": total_tables,
        "rows": total_rows,
        "cells": total_cells,
        "chars": total_chars,
        "lines": total_lines,
        "tables_json_sha256": tables_json_sha,
        "records": page_records,
    }
    (CACHE_DIR / "stage_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"\nSTAGED {STRATUM}: {len(page_records)} pages, {total_tables} tables, "
        f"{total_rows} rows, {total_cells} cells, {total_chars} chars, "
        f"{total_lines} lines, tables.json sha256={tables_json_sha}"
    )


if __name__ == "__main__":
    main()
