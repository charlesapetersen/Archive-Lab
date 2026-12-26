#!/usr/bin/env python3
"""Deterministic extractor & stager for N445: Divyadesa Vaibhava Prakasika (1997) Telugu tables.

Source:
  Kidambi Gopala Krishnamacharya Swami (original) & N. V. L. N. Ramanujacharya
  (Telugu commentary), *దివ్యదేశ వైభవ ప్రకాశికా* (*Divyadesa Vaibhava Prakasika*),
  Ubhaya Vedanta Sabha, Pentapadu (Andhra Pradesh), 1997.
  Wikimedia Commons (CC BY-SA 3.0 per Commons attribution, scanned from Internet Archive):
  `File:DivyaDesaPrakasika.djvu` (422 pp., 3004x4860 native, 36,814,050 B,
  SHA-1 `5503a92bf91a6d9de67d2cb91ce2ac3082718ed3`,
  publish_image=false conservatively).

Ground truth:
  Telugu Wikisource ProofreadPage quality level 4 (double-human validated) verbatim
  text & wikitable rows for 12 visually inspected, unclipped, crisp pages
  (DjVu pp. 351, 353–362, 364; skipping p. 352 which has slightly faded ink on row 6):
  3-column borderless/unruled *Mangalasasanam* pasuram index tables
  (Hymn Incipit | Prabandham Collection | Verse/Decade Reference) with centered
  temple section headings (some in hand-drawn rounded stippled boxes) and section
  subtotals. Printed source mixes Telugu script with Tamil `ழி` (U+0BB4 U+0BBF)
  for the retroflex approximant *ḻ* in *Tirumoḻi* / *Tiruvāymoḻi* titles; retained
  verbatim in NFC Unicode.

Second Telugu (`Telu`) tabular cluster for `tier4:tables-ledgers` (ArchiveOCR-Index Cat 3),
completing the 2-cluster Telu cap alongside N403 (1938 British India financial/salary tables).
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
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-acq2-n445-te-divyadesa"
    )
)
DEFAULT_STAGE_DIR = DEFAULT_CACHE_DIR / "stage_N445"

STRATUM = "N445"
SOURCE = "te-divyadesa-1997-tables"
CLUSTER_ID = "te-divyadesa-1997-tables"
WORK_TITLE = (
    "కిడాంబి గోపాల కృష్ణమాచార్య స్వామి / N. V. L. N. రామానుజాచార్యులు, "
    "దివ్యదేశ వైభవ ప్రకాశికా (Divyadesa Vaibhava Prakasika, Pentapadu, 1997)"
)
COMMONS_FILE = "DivyaDesaPrakasika.djvu"
COMMONS_SHA1 = "5503a92bf91a6d9de67d2cb91ce2ac3082718ed3"
ITEM_URL = "https://commons.wikimedia.org/wiki/File:DivyaDesaPrakasika.djvu"
IMAGE_URL = "https://upload.wikimedia.org/wikipedia/commons/8/89/DivyaDesaPrakasika.djvu"

# 12 visually inspected, crisp, unclipped q=4 validated pages (skips p. 352 due to faded ink on row 6).
SELECTED_PAGES: list[int] = [351, 353, 354, 355, 356, 357, 358, 359, 360, 361, 362, 364]

NOINCLUDE_RE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
QUALITY_RE = re.compile(r'<pagequality\s+level="(\d)"(?:\s+user="([^"]*)")?')
WS_RE = re.compile(r"[ \t\u00a0\u2009\u202f]+")
NOP_RE = re.compile(r"\{\{nop\}\}", re.I)
CENTER_RE = re.compile(r"\{\{center\|(.*?)\}\}", re.S | re.I)
HEADING_RE = re.compile(r"={2,}\s*(.*?)\s*={2,}")
ATTR_RE = re.compile(r"^(?:style|width|align|valign|colspan|rowspan|class)\s*=", re.I)
SPAN_RE = re.compile(r'\b(colspan|rowspan)\s*=\s*"?(\d+)"?', re.I)
TOKEN_RE = re.compile(r"(\{\|.*?\|\}|\{\{center\|.*?\}\})", re.S | re.I)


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
    text = NOP_RE.sub("", text)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    text = re.sub(r"'''?", "", text)
    text = HEADING_RE.sub(r"\1", text)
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
        "row_count": len(rows_struct),
        "rows": [[c["text"] for c in r["cells"]] for r in rows_struct],
        "structured_rows": rows_struct,
    }
    return lines_out, table_obj


def parse_wikitext_to_text_and_tables(raw: str, page_num: int) -> tuple[str, list[dict], int, str]:
    m = QUALITY_RE.search(raw)
    if not m or int(m.group(1)) < 4:
        raise ValueError(f"Page {page_num} is not ProofreadPage quality == 4: {m}")
    quality = int(m.group(1))
    validator = m.group(2) or ""

    body = NOINCLUDE_RE.sub("", raw)
    body = NOP_RE.sub("", body)

    lines_out: list[str] = []
    tables: list[dict] = []
    pos = 0
    for match in TOKEN_RE.finditer(body):
        between = body[pos:match.start()].strip()
        if between:
            for ln in between.splitlines():
                c = clean_inline(ln)
                if c:
                    lines_out.append(c)
        tok = match.group(1)
        if tok.startswith("{|"):
            t_lines, t_obj = parse_wikitable_block(tok, len(tables))
            if t_obj["row_count"] > 0:
                tables.append(t_obj)
                lines_out.extend(t_lines)
        else:
            cm = CENTER_RE.match(tok)
            inner = cm.group(1) if cm else tok
            for ln in inner.splitlines():
                c = clean_inline(ln)
                if c:
                    lines_out.append(c)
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
    if "{{" in gt_text or "}}" in gt_text or "{|" in gt_text or "|}" in gt_text or "<" in gt_text or ">" in gt_text:
        raise ValueError(f"Page {page_num} leaked markup in GT text: {gt_text[:200]}")

    return gt_text, tables, quality, validator


def render_djvu_page(djvu_path: Path, page_num: int, out_png: Path, max_w: int = 1600, max_h: int = 2600) -> tuple[int, int]:
    """Render DjVu page to clean RGB PNG preserving aspect ratio."""
    with tempfile.TemporaryDirectory(prefix="n445_render_") as tmp:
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
    ap.add_argument("--djvu", type=Path, default=DEFAULT_CACHE_DIR / "DivyaDesaPrakasika.djvu")
    ap.add_argument("--gt-json", type=Path, default=DEFAULT_CACHE_DIR / "ws_gt_pages.json")
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    ap.add_argument("--max-w", type=int, default=1600)
    ap.add_argument("--max-h", type=int, default=2600)
    args = ap.parse_args()

    if not args.djvu.exists():
        raise FileNotFoundError(args.djvu)
    if not args.gt_json.exists():
        raise FileNotFoundError(args.gt_json)

    djvu_sha = sha256_file(args.djvu)
    gt_json_sha = sha256_file(args.gt_json)
    script_sha = sha256_file(Path(__file__).resolve())

    gt_data = json.loads(args.gt_json.read_text(encoding="utf-8"))
    by_num = {int(p["page_num"]): p for p in gt_data["pages"]}

    if args.stage_dir.exists():
        shutil.rmtree(args.stage_dir)
    pages_dir = args.stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    source_pairs: list[dict] = []
    all_tables: dict[str, list[dict]] = {}
    total_chars = total_lines = telugu_chars = tamil_chars = digit_chars = 0
    total_tables = total_rows = total_cells = 0

    for num in SELECTED_PAGES:
        pg = by_num[num]
        gt_text, tables, quality, validator = parse_wikitext_to_text_and_tables(pg["raw_wikitext"], num)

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
        n_telugu = len(re.findall(r"[\u0C00-\u0C7F]", gt_text))
        n_tamil = len(re.findall(r"[\u0B80-\u0BFF]", gt_text))
        n_digits = len(re.findall(r"[0-9]", gt_text))
        n_rows = sum(t["row_count"] for t in tables)
        n_cells = sum(len([c for c in r if c]) for t in tables for r in t["rows"])

        total_chars += n_chars
        total_lines += n_lines
        telugu_chars += n_telugu
        tamil_chars += n_tamil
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
            "language": "Telugu",
            "script": "Telu",
            "era": "Late 20th century (1997)",
            "document_date": "1997",
            "document_type": "liturgical hymn index / borderless 3-column tabular register",
            "publication_city": "Pentapadu",
            "publication_country": "India",
            "kind": "Printed 3-column borderless Telugu temple/hymn index tables with inline Tamil llla (ழி) and stippled section headers (1997)",
            "item_url": f"{ITEM_URL}#page={num}",
            "image_url": IMAGE_URL,
            "reference_url": f"https://te.wikisource.org/wiki/{title_enc}",
            "reference_quality": quality,
            "ws_revid": pg["revid"],
            "ws_user": validator or pg["user"],
            "licence": (
                "1997 scan: CC BY-SA 3.0 per Wikimedia Commons attribution "
                f"(File:{COMMONS_FILE}; Internet Archive origin). "
                "Transcription: Telugu Wikisource, CC BY-SA 4.0."
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "convention": (
                "Telugu Wikisource q=4 double-human-validated wikitables and centered temple "
                "section headers/subtotals in top-to-bottom reading order (table cells joined by "
                "' | '; empty wikitable header rows dropped; printed Tamil letter ழி U+0BB4 U+0BBF "
                "for retroflex approximant l in Tirumoḻi/Tiruvāymoḻi titles retained verbatim in NFC "
                "Unicode; running bottom page numbers retained where present on the scan and in the Wikisource body). Structured table "
                "cells and spans saved in tables.json."
            ),
            "contamination": (
                "Public Wikisource text; a general model may have seen it. CHURRO-DS "
                "overlap audit run at freeze; readers trained on Telugu Wikisource pages "
                "need a membership check before scoring."
            ),
            "width": w,
            "height": h,
            "image_sha256": img_sha,
            "truth_sha256": truth_sha,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "telugu_chars": n_telugu,
            "tamil_chars": n_tamil,
            "digit_chars": n_digits,
            "table_count": len(tables),
            "table_row_count": n_rows,
            "table_cell_count": n_cells,
            "extraction_script_sha256": script_sha,
            "gt_quality": "wikisource-proofread-level-4",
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
        "total_chars": total_chars,
        "telugu_chars": telugu_chars,
        "tamil_chars": tamil_chars,
        "digit_chars": digit_chars,
        "telugu_share": round(telugu_chars / max(total_chars, 1), 4),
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
