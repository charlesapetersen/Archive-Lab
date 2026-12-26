#!/usr/bin/env python3
"""Deterministic extractor & stager for N446: Soviet Armenian Encyclopedia Vol. 10 (1984) tables.

Source:
  *Հայկական Սովետական Հանրագիտարան* (*Soviet Armenian Encyclopedia*), Vol. 10 (Ռուսամ-ՍՍՀՄ),
  Armenian SSR Academy of Sciences / Chief Editorial Board of the Armenian Encyclopedia,
  Yerevan, 1984 (ed. V. H. Hambardzumyan, M. V. Arzumanyan).
  Wikimedia Commons (CC BY-SA 3.0, released by the Armenian Encyclopedia publishing house):
  `File:Հայկական Սովետական Հանրագիտարան (Soviet Armenian Encyclopedia) 10.djvu`
  (736 pp., 4696x5796 native, 64,526,877 B,
  SHA-1 `f850b3fa57accd3c8ca3cdba279ac8378b443dcb`,
  publish_image=false conservatively).

Ground truth:
  Armenian Wikisource ProofreadPage verbatim text & wikitables for 12 visually inspected,
  crisp, unclipped, watermark-free pages (4 q=4 double-human-validated + 8 q=3 proofread):
  - p542 (q=3): Communist Party of the Soviet Union membership table (1917-1983)
  - p552 (q=3): USSR & union republic population (1940/1983), natural movement & birth rates (3 tables)
  - p553 (q=3): Natural growth, sex ratio, class composition & population density (4 tables)
  - p555 (q=3): 1979 USSR Census nationality composition (105 rows)
  - p557-p560 (q=3): USSR administrative-territorial division, area & population (Jan 1, 1983; 4-page table)
  - p682 (q=4): Publishing output (books, periodicals, newspapers) by union republic (1940/1960/1982)
  - p719 (q=4): Uzbek SSR industrial output, crop sown area, livestock & animal products (4 tables)
  - p720 (q=4): Kazakh SSR industrial output, crop sown area/harvest & livestock (3 tables)
  - p723 (q=4): Lithuanian SSR industrial output & crop sown area/gross harvest (2 tables)

Second Armenian (`Armn`) tabular cluster for `tier4:tables-ledgers` (ArchiveOCR-Index Cat 3),
completing the 2-cluster Armn cap alongside N419 (1912-1920 Pan-Armenian Consultations).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from html import unescape
from pathlib import Path

from PIL import Image

DEFAULT_CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-acq1-hy-sae10-tables"
    )
)
DEFAULT_STAGE_DIR = DEFAULT_CACHE_DIR / "stage_N446"

STRATUM = "N446"
SOURCE = "hy-sae10-1984-tables"
CLUSTER_ID = "hy-sae10-1984-tables"
WORK_TITLE = (
    "Հայկական Սովետական Հանրագիտարան, հատոր 10 (Ռուսամ-ՍՍՀՄ) "
    "(Soviet Armenian Encyclopedia, Vol. 10, Yerevan, 1984)"
)
COMMONS_FILE = "Հայկական Սովետական Հանրագիտարան (Soviet Armenian Encyclopedia) 10.djvu"
COMMONS_SHA1 = "f850b3fa57accd3c8ca3cdba279ac8378b443dcb"
ITEM_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:%D5%80%D5%A1%D5%B5%D5%AF%D5%A1%D5%AF%D5%A1%D5%B6_%D5%8D%D5%B8%D5%BE%D5%A5%D5%BF%D5%A1%D5%AF%D5%A1%D5%B6_"
    "%D5%80%D5%A1%D5%B6%D6%80%D5%A1%D5%A3%D5%AB%D5%BF%D5%A1%D6%80%D5%A1%D5%B6_%28Soviet_Armenian_Encyclopedia%29_10.djvu"
)
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/0/0b/"
    "%D5%80%D5%A1%D5%B5%D5%AF%D5%A1%D5%AF%D5%A1%D5%B6_%D5%8D%D5%B8%D5%BE%D5%A5%D5%BF%D5%A1%D5%AF%D5%A1%D5%B6_"
    "%D5%80%D5%A1%D5%B6%D6%80%D5%A1%D5%A3%D5%AB%D5%BF%D5%A1%D6%80%D5%A1%D5%B6_%28Soviet_Armenian_Encyclopedia%29_10.djvu"
)

SELECTED_PAGES: list[int] = [542, 552, 553, 555, 557, 558, 559, 560, 682, 719, 720, 723]

NOINCLUDE_RE = re.compile(r"<noinclude>.*?</noinclude>", re.S | re.I)
QUALITY_RE = re.compile(r'<pagequality\s+level="(\d)"(?:\s+user="([^"]*)")?')
SECTION_RE = re.compile(r"<section\b[^>]*/?>", re.I)
REF_TAG_RE = re.compile(r"<ref\b[^>]*>(.*?)</ref>", re.S | re.I)
REF_SELF_RE = re.compile(r"<ref\b[^>]*/>", re.I)
NOWIKI_RE = re.compile(r"</?nowiki\s*/?>", re.I)
ARTICLE_FOOTER_RE = re.compile(r"</?(?:article|footer)\b[^>]*>", re.I)
X_LARGER_RE = re.compile(r"\{\{x-larger\|([^{}]*)\}\}", re.I)
WS_RE = re.compile(r"[ \t\u00a0\u2009\u202f]+")
ATTR_RE = re.compile(r"^(?:style|width|height|align|valign|colspan|rowspan|class|scope)\s*=", re.I)
SPAN_RE = re.compile(r'\b(colspan|rowspan)\s*=\s*"?(\d+)"?', re.I)
TABLE_RE = re.compile(r"(^[ \t]*\{\|.*?^[ \t]*\|\})", re.S | re.M)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_inline(text: str) -> str:
    text = unescape(text)
    text = SECTION_RE.sub("", text)
    text = REF_SELF_RE.sub("", text)
    text = REF_TAG_RE.sub(lambda m: f" ({m.group(1).strip()})" if m.group(1).strip() else "", text)
    text = NOWIKI_RE.sub("", text)
    text = ARTICLE_FOOTER_RE.sub("", text)
    text = X_LARGER_RE.sub(r"\1", text)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"'''?", "", text)
    text = re.sub(r"={2,}\s*(.*?)\s*={2,}", r"\1", text)
    text = WS_RE.sub(" ", text).strip()
    return unicodedata.normalize("NFC", text)


def parse_cell(raw_cell: str) -> tuple[str, int, int]:
    colspan = 1
    rowspan = 1
    text = raw_cell.strip()
    if "|" in text:
        left, right = text.split("|", 1)
        if ATTR_RE.search(left.strip()):
            for k, v in SPAN_RE.findall(left):
                if k.lower() == "colspan":
                    colspan = int(v)
                else:
                    rowspan = int(v)
            text = right.strip()
    return clean_inline(text), colspan, rowspan


def parse_wikitable_block(block: str, table_index: int) -> tuple[list[str], dict]:
    inner = block.strip()
    if inner.endswith("|}"):
        inner = inner[:-2]

    caption = ""
    rows_struct: list[dict] = []
    lines_out: list[str] = []

    raw_rows = re.split(r"^\s*\|-\s*$", inner, flags=re.M)
    for rblock in raw_rows:
        rblock = rblock.strip()
        if not rblock:
            continue
        cells_raw: list[str] = []
        for ln in rblock.splitlines():
            s = ln.strip()
            if not s or s.startswith("{|"):
                continue
            if s.startswith("|+"):
                cap = clean_inline(s[2:].strip())
                if cap:
                    caption = cap
                    lines_out.append(cap)
                continue
            if s.startswith("!"):
                parts = re.split(r"!!|\|\|", s[1:])
                cells_raw.extend(parts)
            elif s.startswith("|"):
                parts = re.split(r"\|\|", s[1:])
                cells_raw.extend(parts)
            else:
                if cells_raw:
                    cells_raw[-1] += " " + s
                else:
                    cells_raw.append(s)

        parsed_cells = []
        texts = []
        for c in cells_raw:
            t, cs, rs = parse_cell(c)
            if not t:
                continue
            parsed_cells.append({"text": t, "colspan": cs, "rowspan": rs})
            texts.append(t)

        if not texts:
            continue

        rows_struct.append({
            "cells": parsed_cells,
            "is_annotation": any(c["colspan"] >= 3 for c in parsed_cells),
        })
        lines_out.append(" | ".join(texts))

    table_obj = {
        "table_index": table_index,
        "caption": caption,
        "row_count": len(rows_struct),
        "rows": [[c["text"] for c in r["cells"]] for r in rows_struct],
        "structured_rows": rows_struct,
    }
    return lines_out, table_obj


def parse_wikitext_to_text_and_tables(raw: str, page_num: int) -> tuple[str, list[dict], int, str]:
    m = QUALITY_RE.search(raw)
    if not m or int(m.group(1)) < 3:
        raise ValueError(f"Page {page_num} is not ProofreadPage quality >= 3: {m}")
    quality = int(m.group(1))
    validator = m.group(2) or ""

    body = NOINCLUDE_RE.sub("", raw)
    body = SECTION_RE.sub("", body)

    lines_out: list[str] = []
    tables: list[dict] = []
    pos = 0
    for match in TABLE_RE.finditer(body):
        between = body[pos:match.start()].strip()
        if between:
            for ln in between.splitlines():
                c = clean_inline(ln)
                if c:
                    lines_out.append(c)
        t_lines, t_obj = parse_wikitable_block(match.group(1), len(tables))
        if t_obj["row_count"] > 0:
            tables.append(t_obj)
            lines_out.extend(t_lines)
        pos = match.end()

    tail = body[pos:].strip()
    if tail:
        for ln in tail.splitlines():
            c = clean_inline(ln)
            if c:
                lines_out.append(c)

    if not tables:
        raise ValueError(f"Page {page_num} produced 0 tables")

    gt_text = "\n".join(lines_out) + "\n"
    for bad in ("{{", "}}", "{|", "|}", "<section", "<ref", "</ref", "<noinclude", "<nowiki"):
        if bad in gt_text:
            raise ValueError(f"Page {page_num} leaked markup {bad!r} in GT text: {gt_text[:250]}")

    return gt_text, tables, quality, validator


def render_djvu_page(djvu_path: Path, page_num: int, out_png: Path, max_w: int = 1600, max_h: int = 2000) -> tuple[int, int]:
    """Render DjVu page to clean RGB PNG preserving aspect ratio."""
    with tempfile.TemporaryDirectory(prefix="n446_render_") as tmp:
        ppm_path = Path(tmp) / f"p{page_num}.ppm"
        subprocess.run(
            ["ddjvu", "-format=ppm", f"-page={page_num}", f"-size={max_w}x{max_h}", str(djvu_path), str(ppm_path)],
            check=True,
        )
        with Image.open(ppm_path) as im:
            rgb = im.convert("RGB")
            rgb.save(out_png, format="PNG", optimize=True)
            return rgb.size


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--djvu", type=Path, default=DEFAULT_CACHE_DIR / "sae_vol10.djvu")
    ap.add_argument("--gt-json", type=Path, default=DEFAULT_CACHE_DIR / "ws_gt_pages.json")
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    ap.add_argument("--max-w", type=int, default=1600)
    ap.add_argument("--max-h", type=int, default=2000)
    args = ap.parse_args()

    if not args.djvu.exists():
        raise FileNotFoundError(args.djvu)
    if not args.gt_json.exists():
        raise FileNotFoundError(args.gt_json)

    djvu_sha = sha256_file(args.djvu)
    gt_json_sha = sha256_file(args.gt_json)
    script_sha = sha256_file(Path(__file__).resolve())

    gt_data = json.loads(args.gt_json.read_text(encoding="utf-8"))

    if args.stage_dir.exists():
        shutil.rmtree(args.stage_dir)
    pages_dir = args.stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    source_pairs: list[dict] = []
    all_tables: dict[str, list[dict]] = {}
    total_chars = total_lines = armenian_chars = digit_chars = 0
    total_tables = total_rows = total_cells = 0

    for num in SELECTED_PAGES:
        pg = gt_data[str(num)]
        gt_text, tables, quality, validator = parse_wikitext_to_text_and_tables(pg["wikitext"], num)

        pid = f"{STRATUM}-p{num:03d}"
        img_path = pages_dir / f"{pid}.png"
        gt_path = pages_dir / f"{pid}.txt"

        w, h = render_djvu_page(args.djvu, num, img_path, max_w=args.max_w, max_h=args.max_h)
        gt_bytes = gt_text.encode("utf-8")
        gt_path.write_bytes(gt_bytes)
        img_sha = sha256_file(img_path)
        truth_sha = sha256_bytes(gt_bytes)

        n_chars = len(gt_text)
        n_lines = len([ln for ln in gt_text.splitlines() if ln.strip()])
        n_armn = len(re.findall(r"[\u0530-\u058F\uFB13-\uFB17]", gt_text))
        n_digits = len(re.findall(r"[0-9]", gt_text))
        n_rows = sum(t["row_count"] for t in tables)
        n_cells = sum(len([c for c in r if c]) for t in tables for r in t["rows"])

        total_chars += n_chars
        total_lines += n_lines
        armenian_chars += n_armn
        digit_chars += n_digits
        total_tables += len(tables)
        total_rows += n_rows
        total_cells += n_cells
        all_tables[pid] = tables

        title_enc = pg["title"].replace(" ", "_")
        source_pairs.append({
            "stratum": STRATUM,
            "cluster_id": CLUSTER_ID,
            "source": SOURCE,
            "page_id": pid,
            "source_page": num,
            "source_reference": f"{pg['title']} (DjVu p.{num})",
            "source_metadata_sha256": gt_json_sha,
            "source_archive_sha256": djvu_sha,
            "collection": WORK_TITLE,
            "language": "Armenian",
            "script": "Armn",
            "era": "Late 20th century (1984)",
            "document_date": "1984",
            "document_type": "census, demographic, administrative, publishing & industrial statistical tables",
            "publication_city": "Yerevan",
            "publication_country": "Armenian SSR (USSR / Armenia)",
            "kind": "Printed 1984 Armenian encyclopedia census, administrative-territorial, publishing & economic statistical tables with rotated headers and curly-brace row groupings",
            "item_url": f"{ITEM_URL}#page={num}",
            "image_url": IMAGE_URL,
            "reference_url": f"https://hy.wikisource.org/wiki/{title_enc}",
            "reference_quality": quality,
            "ws_revid": pg["revid"],
            "ws_user": validator or pg["user"],
            "licence": (
                "1984 print & scan: CC BY-SA 3.0 (Armenian Encyclopedia publishing house via Wikimedia Commons "
                f"File:{COMMONS_FILE}). Transcription: Armenian Wikisource, CC BY-SA 4.0."
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "convention": (
                "Armenian Wikisource ProofreadPage verbatim wikitables and surrounding encyclopedia text "
                "(4 q=4 validated, 8 q=3 proofread; table cells joined by ' | '; captions retained; "
                "empty wikitable rows dropped; NFC Unicode; no silent correction of published reference text). "
                "Structured table cells and spans saved in tables.json."
            ),
            "contamination": (
                "Public Wikisource / CC BY-SA 3.0 text; a general model may have seen it. CHURRO-DS "
                "overlap audit run at freeze; readers trained on Armenian Wikisource pages "
                "need a membership check before scoring."
            ),
            "width": w,
            "height": h,
            "image_sha256": img_sha,
            "truth_sha256": truth_sha,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "armenian_chars": n_armn,
            "digit_chars": n_digits,
            "table_count": len(tables),
            "table_row_count": n_rows,
            "table_cell_count": n_cells,
            "extraction_script_sha256": script_sha,
            "gt_quality": f"wikisource-proofread-level-{quality}",
        })

    tables_path = args.stage_dir / "tables.json"
    tables_path.write_text(
        json.dumps({
            "stratum": STRATUM,
            "source": SOURCE,
            "total_tables": total_tables,
            "total_rows": total_rows,
            "total_non_empty_cells": total_cells,
            "pages": all_tables,
        }, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    pairs_path = args.stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n",
        encoding="utf-8",
    )

    digest_input = "\n".join(
        f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in source_pairs
    ).encode("utf-8")
    draw_digest = sha256_bytes(digest_input)

    print(json.dumps({
        "stratum": STRATUM,
        "pages": len(source_pairs),
        "q4_pages": sum(1 for r in source_pairs if r["reference_quality"] == 4),
        "q3_pages": sum(1 for r in source_pairs if r["reference_quality"] == 3),
        "total_chars": total_chars,
        "armenian_chars": armenian_chars,
        "digit_chars": digit_chars,
        "armenian_share": round(armenian_chars / max(total_chars, 1), 4),
        "total_lines": total_lines,
        "total_tables": total_tables,
        "total_rows": total_rows,
        "total_non_empty_cells": total_cells,
        "source_djvu_sha256": djvu_sha,
        "tables_json_sha256": sha256_file(tables_path),
        "source_pairs_sha256": sha256_file(pairs_path),
        "draw_digest": draw_digest,
        "stage_dir": str(args.stage_dir),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
