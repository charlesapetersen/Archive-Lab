#!/usr/bin/env python3
"""Deterministic extractor & stager for N381: Malayalam Almanac (1868) tables.

Source:
  Basel Mission (ബാസൽ മിഷൻ), *മലയാള പഞ്ചാംഗം 1868* (*The Malayalam Almanac 1868*),
  published 1868-01-01 (Wikidata Q108219429, Gundert Legacy Project).
  Digitized by Universitätsbibliothek Tübingen
  (http://idb.ub.uni-tuebingen.de/opendigi/CiXIV130_1868).
  Public Domain scan on Wikimedia Commons:
  `File:CiXIV130 1868.pdf`
  (95 pp., 119,898,443 B,
  SHA-1 261642da2a022ba7aff85d6f01fc9312b6f4939a,
  SHA-256 6fa78c2d39fed4f11c9ab1876757858eea7aea8fb463fb9a596eeb56a9491666).

Ground truth:
  Malayalam Wikisource ProofreadPage q=3 (human proofread) structured wikitables
  + surrounding prose.

First Malayalam (Mlym) historical printed tabular cluster for tier4:tables-ledgers
(ArchiveOCR-Index Cat 3).
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from PIL import Image

CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-1-ml-almanac-1868"
    )
)
PDF_PATH = CACHE_DIR / "CiXIV130_1868.pdf"
WS_RAW_PATH = CACHE_DIR / "wikitext.json"
STAGE_DIR = CACHE_DIR / "stage_N381"

STRATUM = "N381"
SOURCE_KEY = "ml-almanac-1868-tables"
COMMONS_FILE = "CiXIV130 1868.pdf"
IMAGE_URL = "https://upload.wikimedia.org/wikipedia/commons/e/e4/CiXIV130_1868.pdf"
WORK_URL = "https://ml.wikisource.org/wiki/സൂചിക:CiXIV130_1868.pdf"
RENDER_DPI = 200

# 12 visually inspected, unclipped, q=3 human-proofread Malayalam 1868 tabular pages
# spanning abbreviations, calendars, astronomical planetary tables, postal tariffs,
# telegraph schedules/rates, official rosters, and steam railway timetables.
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (7, "3", "Abbreviations & symbols legend (weekdays, nakshatras, tithis) + eclipse prose"),
    (9, "5", "January 1868 calendar, sunrise/sunset times & festival table (9 cols, rowspan/colspan)"),
    (11, "7", "February 1868 calendar, sunrise/sunset times & festival table (9 cols, vertical month)"),
    (17, "13", "May 1868 calendar, sunrise/sunset times & festival table (9 cols, rowspan/colspan)"),
    (25, "21", "September 1868 calendar, sunrise/sunset times & festival table (9 cols, rowspan/colspan)"),
    (31, "27", "December 1868 calendar, sunrise/sunset times & festival table (9 cols, rowspan/colspan)"),
    (32, "28", "Landscape 25-column astronomical planetary positions table (ഗ്രഹസ്ഥിതികൾ)"),
    (66, "62", "Postal parcel weight/distance tariff table (vertical header) + regulations prose"),
    (75, "71", "Official salaries roster + telegraph stations & distances from Kozhikode (2 tables)"),
    (76, "72", "Telegraph word-count/distance rate schedule (16 cols, vertical headers) + prose"),
    (86, "82", "Landscape side-by-side steam railway timetables from Beypore (Bangalore & NW lines)"),
    (87, "83", "South-bound steam railway timetable & passenger fares (Tiruchirappalli–Nagapattinam)"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def strip_templates(text: str) -> str:
    """Unwrap Malayalam Wikisource formatting templates."""
    text = re.sub(r"\{\{\s*(?:nop|rule|gap|clear|br|p|dhr|hrule)\s*(?:\|[^}]*)?\}\}", "", text, flags=re.I)
    pat = re.compile(
        r"\{\{\s*(?:c|center|right|left|larger|smaller|sc|smallcaps|x-larger|xx-larger|font size|block center|fine block)\s*\|\s*([^{}]*?)\s*\}\}",
        re.I | re.DOTALL,
    )
    for _ in range(6):
        new_text = pat.sub(r"\1", text)
        if new_text == text:
            break
        text = new_text
    # Fallback: unwrap simple {{name|text}} formatting templates
    simple = re.compile(r"\{\{[a-zA-Z0-9 _-]+?\|([^{}|]+)\}\}")
    for _ in range(4):
        new_text = simple.sub(r"\1", text)
        if new_text == text:
            break
        text = new_text
    return text


def clean_inline(text: str) -> str:
    text = strip_templates(text)
    text = re.sub(r"<nowiki>(.*?)</nowiki>", r"\1", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<ref[^>]*>.*?</ref>", "", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"</?br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"</?(?:center|big|small|b|i|u|span|div|hr|poem|p|font|sup|sub|blockquote)(?:\s[^>]*)?>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"'''(.*?)'''", r"\1", text, flags=re.DOTALL)
    text = re.sub(r"''(.*?)''", r"\1", text, flags=re.DOTALL)
    # Remove any bare MediaWiki [[File:...]] markers (e.g. woodcut illustration on p.87)
    text = re.sub(r"\[\[(?:File|Image|പ്രമാണം):[^\]]*\]\]", "", text, flags=re.IGNORECASE)
    text = html.unescape(text)
    text = text.replace("\ufeff", "")
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    return text.strip()


def parse_cell_attrs_and_text(raw_cell: str) -> tuple[int, int, str]:
    """Split optional MediaWiki cell attributes (rowspan/colspan/style) from text."""
    colspan = 1
    rowspan = 1
    content = raw_cell
    if "|" in raw_cell:
        left, right = raw_cell.split("|", 1)
        if re.search(
            r"\b(?:colspan|rowspan|style|align|valign|class|width|scope|border)\s*=",
            left,
            re.I,
        ):
            m_cs = re.search(r'colspan\s*=\s*"?(\d+)"?', left, re.I)
            m_rs = re.search(r'rowspan\s*=\s*"?(\d+)"?', left, re.I)
            if m_cs:
                colspan = int(m_cs.group(1))
            if m_rs:
                rowspan = int(m_rs.group(1))
            content = right
    return rowspan, colspan, clean_inline(content)


def parse_wikitable(block: str) -> dict:
    """Parse a MediaWiki {| ... |} block into a structured dict."""
    lines = block.splitlines()
    caption = None
    rows: list[list[dict]] = []
    cur_row: list[dict] = []

    def flush_row() -> None:
        nonlocal cur_row
        if cur_row:
            rows.append(cur_row)
            cur_row = []

    for line in lines[1:]:
        s = line.strip()
        if s.startswith("|}"):
            flush_row()
            break
        if s.startswith("|-"):
            flush_row()
            continue
        if s.startswith("|+"):
            cap = clean_inline(s[2:])
            if cap:
                caption = cap
            continue
        if s.startswith("!") or s.startswith("|"):
            is_header = s.startswith("!")
            sep = "!!" if is_header else "||"
            body = s[1:]
            if is_header and "||" in body:
                parts = re.split(r"!!|\|\|", body)
            else:
                parts = body.split(sep)
            for part in parts:
                rs, cs, txt = parse_cell_attrs_and_text(part)
                cur_row.append(
                    {
                        "text": txt,
                        "is_header": is_header,
                        "rowspan": rs,
                        "colspan": cs,
                    }
                )
        elif cur_row and s:
            prev = cur_row[-1]["text"]
            add = clean_inline(s)
            if add:
                cur_row[-1]["text"] = f"{prev} {add}".strip()

    flush_row()
    return {"caption": caption, "rows": rows}


def extract_page(wikitext: str, pdf_page: int) -> tuple[str, list[dict]]:
    """Return (plain_reference_text, structured_tables) for a ProofreadPage page."""
    body = re.sub(
        r"<noinclude>(\s*(?:\{\|[^<]*|\|\})\s*)</noinclude>",
        r"\1",
        wikitext,
        flags=re.DOTALL,
    )
    body = re.sub(r"<noinclude>.*?</noinclude>", "", body, flags=re.DOTALL)
    tables: list[dict] = []
    out_lines: list[str] = []

    pos = 0
    while pos < len(body):
        start = body.find("{|", pos)
        if start == -1:
            prose = strip_templates(body[pos:])
            for ln in prose.splitlines():
                cl = clean_inline(ln)
                if cl:
                    out_lines.append(cl)
            break
        if start > pos:
            prose = strip_templates(body[pos:start])
            for ln in prose.splitlines():
                cl = clean_inline(ln)
                if cl:
                    out_lines.append(cl)
        end = body.find("|}", start + 2)
        if end == -1:
            raise AssertionError(f"Unclosed wikitable on p.{pdf_page}")
        block = body[start : end + 2]
        tbl = parse_wikitable(block)
        tables.append(tbl)
        if tbl["caption"]:
            out_lines.append(tbl["caption"])
        for row in tbl["rows"]:
            joined = " | ".join(c["text"] for c in row)
            joined = re.sub(r"[ \t]+", " ", joined).strip()
            if joined and joined != "|":
                out_lines.append(joined)
        pos = end + 2

    text = unicodedata.normalize("NFC", "\n".join(out_lines).strip())
    for bad in ("{{", "}}", "{|", "|}", "<noinclude", "<pagequality", "<br", "<center", "<big", "<nowiki", "</", "[[File:", "[[Image:"):
        if bad in text:
            raise AssertionError(f"Leaked markup {bad!r} on p.{pdf_page}: {text!r}")
    return text, tables


def main() -> int:
    if not PDF_PATH.exists():
        print(f"Missing PDF: {PDF_PATH}", file=sys.stderr)
        return 1
    if not WS_RAW_PATH.exists():
        print(f"Missing WS JSON: {WS_RAW_PATH}", file=sys.stderr)
        return 1

    pdf_sha256 = sha256_file(PDF_PATH)
    script_sha256 = sha256_file(Path(__file__).resolve())
    ws_data = json.loads(WS_RAW_PATH.read_text(encoding="utf-8"))

    pages_dir = STAGE_DIR / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    for old in pages_dir.iterdir():
        if old.is_file():
            old.unlink()

    tables_sidecar: dict[str, list[dict]] = {}
    manifest_rows: list[dict] = []
    source_pairs: list[dict] = []
    digest_items: list[tuple[str, str, str]] = []

    total_tables = 0
    total_rows = 0
    total_chars = 0
    total_lines = 0

    for pdf_page, printed_page, desc in SELECTED_PAGES:
        info = ws_data[str(pdf_page)]
        wt = info["wikitext"]
        m_q = re.search(r'pagequality level="(\d)"(?:\s+user="([^"]*)")?', wt)
        qlevel = int(m_q.group(1)) if m_q else 0
        ws_user = m_q.group(2) if (m_q and m_q.group(2)) else ""
        assert qlevel >= 3, f"p.{pdf_page} is q={qlevel}, expected >=3"
        page_id = f"{STRATUM}-p{pdf_page:03d}"

        png_prefix = pages_dir / page_id
        png_path = pages_dir / f"{page_id}.png"
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-r",
                str(RENDER_DPI),
                "-f",
                str(pdf_page),
                "-l",
                str(pdf_page),
                "-singlefile",
                str(PDF_PATH),
                str(png_prefix),
            ],
            check=True,
        )
        with Image.open(png_path) as im:
            width, height = im.size

        truth_text, page_tables = extract_page(wt, pdf_page)
        assert page_tables, f"No tables extracted on p.{pdf_page}"
        txt_path = pages_dir / f"{page_id}.txt"
        txt_bytes = truth_text.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        n_tables = len(page_tables)
        n_rows = sum(len(t["rows"]) for t in page_tables)
        n_chars = len(truth_text)
        n_lines = len(truth_text.splitlines())
        total_tables += n_tables
        total_rows += n_rows
        total_chars += n_chars
        total_lines += n_lines

        img_sha = sha256_file(png_path)
        txt_sha = sha256_bytes(txt_bytes)
        tables_sidecar[page_id] = page_tables
        digest_items.append((page_id, img_sha, txt_sha))

        ref_url = f"https://ml.wikisource.org/wiki/താൾ:CiXIV130_1868.pdf/{pdf_page}"

        row = {
            "collection": "Malayalam Wikisource / Wikimedia Commons (UB Tübingen Public Domain scan)",
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit (107 shards / 99,491 records, "
                "48 Malayalam records, 49 script-regex records, fast index, 69.48 MB peak RSS): "
                "0 CiXIV130_1868 hits (11 metadata hits are 10 pages of CiXIV130_1874 in train-00098 "
                "+ 1 German dta/nn_almanach10_1493), 0/340 passage hits, 0/99,491 exact image "
                "SHA-256 hits (incl. source PDF SHA-256), 0/28,080 held-out perceptual matches "
                "(1 unrelated borderline dhash=6/108 on landscape N381-p032), 0/66 intradraw matches "
                "(1 expected calendar borderline), 0 manifest duplicates."
            ),
            "commons_file": COMMONS_FILE,
            "convention": (
                "Malayalam Wikisource ProofreadPage q=3 (human proofread, Gundert Legacy Project) "
                "prose + structured wikitable transcriptions (table cells joined with ' | '; "
                "<noinclude> running headers and formatting templates unwrapped/stripped; "
                "HTML entities unescaped; NFC-normalized). "
                "Structured cell/span representation saved alongside in tables.json."
            ),
            "data_source": (
                f"Basel Mission, The Malayalam Almanac 1868 (മലയാള പഞ്ചാംഗം 1868; UB Tübingen "
                f"CiXIV130_1868, Wikidata Q108219429, Public Domain via Wikimedia Commons). "
                f"Ground truth extracted deterministically by n381_ml_almanac_1868_tables.py "
                f"from Malayalam Wikisource ProofreadPage q={qlevel} revision {info['revid']}."
            ),
            "document_date": "1868",
            "document_type": (
                "Printed 19th-century Malayalam almanac tables (1868; calendars with vertical headers, "
                "25-column astronomical planetary positions, postal/telegraph tariffs, official rosters, "
                "and steam railway timetables with rowspan/colspan and Malayalam numerals)"
            ),
            "era": "1868 Basel Mission Press edition",
            "era_bucket": "1800_1899",
            "height": height,
            "image_sha256": img_sha,
            "image_url": IMAGE_URL,
            "item_url": WORK_URL,
            "kind": "19th-century printed Malayalam almanac, tariff & railway tables (1868)",
            "language": "Malayalam",
            "licence": "Public Domain (PD-India, 1868 publication; ml.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "publication_city": "Mangalore",
            "publication_country": "India",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Mlym",
            "source": SOURCE_KEY,
            "source_filename": f"File:{COMMONS_FILE}#page={pdf_page}",
            "source_pdf_sha256": pdf_sha256,
            "stratum": STRATUM,
            "table_count": n_tables,
            "table_rows_total": n_rows,
            "track": "tables-ledgers",
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "truth_sha256": txt_sha,
            "width": width,
            "work_url": WORK_URL,
            "ws_qlevel": qlevel,
            "ws_revid": info["revid"],
            "ws_user": ws_user,
        }
        manifest_rows.append(row)
        source_pairs.append(
            {
                "page_id": page_id,
                "stratum": STRATUM,
                "source": SOURCE_KEY,
                "image": f"pages/{page_id}.png",
                "truth": f"pages/{page_id}.txt",
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "language": "Malayalam",
                "script": "Mlym",
                "title": f"Malayalam Almanac (1868) p.{pdf_page} ({desc})",
                "reference_url": ref_url,
                "image_url": IMAGE_URL,
            }
        )

    tables_path = STAGE_DIR / "tables.json"
    tables_bytes = json.dumps(tables_sidecar, ensure_ascii=False, indent=2).encode("utf-8")
    tables_path.write_bytes(tables_bytes)
    tables_sha256 = sha256_bytes(tables_bytes)

    (STAGE_DIR / "source-pairs.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n",
        encoding="utf-8",
    )
    (STAGE_DIR / "manifest_rows.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in manifest_rows) + "\n",
        encoding="utf-8",
    )

    digest_payload = "\n".join(f"{p}:{i}:{t}" for p, i, t in sorted(digest_items)).encode("utf-8")
    draw_sha256 = sha256_bytes(digest_payload)

    summary = {
        "stratum": STRATUM,
        "source": SOURCE_KEY,
        "pages": len(SELECTED_PAGES),
        "tables": total_tables,
        "rows": total_rows,
        "chars": total_chars,
        "lines": total_lines,
        "draw_sha256": draw_sha256,
        "tables_sha256": tables_sha256,
        "script_sha256": script_sha256,
        "source_pdf_sha256": pdf_sha256,
    }
    (STAGE_DIR / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
