#!/usr/bin/env python3
"""Stage N331: 1889 Meiji Japanese Official Gazette (Kanpo) electoral apportionment tables.

Source:
  Government of Japan, *Kanpo Gogai* (官報號外 / Official Gazette Extra Edition),
  February 11, 1889 (Meiji 22): Appendix to the House of Representatives Election Law
  (*Shugiin Giin Senkyoho Furoku*, 衆議院議員選舉法附錄).
  National Diet Library (NDL2944926) scan, Public Domain on Wikimedia Commons:
    File:NDL2944926_官報_1889年02月11日_-_64_pages.pdf
  Human-proofread (q=3) structured wikitable transcriptions on Japanese Wikisource:
    https://ja.wikisource.org/wiki/Index:Kanpo-1889-02-11.pdf

12 visually inspected, crisp, unclipped, vertical right-to-left Meiji letterpress
electoral apportionment table pages (PDF pp. 32, 33, 34, 35, 37, 39, 41, 43, 45, 47,
48, 49) spanning Tokyo, Kyoto, Osaka, Kanagawa, Hyogo, Nagasaki, Niigata, Nagano,
Miyagi, Fukushima, Hiroshima, Yamaguchi, Wakayama, Kochi, Fukuoka, Oita, Saga,
Kumamoto, Miyazaki, and Kagoshima. Multi-level rowspan (2..10) and colspan (2..3)
braced hierarchy with traditional kyujitai kanji and seat counts.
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

STRATUM = "N331"
SOURCE = "ja-kanpo-1889-electoral-tables"
SELECTED_PAGES = [32, 33, 34, 35, 37, 39, 41, 43, 45, 47, 48, 49]
PDF_SHA256 = "eecb287c123a8fa90555eb1a3f1a7d1946b12985173407f2eef85aea1cf1f8b4"
COMMONS_FILE = "NDL2944926_官報_1889年02月11日_-_64_pages.pdf"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/4/4c/"
    "NDL2944926_%E5%AE%98%E5%A0%B1_1889%E5%B9%B402%E6%9C%8811%E6%97%A5_-_64_pages.pdf"
)
WORK_URL = "https://ja.wikisource.org/wiki/Index:Kanpo-1889-02-11.pdf"
DEFAULT_RAW = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-2-kanpo-1889"
DEFAULT_STAGE = DEFAULT_RAW / "stage"

# Strip Unicode Ideographic Variation Selectors (U+E0100..U+E01EF) which are
# font-specific glyph hints not distinguishable by OCR models.
_IVS_RE = re.compile(r"[\U000E0100-\U000E01EF\uFE00-\uFE0F]")


# Visually verified diplomatic fixes against the rendered 1889 Meiji scan.
PAGE_FIXES: dict[int, list[tuple[str, str]]] = {
    49: [
        ("北大隈郡", "北大隅郡"),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_inline(text: str) -> str:
    """Resolve inline Japanese Wikisource markup diplomatically."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<section\b[^>]*/?>", "", text, flags=re.I)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    # Strip layout wrapper tags and horizontal rules
    text = re.sub(r"</?(?:div|span|center|p)\b[^>]*>", "", text, flags=re.I)
    text = re.sub(r"\{\{\s*rule(?:\|[^{}]*)?\s*\}\}", "", text, flags=re.I)
    text = re.sub(r"\{\{\s*御名御璽\s*\}\}", "御名 御璽", text)
    # Strip wiki definition-list leading semicolon (e.g. ";衆議院議員選舉法附錄")
    text = re.sub(r"^\s*;\s*", "", text)
    # Strip wiki bold/italic markers
    text = text.replace("'''", "").replace("''", "")
    # Unescape HTML entities (e.g. &#xfa19; -> 神, &#xE0101; -> IVS)
    text = html.unescape(text)
    # Strip invisible variation selectors
    text = _IVS_RE.sub("", text)
    # Normalize fullwidth/ideographic space (U+3000) used as blank spacer cell
    text = text.replace("\u00a0", " ").replace("\u3000", " ")
    # NFC maps CJK Compatibility Ideographs (U+FA17/FA19/FA1B/FA1E/FA22/FA26/FA2A/FA45)
    # to canonical unified ideographs while preserving kyujitai forms.
    text = unicodedata.normalize("NFC", text)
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
    """Convert Japanese ProofreadPage wikitext to diplomatic plain text + tables."""
    # Preserve <noinclude> blocks containing repeated {| or |} transclusion tags.
    def _noinc_sub(m: re.Match) -> str:
        inner = m.group(1)
        if "{|" in inner or "|}" in inner:
            return re.sub(r"<pagequality\b[^>]*/?>", "", inner)
        return ""

    text = re.sub(r"<noinclude>(.*?)</noinclude>", _noinc_sub, wikitext, flags=re.S)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"<section\b[^>]*/?>", "", text, flags=re.I)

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

    final = "\n".join(out_parts)
    final = unicodedata.normalize("NFC", _IVS_RE.sub("", final)).strip() + "\n"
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
    ws_path = raw_dir / "wikisource_pages.json"
    ws_revs = json.loads(ws_path.read_text(encoding="utf-8"))

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = stage_dir / "_tmp_render"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    all_tables: dict[str, list[dict]] = {}

    for p in SELECTED_PAGES:
        rec = ws_revs[str(p)]
        assert rec["quality"] >= 3, f"Page {p} quality={rec['quality']} < 3"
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
            for tbl in tables_meta:
                for row in tbl["rows"]:
                    for cell in row:
                        if old in cell["text"]:
                            cell["text"] = cell["text"].replace(old, new, 1)
        assert len(tables_meta) >= 1, f"No wikitable parsed on page {p}"
        txt_path.write_text(truth_text, encoding="utf-8")
        txt_bytes = txt_path.read_bytes()
        all_tables[page_id] = tables_meta

        rendered[0].unlink()

        rows.append({
            "collection": "Japanese Wikisource / Wikimedia Commons (National Diet Library NDL2944926)",
            "commons_file": COMMONS_FILE,
            "contamination": "Pending CHURRO-DS audit (updated on freeze).",
            "convention": (
                "Japanese Wikisource ProofreadPage q=3 diplomatic Meiji kyujitai kanji "
                "electoral apportionment wikitable transcriptions (table cells joined with "
                "' | '; rowspan/colspan preserved in tables.json; IVS variation selectors "
                "U+E0100-U+E01EF stripped; CJK Compatibility Ideographs NFC-normalized to "
                "canonical unified ideographs; <noinclude> running headers excluded; "
                "authentic kyujitai forms preserved)."
            ),
            "source_pdf_sha256": PDF_SHA256,
            "data_source": (
                "Kanpo Gogai (Official Gazette Extra Edition), 1889-02-11 (Meiji 22), "
                "House of Representatives Election Law Appendix (Public Domain, NDL2944926). "
                "Ground truth extracted deterministically by n331_ja_kanpo_1889_tables.py "
                f"from Japanese Wikisource ProofreadPage q={rec['quality']} revision {rec['revid']}."
            ),
            "document_date": "1889-02-11",
            "document_type": "Printed vertical right-to-left government electoral apportionment tables (multi-level braced hierarchy)",
            "era": "1889 Meiji Japan (letterpress official gazette)",
            "era_bucket": "1850_1899",
            "height": img.height,
            "image_sha256": sha256_bytes(img_bytes),
            "image_url": COMMONS_URL,
            "item_url": WORK_URL,
            "kind": "19th-century printed Japanese vertical electoral apportionment tables (1889 Kanpo Official Gazette)",
            "language": "Japanese",
            "licence": "Public Domain (NDL scan; ja.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": p,
            "publication_city": "Tokyo",
            "publication_country": "Japan",
            "publish_image": False,
            "reference_url": f"https://ja.wikisource.org/wiki/{rec['title'].replace(' ', '_')}",
            "script": "Jpan",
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
            "ws_qlevel": rec["quality"],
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
