#!/usr/bin/env python3
"""Deterministic extractor & stager for N443: Kalvettil Oorpeyargal (1983) Tamil epigraphic tables.

Source:
  R. Alavandar (ஆர். ஆளவந்தார்), *கல்வெட்டில் ஊர்ப்பெயர்கள்* (*Place Names in Inscriptions*),
  International Institute of Tamil Studies (உலகத் தமிழாராய்ச்சி நிறுவனம்), Chennai,
  first edition May 1983 (foreword dated 1983-04-25).
  Wikimedia Commons (Public Domain):
  `File:கல்வெட்டில் ஊர்ப்பெயர்கள்.pdf` (221 pp., 74,903,169 B,
  SHA-1 `171e18e997703d186c39cd76bbc6acb7267036d2`,
  SHA-256 `4d156a1fe90f253db7146bd4d06204b0b324474f25e158b4103062fddf4ae936`,
  publish_image=false).

Ground truth:
  Tamil Wikisource ProofreadPage quality level 3 (human-proofread) verbatim text &
  wikitable rows for 12 consecutive pages (PDF pp. 54–65):
  4-column mixed-script epigraphic gazetteer/register tables
  (Place Name | King | Date/Regnal Year | Inscription Citation) with `colspan=3`/`colspan=4`
  annotation rows and mixed Tamil + Latin (`S.I.I. Vol. ... No. ...`) + Arabic numeral citations.

Second Tamil (`Taml`) tabular cluster for `tier4:tables-ledgers` (ArchiveOCR-Index Cat 3),
completing the 2-cluster Taml cap alongside N411 (1997 book tables).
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
        "~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-3-kalvettil"
    )
)
DEFAULT_STAGE_DIR = DEFAULT_CACHE_DIR / "stage_N443"

STRATUM = "N443"
SOURCE = "ta-kalvettil-1983-tables"
CLUSTER_ID = "ta-kalvettil-1983-tables"
WORK_TITLE = (
    "ஆர். ஆளவந்தார், கல்வெட்டில் ஊர்ப்பெயர்கள் "
    "(R. Alavandar, Kalvettil Oorpeyargal / Place Names in Inscriptions, Chennai, 1983)"
)
COMMONS_FILE = "கல்வெட்டில் ஊர்ப்பெயர்கள்.pdf"
COMMONS_SHA1 = "171e18e997703d186c39cd76bbc6acb7267036d2"
ITEM_URL = (
    "https://commons.wikimedia.org/wiki/"
    "File:%E0%AE%95%E0%AE%B2%E0%AF%8D%E0%AE%B5%E0%AF%86%E0%AE%9F%E0%AF%8D%E0%AE%9F%E0%AE%BF%E0%AE%B2%E0%AF%8D_"
    "%E0%AE%8A%E0%AE%B0%E0%AF%8D%E0%AE%AA%E0%AF%8D%E0%AE%AA%E0%AF%86%E0%AE%AF%E0%AE%B0%E0%AF%8D%E0%AE%95%E0%AE%B3%E0%AF%8D.pdf"
)
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/c/c5/"
    "%E0%AE%95%E0%AE%B2%E0%AF%8D%E0%AE%B5%E0%AF%86%E0%AE%9F%E0%AF%8D%E0%AE%9F%E0%AE%BF%E0%AE%B2%E0%AF%8D_"
    "%E0%AE%8A%E0%AE%B0%E0%AF%8D%E0%AE%AA%E0%AF%8D%E0%AE%AA%E0%AF%86%E0%AE%AF%E0%AE%B0%E0%AF%8D%E0%AE%95%E0%AE%B3%E0%AF%8D.pdf"
)

SELECTED_PAGES: list[int] = list(range(54, 66))
# Visually verified on rotated scans: recto (odd) pages carry the printed 4-column
# header row between horizontal rules; verso (even) pages do not.
PAGES_WITH_PRINTED_HEADER: set[int] = {55, 57, 59, 61, 63, 65}

NOINCLUDE_RE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
QUALITY_RE = re.compile(r'<pagequality\s+level="(\d)"')
WS_RE = re.compile(r"[ \t\u00a0\u2009\u202f]+")
NOP_RE = re.compile(r"\{\{nop\}\}", re.I)
HEADER_CELLS = {"ஊர்ப்பெயர்", "மன்னன்", "காலம்", "கல்வெட்டு"}
ATTR_RE = re.compile(r"^(?:style|width|align|valign|colspan|rowspan|class)\s*=", re.I)
SPAN_RE = re.compile(r'\b(colspan|rowspan)\s*=\s*"?(\d+)"?', re.I)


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


def parse_wikitext_to_text_and_tables(raw: str, page_num: int) -> tuple[str, list[dict]]:
    m = QUALITY_RE.search(raw)
    if not m or int(m.group(1)) < 3:
        raise ValueError(f"Page {page_num} is not ProofreadPage quality >= 3: {m}")

    body = NOINCLUDE_RE.sub("", raw)
    body = NOP_RE.sub("", body)
    body = body.replace("|}", "")

    rows_struct: list[dict] = []
    lines_out: list[str] = []

    raw_rows = re.split(r"^\s*\|-\s*$", body, flags=re.M)
    for rblock in raw_rows:
        rblock = rblock.strip()
        if not rblock:
            continue
        is_header = False
        cells_raw: list[str] = []
        for ln in rblock.splitlines():
            s = ln.strip()
            if not s or s.startswith("{|"):
                continue
            if s.startswith("!"):
                is_header = True
                parts = re.split(r"!!", s[1:])
                cells_raw.extend(parts)
            elif s.startswith("|"):
                parts = re.split(r"\|\|", s[1:])
                cells_raw.extend(parts)
            else:
                if cells_raw:
                    cells_raw[-1] += " " + s
                else:
                    cells_raw.append(s)

        if not cells_raw:
            continue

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

        # Skip synthetic repeated column header row added by Wikisource editors on
        # even (verso) pages where no header is printed on the scan; keep it on odd
        # (recto) pages where the header row is physically printed between rules.
        if is_header and set(texts).issubset(HEADER_CELLS) and page_num not in PAGES_WITH_PRINTED_HEADER:
            continue

        rows_struct.append({
            "cells": parsed_cells,
            "is_annotation": any(c["colspan"] >= 3 for c in parsed_cells),
        })
        lines_out.append(" | ".join(texts))

    if not rows_struct:
        raise ValueError(f"Page {page_num} produced 0 table rows")

    gt_text = "\n".join(lines_out) + "\n"
    tables = [{
        "table_index": 0,
        "row_count": len(rows_struct),
        "rows": [[c["text"] for c in r["cells"]] for r in rows_struct],
        "structured_rows": rows_struct,
    }]
    return gt_text, tables


def render_pdf_page_rotated(pdf_path: Path, page_num: int, out_png: Path, dpi: int = 200) -> tuple[int, int]:
    """Render PDF page and rotate 90° clockwise (landscape printed sideways in portrait scan)."""
    with tempfile.TemporaryDirectory(prefix="n443_render_") as tmp:
        prefix = Path(tmp) / "page"
        subprocess.run(
            ["pdftoppm", "-png", "-r", str(dpi), "-f", str(page_num), "-l", str(page_num), str(pdf_path), str(prefix)],
            check=True,
        )
        rendered = sorted(Path(tmp).glob("page-*.png"))
        if len(rendered) != 1:
            raise RuntimeError(f"Expected 1 rendered image for page {page_num}, got {rendered}")
        with Image.open(rendered[0]) as im:
            im = im.convert("RGB")
            # Printed landscape tables are rotated 90° CCW in the PDF; rotate 90° CW upright.
            upright = im.transpose(Image.Transpose.ROTATE_270)
            upright.save(out_png, format="PNG", optimize=True)
            return upright.size


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=Path, default=DEFAULT_CACHE_DIR / "kalvettil_oorpeyargal_1983.pdf")
    ap.add_argument("--gt-json", type=Path, default=DEFAULT_CACHE_DIR / "ws_gt_pages.json")
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    ap.add_argument("--dpi", type=int, default=200)
    args = ap.parse_args()

    if not args.pdf.exists():
        raise FileNotFoundError(args.pdf)
    if not args.gt_json.exists():
        raise FileNotFoundError(args.gt_json)

    pdf_sha = sha256_file(args.pdf)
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
    total_chars = total_lines = tamil_chars = latin_chars = 0
    total_tables = total_rows = total_cells = 0

    for num in SELECTED_PAGES:
        pg = by_num[num]
        gt_text, tables = parse_wikitext_to_text_and_tables(pg["raw_wikitext"], num)

        pid = f"{STRATUM}-p{num:03d}"
        stem = pid
        img_path = pages_dir / f"{stem}.png"
        gt_path = pages_dir / f"{stem}.txt"

        w, h = render_pdf_page_rotated(args.pdf, num, img_path, dpi=args.dpi)
        gt_bytes = gt_text.encode("utf-8")
        gt_path.write_bytes(gt_bytes)
        img_sha = sha256_file(img_path)
        truth_sha = sha256_bytes(gt_bytes)

        n_chars = len(gt_text)
        n_lines = len([ln for ln in gt_text.splitlines() if ln.strip()])
        n_tamil = len(re.findall(r"[\u0B80-\u0BFF]", gt_text))
        n_latin = len(re.findall(r"[A-Za-z]", gt_text))
        n_rows = sum(t["row_count"] for t in tables)
        n_cells = sum(len([c for c in r if c]) for t in tables for r in t["rows"])

        total_chars += n_chars
        total_lines += n_lines
        tamil_chars += n_tamil
        latin_chars += n_latin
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
            "source_reference": f"{pg['title']} (PDF p.{num})",
            "source_metadata_sha256": gt_json_sha,
            "source_archive_sha256": pdf_sha,
            "collection": WORK_TITLE,
            "language": "Tamil",
            "script": "Taml",
            "era": "Late 20th century (1983)",
            "document_date": "1983",
            "document_type": "epigraphic gazetteer / tabular register",
            "publication_city": "Chennai",
            "publication_country": "India",
            "kind": "Printed 4-column Tamil/Latin epigraphic place-name register tables (1983 hot-metal letterpress)",
            "item_url": f"{ITEM_URL}#page={num}",
            "image_url": IMAGE_URL,
            "reference_url": f"https://ta.wikisource.org/wiki/{title_enc}",
            "reference_quality": pg["quality"],
            "ws_revid": pg["revid"],
            "ws_user": pg["user"],
            "licence": (
                "1983 scan: public domain per Wikimedia Commons attribution "
                f"(File:{COMMONS_FILE}). "
                "Transcription: Tamil Wikisource, CC BY-SA 4.0."
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "convention": (
                "Tamil Wikisource q=3 human-proofread wikitables in row reading order "
                "(cells joined by ' | '; colspan=3/4 annotation rows preserved; printed "
                "header row 'ஊர்ப்பெயர் | மன்னன் | காலம் | கல்வெட்டு' kept on odd recto pages "
                "55, 57, 59, 61, 63, 65 and excluded on even verso pages 54, 56, 58, 60, 62, 64 "
                "where it is absent on the scan; ditto marks ',,' expanded by Wikisource "
                "editors are retained verbatim in NFC Unicode; landscape scan rotated 90 "
                "degrees clockwise upright). Structured table cells and spans saved in tables.json."
            ),
            "contamination": (
                "Public Wikisource text; a general model may have seen it. CHURRO-DS "
                "overlap audit run at freeze; readers trained on Tamil Wikisource pages "
                "need a membership check before scoring."
            ),
            "width": w,
            "height": h,
            "image_sha256": img_sha,
            "truth_sha256": truth_sha,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "tamil_chars": n_tamil,
            "latin_chars": n_latin,
            "table_count": len(tables),
            "table_row_count": n_rows,
            "table_cell_count": n_cells,
            "extraction_script_sha256": script_sha,
            "gt_quality": "wikisource-proofread-level-3",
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
        "tamil_chars": tamil_chars,
        "latin_chars": latin_chars,
        "tamil_share": round(tamil_chars / max(total_chars, 1), 4),
        "total_lines": total_lines,
        "total_tables": total_tables,
        "total_rows": total_rows,
        "total_non_empty_cells": total_cells,
        "source_pdf_sha256": pdf_sha,
        "tables_json_sha256": sha256_file(tables_path),
        "source_pairs_sha256": sha256_file(pairs_path),
        "draw_digest": draw_digest,
        "stage_dir": str(args.stage_dir),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
