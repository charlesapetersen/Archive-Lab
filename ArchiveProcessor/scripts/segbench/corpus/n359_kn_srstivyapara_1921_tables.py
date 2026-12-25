#!/usr/bin/env python3
"""Deterministic extractor & stager for N359: Sṛṣṭivyāpāragaḷa Nirīkṣaṇe (1921) Kannada tables.

Source:
  M. Ramabrahma, B.A., L.T., *Elementary Study of Natural Phenomena /
  ಸೃಷ್ಟಿವ್ಯಾಪಾರಗಳ ನಿರೀಕ್ಷಣೆ* (Dharwar: Karnatak Printing Works, printed by Y. B. Jathar,
  published by the author, 1921 CE).
  Public Domain scan on Wikimedia Commons / Internet Archive (`elementarystudyo0000mram`):
  `File:ಸೃಷ್ಟಿವ್ಯಾಪಾರಗಳ ನಿರೀಕ್ಷಣೆ.djvu` (93 pp., bundled color DjVu, ~950x1500 px,
  SHA-1 63dad5c6088da30fef764071d9b7f64a907f48d3,
  SHA-256 9160a6a5882fa5d9360632cad9f2e4471daa35d061da11ac583531ae1a803092).

Ground truth:
  Kannada Wikisource ProofreadPage q=4 (double-human validated) structured wikitables
  + surrounding prose.

First Kannada (Knda) historical printed tabular cluster for tier4:tables-ledgers
(ArchiveOCR-Index Cat 3).
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from PIL import Image

CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-1-kn-1921"
    )
)
DJVU_PATH = CACHE_DIR / "_________________________.djvu"
WS_RAW_PATH = CACHE_DIR / "ws_pages.json"
STAGE_DIR = CACHE_DIR / "stage_N359"

STRATUM = "N359"
SOURCE_KEY = "kn-srstivyapara-1921-tables"
COMMONS_FILE = "ಸೃಷ್ಟಿವ್ಯಾಪಾರಗಳ ನಿರೀಕ್ಷಣೆ.djvu"
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/d/d4/"
    "%E0%B2%B8%E0%B3%83%E0%B2%B7%E0%B3%8D%E0%B2%9F%E0%B2%BF%E0%B2%B5%E0%B3%8D"
    "%E0%B2%AF%E0%B2%BE%E0%B2%AA%E0%B2%BE%E0%B2%B0%E0%B2%97%E0%B2%B3_"
    "%E0%B2%A8%E0%B2%BF%E0%B2%B0%E0%B3%80%E0%B2%95%E0%B3%8D%E0%B2%B7%E0%B2%A3"
    "%E0%B3%86.djvu"
)
WORK_URL = (
    "https://kn.wikisource.org/wiki/"
    "ಸೂಚಿ:ಸೃಷ್ಟಿವ್ಯಾಪಾರಗಳ_ನಿರೀಕ್ಷಣೆ.djvu"
)
IA_ID = "elementarystudyo0000mram"

# 12 visually inspected, unclipped, q=4 double-human validated Kannada tabular pages.
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (7, "TOC", "2-table contents with right-aligned Kannada page numerals"),
    (9, "Errata", "27-row 4-column errata table (ಶುದ್ಧೀಪತ್ರಿಕೆ)"),
    (21, "9", "Sundial/shadow observation table with ditto marks"),
    (39, "27", "Cloud observation table"),
    (45, "33", "30-day 4-col rainfall measurement log + 3-col monthly rainfall summary"),
    (46, "34", "6-col annual average rainfall table for 18 Indian cities"),
    (54, "42", "5-col wind direction/speed and cloud observation log"),
    (59, "47", "4-col daily thermometer reading table"),
    (67, "53", "13-col x 13-row rotated landscape Indian city monthly temperature matrix"),
    (72, "58", "Dry-bulb / wet-bulb hygrometer reading table"),
    (78, "64", "4-col barometric pressure log (Paris, October 1809)"),
    (80, "66", "9-col meteorological log with 4-col colspan and 90-deg rotated headers"),
]

KN_TO_ARABIC = str.maketrans("೦೧೨೩೪೫೬೭೮೯", "0123456789")
ARABIC_TO_KN = str.maketrans("0123456789", "೦೧೨೩೪೫೬೭೮೯")

# Verified diplomatic fix from in-session visual inspection of DjVu p. 80:
# Wikisource has an erroneous copy-paste 'ಉಷ್ಣ ವಾಹಕ ಯ೦ತ್ರ.' after 'ವರ್ಷದ....'
# whereas the 1921 scan prints a blank dotted fill-in line.
VERIFIED_FIXES: dict[int, list[tuple[str, str]]] = {
    59: [
        ("ಹಾಕಿ<", "ಹಾಕಿ"),
    ],
    80: [
        ("..............ವರ್ಷದ....ಉಷ್ಣ ವಾಹಕ ಯ೦ತ್ರ.", "..............ವರ್ಷದ......................"),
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


def strip_templates(text: str) -> str:
    """Iteratively unwrap known Kannada Wikisource formatting templates."""
    # Remove self-closing spacing / rule templates
    text = re.sub(r"\{\{\s*(?:gap|Gap|rule|nop)(?:\|[^}]*)?\}\}", " ", text)
    # Unwrap single-arg formatting templates from inside out
    pat = re.compile(
        r"\{\{\s*(?:c|center|larger|x-larger|xx-larger|smaller|vertical header|vh)\s*\|\s*([^{}]*?)\s*\}\}",
        re.IGNORECASE,
    )
    for _ in range(8):
        new_text = pat.sub(r"\1", text)
        if new_text == text:
            break
        text = new_text
    return text


def clean_inline(text: str) -> str:
    text = strip_templates(text)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"'''(.*?)'''", r"\1", text, flags=re.DOTALL)
    text = re.sub(r"''(.*?)''", r"\1", text, flags=re.DOTALL)
    text = html.unescape(text)
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[ \t\u00a0]+", " ", text)
    return text.strip()


def parse_cell_attrs_and_text(raw_cell: str) -> tuple[int, int, str]:
    """Split optional MediaWiki cell attributes (rowspan/colspan/style) from text."""
    colspan = 1
    rowspan = 1
    content = raw_cell
    if "|" in raw_cell:
        left, right = raw_cell.split("|", 1)
        # Only treat left as attributes if it looks like HTML attrs
        if re.search(r"\b(?:colspan|rowspan|style|align|valign|class|width|scope)\s*=", left, re.I):
            m_cs = re.search(r'colspan\s*=\s*"?(\d+)"?', left, re.I)
            m_rs = re.search(r'rowspan\s*=\s*"?(\d+)"?', left, re.I)
            if m_cs:
                colspan = int(m_cs.group(1))
            if m_rs:
                rowspan = int(m_rs.group(1))
            content = right
    return rowspan, colspan, clean_inline(content)


def parse_wikitable(block: str) -> dict:
    """Parse a MediaWiki {| ... |} block into a structured dict."""
    lines = block.splitlines()
    caption = None
    rows: list[list[dict]] = []
    cur_row: list[dict] = []

    def flush_row() -> None:
        nonlocal cur_row
        if cur_row:
            rows.append(cur_row)
            cur_row = []

    for line in lines[1:]:
        s = line.strip()
        if s.startswith("|}"):
            flush_row()
            break
        if s.startswith("|-"):
            flush_row()
            continue
        if s.startswith("|+"):
            cap = clean_inline(s[2:])
            if cap:
                caption = cap
            continue
        if s.startswith("!") or s.startswith("|"):
            is_header = s.startswith("!")
            sep = "!!" if is_header else "||"
            body = s[1:]
            # Also handle mixed '||' inside a '!' header line
            if is_header and "||" in body:
                parts = re.split(r"!!|\|\|", body)
            else:
                parts = body.split(sep)
            for part in parts:
                rs, cs, txt = parse_cell_attrs_and_text(part)
                cur_row.append(
                    {
                        "text": txt,
                        "is_header": is_header,
                        "rowspan": rs,
                        "colspan": cs,
                    }
                )
        elif cur_row and s:
            # Continuation line of previous cell
            prev = cur_row[-1]["text"]
            add = clean_inline(s)
            if add:
                cur_row[-1]["text"] = f"{prev} {add}".strip()

    flush_row()
    return {"caption": caption, "rows": rows}


def extract_page(wikitext: str, pdf_page: int) -> tuple[str, list[dict]]:
    """Return (plain_reference_text, structured_tables) for a ProofreadPage page."""
    # Remove <noinclude>...</noinclude> blocks (includes pagequality & running headers)
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL)
    # Apply verified diplomatic fixes before table parsing
    for old, new in VERIFIED_FIXES.get(pdf_page, []):
        if old not in body:
            raise AssertionError(f"Expected fix target not found on p.{pdf_page}: {old!r}")
        body = body.replace(old, new)

    tables: list[dict] = []
    out_lines: list[str] = []

    pos = 0
    while pos < len(body):
        start = body.find("{|", pos)
        if start == -1:
            prose = strip_templates(body[pos:])
            for ln in prose.splitlines():
                cl = clean_inline(ln)
                if cl:
                    out_lines.append(cl)
            break
        if start > pos:
            prose = strip_templates(body[pos:start])
            for ln in prose.splitlines():
                cl = clean_inline(ln)
                if cl:
                    out_lines.append(cl)
        end = body.find("|}", start + 2)
        if end == -1:
            raise AssertionError(f"Unclosed wikitable on p.{pdf_page}")
        block = body[start : end + 2]
        tbl = parse_wikitable(block)
        tables.append(tbl)
        if tbl["caption"]:
            out_lines.append(tbl["caption"])
        for row in tbl["rows"]:
            joined = " | ".join(c["text"] for c in row)
            joined = re.sub(r"[ \t]+", " ", joined).strip()
            if joined and joined != "|":
                out_lines.append(joined)
        pos = end + 2

    text = unicodedata.normalize("NFC", "\n".join(out_lines).strip())
    # Hygiene assertions: no leaked wiki/XML markup
    for bad in ("{{", "}}", "{|", "|}", "<noinclude", "<pagequality", "<br", "</"):
        if bad in text:
            raise AssertionError(f"Leaked markup {bad!r} on p.{pdf_page}: {text!r}")
    return text, tables


def main() -> int:
    if not DJVU_PATH.exists():
        print(f"Missing DjVu: {DJVU_PATH}", file=sys.stderr)
        return 1
    if not WS_RAW_PATH.exists():
        print(f"Missing WS JSON: {WS_RAW_PATH}", file=sys.stderr)
        return 1

    djvu_sha256 = sha256_file(DJVU_PATH)
    script_sha256 = sha256_file(Path(__file__).resolve())

    ws_data = json.loads(WS_RAW_PATH.read_text(encoding="utf-8"))
    by_pg: dict[int, dict] = {}
    for _pid, pv in ws_data["query"]["pages"].items():
        title = pv["title"]
        m = re.search(r"/([೦-೯0-9]+)$", title)
        if not m:
            continue
        pg = int(m.group(1).translate(KN_TO_ARABIC))
        rev = pv["revisions"][0]
        raw = rev["slots"]["main"]["*"]
        m_q = re.search(r'level="(\d+)"', raw)
        q = int(m_q.group(1)) if m_q else -1
        by_pg[pg] = {
            "title": title,
            "raw": raw,
            "revid": rev["revid"],
            "timestamp": rev["timestamp"],
            "user": rev["user"],
            "qlevel": q,
        }

    pages_dir = STAGE_DIR / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    # Remove any stale files in pages_dir
    for old in pages_dir.iterdir():
        if old.is_file():
            old.unlink()

    tables_sidecar: dict[str, list[dict]] = {}
    manifest_rows: list[dict] = []
    source_pairs: list[dict] = []
    digest_items: list[tuple[str, str, str]] = []

    total_tables = 0
    total_rows = 0
    total_chars = 0
    total_lines = 0

    for pdf_page, printed_page, desc in SELECTED_PAGES:
        info = by_pg[pdf_page]
        assert info["qlevel"] == 4, f"p.{pdf_page} is q={info['qlevel']}, expected q=4"
        page_id = f"{STRATUM}-p{pdf_page:03d}"

        tif_path = pages_dir / f"{page_id}.tif"
        png_path = pages_dir / f"{page_id}.png"
        subprocess.run(
            ["ddjvu", "-format=tiff", f"-page={pdf_page}", str(DJVU_PATH), str(tif_path)],
            check=True,
        )
        with Image.open(tif_path) as im:
            im.convert("RGB").save(png_path, format="PNG", optimize=True)
            width, height = im.size
        tif_path.unlink()

        truth_text, page_tables = extract_page(info["raw"], pdf_page)
        assert page_tables, f"No tables extracted on p.{pdf_page}"
        txt_path = pages_dir / f"{page_id}.txt"
        txt_bytes = truth_text.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        n_tables = len(page_tables)
        n_rows = sum(len(t["rows"]) for t in page_tables)
        n_chars = len(truth_text)
        n_lines = len(truth_text.splitlines())
        total_tables += n_tables
        total_rows += n_rows
        total_chars += n_chars
        total_lines += n_lines

        img_sha = sha256_file(png_path)
        txt_sha = sha256_bytes(txt_bytes)
        tables_sidecar[page_id] = page_tables
        digest_items.append((page_id, img_sha, txt_sha))

        kn_pg = str(pdf_page).translate(ARABIC_TO_KN)
        ref_url = (
            f"https://kn.wikisource.org/wiki/"
            f"ಪುಟ:ಸೃಷ್ಟಿವ್ಯಾಪಾರಗಳ_ನಿರೀಕ್ಷಣೆ.djvu/{kn_pg}"
        )

        row = {
            "collection": "Kannada Wikisource / Wikimedia Commons (Internet Archive scan)",
            "commons_file": COMMONS_FILE,
            "convention": (
                "Kannada Wikisource ProofreadPage q=4 (double-human validated) prose + "
                "structured wikitable transcriptions (table cells joined with ' | '; "
                "running page headers {{c|- .. -}}, {{gap}}, {{rule}} stripped; "
                "{{center}}/{{larger}}/{{vertical header}} unwrapped; NFC-normalized; "
                "1 verified diplomatic fix on p.80 removing copy-pasted 'ಉಷ್ಣ ವಾಹಕ ಯ೦ತ್ರ.'). "
                "Structured cell/span representation saved alongside in tables.json."
            ),
            "data_source": (
                f"M. Ramabrahma, Elementary Study of Natural Phenomena / "
                f"ಸೃಷ್ಟಿವ್ಯಾಪಾರಗಳ ನಿರೀಕ್ಷಣೆ (Dharwar: Karnatak Printing Works, 1921; "
                f"Public Domain via Internet Archive {IA_ID} / Wikimedia Commons). "
                f"Ground truth extracted deterministically by n359_kn_srstivyapara_1921_tables.py "
                f"from Kannada Wikisource ProofreadPage q=4 revision {info['revid']}."
            ),
            "document_date": "1921",
            "document_type": (
                "Printed Kannada scientific/meteorological observation tables (1921; "
                "TOC, errata table, sundial/cloud/wind/thermometer/hygrometer/barometer logs, "
                "30-day rainfall log, Indian city rainfall & 13x13 rotated temperature matrices, "
                "9-col meteorological log with 4-col colspan & 90-deg vertical headers)"
            ),
            "era": "1921 letterpress edition (early 20th-century colonial South India)",
            "era_bucket": "1900_present",
            "height": height,
            "ia_identifier": IA_ID,
            "image_sha256": img_sha,
            "image_url": IMAGE_URL,
            "item_url": WORK_URL,
            "kind": "20th-century printed Kannada meteorological/scientific tables (1921)",
            "language": "Kannada",
            "licence": "Public Domain (1921 publication; kn.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": pdf_page,
            "printed_page": printed_page,
            "publication_city": "Dharwar",
            "publication_country": "British India (India)",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Knda",
            "source": SOURCE_KEY,
            "source_djvu_sha256": djvu_sha256,
            "source_filename": f"File:{COMMONS_FILE}#page={pdf_page}",
            "stratum": STRATUM,
            "table_count": n_tables,
            "table_rows_total": n_rows,
            "track": "tables-ledgers",
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "truth_sha256": txt_sha,
            "width": width,
            "work_url": WORK_URL,
            "ws_qlevel": 4,
            "ws_revid": info["revid"],
            "ws_user": info["user"],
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
                "language": "Kannada",
                "script": "Knda",
                "title": f"Srstivyaparagala Niriksane (1921) p.{pdf_page} ({desc})",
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

    # Canonical draw_sha256 over sorted page_id:image_sha256:truth_sha256 lines
    digest_payload = "\n".join(f"{p}:{i}:{t}" for p, i, t in sorted(digest_items)).encode("utf-8")
    draw_sha256 = sha256_bytes(digest_payload)

    summary = {
        "stratum": STRATUM,
        "source": SOURCE_KEY,
        "pages": len(SELECTED_PAGES),
        "tables": total_tables,
        "rows": total_rows,
        "chars": total_chars,
        "lines": total_lines,
        "draw_sha256": draw_sha256,
        "tables_sha256": tables_sha256,
        "script_sha256": script_sha256,
        "source_djvu_sha256": djvu_sha256,
    }
    (STAGE_DIR / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
