#!/usr/bin/env python3
"""Stage N325: Ukrainian 1933 printed statistical tables (Sylosni kultury, 1933).

Source:
  V. F. Kariuk & P. M. Bondarenko (В. Ф. Карюк і П. М. Бондаренко),
  *Sylosni kultury* (*Сильосні культури* / Silage Crops).
  Ukrainian SSR: All-Ukrainian Academy of Agricultural Sciences / Ukrainian
  Research Institute of Fodder (Poltava), 1933. (Cornell University Library copy,
  SB 193.K18, Digitized by Google; Public Domain on Wikimedia Commons.)
  File:Сильосні культури. 1933.pdf
  Human-proofread (q=3) structured wikitable transcriptions on Ukrainian Wikisource:
    https://uk.wikisource.org/wiki/Індекс:Сильосні_культури._1933.pdf

12 table-rich pages (PDF pp. 17, 21, 26, 28, 33, 35, 36, 42, 43, 47, 48, 49;
printed pp. 13, 17, 22, 24, 29, 31, 32, 38, 39, 43, 44, 45) featuring multi-level
spanned headers (colspan/rowspan), rotated vertical sub-headers, dot leaders,
ditto marks, footnotes, mixed Cyrillic+Latin botanical names, and 1933 Kharkiv
orthography. PDF pp. 47 and 48 (landscape tables printed sideways in the book)
are rotated 90° clockwise to upright reading orientation.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

STRATUM = "N325"
SOURCE = "uk-sylosni-kultury-1933"
SELECTED_PAGES = [17, 21, 26, 28, 33, 35, 36, 42, 43, 47, 48, 49]
ROTATE_CW_PAGES = {47, 48}
PDF_SHA256 = "bfb19046ca8669583454584bf8c37a79538e6b42cdb86bb1af292f244007ebe4"
COMMONS_FILE = "Сильосні культури. 1933.pdf"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/c/c5/"
    "%D0%A1%D0%B8%D0%BB%D1%8C%D0%BE%D1%81%D0%BD%D1%96_"
    "%D0%BA%D1%83%D0%BB%D1%8C%D1%82%D1%83%D1%80%D0%B8._1933.pdf"
)
WORK_URL = "https://uk.wikisource.org/wiki/Індекс:Сильосні_культури._1933.pdf"
DEFAULT_RAW = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-sylos-1933"
DEFAULT_STAGE = DEFAULT_RAW / "stage"

# Visually verified cell fixes against the rendered 1933 scans (applied after
# wikitable conversion to base uk.wikisource ProofreadPage q=3 revisions).
PAGE_FIXES: dict[int, list[tuple[str, str]]] = {
    47: [
        (
            "Кінський біб чистим засівом | 0,5 | 87,0 | — | — | — | — | +42,1 | — | —",
            "Кінський біб чистим засівом | 0,5 | 87,0 | — | — | — | — | — | — | —",
        ),
        (
            "Сорґо + соя мішаним засівом | 1,0 | — | 291,4 | 163,2 | 128,2 | 72,0 | — | 6,36 | + 1,39",
            "Сорґо + соя мішаним засівом | 1,0 | — | 291,4 | 163,2 | 128,2 | 72,0 | +42,1 | 6,36 | + 1,39",
        ),
        (
            "Соняшник + соя мішаним засівом | 1,0 | — | 285,7 | 207,5 | 78,2 | 57,9 | +41,2 | 6,29 | 1,02",
            "Соняшник + соя мішаним засівом | 1,0 | — | 285,7 | 207,5 | 78,2 | 57,9 | +41,2 | 6,29 | + 1,02",
        ),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_inline(text: str) -> str:
    """Resolve inline Wikisource templates and markup diplomatically."""
    # {{errata|printed|corrected}} -> keep printed diplomatic form
    text = re.sub(r"\{\{errata\|([^|}]*)\|[^}]*\}\}", r"\1", text)
    # {{gap|...}} and {{sp|...}} -> single space
    text = re.sub(r"\{\{(?:gap|sp)(?:\|[^}]*)?\}\}", " ", text)
    # {{larger|...}} / {{right|...}} -> inner text
    for _ in range(4):
        prev = text
        text = re.sub(r"\{\{(?:larger|smaller|right|center|left)\|([^{}]*)\}\}", r"\1", text, flags=re.S)
        if text == prev:
            break
    # Block/layout wrappers
    text = re.sub(r"\{\{(?:block center|fine block|smaller block)/(?:s|e)\}\}", "", text)
    text = re.sub(r"\{\{nop\}\}", "", text)
    # HTML line breaks inside cells/headers -> space
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    # Strip wiki italics/bold markers
    text = text.replace("'''", "").replace("''", "")
    # Unescape HTML entities and normalize NBSP
    text = html.unescape(text).replace("\u00a0", " ")
    # Collapse horizontal whitespace
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def parse_wikitable(block: str) -> tuple[str | None, list[list[dict]]]:
    """Parse a single MediaWiki {| ... |} block into (caption, rows of cells)."""
    body = block.strip()
    if body.startswith("{|"):
        body = body[2:]
    if body.endswith("|}"):
        body = body[:-2]
    # Drop table attributes on first line
    if "\n" in body:
        body = body.split("\n", 1)[1]
    caption = None
    m_cap = re.match(r"^\s*\|\+\s*(.+)$", body, flags=re.M)
    if m_cap:
        caption = clean_inline(m_cap.group(1))
        body = body[: m_cap.start()] + body[m_cap.end() :]

    rows: list[list[dict]] = []
    current: list[dict] = []

    def flush_row() -> None:
        nonlocal current
        if current:
            rows.append(current)
            current = []

    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("|-"):
            flush_row()
            continue
        if line.startswith("|") or line.startswith("!"):
            sep = "||" if line.startswith("|") else "!!"
            content = line[1:]
            parts = content.split(sep)
            for part in parts:
                part = part.strip()
                attrs = ""
                cell_text = part
                # Split attribute prefix `style="..." | text` (single pipe)
                if "|" in part:
                    left, right = part.split("|", 1)
                    if re.search(r'\b(?:rowspan|colspan|style|align|class|width)\s*=', left, flags=re.I):
                        attrs = left
                        cell_text = right
                rs_m = re.search(r'rowspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                cs_m = re.search(r'colspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                current.append({
                    "text": clean_inline(cell_text),
                    "rowspan": int(rs_m.group(1)) if rs_m else 1,
                    "colspan": int(cs_m.group(1)) if cs_m else 1,
                })
    flush_row()
    return caption, rows


def wikitable_to_text(block: str) -> tuple[str, dict]:
    caption, rows = parse_wikitable(block)
    lines: list[str] = []
    if caption:
        lines.append(caption)
    for row in rows:
        cells = [c["text"] for c in row]
        # Skip completely empty separator rows
        if not any(cells):
            continue
        lines.append(" | ".join(cells))
    meta = {"caption": caption, "row_count": len(rows), "rows": rows}
    return "\n".join(lines), meta


def convert_page(wikitext: str) -> tuple[str, list[dict]]:
    """Convert ProofreadPage wikitext to diplomatic plain text + structured tables."""
    # Remove <noinclude>...</noinclude>
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    # Extract <ref>...</ref> footnotes (keep text at bottom)
    footnotes: list[str] = []

    def _ref_sub(m: re.Match) -> str:
        fn = clean_inline(m.group(1))
        if fn:
            footnotes.append(fn)
        return ""

    text = re.sub(r"<ref[^>]*>(.*?)</ref>", _ref_sub, text, flags=re.S | re.I)

    # Replace each {| ... |} table block deterministically
    tables_meta: list[dict] = []
    out_parts: list[str] = []
    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", text, flags=re.S):
        before = text[pos : m.start()]
        for ln in before.splitlines():
            cleaned = clean_inline(ln)
            if cleaned:
                out_parts.append(cleaned)
        tbl_txt, tbl_meta = wikitable_to_text(m.group(0))
        tables_meta.append(tbl_meta)
        if tbl_txt:
            out_parts.append(tbl_txt)
        pos = m.end()
    after = text[pos:]
    for ln in after.splitlines():
        cleaned = clean_inline(ln)
        if cleaned:
            out_parts.append(cleaned)
    for fn in footnotes:
        out_parts.append(fn)

    final = "\n".join(out_parts)
    final = unicodedata.normalize("NFC", final).strip() + "\n"
    return final, tables_meta


def find_pdf(raw_dir: Path) -> Path:
    pdfs = sorted(raw_dir.glob("*.pdf"))
    if not pdfs:
        raise FileNotFoundError(f"No PDF found in {raw_dir}")
    for pdf in pdfs:
        if sha256_bytes(pdf.read_bytes()) == PDF_SHA256:
            return pdf
    raise ValueError(f"No PDF matching SHA-256 {PDF_SHA256} in {raw_dir}")


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    pdf_path = find_pdf(raw_dir)
    ws_revs = json.loads((raw_dir / "ws_revs.json").read_text(encoding="utf-8"))
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = stage_dir / "_tmp_render"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    all_tables: dict[str, list[dict]] = {}

    for p in SELECTED_PAGES:
        rec = ws_revs[str(p)]
        assert rec["qlevel"] >= 3, f"Page {p} qlevel={rec['qlevel']} < 3"
        prefix = tmp_dir / f"p{p:03d}"
        subprocess.run(
            ["pdftoppm", "-png", "-r", "200", "-f", str(p), "-l", str(p), str(pdf_path), str(prefix)],
            check=True,
        )
        rendered = sorted(tmp_dir.glob(f"p{p:03d}-*.png"))
        assert len(rendered) == 1, f"Expected 1 rendered PNG for page {p}, got {rendered}"
        img = Image.open(rendered[0]).convert("RGB")
        if p in ROTATE_CW_PAGES:
            img = img.transpose(Image.Transpose.ROTATE_270)
        # Resize to max width 1280 (preserving crisp table text & numerals)
        target_w = 1280
        if img.width > target_w:
            target_h = round(img.height * target_w / img.width)
            img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
        # Landscape pages p47/p48 are wider after rotation; cap longest edge at 1600
        if max(img.size) > 1600:
            scale = 1600 / max(img.size)
            img = img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.LANCZOS)

        page_id = f"{STRATUM}-p{p:03d}"
        jpg_path = pages_dir / f"{page_id}.jpg"
        txt_path = pages_dir / f"{page_id}.txt"
        img.save(jpg_path, format="JPEG", quality=92, optimize=False)
        img_bytes = jpg_path.read_bytes()

        truth_text, tables_meta = convert_page(rec["wikitext"])
        for old, new in PAGE_FIXES.get(p, []):
            assert old in truth_text, f"PAGE_FIXES target not found on p{p}: {old!r}"
            truth_text = truth_text.replace(old, new, 1)
        txt_path.write_text(truth_text, encoding="utf-8")
        txt_bytes = txt_path.read_bytes()
        all_tables[page_id] = tables_meta

        # Cleanup temp PNG
        rendered[0].unlink()

        rows.append({
            "collection": "Ukrainian Wikisource / Wikimedia Commons (Google Books Cornell SB 193.K18)",
            "commons_file": COMMONS_FILE,
            "contamination": (
                "CHURRO-DS cbeaba69 clean (0 Ukrainian records, 0 metadata hits, "
                "0/776 passage hits, 0/99,491 image SHA-256 hits including source PDF, "
                "0 held-out perceptual matches across 28,080 pairs, 0 intradraw matches)."
            ),
            "convention": (
                "Ukrainian Wikisource ProofreadPage q=3 diplomatic prose + wikitable "
                "transcriptions (table cells joined with ' | '; {{errata}} uses printed "
                "diplomatic form; footnotes appended at bottom; running page numbers and "
                "Google Books watermark excluded; NFC-normalized). Structured cell/span "
                "representation saved alongside in tables.json."
            ),
            "source_pdf_sha256": PDF_SHA256,
            "data_source": (
                "V. F. Kariuk & P. M. Bondarenko, Sylosni kultury (Ukrainian SSR: "
                "Ukrainian Research Institute of Fodder, Poltava, 1933; Cornell SB 193.K18, "
                "Google Books scan, Public Domain on Wikimedia Commons). "
                f"Ground truth extracted deterministically by n325_uk_sylosni_kultury_1933.py "
                f"from Ukrainian Wikisource ProofreadPage q={rec['qlevel']} revision "
                f"{rec['revid']}. Table cells separated by ' | '; {{errata}} uses printed "
                f"diplomatic form; footnotes kept at bottom; NFC-normalized. "
                + (
                    "Rotated 90° clockwise to upright reading orientation."
                    if p in ROTATE_CW_PAGES
                    else "Upright scan orientation."
                )
            ),
            "document_date": "1933",
            "document_type": "Printed statistical agricultural booklet (multi-level tables + prose)",
            "era": "1933 print edition (interwar Ukrainian SSR letterpress, Kharkiv orthography)",
            "era_bucket": "1900_1949",
            "height": img.height,
            "image_sha256": sha256_bytes(img_bytes),
            "image_url": COMMONS_URL,
            "item_url": WORK_URL,
            "kind": "20th-century printed statistical tables (Ukrainian Cyrillic, 1933)",
            "language": "Ukrainian",
            "licence": "Public Domain (pre-1934 Ukrainian SSR publication; Google Books scan; uk.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": False,
            "page_id": page_id,
            "pdf_page": p,
            "printed_page": p - 4,
            "publication_city": "Poltava / Kharkiv",
            "publication_country": "Ukrainian SSR (Ukraine)",
            "publish_image": False,
            "reference_url": f"https://uk.wikisource.org/wiki/{rec['title'].replace(' ', '_')}",
            "rotated_cw_90": p in ROTATE_CW_PAGES,
            "script": "Cyrl",
            "source": SOURCE,
            "source_filename": f"File:{COMMONS_FILE}#page={p}",
            "stratum": STRATUM,
            "table_count": len(tables_meta),
            "table_rows_total": sum(t["row_count"] for t in tables_meta),
            "track": "tables-ledgers",
            "truth_chars": len(truth_text),
            "truth_lines": len(truth_text.splitlines()),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": img.width,
            "work_url": WORK_URL,
            "ws_qlevel": rec["qlevel"],
            "ws_revid": rec["revid"],
            "ws_user": rec["user"],
        })

    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    (stage_dir / "source-pairs.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8",
    )
    (stage_dir / "tables.json").write_text(
        json.dumps(all_tables, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages -> {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    build_stage(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
