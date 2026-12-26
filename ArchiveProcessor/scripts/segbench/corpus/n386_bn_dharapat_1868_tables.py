#!/usr/bin/env python3
"""Deterministic extractor & stager for N386: Dharapat (1868) Bengali arithmetic & ledger tables.

Source:
  Nilmani Mukhopadhyay (শ্রীনিলমণি মুখোপাধ্যায়), *ধারাপাত। বালকদিগের শিক্ষার্থ।*
  (*Dharapat*), printed in Calcutta (কলিকাতা), Chitpur Road Battala No. 244-1,
  Sudhanidhi Press, BS 1274 Chaitra 10 (সন ১২৭৪। ১০ চৈত্র = March 1868; Wikidata
  Q107133241 lists 1867).
  Held & digitized by the British Library as part of *Two Centuries of Indian Print*
  (`ark:/81055/vdc_100086623451.0x000001`, catalogue `BLL01019524389`).
  Public Domain scan on Wikimedia Commons:
  `File:ধারাপাত - নীলমণি মুখোপাধ্যায়.pdf`
  (26 pp., 26,078,199 B,
  SHA-1 e9a5142e690a13080c34f3e13872bd1a5a21e9d2,
  SHA-256 52be28722112f478587dba6ec6cb628140d21df47da2ccd263e79df578d4dd0b).

Ground truth:
  Bengali Wikisource ProofreadPage q=3 (human proofread, Index Progress=V)
  structured wikitables + dot-leader tables + surrounding prose.

First Bengali (Beng) historical printed tabular cluster for tier4:tables-ledgers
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
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-n383-bn-dharapat"
    )
)
PDF_PATH = CACHE_DIR / "dharapat_nilmani_mukhopadhyay.pdf"
WS_DIR = CACHE_DIR / "wikisource"
STAGE_DIR = CACHE_DIR / "stage_N386"

STRATUM = "N386"
SOURCE_KEY = "bn-dharapat-1868-tables"
COMMONS_FILE = "ধারাপাত - নীলমণি মুখোপাধ্যায়.pdf"
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/b/b4/"
    "%E0%A6%A7%E0%A6%BE%E0%A6%B0%E0%A6%BE%E0%A6%AA%E0%A6%BE%E0%A6%A4_-_"
    "%E0%A6%A8%E0%A7%80%E0%A6%B2%E0%A6%AE%E0%A6%A3%E0%A6%BF_"
    "%E0%A6%AE%E0%A7%81%E0%A6%96%E0%A7%8B%E0%A6%AA%E0%A6%BE%E0%A6%A7%E0%A7%8D%E0%A6%AF%E0%A6%BE%E0%A6%AF%E0%A6%BC.pdf"
)
WORK_URL = "https://bn.wikisource.org/wiki/নির্ঘণ্ট:ধারাপাত_-_নীলমণি_মুখোপাধ্যায়.pdf"
RENDER_DPI = 200

# 12 visually inspected, unclipped, q=3 human-proofread Bengali 1868 tabular pages
# spanning numeral grids, cowrie currency & land-measure tables, wavy-divider
# two-column addition/fraction tables, multiplication tables, a rotated 90-deg
# 10-column conversion matrix, four accounting ledgers, side-by-side dual tables
# with colspan, ditto marks, and rowspan curly-brace land-measure units.
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (2, "1", "শতকিয়া গণিত (8-col 1-100 grid) + অঙ্ক নিৰুপণ (dot-leader place-value table)"),
    (3, "2", "কড়া গণিত + গণ্ডা গণিত (cowrie currency & ganda tables with Bengali fraction signs)"),
    (7, "6", "চৌক গণিত + কাঠা গণিত (traditional land/volume tables with Bengali currency signs)"),
    (11, "10", "Two-column wavy-divider addition tables (6 tables)"),
    (12, "11", "নামতা (10-column multiplication tables 1-7 with double horizontal rule dividers)"),
    (13, "12", "নামতা (10-column multiplication tables 8-14 with double horizontal rule dividers)"),
    (15, "14", "নামতা (7 variable-width multiplication tables 12-20)"),
    (16, "15", "Two-column fractional tables সইয়া (1.25x) & দেড়িয়া (1.5x) with dot leaders"),
    (18, "17", "কাক কড়াদির স্থূল গুণাবলী (rotated 90-deg 10-column cross-unit conversion matrix)"),
    (19, "18", "Four accounting ledgers: তেরীজ, জমা খরচ, জমা খরচ ফাজিল, জমা ওয়াসীল বাকী"),
    (23, "22", "Side-by-side কাগজ গণন & পাণের হিসাব (colspan=2) + prose + বাঙ্গালা কাল বিভাগ (ditto) + দ্বাদশ মাসের নাম"),
    (25, "24", "নানা স্থানের ওজন (regional sicca weights with ditto) + কাঠাকে জমীর মাপ (rowspan=2 brace)"),
]

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def strip_templates(text: str) -> str:
    """Unwrap Bengali Wikisource formatting & inline templates."""
    # {{ditto|base|shown}} -> keep shown (printed on page)
    text = re.sub(r"\{\{\s*ditto\s*\|[^|}]*\|([^}]*)\}\}", r"\1", text, flags=re.I)
    # {{SIC|printed|intended}} -> keep printed
    text = re.sub(r"\{\{\s*SIC\s*\|([^|}]*)\|[^}]*\}\}", r"\1", text, flags=re.I)
    # Strip pure layout/rule/brace/style templates
    text = re.sub(
        r"\{\{\s*(?:nop|nopt|rule|custom rule|gap|clear|br|p|dhr|hrule|ts|brace2|Head2Columns|TwoColumns|Foot2Columns)\s*(?:\|[^}]*)?\}\}",
        "",
        text,
        flags=re.I,
    )
    pat = re.compile(
        r"\{\{\s*(?:c|center|right|left|larger|smaller|sc|smallcaps|x-larger|xx-larger|xxx-larger|xxxx-larger|font size|block center|fine block)\s*\|\s*([^{}]*?)\s*\}\}",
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
    text = re.sub(
        r"</?(?:center|big|small|b|i|u|span|div|hr|poem|p|font|sup|sub|blockquote|section)(?:\s[^>]*)?/?>",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = re.sub(r"'''(.*?)'''", r"\1", text, flags=re.DOTALL)
    text = re.sub(r"''(.*?)''", r"\1", text, flags=re.DOTALL)
    text = html.unescape(text)
    text = text.replace("\ufeff", "")
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    return text.strip()


def parse_cell_token(raw: str) -> dict:
    """Parse a single wikitable cell string (possibly with attrs before '|')."""
    rowspan = 1
    colspan = 1
    content = raw
    # Split cell attributes from content when a single '|' separates them
    # (ignoring '||' already split upstream and '{{...|...}}' templates).
    brace_depth = 0
    split_idx = -1
    for i, ch in enumerate(raw):
        if ch == "{":
            brace_depth += 1
        elif ch == "}" and brace_depth > 0:
            brace_depth -= 1
        elif ch == "|" and brace_depth == 0:
            split_idx = i
            break
    if split_idx != -1:
        attr_str = raw[:split_idx]
        m_rs = re.search(r"rowspan\s*=\s*\"?(\d+)\"?", attr_str, flags=re.I)
        m_cs = re.search(r"colspan\s*=\s*\"?(\d+)\"?", attr_str, flags=re.I)
        if m_rs:
            rowspan = int(m_rs.group(1))
        if m_cs:
            colspan = int(m_cs.group(1))
        content = raw[split_idx + 1 :]
    text = clean_inline(content)
    return {"text": text, "rowspan": rowspan, "colspan": colspan}


def split_row_cells(line: str) -> list[str]:
    """Split a wikitable row line on '||' outside {{...}} braces."""
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    i = 0
    n = len(line)
    while i < n:
        if line[i : i + 2] == "{{":
            depth += 1
            buf.append("{{")
            i += 2
        elif line[i : i + 2] == "}}" and depth > 0:
            depth -= 1
            buf.append("}}")
            i += 2
        elif line[i : i + 2] == "||" and depth == 0:
            parts.append("".join(buf))
            buf = []
            i += 2
        else:
            buf.append(line[i])
            i += 1
    parts.append("".join(buf))
    return parts


def parse_wikitable(block: str) -> dict:
    """Parse a single {| ... |} wikitable block into structured rows/cells."""
    lines = block.splitlines()
    # Drop opening '{|' line and closing '|}' line
    body_lines = lines[1:-1] if len(lines) >= 2 else []
    rows_raw: list[list[str]] = []
    cur_row: list[str] = []

    for line in body_lines:
        s = line.strip()
        if not s:
            continue
        if s.startswith("|-"):
            if cur_row:
                rows_raw.append(cur_row)
                cur_row = []
            continue
        if s.startswith("|+") or s.startswith("{{ts"):
            continue
        if s.startswith("||"):
            cur_row.extend(split_row_cells(s[2:]))
        elif s.startswith("|"):
            cur_row.extend(split_row_cells(s[1:]))
        elif s.startswith("!"):
            cur_row.extend(split_row_cells(s[1:].replace("!!", "||")))
        else:
            if cur_row:
                cur_row[-1] = cur_row[-1] + " " + s
            else:
                cur_row.append(s)
    if cur_row:
        rows_raw.append(cur_row)

    rows_struct: list[list[dict]] = []
    for raw_cells in rows_raw:
        cells = [parse_cell_token(c) for c in raw_cells]
        # Skip pure horizontal-rule divider rows (all cells empty after stripping {{rule}})
        if not any(c["text"] for c in cells):
            continue
        rows_struct.append(cells)

    return {"kind": "wikitable", "rows": rows_struct}


def parse_dtpl_block(lines: list[str]) -> dict:
    """Parse consecutive {{dtpl||left|right}} lines into a 2-column table."""
    rows_struct: list[list[dict]] = []
    for ln in lines:
        m = re.match(r"^\{\{\s*dtpl\s*\|[^|}]*\|([^|}]*)\|([^}]*)\}\}\s*$", ln.strip(), flags=re.I)
        if m:
            left = clean_inline(m.group(1))
            right = clean_inline(m.group(2))
            if left or right:
                rows_struct.append(
                    [
                        {"text": left, "rowspan": 1, "colspan": 1},
                        {"text": right, "rowspan": 1, "colspan": 1},
                    ]
                )
    return {"kind": "dot_leader_table", "rows": rows_struct}


def extract_page(wikitext: str, pdf_page: int) -> tuple[str, list[dict]]:
    """Return (plain_truth_text, list_of_table_dicts) for one ProofreadPage."""
    # Remove <noinclude>...</noinclude> EXCEPT preserve any '{|' or '|}' table delimiters
    # that Wikisource placed inside <noinclude> (e.g. continued tables on pp.5,7,9,12,13).
    def noinc_repl(m: re.Match) -> str:
        inner = m.group(1)
        if "{|" in inner:
            return inner[inner.index("{|") :]
        if "|}" in inner:
            return "\n|}"
        return ""

    body = re.sub(r"<noinclude>(.*?)</noinclude>", noinc_repl, wikitext, flags=re.DOTALL | re.I)
    body = re.sub(r"<section\s+(?:begin|end)=[^>]+/?>", "", body, flags=re.I)

    out_lines: list[str] = []
    tables: list[dict] = []

    # Tokenize into wikitable blocks vs non-table lines
    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", body, flags=re.DOTALL):
        pre = body[pos : m.start()]
        dtpl_buf: list[str] = []
        for raw_ln in pre.splitlines():
            s = raw_ln.strip()
            if re.match(r"^\{\{\s*dtpl\s*\|", s, flags=re.I):
                dtpl_buf.append(s)
                continue
            if dtpl_buf:
                tbl = parse_dtpl_block(dtpl_buf)
                if tbl["rows"]:
                    tables.append(tbl)
                    for r in tbl["rows"]:
                        out_lines.append(" | ".join(c["text"] for c in r))
                dtpl_buf = []
            cleaned = clean_inline(s)
            if cleaned:
                out_lines.append(cleaned)
        if dtpl_buf:
            tbl = parse_dtpl_block(dtpl_buf)
            if tbl["rows"]:
                tables.append(tbl)
                for r in tbl["rows"]:
                    out_lines.append(" | ".join(c["text"] for c in r))

        tbl = parse_wikitable(m.group(0))
        if tbl["rows"]:
            tables.append(tbl)
            for r in tbl["rows"]:
                out_lines.append(" | ".join(c["text"] for c in r))
        pos = m.end()

    # Trailing content after last wikitable (e.g. {{dtpl}} on p.2!)
    tail = body[pos:]
    dtpl_buf = []
    for raw_ln in tail.splitlines():
        s = raw_ln.strip()
        if re.match(r"^\{\{\s*dtpl\s*\|", s, flags=re.I):
            dtpl_buf.append(s)
            continue
        if dtpl_buf:
            tbl = parse_dtpl_block(dtpl_buf)
            if tbl["rows"]:
                tables.append(tbl)
                for r in tbl["rows"]:
                    out_lines.append(" | ".join(c["text"] for c in r))
            dtpl_buf = []
        cleaned = clean_inline(s)
        if cleaned:
            out_lines.append(cleaned)
    if dtpl_buf:
        tbl = parse_dtpl_block(dtpl_buf)
        if tbl["rows"]:
            tables.append(tbl)
            for r in tbl["rows"]:
                out_lines.append(" | ".join(c["text"] for c in r))

    truth_text = "\n".join(out_lines).strip() + "\n"
    return truth_text, tables


def main() -> int:
    if not PDF_PATH.exists():
        print(f"Missing PDF: {PDF_PATH}", file=sys.stderr)
        return 1
    meta_path = WS_DIR / "meta.json"
    if not meta_path.exists():
        print(f"Missing WS meta JSON: {meta_path}", file=sys.stderr)
        return 1

    pdf_sha256 = sha256_file(PDF_PATH)
    script_sha256 = sha256_file(Path(__file__).resolve())
    ws_meta = json.loads(meta_path.read_text(encoding="utf-8"))

    pages_dir = STAGE_DIR / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    # Remove stale files not belonging to selected pages
    keep_names = {f"{STRATUM}-p{p:03d}.png" for p, _, _ in SELECTED_PAGES} | {
        f"{STRATUM}-p{p:03d}.txt" for p, _, _ in SELECTED_PAGES
    }
    for old in pages_dir.iterdir():
        if old.is_file() and old.name not in keep_names:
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
        info = ws_meta[str(pdf_page)]
        wt = (WS_DIR / f"p{pdf_page:02d}.wiki").read_text(encoding="utf-8")
        m_q = re.search(r'pagequality level="(\d)"(?:\s+user="([^"]*)")?', wt)
        qlevel = int(m_q.group(1)) if m_q else 0
        ws_user = m_q.group(2) if (m_q and m_q.group(2)) else ""
        assert qlevel >= 3, f"p.{pdf_page} is q={qlevel}, expected >=3"
        page_id = f"{STRATUM}-p{pdf_page:03d}"

        png_prefix = pages_dir / page_id
        png_path = pages_dir / f"{page_id}.png"
        if not png_path.exists():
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
        leaks = re.findall(r"\{\{|\}\}|<|>|\{\||\|\}", truth_text)
        assert not leaks, f"Leaked markup on p.{pdf_page}: {leaks}"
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

        bn_page = str(pdf_page).translate(BN_DIGITS)
        ref_url = f"https://bn.wikisource.org/wiki/পাতা:ধারাপাত_-_নীলমণি_মুখোপাধ্যায়.pdf/{bn_page}"

        row = {
            "collection": "Bengali Wikisource / Wikimedia Commons (British Library Two Centuries of Indian Print PD scan)",
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit (107 shards / 99,491 records, "
                "62 Bangla records, 80 script-regex records, fast index, 282.42 MB peak RSS): "
                "0 metadata hits, 0 text hits, 0/158 passage hits, 0/99,491 exact image SHA-256 "
                "hits (incl. source PDF SHA-256), 0/28,080 held-out perceptual matches "
                "(2 unrelated noise borderline entries on N386-p007: dev-00001 corr=0.1159, "
                "test-00000 corr=0.0792; all Bangla CHURRO records are in dev-00002), "
                "0/66 intradraw matches (0 borderline), 0 manifest duplicates."
            ),
            "commons_file": COMMONS_FILE,
            "convention": (
                "Bengali Wikisource ProofreadPage q=3 (human proofread, Index Progress=V) "
                "prose + structured wikitable/dot-leader transcriptions (table cells joined with ' | '; "
                "<noinclude> running headers and formatting/rule/brace templates stripped; "
                "{{ditto|base|shown}} keeps printed 'shown' token; {{SIC|printed|intended}} keeps printed; "
                "HTML entities unescaped; NFC-normalized; Bengali currency & fraction signs preserved verbatim). "
                "Structured cell/span representation saved alongside in tables.json."
            ),
            "data_source": (
                f"Nilmani Mukhopadhyay, Dharapat (ধারাপাত; BS 1274 Chaitra 10 / March 1868, Calcutta; "
                f"British Library BLL01019524389 / ark:/81055/vdc_100086623451.0x000001, Wikidata Q107133241, "
                f"Public Domain PD-old-70-1923 via Wikimedia Commons). Ground truth extracted deterministically "
                f"by n386_bn_dharapat_1868_tables.py from Bengali Wikisource ProofreadPage q={qlevel} "
                f"revision {info['revid']}."
            ),
            "document_date": "1868",
            "document_type": (
                "Printed 19th-century Bengali arithmetic, currency/measure & accounting-ledger tables "
                "(1868 Battala press; numeral grids, cowrie currency & fraction symbols, wavy-divider "
                "two-column tables, multiplication tables, rotated 90-deg 10-col conversion matrix, "
                "4 accounting ledgers, colspan dual tables, ditto marks, rowspan curly-brace units)"
            ),
            "era": "1868 Sudhanidhi Press Calcutta (Battala) edition",
            "era_bucket": "1800_1899",
            "height": height,
            "image_sha256": img_sha,
            "image_url": IMAGE_URL,
            "item_url": WORK_URL,
            "kind": "19th-century printed Bengali arithmetic, currency & accounting-ledger tables (1868)",
            "language": "Bengali",
            "licence": "Public Domain (PD-old-70-1923, 1868 publication; bn.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "publication_city": "Calcutta",
            "publication_country": "India",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Beng",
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
                "language": "Bengali",
                "script": "Beng",
                "title": f"Dharapat (1868) p.{pdf_page} ({desc})",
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
