#!/usr/bin/env python3
"""Deterministic extractor & stager for N419: Pan-Armenian Consultations 1912-1920 tables.

Source:
  National Archives of Armenia (Հայաստանի ազգային արխիվ),
  *Համահայկական խորհրդակցություններ (1912–1920 թթ.)*
  (*Pan-Armenian Consultations / Conferences, 1912–1920*),
  Yerevan, 2004 (archival documents of the Armenian National Bureau and
  National Congresses, 1912–1920).
  Wikimedia Commons (Public Domain `PD-old-70` declaration; National Library of
  Armenia scan, supported by Wikimedia Armenia 2018):
  `File:Հակահայկական խորհրդատվություններ (1912-1920թ․թ․).djvu`
  (note: filename contains an uploader typo; Index page gives the true title
  `Համահայկական խորհրդակցւոթյուններ (1912-1920թ․թ․)`, 778 pp., 50,029,335 B,
  SHA-1 `32e9bd0b895614a344b42e7187c9cc8f2c652582`, publish_image=false).

Ground truth:
  Armenian Wikisource ProofreadPage q=3 (human-proofread) multi-column
  historical archival tables, financial ledgers, delegate registers, electoral
  district population/quota tables, and congress directories (both Eastern and
  Western Armenian orthography).

First Armenian (Armn) historical printed tabular cluster for
tier4:tables-ledgers (ArchiveOCR-Index Cat 3).
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import unicodedata
from pathlib import Path

from PIL import Image

CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-acq5-hy-check"
    )
)
WS_DIR = CACHE_DIR / "ws"
WS_META_PATH = CACHE_DIR / "ws_meta.json"
PAGES_DIR = CACHE_DIR / "pages"
STAGE_DIR = CACHE_DIR / "stage_N419"

STRATUM = "N419"
SOURCE_KEY = "hy-panarmenian-1912-1920-tables"
COMMONS_FILE = "Հակահայկական խորհրդատվություններ (1912-1920թ․թ․).djvu"
COMMONS_SHA1 = "32e9bd0b895614a344b42e7187c9cc8f2c652582"
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/b/b0/"
    "%D5%80%D5%A1%D5%AF%D5%A1%D5%B0%D5%A1%D5%B5%D5%AF%D5%A1%D5%AF%D5%A1%D5%B6_"
    "%D5%AD%D5%B8%D6%80%D5%B0%D6%80%D5%A4%D5%A1%D5%BF%D5%BE%D5%B8%D6%82%D5%A9%D5%B5%D5%B8%D6%82%D5%B6%D5%B6%D5%A5%D6%80_"
    "%281912-1920%D5%A9%E2%80%A4%D5%A9%E2%80%A4%29.djvu"
)
WORK_URL = (
    "https://hy.wikisource.org/wiki/"
    "Ինդեքս:Հակահայկական_խորհրդատվություններ_(1912-1920թ․թ․).djvu"
)

# 12 visually inspected, unclipped, q=3 (human-proofread) tabular pages
# spanning five distinct archival table/ledger genres (1914-1920 documents).
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (69, "77", "Cashbook income/expense financial ledger (Sept 1914 - May 1915, rubles/kopeks)"),
    (97, "105", "American-Armenian voluntary groups remittance dollar ledger (1915-1916, total 25,800)"),
    (224, "232", "National representative assembly delegate quota allocation table (1-10 factions, total 35)"),
    (226, "234", "National Conference delegate register N 28 (rows 1-37, ruled 5-col header, ditto marks)"),
    (227, "235", "National Conference delegate register N 28 cont. (rows 38-72, ditto marks)"),
    (228, "236", "National Conference delegate register N 28 cont. (rows 73-109, ditto marks)"),
    (229, "237", "National Conference delegate register N 28 cont. (rows 110-144, ditto marks)"),
    (230, "238", "National Conference delegate register N 28 cont. (rows 145-179, ditto marks)"),
    (231, "239", "National Conference delegate register N 28 cont. (rows 180-209, ditto marks)"),
    (232, "240", "National Conference delegate register N 28 cont. (rows 210-228) + Section N 29 2-col table"),
    (287, "295", "Second Western Armenian Congress electoral district population & quota table (1-15, dot leaders)"),
    (496, "504", "1919 Paris National Congress delegate directory (Western Armenian orthography, 2-col ditto marks)"),
]

# Visually verified scan-vs-wikisource corrections (documented verbatim).
VERIFIED_CORRECTIONS: dict[int, list[tuple[str, str, str]]] = {
    69: [
        (
            "19150. ՄԱՅԻՍԻ",
            "1915Թ. ՄԱՅԻՍԻ",
            "Header prints '1915Թ.' (Armenian letter Թ for թիվ); Wikisource OCR had digit '0'.",
        ),
    ],
    97: [
        (
            "... 15 || 1300 ...",
            "... 16 || 1300 ...",
            "March 1915 remittance date prints '16' next to '1300', not '15'.",
        ),
    ],
    287: [
        (
            "Տանոթ.-",
            "Ծանոթ.-",
            "Note marker prints 'Ծանոթ.-' (note); Wikisource OCR had 'Տ' for 'Ծ'.",
        ),
        (
            "թաղկացած",
            "բաղկացած",
            "Image prints 'բաղկացած' (composed of); Wikisource OCR had 'թ' for 'բ'.",
        ),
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
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S | re.I)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(
        r"</?(?:center|small|big|span|div|sub|sup|b|i|u|poem|nowiki|noinclude|includeonly)[^>]*>",
        "",
        s,
        flags=re.I,
    )
    # Keep inner text of layout-alignment templates
    s = re.sub(r"\{\{(?:Կենտրոն|Աջաթև|Ձախաթև|կենտրոն|աջաթև|ձախաթև)\|([^}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^}]*\}\}", "", s)
    s = re.sub(r"'''+", "", s)
    s = re.sub(r"''", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


def strip_cell_attr(cell: str) -> str:
    if "|" in cell and re.match(r'^[\w\-]+\s*=', cell.split("|", 1)[0].strip()):
        return cell.split("|", 1)[1].strip()
    return cell.strip()


def parse_wikitable(block: str) -> list[list[str]]:
    rows: list[list[str]] = []
    cur: list[str] = []
    for raw_line in block.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("{|") or line.startswith("|}"):
            continue
        if line.startswith("|-"):
            if cur:
                rows.append(cur)
                cur = []
            continue
        if line.startswith("!") or line.startswith("|"):
            sep = "||" if "||" in line else ("!!" if "!!" in line else None)
            content = line[1:].strip()
            if sep:
                cells = [clean_text(strip_cell_attr(c)) for c in content.split(sep)]
            else:
                cells = [clean_text(strip_cell_attr(content))]
            cur.extend(cells)
        elif cur:
            cur[-1] = clean_text(cur[-1] + " " + line)
    if cur:
        rows.append(cur)
    return [r for r in rows if any(c for c in r)]


def extract_page(djvu_page: int) -> tuple[str, list[list[list[str]]]]:
    raw = (WS_DIR / f"p{djvu_page:03d}.wikitext").read_text(encoding="utf-8")
    for old, new, _reason in VERIFIED_CORRECTIONS.get(djvu_page, []):
        if old not in raw:
            raise ValueError(f"p.{djvu_page}: correction target not found: {old!r}")
        raw = raw.replace(old, new, 1)

    # Remove <noinclude>...</noinclude> headers/footers
    body = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S | re.I)

    tables: list[list[list[str]]] = []
    out_lines: list[str] = []
    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", body, flags=re.S):
        pre = body[pos : m.start()]
        for ln in pre.splitlines():
            cl = clean_text(ln)
            if cl:
                out_lines.append(cl)
        trows = parse_wikitable(m.group(0))
        if trows:
            tables.append(trows)
            for r in trows:
                out_lines.append(" | ".join(r))
        pos = m.end()
    post = body[pos:]
    for ln in post.splitlines():
        cl = clean_text(ln)
        if cl:
            out_lines.append(cl)

    text = unicodedata.normalize("NFC", "\n".join(out_lines) + "\n")
    leaks = re.findall(r"(\{\{|\}\}|\{\||\|\}|<[a-zA-Z/]|'''|__)", text)
    if leaks:
        raise ValueError(f"p.{djvu_page}: leaked markup detected: {leaks[:5]}")
    return text, tables


def main() -> None:
    ws_meta = json.loads(WS_META_PATH.read_text(encoding="utf-8"))
    img_out = STAGE_DIR / "images"
    txt_out = STAGE_DIR / "truth"
    img_out.mkdir(parents=True, exist_ok=True)
    txt_out.mkdir(parents=True, exist_ok=True)

    manifest_rows = []
    tables_sidecar = {}

    for djvu_page, printed_page, desc in SELECTED_PAGES:
        page_id = f"{STRATUM}-p{djvu_page:03d}"
        src_img = PAGES_DIR / f"p{djvu_page:03d}.jpg"
        if not src_img.exists():
            raise FileNotFoundError(src_img)
        img_bytes = src_img.read_bytes()
        dst_img = img_out / f"{page_id}.jpg"
        dst_img.write_bytes(img_bytes)

        with Image.open(dst_img) as im:
            width, height = im.size

        text, tables = extract_page(djvu_page)
        dst_txt = txt_out / f"{page_id}.txt"
        txt_bytes = text.encode("utf-8")
        dst_txt.write_bytes(txt_bytes)

        row_total = sum(len(t) for t in tables)
        cell_total = sum(len(r) for t in tables for r in t)
        meta = ws_meta[str(djvu_page)]

        tables_sidecar[page_id] = {
            "djvu_page": djvu_page,
            "printed_page": printed_page,
            "description": desc,
            "tables": tables,
            "table_count": len(tables),
            "row_count": row_total,
            "cell_count": cell_total,
        }

        manifest_rows.append(
            {
                "collection": "Armenian Wikisource / Wikimedia Commons (PD-old-70; National Library of Armenia)",
                "commons_file": COMMONS_FILE,
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit (107 shards / 99,491 records, "
                    "0 Armenian records, 7 Armenian-script-regex records, fast index, 71.91 MB peak RSS): "
                    "0 metadata hits, 3 unrelated European/Finnish text hits "
                    "(dta/liszt_voelkerrecht_1898_page_118, dta/liszt_voelkerrecht_1898_page_217, "
                    "finlam/train_588), 0/691 passage hits, 0/99,491 exact image SHA-256 hits, "
                    "0/28,080 held-out perceptual matches (16 unrelated borderline), "
                    "0/66 intradraw matches (4 expected same-book layout borderline), "
                    "0 manifest duplicates."
                ),
                "convention": (
                    "Armenian Wikisource ProofreadPage q=3 (human-proofread) multi-column archival "
                    "tables, financial ledgers, delegate registers, and electoral quota schedules "
                    "(columns joined with ' | '; <noinclude> running headers and formatting tags "
                    "stripped; layout templates {{Կենտրոն}}/{{Աջաթև}} unwrapped to inner text; "
                    "HTML entities unescaped; NFC-normalized). Three visually verified scan-vs-wikisource "
                    "corrections applied: p.69 '19150.' -> '1915Թ.'; p.97 date '15' -> '16'; "
                    "p.287 'Տանոթ.-' -> 'Ծանոթ.-' and 'թաղկացած' -> 'բաղկացած'. "
                    "Structured cell/row representation saved alongside in tables.json."
                ),
                "data_source": (
                    "National Archives of Armenia, Համահայկական խորհրդակցություններ (1912–1920 թթ.) "
                    "(Pan-Armenian Consultations / Conferences, 1912–1920; Yerevan, 2004 edition compiling "
                    "1912–1920 archival documents; Wikimedia Commons File:Հակահայկական խորհրդատվություններ "
                    f"(1912-1920թ․թ․).djvu, SHA-1 {COMMONS_SHA1}). Ground truth extracted deterministically "
                    f"by n419_hy_panarmenian_1912_1920_tables.py from Armenian Wikisource ProofreadPage q=3 "
                    f"revision {meta['revid']}."
                ),
                "document_date": "1914-1919",
                "document_type": (
                    "Printed archival financial ledgers, delegate registers, quota allocation tables, "
                    "electoral district population tables, and congress directories (Eastern & Western Armenian)"
                ),
                "era": "1914-1919 archival documents (2004 National Archives of Armenia printed edition)",
                "era_bucket": "1900_1949",
                "height": height,
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": IMAGE_URL,
                "item_url": WORK_URL,
                "kind": "Printed Armenian archival financial ledgers, delegate registers & quota tables (1914-1919 docs, 2004 ed.)",
                "language": "Armenian",
                "licence": "Public domain (PD-old-70 tag on Wikimedia Commons for 1912-1917 National Bureau documents; hy.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": True,
                "page_id": page_id,
                "pdf_page": djvu_page,
                "printed_page": printed_page,
                "publication_city": "Yerevan",
                "publication_country": "Armenia",
                "publish_image": False,
                "reference_url": f"https://hy.wikisource.org/wiki/Էջ:{COMMONS_FILE}/{djvu_page}",
                "script": "Armn",
                "source": SOURCE_KEY,
                "source_djvu_sha1": COMMONS_SHA1,
                "source_filename": f"File:{COMMONS_FILE}#page={djvu_page}",
                "stratum": STRATUM,
                "table_count": len(tables),
                "table_entries_total": cell_total,
                "table_rows_total": row_total,
                "track": "tables-ledgers",
                "truth_chars": len(text.rstrip("\n")),
                "truth_lines": len(text.rstrip("\n").splitlines()),
                "truth_sha256": sha256_bytes(txt_bytes),
                "width": width,
                "work_url": WORK_URL,
                "ws_qlevel": 3,
                "ws_revid": meta["revid"],
                "ws_user": meta["user"],
            }
        )
        print(
            f"{page_id} (printed {printed_page:>3s}): {width}x{height} | "
            f"tables={len(tables)} rows={row_total:2d} cells={cell_total:3d} "
            f"chars={len(text.rstrip(chr(10))):4d} lines={len(text.rstrip(chr(10)).splitlines()):2d}"
        )

    tables_path = STAGE_DIR / "tables.json"
    tables_bytes = (
        json.dumps(tables_sidecar, ensure_ascii=False, indent=2) + "\n"
    ).encode("utf-8")
    tables_path.write_bytes(tables_bytes)
    tables_sha = sha256_bytes(tables_bytes)

    manifest_path = STAGE_DIR / "manifest.jsonl"
    with manifest_path.open("w", encoding="utf-8") as f:
        for row in manifest_rows:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    tot_tables = sum(r["table_count"] for r in manifest_rows)
    tot_rows = sum(r["table_rows_total"] for r in manifest_rows)
    tot_cells = sum(r["table_entries_total"] for r in manifest_rows)
    tot_chars = sum(r["truth_chars"] for r in manifest_rows)
    tot_lines = sum(r["truth_lines"] for r in manifest_rows)
    print(
        f"\nStaged {len(manifest_rows)} pages -> {STAGE_DIR}\n"
        f"  tables={tot_tables}, rows={tot_rows}, cells={tot_cells}, "
        f"chars={tot_chars}, lines={tot_lines}\n"
        f"  tables.json SHA-256: {tables_sha}"
    )


if __name__ == "__main__":
    main()
