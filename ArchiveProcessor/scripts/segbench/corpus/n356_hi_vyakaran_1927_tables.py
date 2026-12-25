#!/usr/bin/env python3
"""Deterministic extractor & stager for N356: Hindi Vyakaran (1927) Devanagari tables.

Source:
  Pandit Kamta Prasad Guru, *Hindi Vyakaran* (Revised ed., Vikram Samvat 1984 / 1927 CE;
  Prayag / Allahabad: Indian Press, Limited, by order of Kashi Nagari Pracharini Sabha).
  Public Domain scan on Wikimedia Commons: File:हिंदी व्याकरण.pdf
  (696 pp., 300 dpi native bilevel CCITT scan, SHA-1 ef19ebde145cdd31e6792ac8dba200db5d7d1d1e,
  SHA-256 7dfbe945152ed2d0d724444dbea9161a2800a5ac0c701ab878ea03497fdd98d4).

Ground truth:
  Hindi Wikisource ProofreadPage q=3 (proofread) and q=4 (validated, p. 72)
  structured wikitables + surrounding prose.

First Devanagari (Deva) historical printed tabular cluster for tier4:tables-ledgers
(ArchiveOCR-Index Cat 3).
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import shutil
import sys
import unicodedata
from pathlib import Path

CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-2-hi-vyakaran-1927"
    )
)
STAGE_DIR = CACHE_DIR / "stage_N356"
PDF_PATH = CACHE_DIR / "hindi_vyakaran_1927.pdf"
WS_RAW_PATH = CACHE_DIR / "ws_raw.json"
RENDERS_DIR = CACHE_DIR / "renders"

STRATUM = "N356"
SOURCE_KEY = "hi-vyakaran-1927-tables"
COMMONS_FILE = "हिंदी व्याकरण.pdf"
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/0/01/"
    "%E0%A4%B9%E0%A4%BF%E0%A4%82%E0%A4%A6%E0%A5%80_%E0%A4%B5%E0%A5%8D%E0%A4%AF%E0%A4%BE%E0%A4%95%E0%A4%B0%E0%A4%A3.pdf"
)
WORK_URL = "https://hi.wikisource.org/wiki/विषयसूची:हिंदी_व्याकरण.pdf"

# 12 visually inspected, upright, unclipped, data-rich Devanagari table pages
# spanning the entire 1927 Prayag Indian Press edition.
SELECTED_PAGES: list[tuple[int, int, str]] = [
    (33, 12, "7-column Indo-European cognate table + prose"),
    (72, 51, "Multi-level rowspan/colspan Devanagari phonetic matrix with 90-deg headers"),
    (135, 114, "4-column pronominal derivation table + 3-column Sanskrit-Prakrit-Hindi table"),
    (326, 305, "5-column verbal mood/tense paradigm box + prose"),
    (458, 437, "20-row 3-column Arabic-to-Hindi morphological weight table"),
    (461, 440, "4-column active/passive participle weight table + prose"),
    (619, 598, "3-level hierarchical syntax analysis table (sentences 1-12)"),
    (620, 599, "3-level hierarchical syntax analysis table (sentences 13-16) + prose"),
    (635, 614, "Dual complex-sentence analysis tables with 90-deg headers"),
    (636, 615, "Dual complex-sentence analysis tables with 90-deg headers"),
    (639, 618, "Complex-sentence analysis table + prose"),
    (642, 621, "Complex-sentence analysis table with rotated vertical cell + chapter heading"),
]

DEV_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def expand_templates(text: str) -> str:
    """Recursively expand known Hindi Wikisource formatting templates."""
    # Iteratively unwrap nested templates from inside out
    for _ in range(12):
        prev = text
        # {{dhr}}, {{rule|...}}, {{reflist}}, {{gap|...}}
        text = re.sub(r"\{\{\s*dhr\s*\}\}", "\n", text)
        text = re.sub(r"\{\{\s*rule\s*(?:\|[^}]*)?\}\}", "", text)
        text = re.sub(r"\{\{\s*reflist\s*(?:\|[^}]*)?\}\}", "", text)
        text = re.sub(r"\{\{\s*gap\s*(?:\|[^}]*)?\}\}", " ", text)
        text = re.sub(r"\{\{\s*ts\s*(?:\|[^}]*)?\}\}", "", text)
        text = re.sub(r"\{\{\s*rh\s*\|[^{}]*\}\}", "", text)
        # {{SIC|corrected|printed}} -> keep printed diplomatic form (arg 2)
        text = re.sub(
            r"\{\{\s*SIC\s*\|([^{}|]*)\|([^{}|]*)\}\}",
            lambda m: m.group(2),
            text,
        )
        # {{left|content|...}} -> content
        text = re.sub(
            r"\{\{\s*left\s*\|([^{}|]*)(?:\|[^{}]*)?\}\}",
            lambda m: m.group(1),
            text,
        )
        # Simple wrappers: c, larger, x-larger, xxx-larger, smaller
        text = re.sub(
            r"\{\{\s*(?:c|larger|x-larger|xxx-larger|smaller)\s*\|([^{}]*)\}\}",
            lambda m: m.group(1),
            text,
        )
        if text == prev:
            break
    return text


def clean_inline(text: str, refs: list[str] | None = None) -> str:
    """Strip inline wiki/HTML markup while preserving Devanagari Unicode text."""
    # Extract <ref>...</ref> footnotes if collector provided
    def _ref_sub(m: re.Match[str]) -> str:
        if refs is not None:
            note = re.sub(r"\s+", " ", m.group(1)).strip()
            if note:
                refs.append(note)
                return f"[{str(len(refs)).translate(DEV_DIGITS)}]"
        return ""

    text = re.sub(r"<ref[^>]*>(.*?)</ref>", _ref_sub, text, flags=re.S | re.I)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"</?small[^>]*>", "", text, flags=re.I)
    text = expand_templates(text)
    text = html.unescape(text)
    text = text.replace("\u00a0", " ")
    # Remove wiki bold/italic quotes
    text = text.replace("'''", "").replace("''", "")
    # Collapse horizontal whitespace
    text = re.sub(r"[ \t]+", " ", text).strip()
    return unicodedata.normalize("NFC", text)


def parse_cell_attrs(raw_cell: str) -> tuple[dict[str, int], str]:
    """Split optional cell attributes (colspan/rowspan/align/style) from cell content."""
    attrs: dict[str, int] = {}
    if "|" in raw_cell:
        left, right = raw_cell.split("|", 1)
        if re.search(
            r"\b(?:colspan|rowspan|align|valign|width|height|style|class)\s*=",
            left,
            re.I,
        ):
            for m in re.finditer(r"\b(colspan|rowspan)\s*=\s*[\"']?(\d+)", left, re.I):
                attrs[m.group(1).lower()] = int(m.group(2))
            return attrs, right
    return attrs, raw_cell


def parse_wikitable(block: str, refs: list[str]) -> tuple[dict, list[str]]:
    """Parse a single MediaWiki {| ... |} table into structured JSON + text rows."""
    lines = block.splitlines()
    caption = ""
    rows_struct: list[list[dict]] = []
    current_row: list[dict] | None = None

    for line in lines[1:]:  # skip opening {| line
        s = line.strip()
        if not s:
            continue
        if s == "|}":
            break
        if s.startswith("|+"):
            caption = clean_inline(s[2:].strip(), refs)
            continue
        if s.startswith("|-"):
            if current_row is not None and current_row:
                rows_struct.append(current_row)
            current_row = []
            continue
        if s.startswith("!") or s.startswith("|"):
            if current_row is None:
                current_row = []
            is_header = s.startswith("!")
            sep = "!!" if is_header else "||"
            body = s[1:]
            parts = body.split(sep)
            for part in parts:
                attrs, content = parse_cell_attrs(part)
                cell_text = clean_inline(content, refs)
                cell_obj: dict = {
                    "text": cell_text,
                    "header": is_header,
                }
                if "colspan" in attrs and attrs["colspan"] > 1:
                    cell_obj["colspan"] = attrs["colspan"]
                if "rowspan" in attrs and attrs["rowspan"] > 1:
                    cell_obj["rowspan"] = attrs["rowspan"]
                current_row.append(cell_obj)
        else:
            # Continuation line for previous cell
            if current_row:
                extra = clean_inline(s, refs)
                if extra:
                    prev = current_row[-1]["text"]
                    current_row[-1]["text"] = (prev + " " + extra).strip() if prev else extra

    if current_row is not None and current_row:
        rows_struct.append(current_row)

    text_lines: list[str] = []
    if caption:
        text_lines.append(caption)
    for row in rows_struct:
        vals = [c["text"] for c in row]
        # Strip trailing empty cells only if entire row is blank
        if any(v.strip() for v in vals):
            text_lines.append(" | ".join(vals))

    table_obj = {
        "caption": caption,
        "row_count": len(rows_struct),
        "rows": rows_struct,
    }
    return table_obj, text_lines


def extract_page(wikitext: str) -> tuple[str, list[dict]]:
    """Convert ProofreadPage wikitext into diplomatic plain text + structured tables."""
    # Strip <noinclude>...</noinclude> headers/footers (pagequality, running header, signature)
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S | re.I)
    body = body.strip()

    refs: list[str] = []
    tables_out: list[dict] = []
    out_lines: list[str] = []

    # Strip optional leading indentation "::" right before "{|"
    body = re.sub(r"^:+(\{\|)", r"\1", body, flags=re.M)

    # Walk through text and {| ... |} blocks in reading order
    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", body, flags=re.S):
        before = body[pos : m.start()]
        for bline in before.splitlines():
            cleaned = clean_inline(bline, refs)
            if cleaned:
                out_lines.append(cleaned)
        table_obj, table_lines = parse_wikitable(m.group(0), refs)
        tables_out.append(table_obj)
        out_lines.extend(table_lines)
        pos = m.end()

    after = body[pos:]
    for aline in after.splitlines():
        cleaned = clean_inline(aline, refs)
        if cleaned:
            out_lines.append(cleaned)

    if refs:
        for i, note in enumerate(refs, start=1):
            out_lines.append(f"[{str(i).translate(DEV_DIGITS)}] {note}")

    plain = "\n".join(out_lines) + "\n"
    plain = unicodedata.normalize("NFC", plain)

    # Assert zero leaked wiki/XML artifacts
    bad_patterns = ["{{", "}}", "{|", "|}", "||", "!!", "<noinclude", "<pagequality", "<ref", "<small", "<br"]
    for pat in bad_patterns:
        if pat in plain:
            raise AssertionError(f"Leaked markup {pat!r} in extracted text:\n{plain[:400]}")

    return plain, tables_out


def main() -> int:
    if not PDF_PATH.exists():
        raise FileNotFoundError(f"Missing PDF: {PDF_PATH}")
    if not WS_RAW_PATH.exists():
        raise FileNotFoundError(f"Missing raw Wikisource JSON: {WS_RAW_PATH}")

    pdf_sha256 = sha256_file(PDF_PATH)
    script_sha256 = sha256_file(Path(__file__))
    ws_data = json.loads(WS_RAW_PATH.read_text(encoding="utf-8"))

    pages_dir = STAGE_DIR / "pages"
    if STAGE_DIR.exists():
        shutil.rmtree(STAGE_DIR)
    pages_dir.mkdir(parents=True)

    tables_sidecar: dict[str, list[dict]] = {}
    manifest_rows: list[dict] = []
    total_tables = 0
    total_rows = 0
    total_chars = 0
    total_lines = 0

    try:
        from PIL import Image
    except ImportError:
        Image = None  # type: ignore

    for pdf_p, printed_p, desc in SELECTED_PAGES:
        entry = ws_data[str(pdf_p)]
        q = int(entry["quality"])
        if q not in (3, 4):
            raise ValueError(f"Page {pdf_p} has quality {q}, expected 3 or 4")

        plain, tables = extract_page(entry["wikitext"])
        page_id = f"{STRATUM}-p{pdf_p:03d}"

        src_png = RENDERS_DIR / f"p{pdf_p:03d}-{pdf_p:03d}.png"
        if not src_png.exists():
            raise FileNotFoundError(f"Missing rendered PNG: {src_png}")
        stem = f"{SOURCE_KEY}__{page_id}"
        dst_png = pages_dir / f"{stem}.png"
        shutil.copy2(src_png, dst_png)

        dst_gt = pages_dir / f"{stem}.txt"
        dst_gt.write_text(plain, encoding="utf-8")

        width, height = (0, 0)
        if Image is not None:
            with Image.open(dst_png) as im:
                width, height = im.size

        img_sha = sha256_file(dst_png)
        gt_bytes = plain.encode("utf-8")
        gt_sha = sha256_bytes(gt_bytes)
        n_tables = len(tables)
        n_rows = sum(t["row_count"] for t in tables)
        n_chars = len(plain)
        n_lines = len(plain.splitlines())

        total_tables += n_tables
        total_rows += n_rows
        total_chars += n_chars
        total_lines += n_lines

        tables_sidecar[page_id] = tables

        dev_p = str(pdf_p).translate(DEV_DIGITS)
        ref_url = f"https://hi.wikisource.org/wiki/पृष्ठ:हिंदी_व्याकरण.pdf/{dev_p}"
        row = {
            "stratum": STRATUM,
            "page_id": page_id,
            "source": SOURCE_KEY,
            "track": "tables-ledgers",
            "language": "Hindi",
            "script": "Deva",
            "document_date": "1927",
            "era": "1927 letterpress edition (Prayag Indian Press, Vikram Samvat 1984)",
            "era_bucket": "1900_1949",
            "document_type": "Printed Devanagari grammar & syntax tables (multi-level headers, rotated headers, prose)",
            "kind": "20th-century printed Devanagari tables (Hindi, 1927)",
            "publication_city": "Prayag (Allahabad)",
            "publication_country": "British India (India)",
            "collection": "Hindi Wikisource / Wikimedia Commons",
            "commons_file": COMMONS_FILE,
            "source_filename": f"File:{COMMONS_FILE}#page={pdf_p}",
            "pdf_page": pdf_p,
            "printed_page": printed_p,
            "description": desc,
            "image_url": IMAGE_URL,
            "work_url": WORK_URL,
            "item_url": WORK_URL,
            "reference_url": ref_url,
            "licence": "Public Domain (1927 CE / VS 1984 publication, Kamta Prasad Guru d. 1947; hi.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "publish_image": False,
            "contamination": (
                "CHURRO-DS cbeaba69 clean (107 shards / 99,491 rows, 154 Hindi records, "
                "933 Devanagari script-regex records, fast index, 88.81 MB peak RSS: "
                "0 metadata hits, 0 text hits, 0/209 passage hits, 0/99,491 exact image SHA-256 hits "
                "including source PDF, 0/28,080 held-out perceptual matches, 0 intradraw matches, "
                "0 manifest duplicates)."
            ),
            "width": width,
            "height": height,
            "image_sha256": img_sha,
            "source_pdf_sha256": pdf_sha256,
            "truth_sha256": gt_sha,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "table_count": n_tables,
            "table_rows_total": n_rows,
            "ws_qlevel": q,
            "ws_revid": entry["revid"],
            "ws_user": entry["user"],
            "script_sha256": script_sha256,
            "convention": (
                "Hindi Wikisource ProofreadPage q=3/q=4 diplomatic prose + wikitable transcriptions "
                "(table cells joined with ' | '; {{SIC|corr|printed}} kept as printed form; "
                "inline <ref> footnotes appended at bottom; ProofreadPage running headers stripped; "
                "NFC-normalized). Structured cell/colspan/rowspan sidecar saved as tables.json."
            ),
            "data_source": (
                "Pandit Kamta Prasad Guru, Hindi Vyakaran (Revised ed., Vikram Samvat 1984 / 1927 CE; "
                "Prayag: Indian Press, Limited; Public Domain on Wikimedia Commons). "
                f"Ground truth extracted deterministically by n356_hi_vyakaran_1927_tables.py "
                f"from Hindi Wikisource ProofreadPage q={q} revision {entry['revid']}."
            ),
        }
        manifest_rows.append(row)
        print(f"  {page_id} (p.{pdf_p:3d}/pr.{printed_p:3d}) q={q} tables={n_tables} rows={n_rows:2d} chars={n_chars:4d} lines={n_lines:2d} {width}x{height}")

    tables_path = STAGE_DIR / "tables.json"
    tables_path.write_text(
        json.dumps(tables_sidecar, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tables_sha = sha256_file(tables_path)

    manifest_path = STAGE_DIR / "source-pairs.jsonl"
    with manifest_path.open("w", encoding="utf-8") as f:
        for r in manifest_rows:
            r["tables_json_sha256"] = tables_sha
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"\nStaged {STRATUM}: {len(manifest_rows)} pages, {total_tables} tables, {total_rows} rows, {total_chars} chars, {total_lines} lines")
    print(f"tables.json SHA-256: {tables_sha}")
    print(f"script_sha256: {script_sha256}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
