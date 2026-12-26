#!/usr/bin/env python3
"""Deterministic extractor & stager for N414: Skokos' Almanac (1888) Greek tables.

Source:
  Konstantinos F. Skokos (Κωνσταντίνος Φ. Σκόκος, 1854–1929),
  *Εθνικόν Ημερολόγιον* / *Ημερολόγιον Σκόκου*, Year Γ' (1888), Athens.
  Public Domain individual page scans on Wikimedia Commons:
  `File:Ημερολόγιο Σκόκου 1888 - 0XX.jpg` (12 crisp ~1200x1850 px scans).

Ground truth:
  Greek Wikisource (`el.wikisource.org`) ProofreadPage proofread/validated
  transcriptions (q=4 on pp. 21, 23, 24; q=3 on pp. 7, 8, 9, 10, 11, 12, 15,
  18, 22), preserving polytonic Greek Unicode (NFC) and exact printed typos
  (`{{sic|printed|intended}}` expands to the printed value).

First Greek (Grek) historical printed tabular cluster for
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
    os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/w52-el-skokos-1888-tables")
)
WS_DIR = CACHE_DIR / "wikisource"
IMG_DIR = CACHE_DIR / "images"
STAGE_DIR = CACHE_DIR / "stage_N414"

STRATUM = "N414"
SOURCE_KEY = "el-skokos-1888-tables"
WORK_URL = "https://el.wikisource.org/wiki/%CE%97%CE%BC%CE%B5%CF%81%CE%BF%CE%BB%CF%8C%CE%B3%CE%B9%CE%BF_%CE%A3%CE%BA%CF%8C%CE%BA%CE%BF%CF%85_1888"

# 12 visually inspected, unclipped 1888 Athens polytonic Greek tabular pages:
# 3 q=4 validated astronomical/holiday tables + 1 q=3 17-column solar ephemeris
# + 8 q=3 dual-calendar (New/Old Style) monthly register tables.
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (7, "7", "January dual-calendar register (N./P. dates, weekday, feast entries)"),
    (8, "8", "February dual-calendar register (leap year 1888, 29 days)"),
    (9, "9", "March dual-calendar register (N./P. dates, weekday, feast entries)"),
    (10, "10", "April dual-calendar register (N./P. dates, Pascha week entries)"),
    (11, "11", "May dual-calendar register (N./P. dates, weekday, feast entries)"),
    (12, "12", "June dual-calendar register (N./P. dates, weekday, feast entries)"),
    (15, "15", "September dual-calendar register (N./P. dates, weekday, feast entries)"),
    (18, "18", "December dual-calendar register (N./P. dates, weekday, feast entries)"),
    (21, "21", "Paschalion, world-cities meridian time-difference table, and 1888 eclipses (q=4)"),
    (22, "22", "Iliodromion solar ephemeris matrix (17 columns, rotated header, 36 rows)"),
    (23, "23", "Selinodromion 1888 lunar phases dual-column table (q=4)"),
    (24, "24", "Eortologion royal holidays and seasons start-times tables (q=4)"),
]

NOISE_TEMPLATES = {
    "ts",
    "0",
    "rule",
    "vgap",
    "brace2",
    "SimpleLeader block/s",
    "SimpleLeader block/e",
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def expand_templates(s: str) -> str:
    """Iteratively expand innermost {{...}} wikitext templates."""
    for _ in range(12):
        new_s = []
        i = 0
        changed = False
        while i < len(s):
            if s.startswith("{{", i):
                # Find matching }} with no nested {{ inside
                j = s.find("}}", i + 2)
                inner_open = s.find("{{", i + 2)
                if j != -1 and (inner_open == -1 or j < inner_open):
                    body = s[i + 2 : j]
                    parts = body.split("|")
                    name = parts[0].strip()
                    if name in NOISE_TEMPLATES:
                        rep = ""
                    elif name == "SimpleLeader":
                        # {{SimpleLeader|label|value}}
                        label = parts[1].strip() if len(parts) > 1 else ""
                        val = parts[2].strip() if len(parts) > 2 else ""
                        rep = f"{label} {val}".strip()
                    elif name == "sic":
                        # Keep printed text (first argument)
                        rep = parts[1].strip() if len(parts) > 1 else ""
                    else:
                        # Formatting wrappers: c, larger, x-larger, xx-larger,
                        # xxx-larger, fine, smaller, κσγ, etc.
                        rep = parts[1] if len(parts) > 1 else ""
                    new_s.append(rep)
                    i = j + 2
                    changed = True
                    continue
            new_s.append(s[i])
            i += 1
        s = "".join(new_s)
        if not changed:
            break
    return s


def clean_inline(s: str) -> str:
    s = html.unescape(s)
    # Remove HTML comments, <noinclude>, <section>
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<section\b[^>]*/>", "", s, flags=re.I)
    # Unwrap <span>, <sup>, <sub>
    s = re.sub(r"</?(?:span|sup|sub|small|big|center|div|p|br)\b[^>]*>", " ", s, flags=re.I)
    s = expand_templates(s)
    # Strip wiki links [[target|label]] -> label
    s = re.sub(r"\[\[([^|\]]*\|)?([^\]]+)\]\]", r"\2", s)
    # Strip bold/italic markers
    s = s.replace("'''", "").replace("''", "")
    # Remove stray {{ts|...}} or trailing braces
    s = re.sub(r"\s+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


def parse_cell_token(raw: str) -> str:
    """Split a wikitable cell's attributes (before single |) from its content."""
    # Remove leading {{ts|...}} attributes before matching attribute pipe
    tmp = re.sub(r"^\s*(?:\{\{ts\|[^{}]*\}\}\s*)+", "", raw)
    # Handle HTML table attributes (rowspan/colspan/style/align/class) before |
    m = re.match(
        r"""^\s*(?:(?:rowspan|colspan|style|align|valign|class|width)\s*=\s*(?:"[^"]*"|'[^']*'|[^\s|]+)\s*)+\|\s*(.*)$""",
        tmp,
        flags=re.S | re.I,
    )
    if m:
        content = m.group(1)
    elif tmp.lstrip().startswith("|"):
        # {{ts|...}}|content form with no HTML attributes
        content = tmp.lstrip()[1:]
    else:
        content = tmp
    return clean_inline(content)


def parse_wikitable(block: str) -> dict:
    """Parse one {| ... |} block into {'rows': [[cell, ...], ...]}."""
    lines = block.splitlines()
    # Drop opening {| and closing |}
    if lines and lines[0].lstrip().startswith("{|"):
        lines = lines[1:]
    if lines and lines[-1].strip().startswith("|}"):
        lines = lines[:-1]

    rows: list[list[str]] = []
    cur_row: list[str] = []

    def flush_row():
        nonlocal cur_row
        if cur_row and any(c for c in cur_row):
            rows.append(cur_row)
        cur_row = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("|-"):
            flush_row()
            continue
        if stripped.startswith("|+"):
            # Caption
            cap = clean_inline(stripped[2:])
            if cap:
                rows.append([cap])
            continue
        if stripped.startswith("|}"):
            flush_row()
            break
        if stripped.startswith("|") or stripped.startswith("!"):
            prefix = stripped[0]
            body = stripped[1:]
            sep = "||" if prefix == "|" else "!!"
            # Split inline cells, avoiding pipes inside {{...}}
            parts: list[str] = []
            buf: list[str] = []
            depth = 0
            i = 0
            while i < len(body):
                if body.startswith("{{", i):
                    depth += 1
                    buf.append("{{")
                    i += 2
                elif body.startswith("}}", i) and depth > 0:
                    depth -= 1
                    buf.append("}}")
                    i += 2
                elif depth == 0 and body.startswith(sep, i):
                    parts.append("".join(buf))
                    buf = []
                    i += len(sep)
                else:
                    buf.append(body[i])
                    i += 1
            parts.append("".join(buf))
            for part in parts:
                cur_row.append(parse_cell_token(part))
        else:
            # Continuation line of previous cell
            val = clean_inline(stripped)
            if val:
                if cur_row:
                    cur_row[-1] = (cur_row[-1] + " " + val).strip()
                else:
                    cur_row.append(val)

    flush_row()
    return {"rows": rows}


def extract_page(wikitext: str) -> tuple[str, list[dict], int, str]:
    """Return (plain_text, tables_list, qlevel, ws_user)."""
    qm = re.search(r'<pagequality\s+level="(\d)"\s+user="([^"]*)"', wikitext)
    qlevel = int(qm.group(1)) if qm else 0
    ws_user = qm.group(2) if qm else ""

    # Strip <noinclude>...</noinclude> headers/footers
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S | re.I)
    body = re.sub(r"<section\b[^>]*/>", "", body, flags=re.I)

    out_lines: list[str] = []
    tables: list[dict] = []

    # Walk wikitext separating {| ... |} blocks from surrounding prose/headings
    pos = 0
    while pos < len(body):
        start = body.find("{|", pos)
        if start == -1:
            tail = body[pos:]
            _append_prose(out_lines, tail)
            break
        _append_prose(out_lines, body[pos:start])
        # Find matching |} at start of a line (avoid matching |}} in templates!)
        m_end = re.search(r"^\s*\|\}", body[start + 2 :], flags=re.M)
        if m_end is None:
            end = len(body) - 2
        else:
            end = start + 2 + m_end.end() - 2
        block = body[start : end + 2]
        tbl = parse_wikitable(block)
        if tbl["rows"]:
            tables.append(tbl)
            for row in tbl["rows"]:
                line = " | ".join(c for c in row if c)
                if line:
                    out_lines.append(line)
        pos = end + 2

    text = "\n".join(out_lines).strip() + "\n"
    text = unicodedata.normalize("NFC", text)
    return text, tables, qlevel, ws_user


def _append_prose(out_lines: list[str], chunk: str) -> None:
    for line in chunk.splitlines():
        s = clean_inline(line)
        if s:
            out_lines.append(s)


def main() -> None:
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    STAGE_DIR.mkdir(parents=True, exist_ok=True)

    meta = json.loads((CACHE_DIR / "source_meta.json").read_text(encoding="utf-8"))

    tables_sidecar: dict[str, list[dict]] = {}
    page_records: list[dict] = []
    total_tables = 0
    total_rows = 0
    total_cells = 0
    total_chars = 0
    total_lines = 0

    for page_num, printed_page, desc in SELECTED_PAGES:
        ws_path = WS_DIR / f"p{page_num:03d}.wiki"
        img_src = IMG_DIR / f"p{page_num:03d}.jpg"
        assert ws_path.exists(), f"Missing cached wikitext: {ws_path}"
        assert img_src.exists(), f"Missing image: {img_src}"

        wikitext = ws_path.read_text(encoding="utf-8")
        text, tables, qlevel, ws_user = extract_page(wikitext)
        assert qlevel in (3, 4), f"Expected q=3 or q=4 on p.{page_num}, got {qlevel}"
        assert len(tables) >= 1, f"No tables extracted on p.{page_num}"

        page_id = f"{STRATUM}-p{page_num:03d}"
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

        pm = meta["pages"][str(page_num)]
        ref_url = (
            "https://el.wikisource.org/wiki/"
            + pm["title"].replace(" ", "_")
        )
        page_records.append(
            {
                "page_id": page_id,
                "page_num": page_num,
                "printed_page": printed_page,
                "description": desc,
                "commons_title": pm["commons_title"],
                "source_image_sha1": pm["sha1"],
                "source_image_bytes": pm["bytes"],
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
                "ws_revid": pm["revid"],
                "ws_user": ws_user,
                "reference_url": ref_url,
            }
        )
        print(
            f"{page_id} (q={qlevel}): {width}x{height} "
            f"tbl={t_count} rows={r_count:2d} cells={c_count:3d} "
            f"chars={n_chars:4d} lines={n_lines:2d} rev={pm['revid']}"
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
