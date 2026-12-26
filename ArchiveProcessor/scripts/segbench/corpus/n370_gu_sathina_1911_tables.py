#!/usr/bin/env python3
"""Deterministic extractor & stager for N370: Sathina Sahityanu Digdarshan (1911) Gujarati tables.

Source:
  Dahyabhai Pitambardas Derasari, *સાઠીના સાહિત્યનું દિગ્દર્શન* /
  *Sathina Sahityanu Digdarshan (Literature of the Sixties)*
  (Ahmedabad: Gujarat Vernacular Society Diamond Jubilee Series No. 1,
  published by Hiralal Tribhovandas Parekh, Samvat 1968 / 1911 CE).
  Public Domain scan on Wikimedia Commons:
  `File:Sathina_Sahityanu_Digdarshan_(Eng._Literature_of_sixties)_by_Dahyabhai_Derasari.pdf`
  (350 pp., ~1083x1443 RGB JPEG @ 200 DPI,
  SHA-1 fc83cc7732b3e84d9185c0c5a136d50afbe133f7,
  SHA-256 cda10c238b72cf6da4b288c5c88705ec5cd4d528f45cc057c13ae08803a02105).

Ground truth:
  Gujarati Wikisource ProofreadPage q=4 (double-human validated) structured wikitables
  + surrounding prose.

First Gujarati (Gujr) historical printed tabular cluster for tier4:tables-ledgers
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
        "~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-gu-1911"
    )
)
PDF_PATH = CACHE_DIR / "sathina_1911.pdf"
WS_RAW_PATH = CACHE_DIR / "ws_pages.json"
STAGE_DIR = CACHE_DIR / "stage_N370"

STRATUM = "N370"
SOURCE_KEY = "gu-sathina-1911-tables"
COMMONS_FILE = (
    "Sathina Sahityanu Digdarshan (Eng. Literature of sixties) by Dahyabhai Derasari.pdf"
)
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/4/4e/"
    "Sathina_Sahityanu_Digdarshan_%28Eng._Literature_of_sixties%29_by_Dahyabhai_Derasari.pdf"
)
WORK_URL = (
    "https://gu.wikisource.org/wiki/"
    "અનુક્રમણિકા:Sathina_Sahityanu_Digdarshan_(Eng._Literature_of_sixties)_by_Dahyabhai_Derasari.pdf"
)
RENDER_DPI = 200
GU_DIGITS = str.maketrans("0123456789", "૦૧૨૩૪૫૬૭૮૯")

# All 13 visually inspected, unclipped, q=4 double-human validated Gujarati tabular pages.
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (237, "217", "Prose + unruled prosodic/metrical classification table (rowspan)"),
    (238, "218", "Unruled multi-level prosodic/metrical classification table (9 rowspans)"),
    (316, "296", "Gujarati printing presses directory to 1867 (p. 1; 90-deg headers, ditto marks)"),
    (317, "297", "Gujarati printing presses directory to 1867 (p. 2; Ahmedabad/Bombay)"),
    (318, "298", "Gujarati printing presses directory to 1867 (p. 3; Bombay)"),
    (319, "299", "Gujarati printing presses directory to 1867 (p. 4; Bombay/Surat)"),
    (320, "300", "Gujarati printing presses directory to 1867 (p. 5; Surat/Bhavnagar/Thana)"),
    (321, "301", "Gujarati newspapers & periodicals directory to 1867 (p. 1; dot leaders)"),
    (322, "302", "Gujarati newspapers & periodicals directory to 1867 (p. 2)"),
    (323, "303", "Gujarati newspapers & periodicals directory to 1867 (p. 3)"),
    (324, "304", "Gujarati newspapers & periodicals directory to 1867 (p. 4; ms red-ink 58)"),
    (325, "305", "Gujarati newspapers & periodicals directory to 1867 (p. 5)"),
    (326, "306", "Gujarati newspapers & periodicals directory to 1867 (p. 6; 20 entries)"),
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
    """Iteratively unwrap Gujarati Wikisource formatting templates."""
    text = re.sub(r"\{\{\s*(?:જગ્યા|gap|Gap|rule|nop)(?:\|[^}]*)?\}\}", " ", text)
    # {{Rotate text|270|...}} -> inner text
    rot_pat = re.compile(r"\{\{\s*Rotate\s+text\s*\|\s*[^|{}]*\|\s*([^{}]*?)\s*\}\}", re.I)
    for _ in range(4):
        new_text = rot_pat.sub(r"\1", text)
        if new_text == text:
            break
        text = new_text
    # {{center|...}} / {{c|...}} / etc.
    pat = re.compile(
        r"\{\{\s*(?:c|center|larger|x-larger|xx-larger|smaller|vertical header|vh)\s*\|\s*([^{}]*?)\s*\}\}",
        re.IGNORECASE | re.DOTALL,
    )
    for _ in range(8):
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
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL)
    # Unwrap Rotate text inside table cells BEFORE splitting on '|'
    rot_pat = re.compile(r"\{\{\s*Rotate\s+text\s*\|\s*[^|{}]*\|\s*([^{}]*?)\s*\}\}", re.I)
    for _ in range(4):
        new_body = rot_pat.sub(r"\1", body)
        if new_body == body:
            break
        body = new_body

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
        assert info["quality"] == 4, f"p.{pdf_page} is q={info['quality']}, expected q=4"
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

        truth_text, page_tables = extract_page(info["wikitext"], pdf_page)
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

        gu_pg = str(pdf_page).translate(GU_DIGITS)
        ref_url = (
            "https://gu.wikisource.org/wiki/"
            f"પૃષ્ઠ:Sathina_Sahityanu_Digdarshan_(Eng._Literature_of_sixties)_by_Dahyabhai_Derasari.pdf/{gu_pg}"
        )

        row = {
            "collection": "Gujarati Wikisource / Wikimedia Commons (Public Domain scan)",
            "contamination": "Verified via pinned CHURRO-DS cbeaba69 audit (107 shards / 99,491 records, 0 Gujarati records, 9 script-regex records, fast index): 0 metadata hits, 0 text hits, 0/194 passage hits, 0/99,491 exact image SHA-256 hits (incl. source PDF SHA-256), 0/30,420 held-out perceptual matches (0 borderline), 0/78 intradraw matches, 0 manifest duplicates.",
            "commons_file": COMMONS_FILE,
            "convention": (
                "Gujarati Wikisource ProofreadPage q=4 (double-human validated) prose + "
                "structured wikitable transcriptions (table cells joined with ' | '; "
                "<noinclude> running headers, {{Rotate text|270|...}}, {{center}}, {{જગ્યા}}, "
                "<center>/<big>/<nowiki> unwrapped/stripped; HTML entities unescaped; NFC-normalized). "
                "Structured cell/span representation saved alongside in tables.json."
            ),
            "data_source": (
                f"Dahyabhai Pitambardas Derasari, Sathina Sahityanu Digdarshan "
                f"(Ahmedabad: Gujarat Vernacular Society, 1911; Public Domain via Wikimedia Commons). "
                f"Ground truth extracted deterministically by n370_gu_sathina_1911_tables.py "
                f"from Gujarati Wikisource ProofreadPage q=4 revision {info['revid']}."
            ),
            "document_date": "1911",
            "document_type": (
                "Printed Gujarati historical directories & prosodic tables (1911; "
                "2 unruled prosodic/metrical tables with rowspan, 5-page directory of "
                "Gujarati printing presses to 1867, 6-page directory of Gujarati newspapers "
                "and periodicals to 1867 with 90-deg rotated headers, ditto marks, dot leaders)"
            ),
            "era": "1911 letterpress edition (Gujarat Vernacular Society, Ahmedabad)",
            "era_bucket": "1900_present",
            "height": height,
            "image_sha256": img_sha,
            "image_url": IMAGE_URL,
            "item_url": WORK_URL,
            "kind": "20th-century printed Gujarati press/periodical directories & prosodic tables (1911)",
            "language": "Gujarati",
            "licence": "Public Domain (1911 publication; gu.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "publication_city": "Ahmedabad",
            "publication_country": "British India (India)",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Gujr",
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
            "ws_qlevel": 4,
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
                "language": "Gujarati",
                "script": "Gujr",
                "title": f"Sathina Sahityanu Digdarshan (1911) p.{pdf_page} ({desc})",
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
