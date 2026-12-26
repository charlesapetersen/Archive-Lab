#!/usr/bin/env python3
"""Deterministic extractor & stager for N396: Apabhramsabodhini (1928) Odia tables.

Source:
  Artatrana Satpathy (ଆର୍ତ୍ତତ୍ରାଣ ଶତପଥୀ),
  *ଅପଭ୍ରଂଶବୋଧିନୀ* (*Apabhramsabodhini*),
  22nd revised edition (ପରିବର୍ଦ୍ଧିତ ଦ୍ୱାବିଂଶ ସଂସ୍କରଣ),
  Published by P. Book Stall, printed by V. Kar, The Utkal Sahitya Press,
  Cuttack, 1928 (Wikimedia Commons file metadata lists 1st ed. 1892-12-10;
  title page prints 1928).
  CC0 scan on Wikimedia Commons:
  `File:Apabhramsabodhini (1892).pdf`
  (41 pp., 2,296,554 B,
  SHA-1 09efffa955f78d0b870cb95aef7e6b5f3e04cc40,
  SHA-256 56575d9e725c299ecca8b16d9a531a279505d722086c46c3170cad4732ad45e4).

Ground truth:
  Odia Wikisource ProofreadPage q=4 (validated — double-proofread by independent
  human contributors) structured 2-column vertical-ruled equivalence tables
  (Tadbhava/Odia = Tatsama/Sanskrit and Desya/archaic Odia glossary sections).

First Odia (Orya) historical printed tabular cluster for
tier4:tables-ledgers (ArchiveOCR-Index Cat 3).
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
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-or-apabhramsabodhini"
    )
)
PDF_PATH = CACHE_DIR / "apabhramsabodhini.pdf"
WS_DIR = CACHE_DIR / "wikisource"
RENDERS_DIR = CACHE_DIR / "renders250"
STAGE_DIR = CACHE_DIR / "stage_N396"

STRATUM = "N396"
SOURCE_KEY = "or-apabhramsabodhini-1928-tables"
COMMONS_FILE = "Apabhramsabodhini (1892).pdf"
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/d/de/"
    "Apabhramsabodhini_%281892%29.pdf"
)
WORK_URL = "https://or.wikisource.org/wiki/ସୂଚୀ:Apabhramsabodhini_(1892).pdf"
ODIA_DIGITS = str.maketrans("0123456789", "୦୧୨୩୪୫୬୭୮୯")

# 12 visually inspected, unclipped, q=4 (double-proofread/validated) Odia 1928
# 2-column equivalence table pages spanning both Section 1 (Tadbhava=Tatsama,
# PDF pp. 4-27) and Section 2 (Desya/archaic Odia glossary, PDF pp. 30-39).
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (4, "1", "Section 1 opening: verb equivalences (ଅଣେଇବା–ଧାଇବା)"),
    (5, "2", "Section 1 verb equivalences with rowspan curly brace (ନାଚିବା–ହସିବା)"),
    (6, "3", "Section 1 noun equivalences (ଅଙ୍ଗୁଳି–ଉହ୍ମ)"),
    (7, "4", "Section 1 noun equivalences (ଉଆସ–କଚ୍ଚା)"),
    (10, "7", "Section 1 noun equivalences with curly brace & wrap (କୁଢ଼–ଖାଲ)"),
    (12, "9", "Section 1 noun equivalences (ଗାଁ–ଘୋଡ଼ା)"),
    (16, "13", "Section 1 noun equivalences with signature mark ୨ (ଆକୁଳ–ଧ'ଇ)"),
    (20, "17", "Section 1 noun equivalences (ପିତଳ–ବାହା)"),
    (26, "23", "Section 1 noun equivalences (ଶିଶୁ–ସୁଦ)"),
    (31, "28", "Section 2 Desya glossary with wrapped glosses (ଅଳି–ଓହ୍ମଗୁଣ୍ଡିଆ)"),
    (35, "32", "Section 2 Desya glossary (ଡ–ପ)"),
    (38, "35", "Section 2 Desya glossary with wrapped glosses (ବାଲିଙ୍ଗି–ଲୁଚକାଳି)"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_line(s: str) -> str:
    s = html.unescape(s)
    s = s.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
    s = re.sub(r"[ \t]+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


def split_entry(entry: str) -> tuple[str, str]:
    if "=" in entry:
        left, right = entry.split("=", 1)
        return left.strip(), right.strip()
    return entry.strip(), ""


def extract_page(wikitext: str) -> tuple[str, list[dict]]:
    # Strip <noinclude>...</noinclude> running headers & pagequality tags
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL).strip()

    # Optional title line before wikitable (e.g. p.4 'ଅପଭ୍ରଂଶବୋଧିନୀ ।')
    out_lines: list[str] = []
    m = re.search(r"\{\|.*?\|\}", body, flags=re.DOTALL)
    assert m, "No wikitable found in page"

    before = re.sub(r"<[^>]+>", "", body[: m.start()]).strip()
    before = clean_line(before)
    if before:
        out_lines.append(before)

    poems = re.findall(r"<poem>(.*?)</poem>", m.group(0), flags=re.DOTALL)
    assert len(poems) == 2, f"Expected 2 <poem> columns, got {len(poems)}"

    col1 = [clean_line(ln) for ln in poems[0].splitlines() if clean_line(ln)]
    col2 = [clean_line(ln) for ln in poems[1].splitlines() if clean_line(ln)]
    # Promote non-entry column-1 intro header (e.g. p.4 'କେତେଗୁଡ଼ିଏ କ୍ରିୟା ଯଥା-')
    # above the table so both columns align row-for-row.
    if col1 and "=" not in col1[0] and col1[0].endswith("-"):
        out_lines.append(col1.pop(0))
    max_rows = max(len(col1), len(col2))

    rows: list[list[dict]] = []
    for r in range(max_rows):
        c1 = col1[r] if r < len(col1) else ""
        c2 = col2[r] if r < len(col2) else ""
        l1, r1 = split_entry(c1) if c1 else ("", "")
        l2, r2 = split_entry(c2) if c2 else ("", "")
        rows.append(
            [
                {"text": c1, "term": l1, "gloss": r1, "col": 0},
                {"text": c2, "term": l2, "gloss": r2, "col": 1},
            ]
        )
        out_lines.append(f"{c1} | {c2}" if (c1 and c2) else (c1 or c2))

    table_obj = {
        "num_rows": len(rows),
        "num_cols": 2,
        "columns": ["left_column (term = equivalent)", "right_column (term = equivalent)"],
        "rows": rows,
    }

    truth_text = "\n".join(out_lines) + "\n"
    return truth_text, [table_obj]


def main() -> int:
    assert PDF_PATH.exists(), f"Missing PDF: {PDF_PATH}"
    pdf_sha256 = sha256_file(PDF_PATH)
    script_sha256 = sha256_file(Path(__file__))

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
                    "pdftoppm",
                    "-png",
                    "-r",
                    "250",
                    "-f",
                    str(pdf_page),
                    "-l",
                    str(pdf_page),
                    "-singlefile",
                    str(PDF_PATH),
                    str(src_png.with_suffix("")),
                ],
                check=True,
            )

        dst_png.write_bytes(src_png.read_bytes())
        with Image.open(dst_png) as im:
            width, height = im.size

        wt = (WS_DIR / f"p{pdf_page:03d}.wikitext").read_text(encoding="utf-8")
        ws_meta = json.loads((WS_DIR / f"p{pdf_page:03d}.meta.json").read_text(encoding="utf-8"))
        mq = re.search(r'pagequality level="(\d)"', wt)
        qlevel = int(mq.group(1)) if mq else -1
        assert qlevel == 4, f"Expected q=4 validated page on p.{pdf_page}, got {qlevel}"

        truth_text, page_tables = extract_page(wt)
        assert page_tables, f"No tables extracted on p.{pdf_page}"
        leaks = re.findall(r"\{\{|\}\}|<|>|\{\||\|\}|'''", truth_text)
        assert not leaks, f"Leaked markup on p.{pdf_page}: {leaks}"

        txt_path = pages_dir / f"{page_id}.txt"
        txt_bytes = truth_text.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        n_tables = len(page_tables)
        n_rows = sum(t["num_rows"] for t in page_tables)
        n_entries = sum(
            1 for t in page_tables for r in t["rows"] for c in r if c["text"]
        )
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

        odia_p = str(pdf_page).translate(ODIA_DIGITS)
        ref_url = f"https://or.wikisource.org/wiki/ପୃଷ୍ଠା:Apabhramsabodhini_(1892).pdf/{odia_p}"

        row = {
            "collection": "Odia Wikisource / Wikimedia Commons (CC0 scan)",
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit (107 shards / 99,491 records, "
                "0 Odia records, 1 Odia-script-regex record, fast index, 89.08 MB peak RSS): "
                "0 metadata hits, 0 text identifier hits, 0/203 passage hits, "
                "0/99,491 exact image SHA-256 hits (incl. source PDF SHA-256), "
                "0/28,080 held-out perceptual matches (7 unrelated borderline), "
                "0/66 intradraw matches (22 expected same-book 2-col layout borderline), "
                "0 manifest duplicates."
            ),
            "commons_file": COMMONS_FILE,
            "convention": (
                "Odia Wikisource ProofreadPage q=4 (validated — double-proofread by two "
                "independent contributors) structured 2-column vertical-ruled equivalence "
                "tables (left and right column entries joined with ' | '; '=' separators, "
                "orthography, and Odia punctuation preserved verbatim; <noinclude> running "
                "headers and formatting tags stripped; HTML entities unescaped; NFC-normalized). "
                "Structured cell/term/gloss representation saved alongside in tables.json."
            ),
            "data_source": (
                f"Artatrana Satpathy, Apabhramsabodhini (ଅପଭ୍ରଂଶବୋଧିନୀ; 22nd rev. ed., 1928, "
                f"The Utkal Sahitya Press, Cuttack; CC0 via Wikimedia Commons File:{COMMONS_FILE}, "
                f"which lists 1st ed. date 1892-12-10). Ground truth extracted deterministically "
                f"by n396_or_apabhramsabodhini_1928_tables.py from Odia Wikisource ProofreadPage "
                f"q={qlevel} revision {ws_meta['revid']}."
            ),
            "document_date": "1928",
            "document_type": (
                "Printed early-20th-century Odia 2-column vertical-ruled lexical/equivalence "
                "tables (1928 Cuttack movable type; Tadbhava=Tatsama and Desya glossary sections "
                "with curly-brace rowspan, wrapped multi-line glosses, and signature marks)"
            ),
            "era": "1928 Utkal Sahitya Press Cuttack 22nd rev. ed.",
            "era_bucket": "1900_1949",
            "height": height,
            "image_sha256": img_sha,
            "image_url": IMAGE_URL,
            "item_url": WORK_URL,
            "kind": "Early-20th-century printed Odia equivalence/glossary tables (1928)",
            "language": "Odia",
            "licence": "CC0 (Wikimedia Commons scan; or.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "publication_city": "Cuttack",
            "publication_country": "India",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Orya",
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
                "language": "Odia",
                "script": "Orya",
                "title": f"Apabhramsabodhini (1928) p.{pdf_page} ({desc})",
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
