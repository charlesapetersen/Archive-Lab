#!/usr/bin/env python3
"""Deterministic extractor & stager for N439: Jiangnan/Wu Sin Wenz (1930s) tables.

Source:
  胡繩 (Hu Zen / Hu Sheng, ed.), 《江南話新文字概論》
  (*Konqnonho Sin Venz Kelen / Giangnanxua Sin Wenz Gailun*),
  天馬書店 (T'ien-mo Swtien), Republican era (1930s), CADAL 07014698
  (Fudan University scan; Public Domain `PD-old` on Wikimedia Commons):
  `File:CADAL07014698 江南話新概說.djvu`
  (117 pp., 3,256,223 B, SHA-1 `67c2f16989d28f16e8a4b1d13474e4cbaa609c5a`,
  publish_image=false conservatively).

Ground truth:
  Chinese Wikisource (`zh.wikisource.org`) ProofreadPage q=3 (human-proofread)
  bilingual Traditional Chinese (Hant) + Latinxua Sin Wenz (Latn) tabular pages:
  - 6-column consonant alphabet tables (DjVu pp. 44-45)
  - 3-column diphthong / nasal / checked-tone vowel tables with rowspan (pp. 51-54, 56)
  - 4-to-9-column fully ruled syllabary matrix tables (`拼音表一/二/四/六`, pp. 75-79)

Diplomatic convention (matching N340):
  - `{{校|printed|corrected}}` -> `printed` (what is inked on the page)
  - `{{參|printed|note}}` -> `printed`
  - `{{*|text}}` -> `text`
  - `{{visible anchor|text}}` -> `text`
  - `{{nop}}`, `{{nopt}}`, `<noinclude>...</noinclude>`, `<references />` stripped
  - Structured row/cell/span sidecar saved alongside as `tables.json`.

Second Traditional Chinese (`Hant`) historical printed tabular cluster for
tier4:tables-ledgers (ArchiveOCR-Index Cat 3), completing the 2-cluster script
cap alongside N340 (1954 Taiwan election supervision statistical tables).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import pathlib
import re
import subprocess
import unicodedata
import urllib.parse
from PIL import Image

STRATUM = "N439"
SOURCE_ID = "zh-jiangnan-sinwenz-tables"
COMMONS_FILE = "CADAL07014698 江南話新概說.djvu"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/e/e7/"
    "CADAL07014698_%E6%B1%9F%E5%8D%97%E8%A9%B1%E6%96%B0%E6%A6%82%E8%AA%AA.djvu"
)
REFERENCE_INDEX_URL = (
    "https://zh.wikisource.org/wiki/Index:"
    + urllib.parse.quote(COMMONS_FILE.replace(" ", "_"))
)
EXPECTED_DJVU_SIZE = 3256223
EXPECTED_DJVU_SHA1 = "67c2f16989d28f16e8a4b1d13474e4cbaa609c5a"

DEFAULT_CACHE_DIR = pathlib.Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-zh-jiangnan-sinwenz-tables"
    )
)
DEFAULT_STAGE_DIR = DEFAULT_CACHE_DIR / "stage_N439"

# 12 visually inspected, crisp, unclipped, watermark-free q=3 proofread pages:
# (djvu_page, book_page, kind)
PAGES: list[tuple[int, str, str]] = [
    (44, "43", "6-column bilingual Wu/Jiangnan consonant alphabet table (U, Y, B-Nq)"),
    (45, "44", "6-column bilingual Wu/Jiangnan consonant alphabet table (P-Z) with note"),
    (51, "50", "3-column bilingual diphthong table with rowspan headers"),
    (52, "51", "Linguistic note + 3-column nasal vowel table with rowspan headers"),
    (53, "52", "3-column nasal vowel table continued with rowspan headers"),
    (54, "53", "3-column nasal vowel table continued with rowspan headers"),
    (56, "55", "3-column checked-tone vowel table with rowspan headers + note"),
    (75, "74", "7-column x 21-row ruled syllabary matrix table (拼音表一)"),
    (76, "75", "9-column ruled syllabary matrix tables (拼音表一 cont. + 拼音表二) with footnotes"),
    (77, "76", "9-column x 11-row ruled syllabary matrix table (拼音表二 cont.) with footnotes"),
    (78, "77", "4-column x 20-row ruled syllabary matrix table (拼音表四)"),
    (79, "78", "4-column ruled syllabary matrix tables (拼音表四 cont. + 拼音表六) with footnote"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha1_bytes(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def _clean_inline(text: str) -> str:
    # Unwrap templates deterministically (diplomatic: printed text first arg)
    text = re.sub(r"\{\{\*\|([^}|]+)\}\}", r"\1", text)
    text = re.sub(r"\{\{visible anchor\|([^}|]+)\}\}", r"\1", text)
    text = re.sub(r"\{\{校\|([^}|]*)\|[^}]*\}\}", r"\1", text)
    text = re.sub(r"\{\{參\|([^}|]*)\|[^}]*\}\}", r"\1", text)
    text = re.sub(r"\{\{(?:nop|nopt)\}\}", "", text, flags=re.IGNORECASE)
    # Remove wikilinks if any
    text = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    # Remove HTML formatting / refs wrappers keeping text
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<references\s*/?>", "", text, flags=re.IGNORECASE)
    text = re.sub(r"<ref[^>]*>(.*?)</ref>", r" [\1]", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"</?(?:h\d|span|div|center|small|big|b|i|u)[^>]*>", "", text, flags=re.IGNORECASE)
    # Strip wiki bold/italic markers
    text = text.replace("'''", "").replace("''", "")
    text = html.unescape(text)
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[ \t\r\n]+", " ", text).strip()
    return text


def _split_attr_cell(raw_cell: str) -> tuple[dict[str, int], str]:
    spans: dict[str, int] = {}
    body = raw_cell.strip()
    if "|" in body and re.match(r'^(?:rowspan|colspan|style|class|align)\b', body, re.IGNORECASE):
        attr_part, body = body.split("|", 1)
        for m in re.finditer(r'(rowspan|colspan)\s*=\s*"?(\d+)"?', attr_part, re.IGNORECASE):
            spans[m.group(1).lower()] = int(m.group(2))
    return spans, _clean_inline(body)


def parse_wikitext_page(wikitext: str) -> tuple[str, list[dict]]:
    # Preserve opening table marker if Wikisource placed it inside <noinclude>
    header_match = re.search(r"<noinclude>(.*?)</noinclude>", wikitext, flags=re.DOTALL)
    opening_table = ""
    if header_match:
        hm = re.search(r"(\{\|[^\n]*)", header_match.group(1))
        if hm:
            opening_table = hm.group(1) + "\n"

    # Strip all <noinclude>...</noinclude> blocks
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL)
    body = opening_table + body
    # Collapse multi-line <ref>...</ref> blocks before line-by-line table parsing
    # (bounded so an unclosed <ref> in Wikisource never eats across a table)
    body = re.sub(
        r"<ref[^>]*>([^<{|}]*?)</ref>",
        lambda m: " [" + re.sub(r"\s+", " ", m.group(1)).strip() + "]",
        body,
        flags=re.DOTALL | re.IGNORECASE,
    )
    # Remove any leaked trailing table closer without opening
    body = body.replace("<references />", "")

    lines_out: list[str] = []
    tables_meta: list[dict] = []

    in_table = False
    cur_table: dict | None = None
    cur_row: list[dict] = []

    def flush_row() -> None:
        nonlocal cur_row
        if cur_row and cur_table is not None:
            cur_table["rows"].append(cur_row)
            row_txt = " | ".join(c["text"] for c in cur_row if c["text"])
            if row_txt:
                lines_out.append(row_txt)
        cur_row = []

    for raw_line in body.splitlines():
        s = raw_line.strip()
        if not s:
            continue
        if s.startswith("{|"):
            in_table = True
            cur_table = {"caption": "", "rows": []}
            cur_row = []
            continue
        if in_table and s.startswith("|}"):
            flush_row()
            if cur_table is not None:
                tables_meta.append(cur_table)
            in_table = False
            cur_table = None
            continue
        if in_table:
            if s.startswith("|+"):
                cap = _clean_inline(s[2:])
                if cur_table is not None:
                    cur_table["caption"] = cap
                if cap:
                    lines_out.append(cap)
                continue
            if s.startswith("|-"):
                flush_row()
                continue
            if s.startswith("!"):
                parts = re.split(r"!!|\|\|", s[1:])
                for pt in parts:
                    spans, txt = _split_attr_cell(pt)
                    cur_row.append({"header": True, "text": txt, **spans})
                continue
            if s.startswith("|"):
                parts = s[1:].split("||")
                for pt in parts:
                    # Handle odd-pipe empty-cell typos in MediaWiki wikitext (e.g. ||||foo)
                    cleaned_pt = pt.lstrip("|")
                    spans, txt = _split_attr_cell(cleaned_pt)
                    cur_row.append({"header": False, "text": txt, **spans})
                continue
            # Continuation line inside a cell (e.g. multi-line <ref>)
            if cur_row:
                cont = _clean_inline(s)
                if cont:
                    cur_row[-1]["text"] = (cur_row[-1]["text"] + " " + cont).strip()
            continue

        # Outside table (prose/headings/notes)
        cleaned = _clean_inline(s)
        if cleaned:
            lines_out.append(cleaned)

    if in_table:
        flush_row()
        if cur_table is not None:
            tables_meta.append(cur_table)

    # Second pass: finalize any remaining <ref> text inside table cells
    for t in tables_meta:
        for r in t["rows"]:
            for c in r:
                c["text"] = unicodedata.normalize("NFC", c["text"].strip())

    # Verify zero leaked wiki/XML markup
    plain = "\n".join(lines_out)
    # Remove any stray unmatched </ref> or <ref> tags that spanned lines
    plain = re.sub(r"<ref[^>]*>", " [", plain, flags=re.IGNORECASE)
    plain = re.sub(r"</ref>", "]", plain, flags=re.IGNORECASE)
    plain = re.sub(r"[ \t]+\n", "\n", plain)
    plain = re.sub(r"\n{3,}", "\n\n", plain).strip() + "\n"

    for bad in ("<noinclude", "<pagequality", "{{", "}}", "{|", "|}"):
        if bad in plain:
            raise ValueError(f"Leaked markup {bad!r} in parsed text: {plain[:200]}")

    return plain, tables_meta


def render_djvu_page(djvu_path: pathlib.Path, page_num: int, out_png: pathlib.Path) -> tuple[int, int]:
    tmp_tiff = out_png.with_suffix(".tiff")
    subprocess.run(
        ["ddjvu", "-format=tiff", f"-page={page_num}", str(djvu_path), str(tmp_tiff)],
        check=True,
    )
    with Image.open(tmp_tiff) as im:
        rgb = im.convert("RGB")
        # Resize deterministically to 1600 px width (matching N425) for crisp OCR & compact storage
        if rgb.width > 1600:
            new_h = round(rgb.height * (1600 / rgb.width))
            rgb = rgb.resize((1600, new_h), Image.Resampling.LANCZOS)
        rgb.save(out_png, format="PNG", optimize=True)
        w, h = rgb.size
    tmp_tiff.unlink(missing_ok=True)
    return w, h


def build(cache_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    djvu_path = cache_dir / "source.djvu"
    ws_dir = cache_dir / "wikisource"
    raw_bytes = djvu_path.read_bytes()
    got_sha1 = sha1_bytes(raw_bytes)
    if len(raw_bytes) != EXPECTED_DJVU_SIZE or got_sha1 != EXPECTED_DJVU_SHA1:
        raise ValueError(
            f"DjVu mismatch: size={len(raw_bytes)} (expected {EXPECTED_DJVU_SIZE}), "
            f"sha1={got_sha1} (expected {EXPECTED_DJVU_SHA1})"
        )
    djvu_sha256 = sha256_bytes(raw_bytes)

    pages_out = stage_dir / "pages"
    pages_out.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    tables_sidecar: dict[str, list[dict]] = {}
    total_chars = 0
    total_rows = 0
    total_cells = 0

    for djvu_page, book_page, kind in PAGES:
        ws_json_path = ws_dir / f"p{djvu_page:03d}.json"
        ws_raw = ws_json_path.read_bytes()
        ws_meta = json.loads(ws_raw.decode("utf-8"))
        if ws_meta.get("quality") not in (3, 4):
            raise ValueError(f"p{djvu_page:03d} quality={ws_meta.get('quality')} is not q=3/4")

        truth_text, tables_meta = parse_wikitext_page(ws_meta["wikitext"])
        stem = f"{SOURCE_ID}__p{djvu_page:03d}"
        png_path = pages_out / f"{stem}.png"
        txt_path = pages_out / f"{stem}.txt"

        w, h = render_djvu_page(djvu_path, djvu_page, png_path)
        truth_bytes = truth_text.encode("utf-8")
        txt_path.write_bytes(truth_bytes)

        t_rows = sum(len(t["rows"]) for t in tables_meta)
        t_cells = sum(len(r) for t in tables_meta for r in t["rows"])
        total_chars += len(truth_text)
        total_rows += t_rows
        total_cells += t_cells
        tables_sidecar[f"p{djvu_page:03d}"] = tables_meta

        row = {
            "stratum": STRATUM,
            "source": SOURCE_ID,
            "page_id": f"p{djvu_page:03d}",
            "source_page": djvu_page,
            "source_reference": f"{COMMONS_FILE}, DjVu p. {djvu_page} (book p. {book_page}): {kind}",
            "collection": "Chinese Wikisource / Wikimedia Commons (CADAL 07014698, Fudan University)",
            "commons_file": COMMONS_FILE,
            "data_source": (
                "胡繩 (Hu Zen, ed.), 江南話新文字概論 (天馬書店 T'ien-mo Swtien, 1930s, "
                "CADAL 07014698, Public Domain). Extracted deterministically by "
                "n439_zh_jiangnan_sinwenz_tables.py from zh.wikisource.org ProofreadPage q=3."
            ),
            "document_date": "1930s (Republican era, undated imprint)",
            "document_type": "print",
            "era": "Republican-era Chinese letterpress (1930s)",
            "era_bucket": "1900_1949",
            "kind": kind,
            "language": "Traditional Chinese",
            "script": "Hant",
            "track": "tables-ledgers",
            "publication_city": "Shanghai",
            "publication_country": "China",
            "convention": (
                "zh.wikisource ProofreadPage q=3 (human-proofread) bilingual Traditional Chinese (Hant) "
                "+ Latinxua Sin Wenz (Latn) tabular pages. Diplomatic convention (matching N340): "
                "{{校|printed|corrected}} and {{參|printed|note}} expand to printed; {{*|text}} unwraps to text; "
                "<noinclude>, {{nop}}, {{nopt}}, <references /> stripped; HTML entities decoded; Unicode NFC. "
                "Structured row/cell/span sidecar saved alongside as tables.json."
            ),
            "contamination": (
                "Publicly hosted DjVu on Wikimedia Commons (CADAL 07014698) and proofread text on "
                "zh.wikisource.org. Verified via pinned CHURRO-DS cbeaba69 audit (N439-churro-audit.json). "
                "Images kept outside git (publish_image=false conservatively)."
            ),
            "licence": "Public domain (PD-old on Wikimedia Commons; zh.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "publish_image": False,
            "item_url": REFERENCE_INDEX_URL,
            "image_url": COMMONS_URL,
            "reference_url": f"https://zh.wikisource.org/wiki/Special:PermanentLink/{ws_meta['revid']}",
            "source_pdf_sha256": djvu_sha256,
            "source_raw_sha1": EXPECTED_DJVU_SHA1,
            "reference_sha256": sha256_bytes(ws_raw),
            "ws_revid": ws_meta["revid"],
            "ws_qlevel": ws_meta["quality"],
            "ws_user": ws_meta.get("user", ""),
            "width": w,
            "height": h,
            "image": f"pages/{stem}.png",
            "truth": f"pages/{stem}.txt",
            "image_sha256": sha256_bytes(png_path.read_bytes()),
            "truth_chars": len(truth_text),
            "truth_lines": len(truth_text.splitlines()),
            "truth_sha256": sha256_bytes(truth_bytes),
            "table_count": len(tables_meta),
            "table_rows_total": t_rows,
            "table_cells_total": t_cells,
            "gt_origin": "external-human-unreviewed",
        }
        rows.append(row)

    tables_path = stage_dir / "tables.json"
    tables_bytes = (
        json.dumps(tables_sidecar, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    ).encode("utf-8")
    tables_path.write_bytes(tables_bytes)

    manifest_path = stage_dir / "source-pairs.jsonl"
    manifest_bytes = "".join(
        json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows
    ).encode("utf-8")
    manifest_path.write_bytes(manifest_bytes)

    print(
        f"Staged {STRATUM} ({len(rows)}p, {total_rows} rows, {total_cells} cells, "
        f"{total_chars} chars) -> {stage_dir}\n"
        f"  tables.json SHA-256:        {sha256_bytes(tables_bytes)}\n"
        f"  source-pairs.jsonl SHA-256: {sha256_bytes(manifest_bytes)}"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cache-dir", type=pathlib.Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    build(args.cache_dir, args.stage_dir)


if __name__ == "__main__":
    main()
