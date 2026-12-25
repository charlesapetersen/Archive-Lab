#!/usr/bin/env python3
"""Stage N340: 1954 Taiwan provincial & county election supervision statistical tables.

Source:
  臺灣省縣市選舉監察委員會, 《臺灣省第二屆臨時省議會議員各縣市縣市長選舉監察工作總報告》
  (General Report on Election Supervision for the 2nd Provisional Taiwan Provincial
  Assembly & County Magistrates / Mayors), November 1954.
  National Taiwan Library scan (臺灣政經資料庫 epli2014-bk-sd_0752_V4_19_1954),
  Public Domain on Wikimedia Commons:
    File:NTL-31111003609250 臺灣省第二屆臨時省議會議員各縣市縣市長選舉監察工作總報告.pdf
  Human-proofread (q=3) structured wikitable transcriptions on Chinese Wikisource:
    https://zh.wikisource.org/wiki/Index:NTL-31111003609250_臺灣省第二屆臨時省議會議員各縣市縣市長選舉監察工作總報告.pdf

12 visually inspected, crisp, unclipped, modern-watermark-free 1954 Traditional
Chinese (Hant) letterpress government statistical table pages covering all 6
numbered summary tables:
  - Table 1 (PDF pp. 11-12): 各縣市監察小組組織狀況簡表 (22 counties/cities + footnotes)
  - Table 2 (PDF p. 13): 各縣市監察小組舉行會議次數統計表 (two-panel side-by-side)
  - Table 3 (PDF pp. 23-24): 第二屆選舉日期一覽表 (with rowspan merged county cells)
  - Table 4 (PDF pp. 25-27): 候選人當選人及選舉人數 (multi-level colspan/rowspan)
  - Table 5 (PDF pp. 28-29): 投票所數暨監察工作人員數一覽表
  - Table 6 (PDF p. 30, rotated 90° CCW upright): 各縣市投票情形 (Arabic numerals & rates;
    faint red physical library stamp over blank header corner)
  - Table 7 (PDF p. 32, already upright landscape): 第二屆臨時省議會議員選舉概況表
    (24 rows x 26 columns, 3-level nested headers, Arabic numerals & percentages).

Diplomatic convention:
  - {{校|printed|corrected}} -> printed (what is actually inked on the page)
  - {{漏字|omitted}} -> "" (character physically omitted in the 1954 print)
  - {{UnO|char|code}} -> char (original Unicode character)
  - {{lsp|size|p1|p2|...}} -> p1+p2+... (letter-spacing formatting unwrapped)
  - {{多行合一|a|b}} -> "a b" (stacked dual-line header)
  - {{gap|...}}, {{Table alignment}}, {{nop}}, {{nopt}} -> ""
  - Table cells joined with " | "; rowspan/colspan preserved in tables.json.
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

STRATUM = "N340"
SOURCE = "zh-ntl-tw-1954-election-tables"
SELECTED_PAGES = [11, 12, 13, 23, 24, 25, 26, 27, 28, 29, 30, 32]
ROTATE_CCW_90 = {30}
PDF_SHA256 = "eaf996ebeece03bb1ccabe0a4d86b29aaa9d1b1e8f4e0b63f82e27ad7e733f19"
COMMONS_FILE = "NTL-31111003609250 臺灣省第二屆臨時省議會議員各縣市縣市長選舉監察工作總報告.pdf"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/8/85/"
    "NTL-31111003609250_%E8%87%BA%E7%81%A3%E7%9C%81%E7%AC%AC%E4%BA%8C%E5%B1%86"
    "%E8%87%A8%E6%99%82%E7%9C%81%E8%AD%B0%E6%9C%83%E8%AD%B0%E5%93%A1%E5%90%84"
    "%E7%B8%A3%E5%B8%82%E7%B8%A3%E5%B8%82%E9%95%B7%E9%81%B8%E8%88%89%E7%9B%A3"
    "%E5%AF%9F%E5%B7%A5%E4%BD%9C%E7%B8%BD%E5%A0%B1%E5%91%8A.pdf"
)
WORK_URL = (
    "https://zh.wikisource.org/wiki/"
    "Index:NTL-31111003609250_%E8%87%BA%E7%81%A3%E7%9C%81%E7%AC%AC%E4%BA%8C%E5%B1%86"
    "%E8%87%A8%E6%99%82%E7%9C%81%E8%AD%B0%E6%9C%83%E8%AD%B0%E5%93%A1%E5%90%84"
    "%E7%B8%A3%E5%B8%82%E7%B8%A3%E5%B8%82%E9%95%B7%E9%81%B8%E8%88%89%E7%9B%A3"
    "%E5%AF%9F%E5%B7%A5%E4%BD%9C%E7%B8%BD%E5%A0%B1%E5%91%8A.pdf"
)
DEFAULT_RAW = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-zh-ntl-tw-1954-tables"
)
DEFAULT_STAGE = DEFAULT_RAW / "stage"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _unwrap_simple_templates(text: str) -> str:
    """Iteratively unwrap Chinese Wikisource formatting & diplomatic templates."""
    for _ in range(10):
        prev = text
        # Zero-output formatting templates
        text = re.sub(r"\{\{\s*(?:Table alignment|nop|nopt)\s*\}\}", "", text, flags=re.I)
        text = re.sub(r"\{\{\s*gap(?:\|[^{}]*)?\}\}", "", text, flags=re.I)
        # {{漏字|missing}} -> omitted in physical print
        text = re.sub(r"\{\{\s*漏字\s*\|[^{}]*\}\}", "", text)
        # {{校|printed|corrected}} -> printed (diplomatic)
        text = re.sub(
            r"\{\{\s*校\s*\|([^{}|]*)\|[^{}]*\}\}",
            lambda m: m.group(1),
            text,
        )
        # {{UnO|char|code}} -> char
        text = re.sub(
            r"\{\{\s*UnO\s*\|([^{}|]*)(?:\|[^{}]*)?\}\}",
            lambda m: m.group(1),
            text,
        )
        # {{lsp|width|p1|p2|...}} -> concatenation of p1, p2, ...
        text = re.sub(
            r"\{\{\s*lsp\s*\|[^{}|]*\|([^{}]*)\}\}",
            lambda m: "".join(part for part in m.group(1).split("|")),
            text,
        )
        # {{多行合一|a|b}} -> "a b"
        text = re.sub(
            r"\{\{\s*多行合一\s*\|([^{}|]*)\|([^{}]*)\}\}",
            lambda m: f"{m.group(1).strip()} {m.group(2).strip()}",
            text,
        )
        # {{right|text}} -> text
        text = re.sub(
            r"\{\{\s*right\s*\|([^{}]*)\}\}",
            lambda m: m.group(1).strip(),
            text,
            flags=re.I,
        )
        # {{hin|indent|[ml=...|]text}} -> last positional arg
        text = re.sub(
            r"\{\{\s*hin\s*\|([^{}]*)\}\}",
            lambda m: [p for p in m.group(1).split("|") if not p.strip().startswith("ml=")][-1],
            text,
            flags=re.I,
        )
        if text == prev:
            break
    return text


def clean_inline(text: str) -> str:
    """Resolve inline Chinese Wikisource markup diplomatically."""
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = _unwrap_simple_templates(text)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"</?(?:div|span|center|p|small|big|sub|sup)\b[^>]*>", "", text, flags=re.I)
    text = text.replace("'''", "").replace("''", "")
    text = html.unescape(text)
    text = text.replace("\u00a0", " ")
    # Keep CJK Compatibility Ideographs readable consistently while avoiding unwanted NFKC changes
    # (note &#x2F9D7; is visually identical to 起 in the 1954 print).
    text = text.replace("\U0002f9d7", "起")
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[ \t\u3000]+", " ", text)
    text = text.lstrip(";").strip()
    return text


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
            # Protect pipes inside {{...}} templates before splitting cells on || / !!
            depth = 0
            parts: list[str] = []
            buf: list[str] = []
            i = 0
            while i < len(content):
                if content[i : i + 2] == "{{":
                    depth += 1
                    buf.append("{{")
                    i += 2
                elif content[i : i + 2] == "}}":
                    depth = max(0, depth - 1)
                    buf.append("}}")
                    i += 2
                elif depth == 0 and content[i : i + len(sep)] == sep:
                    parts.append("".join(buf))
                    buf = []
                    i += len(sep)
                else:
                    buf.append(content[i])
                    i += 1
            parts.append("".join(buf))

            for part in parts:
                part = part.strip()
                attrs = ""
                cell_text = part
                # Split attribute prefix on first top-level '|' (outside {{...}})
                d = 0
                split_idx = -1
                j = 0
                while j < len(part):
                    if part[j : j + 2] == "{{":
                        d += 1
                        j += 2
                    elif part[j : j + 2] == "}}":
                        d = max(0, d - 1)
                        j += 2
                    elif d == 0 and part[j] == "|":
                        split_idx = j
                        break
                    else:
                        j += 1
                if split_idx != -1:
                    left = part[:split_idx]
                    right = part[split_idx + 1 :]
                    if re.search(
                        r"\b(?:rowspan|colspan|style|align|valign|class|width)\s*=",
                        left,
                        flags=re.I,
                    ):
                        attrs = left
                        cell_text = right
                rs_m = re.search(r'rowspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                cs_m = re.search(r'colspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                current.append(
                    {
                        "text": clean_inline(cell_text),
                        "header": is_header,
                        "rowspan": int(rs_m.group(1)) if rs_m else 1,
                        "colspan": int(cs_m.group(1)) if cs_m else 1,
                    }
                )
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
    # Strip <noinclude> tags while preserving wikitable delimiters ({| / |})
    def _noinc_sub(m: re.Match) -> str:
        inner = m.group(1)
        inner = re.sub(r"<pagequality\b[^>]*/?>", "", inner, flags=re.I)
        inner = re.sub(r"\{\{\s*(?:Table alignment|nop|nopt)\s*\}\}", "", inner, flags=re.I)
        return inner if ("{|" in inner or "|}" in inner) else ""

    text = re.sub(r"<noinclude>(.*?)</noinclude>", _noinc_sub, wikitext, flags=re.S | re.I)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    # Close an unclosed wikitable when a page continues a table without <noinclude>|}</noinclude>
    if text.count("{|") > text.count("|}"):
        text = text.rstrip() + "\n|}"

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

    final = unicodedata.normalize("NFC", "\n".join(out_parts)).strip() + "\n"
    return final, tables_meta


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    pdf_path = raw_dir / "source.pdf"
    if not pdf_path.exists():
        raise FileNotFoundError(f"Missing {pdf_path}")
    actual_sha = sha256_bytes(pdf_path.read_bytes())
    assert actual_sha == PDF_SHA256, f"PDF SHA-256 mismatch: {actual_sha}"

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = stage_dir / "_tmp_render"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    all_tables: dict[str, list[dict]] = {}

    for p in SELECTED_PAGES:
        wt_path = raw_dir / "wikitext" / f"p{p:03d}.wikitext"
        meta_path = raw_dir / "wikitext" / f"p{p:03d}.meta.json"
        wikitext = wt_path.read_text(encoding="utf-8")
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        mq = re.search(r'pagequality level="(\d+)"', wikitext)
        qlevel = int(mq.group(1)) if mq else -1
        assert qlevel >= 3, f"Page {p} quality={qlevel} < 3"

        png_prefix = tmp_dir / f"p{p:03d}"
        subprocess.run(
            ["pdftoppm", "-png", "-r", "150", "-f", str(p), "-l", str(p), "-singlefile", str(pdf_path), str(png_prefix)],
            check=True,
        )
        png_path = png_prefix.with_suffix(".png")
        img = Image.open(png_path).convert("RGB")
        if p in ROTATE_CCW_90:
            img = img.transpose(Image.Transpose.ROTATE_90)
        # Keep portrait pages at max width 1280 and landscape pages up to 1920 wide
        max_dim = 1920 if img.width > img.height else 1800
        if img.width > img.height:
            if img.width > max_dim:
                scale = max_dim / img.width
                img = img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.LANCZOS)
        else:
            target_w = 1280
            if img.width > target_w:
                target_h = round(img.height * target_w / img.width)
                img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
            if max(img.size) > max_dim:
                scale = max_dim / max(img.size)
                img = img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.LANCZOS)

        page_id = f"{STRATUM}-p{p:03d}"
        jpg_path = pages_dir / f"{page_id}.jpg"
        txt_path = pages_dir / f"{page_id}.txt"
        img.save(jpg_path, format="JPEG", quality=92, optimize=False)
        img_bytes = jpg_path.read_bytes()

        truth_text, tables_meta = convert_page(wikitext)

        # Assert no leaked wiki/XML artifacts
        for bad in ("{{", "}}", "<ref", "<noinclude", "<pagequality", "class=", "style=", "rowspan", "colspan", "&#x"):
            assert bad not in truth_text, f"Leaked markup {bad!r} on page {p}:\n{truth_text[:400]}"
        assert len(tables_meta) >= 1, f"No wikitable parsed on page {p}"

        txt_path.write_text(truth_text, encoding="utf-8")
        txt_bytes = txt_path.read_bytes()
        all_tables[page_id] = tables_meta
        png_path.unlink()

        rows.append(
            {
                "collection": "Chinese Wikisource / Wikimedia Commons (National Taiwan Library PDF)",
                "commons_file": COMMONS_FILE,
                "contamination": "Pending CHURRO-DS audit (updated on freeze).",
                "convention": (
                    "Chinese Wikisource ProofreadPage q=3 diplomatic 1954 letterpress "
                    "wikitable transcriptions (table cells joined with ' | '; rowspan/colspan "
                    "preserved in tables.json; {{校|printed|corrected}} keeps printed text; "
                    "{{漏字|omitted}} dropped diplomatically; {{UnO|char|code}} keeps original "
                    "Unicode char; landscape p. 30 rotated 90 deg CCW upright)."
                ),
                "source_pdf_sha256": PDF_SHA256,
                "data_source": (
                    "臺灣省縣市選舉監察委員會, 《臺灣省第二屆臨時省議會議員各縣市縣市長選舉監察工作總報告》 "
                    "(Taipei, Nov. 1954; National Taiwan Library Public Domain scan). "
                    "Ground truth extracted deterministically by n340_zh_ntl_tw_1954_tables.py "
                    f"from Chinese Wikisource ProofreadPage q={qlevel} revision {meta['revid']}."
                ),
                "document_date": "1954",
                "document_type": (
                    "Printed government election supervision statistical tables "
                    "(vertical Traditional Chinese tables with Chinese numerals and landscape "
                    "Arabic-numeral statistical summary sheets)"
                ),
                "era": "1954 postwar Taiwan (official provincial election supervision report)",
                "era_bucket": "1950_1979",
                "height": img.height,
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": COMMONS_URL,
                "item_url": WORK_URL,
                "kind": (
                    "Mid-20th-century printed Traditional Chinese election statistical tables "
                    "(vertical CJK & landscape Arabic-numeral layouts, 1954)"
                ),
                "language": "Traditional Chinese",
                "licence": "Public Domain (1954 Taiwan government report; zh.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "page_id": page_id,
                "pdf_page": p,
                "publication_city": "Taipei",
                "publication_country": "Taiwan",
                "publish_image": False,
                "reference_url": f"https://zh.wikisource.org/wiki/Page:{COMMONS_FILE.replace(' ', '_')}/{p}",
                "script": "Hant",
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
                "ws_qlevel": qlevel,
                "ws_revid": meta["revid"],
                "ws_user": meta["user"],
            }
        )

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
