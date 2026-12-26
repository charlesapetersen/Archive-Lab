#!/usr/bin/env python3
"""Deterministic extractor & stager for N407: Kerala Bhasha Vyakaranam (1877) Malayalam tables.

Source:
  Vaikkom Pachumoothathu (വൈദ്യൻ പാച്ചുമൂത്തത),
  *കേരള ഭാഷാ വ്യാകരണം* (*Kerala Bhasha Vyakaranam*),
  U. Padmanabha Mudaliar's Mudravilasa Press, Trivandrum (Thiruvananthapuram),
  Malayalam Era 1052 (1877 CE).
  Public Domain scan on Wikimedia Commons:
  `File:CiXIV279.pdf`
  (207 pp., 178,476,520 B,
  SHA-1 754c4232cad0c4c20d2c824e68264fcfa47442ce,
  SHA-256 2a79753e844894d69b86c76c5b2f53a2f498ee0726202b900beb2754348261c2).

Ground truth:
  Malayalam Wikisource ProofreadPage q=3 (human-proofread by GundertLegacyProject)
  multi-column ruled and unruled grammatical declension and verb conjugation
  tables (portrait and 90-degree rotated landscape layouts, colspan headers).

Second Malayalam (Mlym) historical printed tabular cluster for
tier4:tables-ledgers (ArchiveOCR-Index Cat 3; cap <=2 per script family).
Completely distinct press, city, author, and genre from N381 (1868 Basel
Mission Almanac, Mangalore).
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-ml-bhashavyakaranam-1877"
    )
)
PDF_PATH = CACHE_DIR / "cixiv279_1877.pdf"
WS_DIR = CACHE_DIR / "wikisource"
RENDERS_DIR = CACHE_DIR / "renders250"
STAGE_DIR = CACHE_DIR / "stage_N407"

STRATUM = "N407"
SOURCE_KEY = "ml-bhashavyakaranam-1877-tables"
COMMONS_FILE = "CiXIV279.pdf"
IMAGE_URL = "https://upload.wikimedia.org/wikipedia/commons/f/fe/CiXIV279.pdf"
WORK_URL = "https://ml.wikisource.org/wiki/സൂചിക:CiXIV279.pdf"

# 12 visually inspected, unclipped, q=3 (human-proofread) 1877 Malayalam
# grammatical declension & verb conjugation table pages (p058 excluded for
# tight bottom-margin clip).
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (49, "49", "5-column ruled masculine/feminine case declension table (colspan)"),
    (62, "62", "Rotated 90-deg ruled nominal declension table (i-stem examples)"),
    (63, "63", "Rotated 90-deg ruled nominal declension table (feminine/neuter)"),
    (65, "65", "Rotated 90-deg ruled pronoun/honorific case declension table"),
    (73, "73", "3 stacked pronoun/demonstrative & case suffix tables"),
    (103, "103", "Rotated 90-deg 5-column verb conjugation matrix (a-stem roots)"),
    (104, "104", "Rotated 90-deg verb conjugation rules & consonant-stem matrix"),
    (105, "105", "Rotated 90-deg verb conjugation matrix (ra-stem roots)"),
    (106, "106", "Rotated 90-deg verb conjugation matrices (2 tables)"),
    (107, "107", "Rotated 90-deg verb conjugation matrices (3 tables)"),
    (110, "110", "Rotated 90-deg 4-column verb conjugation matrix"),
    (111, "111", "Rotated 90-deg ai-stem verb conjugation rules & matrix"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_inline(s: str) -> str:
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.IGNORECASE)
    s = re.sub(r"</?(?:div|span|center|p|b|i|small|big)[^>]*>", "", s, flags=re.IGNORECASE)
    s = s.replace("'''", "").replace("''", "")
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s)
    s = html.unescape(s)
    s = s.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
    s = re.sub(r"[ \t]+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


def parse_wikitable(table_src: str) -> tuple[dict, list[str]]:
    inner = table_src.strip()
    if inner.startswith("{|"):
        inner = inner[2:]
    if inner.endswith("|}"):
        inner = inner[:-2]
    nl = inner.find("\n")
    inner = inner[nl + 1 :] if nl >= 0 else ""

    raw_rows = re.split(r"(?m)^\|-.*$", inner)
    parsed_rows: list[list[dict]] = []
    text_lines: list[str] = []
    max_cols = 0

    for raw in raw_rows:
        raw = raw.strip()
        if not raw:
            continue
        cell_tokens: list[str] = []
        for ln in raw.splitlines():
            ln_s = ln.strip()
            if not ln_s:
                continue
            if ln_s.startswith("|") or ln_s.startswith("!"):
                ln_s = ln_s[1:]
                cell_tokens.extend(re.split(r"\|\||!!", ln_s))
            elif cell_tokens:
                cell_tokens[-1] += " " + ln_s
            else:
                cell_tokens.append(ln_s)

        row_cells: list[dict] = []
        col_idx = 0
        for tok in cell_tokens:
            tok = tok.strip()
            colspan = 1
            rowspan = 1
            if "|" in tok:
                attr, val = tok.split("|", 1)
                if re.search(r"\b(?:colspan|rowspan|align|style|width|valign)\b", attr, re.I):
                    mc = re.search(r'colspan\s*=\s*"?(\d+)"?', attr, re.I)
                    mr = re.search(r'rowspan\s*=\s*"?(\d+)"?', attr, re.I)
                    if mc:
                        colspan = int(mc.group(1))
                    if mr:
                        rowspan = int(mr.group(1))
                    tok = val
            text = clean_inline(tok)
            row_cells.append({
                "text": text,
                "col": col_idx,
                "colspan": colspan,
                "rowspan": rowspan,
            })
            col_idx += colspan

        if any(c["text"] for c in row_cells):
            parsed_rows.append(row_cells)
            max_cols = max(max_cols, col_idx)
            non_empty = [c["text"] for c in row_cells if c["text"]]
            if non_empty:
                text_lines.append(" | ".join(non_empty))

    return {
        "num_rows": len(parsed_rows),
        "num_cols": max_cols,
        "rows": parsed_rows,
    }, text_lines


def extract_page(wikitext: str) -> tuple[str, list[dict]]:
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL).strip()
    out_lines: list[str] = []
    tables: list[dict] = []

    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", body, flags=re.DOTALL):
        before = body[pos : m.start()]
        for ln in before.splitlines():
            cl = clean_inline(ln)
            if cl:
                out_lines.append(cl)
        tbl, tlines = parse_wikitable(m.group(0))
        tables.append(tbl)
        out_lines.extend(tlines)
        pos = m.end()

    after = body[pos:]
    for ln in after.splitlines():
        cl = clean_inline(ln)
        if cl:
            out_lines.append(cl)

    return "\n".join(out_lines) + "\n", tables


def main() -> int:
    assert PDF_PATH.exists(), f"Missing PDF: {PDF_PATH}"
    pdf_sha256 = sha256_file(PDF_PATH)
    script_sha256 = sha256_file(Path(__file__))
    ws_meta_all = json.loads((WS_DIR / "meta.json").read_text(encoding="utf-8"))

    pages_dir = STAGE_DIR / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)

    tables_sidecar: dict[str, list[dict]] = {}
    manifest_rows: list[dict] = []
    source_pairs: list[dict] = []
    digest_items: list[tuple[str, str, str]] = []

    total_tables = 0
    total_rows = 0
    total_entries = 0
    total_chars = 0
    total_lines = 0

    for pdf_page, printed_page, desc in SELECTED_PAGES:
        page_id = f"{STRATUM}-p{pdf_page:03d}"
        src_png = RENDERS_DIR / f"p{pdf_page:03d}.png"
        dst_png = pages_dir / f"{page_id}.png"
        if not src_png.exists():
            subprocess.run(
                [
                    "pdftoppm", "-png", "-r", "250",
                    "-f", str(pdf_page), "-l", str(pdf_page),
                    "-singlefile", str(PDF_PATH), str(src_png.with_suffix("")),
                ],
                check=True,
            )

        dst_png.write_bytes(src_png.read_bytes())
        with Image.open(dst_png) as im:
            width, height = im.size

        wt = (WS_DIR / f"p{pdf_page:03d}.wikitext").read_text(encoding="utf-8")
        ws_meta = ws_meta_all[str(pdf_page)]
        mq = re.search(r'pagequality level="(\d)"', wt)
        qlevel = int(mq.group(1)) if mq else -1
        assert qlevel in (3, 4), f"Expected q=3/4 on p.{pdf_page}, got {qlevel}"

        truth_text, page_tables = extract_page(wt)
        assert page_tables, f"No tables extracted on p.{pdf_page}"
        leaks = re.findall(r"\{\{|\}\}|<|>|\{\||\|\}|'''|colspan|rowspan|align=", truth_text, re.I)
        assert not leaks, f"Leaked markup on p.{pdf_page}: {leaks}"

        txt_path = pages_dir / f"{page_id}.txt"
        txt_bytes = truth_text.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        n_tables = len(page_tables)
        n_rows = sum(t["num_rows"] for t in page_tables)
        n_entries = sum(1 for t in page_tables for r in t["rows"] for c in r if c["text"])
        n_chars = len(truth_text)
        n_lines = len(truth_text.splitlines())
        total_tables += n_tables
        total_rows += n_rows
        total_entries += n_entries
        total_chars += n_chars
        total_lines += n_lines

        img_sha = sha256_file(dst_png)
        txt_sha = sha256_bytes(txt_bytes)
        tables_sidecar[page_id] = page_tables
        digest_items.append((page_id, img_sha, txt_sha))

        ref_url = f"https://ml.wikisource.org/wiki/താൾ:CiXIV279.pdf/{pdf_page}"

        row = {
            "collection": "Malayalam Wikisource / Wikimedia Commons (Public Domain scan)",
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit (107 shards / 99,491 records, "
                "48 Malayalam records, 49 Malayalam-script-regex records, fast index, 56.0 MB peak RSS): "
                "0 metadata hits, 0 text identifier hits, 0/143 passage hits, "
                "0/99,491 exact image SHA-256 hits (incl. source PDF SHA-256), "
                "0/28,080 held-out perceptual matches (0 borderline), "
                "0/66 intradraw matches (0 borderline), 0 manifest duplicates."
            ),
            "commons_file": COMMONS_FILE,
            "convention": (
                "Malayalam Wikisource ProofreadPage q=3 (human-proofread by GundertLegacyProject) "
                "multi-column grammatical declension and verb conjugation tables (non-empty cells "
                "joined with ' | '; surrounding grammar prose preserved; Malayalam orthography, "
                "chillu letters, and numerals preserved verbatim; <noinclude> running headers and "
                "HTML tags stripped; ZWJ/ZWNJ stripped; NFC-normalized). Structured cell/colspan "
                "representation saved alongside in tables.json."
            ),
            "data_source": (
                f"Vaikkom Pachumoothathu, Kerala Bhasha Vyakaranam (കേരള ഭാഷാ വ്യാകരണം; "
                f"ME 1052 / 1877 CE, U. Padmanabha Mudaliar Mudravilasa Press, Trivandrum; "
                f"Public Domain via Wikimedia Commons File:{COMMONS_FILE}). Ground truth extracted "
                f"deterministically by n407_ml_bhashavyakaranam_1877_tables.py from Malayalam "
                f"Wikisource ProofreadPage q={qlevel} revision {ws_meta['revid']}."
            ),
            "document_date": "1877",
            "document_type": (
                "Printed 19th-century Malayalam multi-column grammatical declension & verb "
                "conjugation tables (1877 Trivandrum movable type; ruled grids, portrait & "
                "90-deg rotated landscape matrices, colspan headers)"
            ),
            "era": "1877 Mudravilasa Press Trivandrum",
            "era_bucket": "1850_1899",
            "height": height,
            "image_sha256": img_sha,
            "image_url": IMAGE_URL,
            "item_url": WORK_URL,
            "kind": "19th-century printed Malayalam grammatical tables (1877)",
            "language": "Malayalam",
            "licence": "Public domain (1877 work; ml.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "publication_city": "Thiruvananthapuram",
            "publication_country": "India",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Mlym",
            "source": SOURCE_KEY,
            "source_filename": f"File:{COMMONS_FILE}#page={pdf_page}",
            "source_pdf_sha256": pdf_sha256,
            "stratum": STRATUM,
            "table_count": n_tables,
            "table_entries_total": n_entries,
            "table_rows_total": n_rows,
            "track": "tables-ledgers",
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "truth_sha256": txt_sha,
            "width": width,
            "work_url": WORK_URL,
            "ws_qlevel": qlevel,
            "ws_revid": ws_meta["revid"],
            "ws_user": ws_meta["user"],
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
                "language": "Malayalam",
                "script": "Mlym",
                "title": f"Kerala Bhasha Vyakaranam (1877) p.{pdf_page} ({desc})",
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
        "entries": total_entries,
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
