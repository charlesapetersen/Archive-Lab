#!/usr/bin/env python3
"""Deterministic extractor & stager for N375: Al-Tuhfa al-Maktabiyya (1869 / 1286 AH) Arabic tables.

Source:
  Rifa'a Rafi' al-Tahtawi (1801-1873), *التحفة المكتبية لتقريب اللغة العربية*
  (*Al-Tuhfa al-Maktabiyya li-Taqrib al-Lugha al-'Arabiyya*,
  Cairo/Egypt lithograph edition, 1286 AH / 1869 CE).
  Public Domain scan on Wikimedia Commons:
  `File:التحفة المكتبية.pdf`
  (187 pp., 3,863,325 B,
  SHA-1 d37e57e3fed2b716608347c1f4383e68df611fdd,
  SHA-256 0c3ab79697f174f893ec200eef0dae97f7fee9154cb80ee6200e933c2e126c46).

Ground truth:
  Arabic Wikisource ProofreadPage q=3 (human proofread) structured wikitables
  + surrounding prose.

First Arabic (Arab) historical lithograph tabular cluster for tier4:tables-ledgers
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
        "~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-1-ar-tuhfa"
    )
)
PDF_PATH = CACHE_DIR / "tuhfa_maktabiyya.pdf"
WS_RAW_PATH = CACHE_DIR / "wikitext.json"
STAGE_DIR = CACHE_DIR / "stage_N375"

STRATUM = "N375"
SOURCE_KEY = "ar-tuhfa-1869-tables"
COMMONS_FILE = "التحفة المكتبية.pdf"
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/2/21/"
    "%D8%A7%D9%84%D8%AA%D8%AD%D9%81%D8%A9_%D8%A7%D9%84%D9%85%D9%83%D8%AA%D8%A8%D9%8A%D8%A9.pdf"
)
WORK_URL = "https://ar.wikisource.org/wiki/فهرس:التحفة_المكتبية.pdf"
RENDER_DPI = 200

# All 12 visually inspected, unclipped, q=3 human-proofread Arabic lithograph tabular pages.
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (31, "26", "Full-page table of grammatical inflection markers (rowspan, diagonal labels)"),
    (37, "32", "Prose + table of nominative categories & examples (colspan/rowspan)"),
    (39, "34", "Prose + table of attached & detached nominative pronouns"),
    (44, "39", "Full-page table of detached-pronoun subject/predicate parsing (diagonal column)"),
    (48, "43", "Prose + table of kana and its sisters (diagonal headers & notes)"),
    (49, "44", "Two tables: kada and its sisters + verbs functioning like sara"),
    (54, "49", "Two tables: agreement summary header + real-adjective agreement table"),
    (55, "50", "Prose + table of imperfect-verb-clause adjective examples"),
    (58, "53", "Full-page table of coordinating conjunctions, examples & meanings"),
    (65, "60", "Two tables: apposition (badal) types in nouns and verbs"),
    (67, "62", "Prose + table of types of accusative governors (part 1)"),
    (68, "63", "Table of types of accusative governors (part 2, rows 6-15)"),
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
    """Unwrap Arabic Wikisource formatting templates."""
    text = re.sub(r"\{\{\s*(?:أسفل|nop|rule|gap)\s*\}\}", "", text, flags=re.I)
    # {{أسفل|...}} -> inner text (catchword / bottom line)
    pat = re.compile(r"\{\{\s*(?:أسفل|يمين|وسط|يسار|c|center|larger|smaller)\s*\|\s*([^{}]*?)\s*\}\}", re.I | re.DOTALL)
    for _ in range(6):
        new_text = pat.sub(r"\1", text)
        if new_text == text:
            break
        text = new_text
    return text


def clean_inline(text: str) -> str:
    text = strip_templates(text)
    text = re.sub(r"<nowiki>(.*?)</nowiki>", r"\1", text, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"</?br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"</?(?:center|big|small|b|i|span|div|hr)(?:\s[^>]*)?>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"'''(.*?)'''", r"\1", text, flags=re.DOTALL)
    text = re.sub(r"''(.*?)''", r"\1", text, flags=re.DOTALL)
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
            r"\b(?:colspan|rowspan|style|align|valign|class|width|scope)\s*=",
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
    # Preserve ProofreadPage multi-page table open/close delimiters wrapped in <noinclude>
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
    for bad in ("{{", "}}", "{|", "|}", "<noinclude", "<pagequality", "<br", "<center", "<big", "<nowiki", "</"):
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
        m_q = re.search(r'pagequality level="(\d)"', info["content"])
        qlevel = int(m_q.group(1)) if m_q else 0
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

        truth_text, page_tables = extract_page(info["content"], pdf_page)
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

        ref_url = f"https://ar.wikisource.org/wiki/صفحة:التحفة_المكتبية.pdf/{pdf_page}"

        row = {
            "collection": "Arabic Wikisource / Wikimedia Commons (Public Domain scan)",
            "contamination": "Verified via pinned CHURRO-DS cbeaba69 audit (107 shards / 99,491 records, 2,367 Arabic records, 3,166 script-regex records, fast index, 137.23 MB RSS): 0 metadata hits, 0 text hits, 0/600 passage hits, 0/99,491 exact image SHA-256 hits (incl. source PDF SHA-256), 0/28,080 held-out perceptual matches (0 borderline), 0/66 intradraw matches, 0 manifest duplicates.",
            "commons_file": COMMONS_FILE,
            "convention": (
                "Arabic Wikisource ProofreadPage q=3 (human proofread) prose + "
                "structured wikitable transcriptions (table cells joined with ' | '; "
                "<noinclude> running headers, {{أسفل}}, <big>/<br> unwrapped/stripped; "
                "HTML entities unescaped; NFC-normalized). "
                "Structured cell/span representation saved alongside in tables.json."
            ),
            "data_source": (
                f"Rifa'a Rafi' al-Tahtawi, Al-Tuhfa al-Maktabiyya li-Taqrib al-Lugha al-'Arabiyya "
                f"(Egypt lithograph edition, 1286 AH / 1869 CE; Public Domain via Wikimedia Commons). "
                f"Ground truth extracted deterministically by n375_ar_tuhfa_1869_tables.py "
                f"from Arabic Wikisource ProofreadPage q={qlevel} revision {info['revid']}."
            ),
            "document_date": "1869",
            "document_type": (
                "Lithographed 19th-century Arabic grammatical classification tables (1286 AH / 1869 CE; "
                "hand-ruled tables with rowspan/colspan, multi-table pages, and diagonal rotated notes)"
            ),
            "era": "1869 (1286 AH) Egyptian lithograph edition",
            "era_bucket": "1800_1899",
            "height": height,
            "image_sha256": img_sha,
            "image_url": IMAGE_URL,
            "item_url": WORK_URL,
            "kind": "19th-century lithographed Arabic grammatical classification tables (1869 / 1286 AH)",
            "language": "Arabic",
            "licence": "Public Domain (1869 publication; ar.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "publication_city": "Cairo",
            "publication_country": "Egypt",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Arab",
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
            "ws_user": info.get("user", ""),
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
                "language": "Arabic",
                "script": "Arab",
                "title": f"Al-Tuhfa al-Maktabiyya (1869) p.{pdf_page} ({desc})",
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
