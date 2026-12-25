#!/usr/bin/env python3
"""Stage N328: ca. 1730 Arabic manuscript astronomical star-catalog tables (al-Sufi).

Source:
  ʿAbd al-Raḥmān ibn ʿUmar al-Ṣūfī (عبد الرحمن بن عمر الصوفي, 903–986 CE),
  *Kitāb Ṣuwar al-Kawākib al-Thābita* (*كتاب الكواكب الثابتة* / *Book of Fixed Stars*),
  followed by excerpts and *ʿAjāʾib al-makhlūqāt* by al-Qazwīnī.
  Library of Congress copy (ca. 1730 CE, based on the 1417/820 AH Timurid MS
  prepared for Ulugh Beg in Samarkand; Public Domain on Wikimedia Commons):
    File:كتاب الكواكب الثابتة للصوفي متبوعًا بأقوال مأثورة وعجائب الخلق للقزويني (مكتبة الكنغرس).pdf
  Human-proofread (q=3, تصنيف:صححت) structured wikitable transcriptions on
  Arabic Wikisource:
    https://ar.wikisource.org/wiki/فهرس:كتاب_الكواكب_الثابتة_للصوفي_متبوعًا_بأقوال_مأثورة_وعجائب_الخلق_للقزويني_(مكتبة_الكنغرس).pdf

12 visually inspected, unclipped, watermark-free handwritten RTL Arabic
star-catalog table pages (PDF pp. 42, 57, 260, 289, 309, 317, 318, 334, 335,
336, 340, 341) featuring rubricated red-ink ruled grids, multi-level
colspan/rowspan headers, rotated vertical headers (جهة العرض, درج, دقائق, بروج,
العدد, الأقدار على ما وجدنا), Abjad numerals (including ؛ zero symbol),
summary totals rows, and mixed table + rubricated prose pages.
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

STRATUM = "N328"
SOURCE = "ar-sufi-kawakib-1730"
SELECTED_PAGES = [42, 57, 260, 289, 309, 317, 318, 334, 335, 336, 340, 341]
PDF_SHA256 = "13dcad27dca6378c8ece0a2df4246a34045e874b577589070aa30109e1553433"
COMMONS_FILE = (
    "كتاب الكواكب الثابتة للصوفي متبوعًا بأقوال مأثورة وعجائب الخلق للقزويني "
    "(مكتبة الكنغرس).pdf"
)
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/b/bc/"
    "%D9%83%D8%AA%D8%A7%D8%A8_%D8%A7%D9%84%D9%83%D9%88%D8%A7%D9%83%D8%A8_"
    "%D8%A7%D9%84%D8%AB%D8%A7%D8%A8%D8%AA%D8%A9_%D9%84%D9%84%D8%B5%D9%88%D9%81%D9%8A_"
    "%D9%85%D8%AA%D8%A8%D9%88%D8%B9%D9%8B%D8%A7_%D8%A8%D8%A3%D9%82%D9%88%D8%A7%D9%84_"
    "%D9%85%D8%A3%D8%AB%D9%88%D8%B1%D8%A9_%D9%88%D8%B9%D8%AC%D8%A7%D8%A6%D8%A8_"
    "%D8%A7%D9%84%D8%AE%D9%84%D9%82_%D9%84%D9%84%D9%82%D8%B2%D9%88%D9%8A%D9%86%D9%8A_"
    "%28%D9%85%D9%83%D8%AA%D8%A8%D8%A9_%D8%A7%D9%84%D9%83%D9%86%D8%BA%D8%B1%D8%B3%29.pdf"
)
WORK_URL = (
    "https://ar.wikisource.org/wiki/فهرس:"
    "كتاب_الكواكب_الثابتة_للصوفي_متبوعًا_بأقوال_مأثورة_وعجائب_الخلق_للقزويني_(مكتبة_الكنغرس).pdf"
)
LOC_URL = "https://www.loc.gov/item/2021666711/"
DEFAULT_RAW = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-ar-sufi"
DEFAULT_STAGE = DEFAULT_RAW / "stage"

# Visually verified diplomatic fixes against the rendered ca. 1730 manuscript scan.
PAGE_FIXES: dict[int, list[tuple[str, str]]] = {
    42: [
        ("لعدد | أسماء الكواكب", "العدد | أسماء الكواكب"),
        ("وفي الثالث ب وفي الرابع جـ وفي الخامس ا", "ومن الثالث ب ومن الرابع جـ ومن الخامس ا"),
        ("الذي تحتها وليس من الصورة", "الذي تحتها وليست من الصورة"),
        ("وكواكبة سبعة وعشرون كوكباً", "وكواكبه سبعة وعشرون كوكباً"),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_inline(text: str) -> str:
    """Resolve inline Arabic Wikisource templates and markup diplomatically."""
    # Remove HTML comments and section tags
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<section\b[^>]*/?>", "", text, flags=re.I)
    # Remove standalone layout/image markers
    text = re.sub(r"\{\{\s*(?:missing image|nop|يمين|يسار)(?:\|[^{}]*)?\s*\}\}", "", text, flags=re.I)
    # Unwrap nested inline formatting templates (overline, red, heading, size, align)
    wrap_names = (
        r"سطر فوقي|أحمر|عنوان|وسط|يمين|يسار|كبير|صغير|عريض|توسيط|"
        r"larger|smaller|right|center|left|overline|red"
    )
    for _ in range(6):
        prev = text
        text = re.sub(
            rf"\{{\{{\s*(?:{wrap_names})\s*\|([^{{}}]*)\}}\}}",
            r"\1",
            text,
            flags=re.S | re.I,
        )
        text = re.sub(r"\{\{(?:gap|sp)(?:\|[^{}]*)?\}\}", " ", text, flags=re.I)
        if text == prev:
            break
    # HTML line breaks inside cells -> single space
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
            is_header = line.startswith("!")
            sep = "!!" if is_header else "||"
            content = line[1:]
            parts = content.split(sep)
            for part in parts:
                part = part.strip()
                attrs = ""
                cell_text = part
                if "|" in part:
                    left, right = part.split("|", 1)
                    if re.search(r'\b(?:rowspan|colspan|style|align|class|width)\s*=', left, flags=re.I):
                        attrs = left
                        cell_text = right
                rs_m = re.search(r'rowspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                cs_m = re.search(r'colspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                current.append({
                    "text": clean_inline(cell_text),
                    "header": is_header,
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
        if not any(cells):
            continue
        lines.append(" | ".join(cells))
    meta = {"caption": caption, "row_count": len(rows), "rows": rows}
    return "\n".join(lines), meta


def convert_page(wikitext: str) -> tuple[str, list[dict]]:
    """Convert Arabic ProofreadPage wikitext to diplomatic plain text + tables."""
    # Preserve <noinclude> blocks that hold repeated table headers ({|) or closing (|})
    # tags for ProofreadPage transclusion; strip pagequality/references/header-only ones.
    def _noinc_sub(m: re.Match) -> str:
        inner = m.group(1)
        if "{|" in inner or "|}" in inner:
            return inner
        return ""

    text = re.sub(r"<noinclude>(.*?)</noinclude>", _noinc_sub, wikitext, flags=re.S)
    # Remove HTML comments and section markers outside tables
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<section\b[^>]*/?>", "", text, flags=re.I)

    footnotes: list[str] = []

    def _ref_sub(m: re.Match) -> str:
        fn = clean_inline(m.group(1))
        if fn:
            footnotes.append(fn)
        return ""

    text = re.sub(r"<ref[^>]*>(.*?)</ref>", _ref_sub, text, flags=re.S | re.I)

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


def load_ws_revs(raw_dir: Path) -> dict[str, dict]:
    ws_path = raw_dir / "ws_revs.json"
    if ws_path.exists():
        return json.loads(ws_path.read_text(encoding="utf-8"))
    rev_dir = raw_dir / "revids"
    out: dict[str, dict] = {}
    for p in sorted(rev_dir.glob("rev_*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        for pv in data.get("query", {}).get("pages", {}).values():
            title = pv["title"]
            pnum = title.rsplit("/", 1)[-1]
            rev = pv["revisions"][0]
            txt = rev["slots"]["main"]["*"]
            qm = re.search(r'level="(\d+)"', txt)
            ql = int(qm.group(1)) if qm else 0
            out[pnum] = {
                "title": title,
                "revid": rev["revid"],
                "timestamp": rev["timestamp"],
                "user": rev["user"],
                "qlevel": ql,
                "wikitext": txt,
            }
    ws_path.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return out


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    pdf_path = find_pdf(raw_dir)
    ws_revs = load_ws_revs(raw_dir)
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
        target_w = 1280
        if img.width > target_w:
            target_h = round(img.height * target_w / img.width)
            img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
        if max(img.size) > 1920:
            scale = 1920 / max(img.size)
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
        assert len(tables_meta) >= 1, f"No wikitable parsed on page {p}"
        txt_path.write_text(truth_text, encoding="utf-8")
        txt_bytes = txt_path.read_bytes()
        all_tables[page_id] = tables_meta

        rendered[0].unlink()

        rows.append({
            "collection": "Arabic Wikisource / Wikimedia Commons (Library of Congress copy)",
            "commons_file": COMMONS_FILE,
            "contamination": "Pending CHURRO-DS audit (updated on freeze).",
            "convention": (
                "Arabic Wikisource ProofreadPage q=3 (تصنيف:صححت) diplomatic RTL Arabic "
                "star-catalog wikitable + rubricated prose transcriptions (table cells "
                "joined with ' | '; overline/color/size templates unwrapped; Abjad "
                "numerals and ؛ zero markers preserved; <noinclude> running headers and "
                "catchwords excluded; NFC-normalized). Structured cell/span representation "
                "saved alongside in tables.json."
            ),
            "source_pdf_sha256": PDF_SHA256,
            "data_source": (
                "Abd al-Rahman ibn Umar al-Sufi (903-986 CE), Kitab Suwar al-Kawakib "
                "al-Thabita (Book of Fixed Stars), Library of Congress MS copy ca. 1730 CE "
                "(Public Domain on Wikimedia Commons). Ground truth extracted "
                f"deterministically by n328_ar_sufi_kawakib_1730.py from Arabic Wikisource "
                f"ProofreadPage q={rec['qlevel']} revision {rec['revid']}."
            ),
            "document_date": "ca. 1730 (text composed ca. 964 CE)",
            "document_type": "Handwritten astronomical star-catalog tables (rubricated red-ink ruled grid + prose)",
            "era": "ca. 1730 manuscript copy (Islamicate astronomical table tradition)",
            "era_bucket": "1500_1749",
            "height": img.height,
            "image_sha256": sha256_bytes(img_bytes),
            "image_url": COMMONS_URL,
            "item_url": WORK_URL,
            "kind": "18th-century handwritten Arabic star-catalog tables (ca. 1730, Library of Congress MS)",
            "language": "Arabic",
            "licence": "Public Domain (Library of Congress manuscript scan; ar.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": p,
            "publication_city": "Unknown (Islamicate copy of 1417 Samarkand MS tradition)",
            "publication_country": "Middle East / Central Asia",
            "publish_image": False,
            "reference_url": f"https://ar.wikisource.org/wiki/{rec['title'].replace(' ', '_')}",
            "script": "Arab",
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
    total_tables = sum(r["table_count"] for r in rows)
    total_rows = sum(r["table_rows_total"] for r in rows)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(
        f"Staged {len(rows)} pages -> {stage_dir} "
        f"(tables={total_tables}, rows={total_rows}, chars={total_chars}, lines={total_lines})"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    build_stage(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
