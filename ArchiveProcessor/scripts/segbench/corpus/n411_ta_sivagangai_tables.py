#!/usr/bin/env python3
"""Deterministic extractor & stager for N411: Seermigu Sivagangai Seemai Tamil tables.

Source:
  Dr. S. M. Kamal (எஸ். எம். கமால்),
  *சீர்மிகு சிவகங்கைச் சீமை* (*Seermigu Sivagangai Seemai*),
  Pasumpon District Art, Literary & Historical Research Centre, Sivagangai, 1997.
  CC0 1.0 scan via Wikimedia Commons & Tamil Virtual Academy nationalized-books
  public-domain declaration:
  `File:சீர்மிகு சிவகங்கைச் சீமை.pdf`
  (359 pp., 41,988,994 B,
  SHA-1 f4d9b5956a975c1f97105ecdd3d272771b49ddef,
  SHA-256 75d2443ab69b4ca77050cfad16363d103e91cf06d5065ff83a018706e9bf50b9).

Ground truth:
  Tamil Wikisource ProofreadPage q=3 (human-proofread) multi-column historical
  archival tables/registers (royal endowments 1750-1799, temple registers,
  temple land grants, special kattalai endowments, inscription registers, and
  chronology ledger).

First Tamil (Taml) historical printed tabular cluster for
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
        "~/Library/Caches/ArchiveSuiteRehearsal/n409_ta_sivagangai"
    )
)
PDF_PATH = CACHE_DIR / "source.pdf"
WS_DIR = CACHE_DIR / "cand_wt"
RENDERS_DIR = CACHE_DIR / "renders250"
STAGE_DIR = CACHE_DIR / "stage_N411"

STRATUM = "N411"
SOURCE_KEY = "ta-sivagangai-1997-tables"
COMMONS_FILE = "சீர்மிகு சிவகங்கைச் சீமை.pdf"
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/f/fe/"
    "%E0%AE%9A%E0%AF%80%E0%AE%B0%E0%AF%8D%E0%AE%AE%E0%AE%BF%E0%AE%95%E0%AF%81_"
    "%E0%AE%9A%E0%AE%BF%E0%AE%B5%E0%AE%95%E0%AE%99%E0%AF%8D%E0%AE%95%E0%AF%88%E0%AE%9A%E0%AF%8D_"
    "%E0%AE%9A%E0%AF%80%E0%AE%AE%E0%AF%88.pdf"
)
WORK_URL = (
    "https://ta.wikisource.org/wiki/"
    "அட்டவணை:சீர்மிகு_சிவகங்கைச்_சீமை.pdf"
)

# 12 visually inspected, unclipped, q=3 (human-proofread) pure-table pages
# spanning six distinct register/table types across the volume.
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (69, "49", "Royal endowments table, Muthu Vaduga Natha Thevar (1750-1759)"),
    (147, "127", "Royal endowments table, Vijaya Raghunatha Vengan (1785-1789)"),
    (148, "128", "Royal endowments table cont. (1790-1795)"),
    (149, "129", "Royal endowments table cont. (1796-1799)"),
    (284, "264", "Register of Sivagangai literary authors and works (1-16)"),
    (288, "268", "Devasthanam temples register (1-14, ditto marks)"),
    (291, "271", "Devasthanam temples register cont. (46-62, ditto marks)"),
    (294, "274", "Temple land-grant register (numbered sub-lists)"),
    (306, "286", "Special temple endowments (kattalai) register (1-23)"),
    (313, "293", "Historical inscription register (place, ID/year, ruler)"),
    (318, "298", "Historical inscription register cont. (149/1903-168/pi)"),
    (329, "309", "Chronology ledger (1816-1859)"),
]

# Visually verified scan-vs-wikisource corrections (documented verbatim).
VERIFIED_CORRECTIONS: dict[int, list[tuple[str, str, str]]] = {
    291: [
        (
            "சிவகங்கை வட்டம்",
            "திருவாடானை வட்டம்",
            "Row 62 prints ditto mark ',,' under row 58 (திருவாடானை வட்டம்), not சிவகங்கை வட்டம்.",
        )
    ],
    306: [
        (
            "நயினார்கோவில் கோவில்",
            "நயினார்கோவில்",
            "Row 23 prints நயினார்கோவில் once; duplicate word removed.",
        )
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_text(s: str) -> str:
    s = html.unescape(s)
    s = s.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
    s = re.sub(r"</?br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"</?center>", "", s, flags=re.I)
    s = re.sub(r"</?small>", "", s, flags=re.I)
    s = re.sub(r"'''+", "", s)
    s = re.sub(r"''", "", s)
    s = re.sub(r"\{\{[^}]*\}\}", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


def extract_page(wikitext: str, pdf_page: int) -> tuple[str, list[dict]]:
    # Strip <noinclude>...</noinclude> running headers & pagequality tags
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL).strip()

    # Extract trailing <ref>...</ref> footnotes before stripping from body
    refs = [clean_text(r) for r in re.findall(r"<ref[^>]*>(.*?)</ref>", body, flags=re.DOTALL)]
    body = re.sub(r"<ref[^>]*>.*?</ref>", "", body, flags=re.DOTALL)

    # Locate wikitable (handling the malformed doubled `{| class={|class=...`)
    tbl_start = body.find("{|")
    tbl_end = body.rfind("|}")
    assert tbl_start != -1 and tbl_end > tbl_start, f"No wikitable on p.{pdf_page}"

    before_raw = body[:tbl_start].strip()
    before = clean_text(re.sub(r"<[^>]+>", " ", before_raw))

    tbl_body = body[tbl_start:tbl_end]
    # Remove the opening `{| ...` line (including doubled `{| class={|...`)
    tbl_lines = tbl_body.splitlines()
    assert tbl_lines, f"Empty wikitable on p.{pdf_page}"
    tbl_lines = tbl_lines[1:]

    # Parse rows separated by `|-`
    raw_rows: list[list[str]] = []
    cur_cells: list[str] = []
    in_row = False

    def flush_row() -> None:
        nonlocal cur_cells
        if cur_cells:
            # Skip pure empty spacer rows and `scope="col"` empty header stubs
            if any(c.strip() for c in cur_cells):
                raw_rows.append(cur_cells)
        cur_cells = []

    for line in tbl_lines:
        s = line.strip()
        if s.startswith("|-"):
            flush_row()
            in_row = True
            continue
        if not in_row:
            in_row = True
        if s.startswith("!"):
            content = s[1:]
            # Ignore empty style-only header stub cells
            parts = content.split("!!")
            for pt in parts:
                if "|" in pt and ("scope=" in pt or "style=" in pt):
                    pt = pt.split("|", 1)[1]
                cur_cells.append(clean_text(pt))
        elif s.startswith("|"):
            content = s[1:]
            parts = content.split("||")
            for pt in parts:
                # Strip cell attribute prefix if present (e.g. align="left" | ...)
                if re.match(r'^\s*(style|align|colspan|rowspan|width|class)\s*=', pt, re.I) and "|" in pt:
                    pt = pt.split("|", 1)[1]
                cur_cells.append(clean_text(pt))
        elif s and cur_cells:
            # Continuation line of previous cell
            cur_cells[-1] = clean_text(cur_cells[-1] + " " + s)
    flush_row()

    # Apply visually verified scan-vs-wikisource corrections
    for old, new, _reason in VERIFIED_CORRECTIONS.get(pdf_page, []):
        replaced = False
        for r in raw_rows:
            for ci in range(len(r)):
                if old in r[ci]:
                    r[ci] = r[ci].replace(old, new)
                    replaced = True
        assert replaced, f"Correction target {old!r} not found on p.{pdf_page}"

    assert raw_rows, f"No data rows parsed on p.{pdf_page}"
    num_cols = max(len(r) for r in raw_rows)

    out_lines: list[str] = []
    if before:
        out_lines.append(before)

    structured_rows: list[list[dict]] = []
    for r in raw_rows:
        padded = r + [""] * (num_cols - len(r))
        structured_rows.append(
            [{"text": c, "col": ci} for ci, c in enumerate(padded)]
        )
        out_lines.append(" | ".join(padded))

    for ref in refs:
        if ref:
            out_lines.append(ref)

    table_obj = {
        "num_rows": len(structured_rows),
        "num_cols": num_cols,
        "rows": structured_rows,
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
    total_cells = 0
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

        wt = (WS_DIR / f"p{pdf_page:03d}.wiki").read_text(encoding="utf-8")
        ws_meta = json.loads((WS_DIR / f"p{pdf_page:03d}.meta.json").read_text(encoding="utf-8"))
        mq = re.search(r'pagequality level="(\d)"', wt)
        qlevel = int(mq.group(1)) if mq else -1
        assert qlevel >= 3, f"Expected q>=3 proofread page on p.{pdf_page}, got {qlevel}"

        truth_text, page_tables = extract_page(wt, pdf_page)
        assert page_tables, f"No tables extracted on p.{pdf_page}"
        leaks = re.findall(r"\{\{|\}\}|<|>|\{\||\|\}|'''", truth_text)
        assert not leaks, f"Leaked markup on p.{pdf_page}: {leaks}"

        txt_path = pages_dir / f"{page_id}.txt"
        txt_bytes = truth_text.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        n_tables = len(page_tables)
        n_rows = sum(t["num_rows"] for t in page_tables)
        n_cells = sum(
            1 for t in page_tables for r in t["rows"] for c in r if c["text"]
        )
        n_chars = len(truth_text)
        n_lines = len(truth_text.splitlines())
        total_tables += n_tables
        total_rows += n_rows
        total_cells += n_cells
        total_chars += n_chars
        total_lines += n_lines

        img_sha = sha256_file(dst_png)
        txt_sha = sha256_bytes(txt_bytes)
        tables_sidecar[page_id] = page_tables
        digest_items.append((page_id, img_sha, txt_sha))

        ref_url = f"https://ta.wikisource.org/wiki/பக்கம்:சீர்மிகு_சிவகங்கைச்_சீமை.pdf/{pdf_page}"

        row = {
            "collection": "Tamil Wikisource / Wikimedia Commons (CC0 1.0 Tamil Virtual Academy)",
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit (107 shards / 99,491 records, "
                "0 Tamil records, 3 Tamil-script-regex records, fast index, 68.66 MB peak RSS): "
                "0 metadata hits, 24 unrelated European/Finnish text hits (substring 'kamal'), "
                "0/300 passage hits, 0/99,491 exact image SHA-256 hits (incl. source PDF SHA-256), "
                "0/28,080 held-out perceptual matches (7 unrelated borderline), "
                "0/66 intradraw matches (5 expected same-book layout borderline), "
                "0 manifest duplicates."
            ),
            "commons_file": COMMONS_FILE,
            "convention": (
                "Tamil Wikisource ProofreadPage q=3 (human-proofread) multi-column archival "
                "tables and registers (columns joined with ' | '; <noinclude> running headers, "
                "formatting tags, and malformed doubled wikitable header stripped; footnotes "
                "preserved at end of page; HTML entities unescaped; NFC-normalized). Two visually "
                "verified scan-vs-wikisource corrections applied: p.291 row 62 ditto mark "
                "corrected to திருவாடானை வட்டம், and p.306 row 23 duplicate word removed "
                "(நயினார்கோவில்). Structured cell/row representation saved alongside in tables.json."
            ),
            "data_source": (
                f"Dr. S. M. Kamal, Seermigu Sivagangai Seemai (சீர்மிகு சிவகங்கைச் சீமை; "
                f"1997, Sivagangai; CC0 1.0 via Tamil Virtual Academy / Wikimedia Commons "
                f"File:{COMMONS_FILE}). Ground truth extracted deterministically by "
                f"n411_ta_sivagangai_tables.py from Tamil Wikisource ProofreadPage "
                f"q={qlevel} revision {ws_meta['revid']}."
            ),
            "document_date": "1997",
            "document_type": (
                "Printed late-20th-century Tamil multi-column archival tables and registers "
                "(royal endowments 1750-1799, temple registers with ditto marks, temple land "
                "grants, kattalai endowments, inscription registers, and chronology ledger)"
            ),
            "era": "1997 Sivagangai printed edition (1750-1859 archival records)",
            "era_bucket": "1950_1999",
            "height": height,
            "image_sha256": img_sha,
            "image_url": IMAGE_URL,
            "item_url": WORK_URL,
            "kind": "Printed Tamil archival endowment, temple, and inscription tables (1997)",
            "language": "Tamil",
            "licence": "CC0 1.0 (Tamil Virtual Academy declaration on Wikimedia Commons; ta.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "publication_city": "Sivagangai",
            "publication_country": "India",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Taml",
            "source": SOURCE_KEY,
            "source_filename": f"File:{COMMONS_FILE}#page={pdf_page}",
            "source_pdf_sha256": pdf_sha256,
            "stratum": STRATUM,
            "table_count": n_tables,
            "table_entries_total": n_cells,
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
                "language": "Tamil",
                "script": "Taml",
                "title": f"Seermigu Sivagangai Seemai (1997) p.{pdf_page} ({desc})",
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
        "entries": total_cells,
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
