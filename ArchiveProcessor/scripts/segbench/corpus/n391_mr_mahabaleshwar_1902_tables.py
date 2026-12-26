#!/usr/bin/env python3
"""Deterministic extractor & stager for N391: Mahabaleshwar (1902) Marathi botanical tables.

Source:
  Dattatray Kamalakar Dikshit (दत्तात्रय कमलाकर दीक्षित),
  *महाबळेश्वर. क्षेत्र व सॅनिटेरियम याचें वर्णन.* (*Mahabaleshwar*),
  Dnyanprakash Press (ज्ञानप्रकाश), Pune, 1902 (preface by Gopal Krishna Gokhale
  dated Pune, 18 October 1902).
  Public Domain scan on Wikimedia Commons (from Internet Archive):
  `File:महाबळेश्वर.djvu`
  (419 pp., 60,979,693 B,
  SHA-1 0352a99083db84f8ffbda6b0e98cef918847539e,
  SHA-256 ed06b7691a23290096fc6b971aa7b31deeea4ed5cff21ce3345fa84480b197fa).

Ground truth:
  Marathi Wikisource ProofreadPage q=4 (validated — double-proofread by independent
  human contributors) structured 3-column wikitables + introductory prose on p. 129.

First Marathi / Devanagari (Deva) historical printed tabular cluster for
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
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-n390-mr-mahabaleshwar"
    )
)
DJVU_PATH = CACHE_DIR / "mahabaleshwar_1902.djvu"
WS_DIR = CACHE_DIR / "wikisource"
RENDERS_DIR = CACHE_DIR / "renders"
STAGE_DIR = CACHE_DIR / "stage_N391"

STRATUM = "N391"
SOURCE_KEY = "mr-mahabaleshwar-1902-tables"
COMMONS_FILE = "महाबळेश्वर.djvu"
IMAGE_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/e/eb/"
    "%E0%A4%AE%E0%A4%B9%E0%A4%BE%E0%A4%AC%E0%A4%B3%E0%A5%87%E0%A4%B6%E0%A5%8D%E0%A4%B5%E0%A4%B0.djvu"
)
WORK_URL = "https://mr.wikisource.org/wiki/अनुक्रमणिका:महाबळेश्वर.djvu"

# 12 visually inspected, unclipped, q=4 (double-proofread/validated) Marathi 1902
# botanical table pages (PDF/DjVu pp. 129–139, 142; printed pp. 94–104, 107).
# Skipping p.140 (sparse) and p.143 (compositor header typo on scan: 'संस्कृत' vs 'प्राकृत').
SELECTED_PAGES: list[tuple[int, str, str]] = [
    (129, "94", "Introductory prose + botanical table header & entries १–५ (आ)"),
    (130, "95", "Botanical table entries ६–१८ (आ, इ, उ, ए/ऐ, ओ, अं)"),
    (131, "96", "Botanical table entries १९–३४ (क)"),
    (132, "97", "Botanical table entries ३५–४९ (क)"),
    (133, "98", "Botanical table entries ५०–६५ (ख, ग)"),
    (134, "99", "Botanical table entries ६६–७८ (घ, च, ज)"),
    (135, "100", "Botanical table entries ७९–९१ (ट, ड, ढ, त)"),
    (136, "101", "Botanical table entries ९२–१०४ (त, थ, द, ध, न)"),
    (137, "102", "Botanical table entries १०५–१२१ (न, प)"),
    (138, "103", "Botanical table entries १२२–१३६ (प, फ, ब)"),
    (139, "104", "Botanical table entries १३७–१५२ (भ, म)"),
    (142, "107", "Botanical table entries १७८–१८९ (श, स)"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_inline(text: str) -> str:
    # Unwrap common formatting templates
    for _ in range(3):
        text = re.sub(r"\{\{align\|[^|}]+\|([^{}]*)\}\}", r"\1", text)
        text = re.sub(r"\{\{center\|([^{}]*)\}\}", r"\1", text)
        text = re.sub(r"\{\{gap\}\}", " ", text)
    # Remove HTML formatting tags
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"</?(?:big|small|center|span|div|b|i|u|sup|sub)(?:\s+[^>]*)?>", "", text, flags=re.IGNORECASE)
    # Remove wiki bold/italic quotes
    text = text.replace("'''", "").replace("''", "")
    text = html.unescape(text)
    text = unicodedata.normalize("NFC", text)
    # Normalize internal whitespace
    text = re.sub(r"[ \t\u00a0]+", " ", text).strip()
    return text


def parse_wikitable(block: str) -> dict:
    """Parse a single MediaWiki {| ... |} table into structured rows/cells."""
    # Remove opening {| ... and closing |}
    body = re.sub(r"^\{\|[^\n]*\n?", "", block.strip())
    body = re.sub(r"\|\}\s*$", "", body.strip())

    raw_rows = re.split(r"(?:^|\n)\|-[^\n]*\n?", body)
    rows: list[list[dict]] = []
    for raw_row in raw_rows:
        raw_row = raw_row.strip()
        if not raw_row:
            continue
        cells: list[dict] = []
        is_header = False
        for line in raw_row.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("!"):
                is_header = True
                parts = line[1:].split("!!")
                for part in parts:
                    # Strip cell attributes before first '|' if present
                    if "|" in part:
                        part = part.split("|", 1)[1]
                    cells.append({"text": clean_inline(part), "header": True, "colspan": 1, "rowspan": 1})
            elif line.startswith("|"):
                parts = line[1:].split("||")
                for part in parts:
                    # Only treat single '|' inside a cell as attr separator if left side has attr syntax
                    if "|" in part and re.match(r"^\s*(?:style|class|align|colspan|rowspan|scope)\s*=", part):
                        part = part.split("|", 1)[1]
                    cells.append({"text": clean_inline(part), "header": False, "colspan": 1, "rowspan": 1})
            else:
                if cells:
                    cells[-1]["text"] = clean_inline(cells[-1]["text"] + " " + line)
        if cells:
            rows.append(cells)
    return {
        "header_present": any(c["header"] for r in rows[:1] for c in r) if rows else False,
        "num_rows": len(rows),
        "num_cols": max((len(r) for r in rows), default=0),
        "rows": rows,
    }


def extract_page(wikitext: str) -> tuple[str, list[dict]]:
    # Strip <noinclude>...</noinclude> running headers/pagequality tags
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL)
    body = body.strip()

    tables: list[dict] = []
    out_lines: list[str] = []

    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", body, flags=re.DOTALL):
        before = body[pos : m.start()].strip()
        if before:
            for para in re.split(r"\n\s*\n", before):
                cleaned = clean_inline(para.replace("\n", " "))
                if cleaned:
                    out_lines.append(cleaned)
        tbl = parse_wikitable(m.group(0))
        tables.append(tbl)
        for row in tbl["rows"]:
            out_lines.append(" | ".join(c["text"] for c in row))
        pos = m.end()

    after = body[pos:].strip()
    if after:
        for para in re.split(r"\n\s*\n", after):
            cleaned = clean_inline(para.replace("\n", " "))
            if cleaned:
                out_lines.append(cleaned)

    truth_text = "\n".join(out_lines) + "\n"
    return truth_text, tables


def main() -> int:
    assert DJVU_PATH.exists(), f"Missing DjVu: {DJVU_PATH}"
    djvu_sha256 = sha256_file(DJVU_PATH)
    script_sha256 = sha256_file(Path(__file__))

    pages_dir = STAGE_DIR / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    tables_sidecar: dict[str, list[dict]] = {}
    manifest_rows: list[dict] = []
    source_pairs: list[dict] = []
    digest_items: list[tuple[str, str, str]] = []

    total_tables = 0
    total_rows = 0
    total_chars = 0
    total_lines = 0

    for idx, (djvu_page, printed_page, desc) in enumerate(SELECTED_PAGES, start=1):
        page_id = f"{STRATUM}-p{djvu_page:03d}"
        src_png = RENDERS_DIR / f"p{djvu_page}.png"
        dst_png = pages_dir / f"{page_id}.png"
        if not src_png.exists():
            ppm = RENDERS_DIR / f"p{djvu_page}.ppm"
            subprocess.run(
                ["ddjvu", "-format=ppm", f"-page={djvu_page}", "-scale=200", str(DJVU_PATH), str(ppm)],
                check=True,
            )
            with Image.open(ppm) as im:
                im.save(src_png)
            ppm.unlink(missing_ok=True)

        # Copy lossless PNG into stage dir
        dst_png.write_bytes(src_png.read_bytes())
        with Image.open(dst_png) as im:
            width, height = im.size

        ws_json = json.loads((WS_DIR / f"p{djvu_page:03d}.json").read_text(encoding="utf-8"))
        wt = ws_json["content"]
        mq = re.search(r'pagequality level="(\d)"', wt)
        qlevel = int(mq.group(1)) if mq else -1
        assert qlevel == 4, f"Expected q=4 validated page on p.{djvu_page}, got {qlevel}"

        truth_text, page_tables = extract_page(wt)
        assert page_tables, f"No tables extracted on p.{djvu_page}"
        leaks = re.findall(r"\{\{|\}\}|<|>|\{\||\|\}|'''", truth_text)
        assert not leaks, f"Leaked markup on p.{djvu_page}: {leaks}"

        txt_path = pages_dir / f"{page_id}.txt"
        txt_bytes = truth_text.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        n_tables = len(page_tables)
        n_rows = sum(t["num_rows"] for t in page_tables)
        n_chars = len(truth_text)
        n_lines = len(truth_text.splitlines())
        total_tables += n_tables
        total_rows += n_rows
        total_chars += n_chars
        total_lines += n_lines

        img_sha = sha256_file(dst_png)
        txt_sha = sha256_bytes(txt_bytes)
        tables_sidecar[page_id] = page_tables
        digest_items.append((page_id, img_sha, txt_sha))

        ref_url = f"https://mr.wikisource.org/wiki/पान:महाबळेश्वर.djvu/{djvu_page}"

        row = {
            "collection": "Marathi Wikisource / Wikimedia Commons (Internet Archive PD scan)",
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit (107 shards / 99,491 records, "
                "0 Marathi records, 933 Devanagari-script-regex records, fast index, 92.2 MB peak RSS): "
                "0 metadata hits, 3 unrelated text identifier hits matching generic surname 'दीक्षित' "
                "(devanagari/diksita1895_00c, postocr/BHSv1S1_page-093, postocr/BHSv1S1_page-096), "
                "0/65 passage hits, 0/99,491 exact image SHA-256 hits (incl. source DjVu SHA-256), "
                "0/28,080 held-out perceptual matches (0 borderline), 0/66 intradraw matches "
                "(0 borderline), 0 manifest duplicates."
            ),
            "commons_file": COMMONS_FILE,
            "convention": (
                "Marathi Wikisource ProofreadPage q=4 (validated — double-proofread by two "
                "independent contributors) prose + structured 3-column wikitable transcriptions "
                "(table cells joined with ' | '; <noinclude> running headers and formatting "
                "templates stripped; HTML entities unescaped; NFC-normalized; Devanagari numerals "
                "and orthography preserved verbatim). Structured cell/span representation saved "
                "alongside in tables.json."
            ),
            "data_source": (
                f"Dattatray Kamalakar Dikshit, Mahabaleshwar (महाबळेश्वर; 1902, Dnyanprakash Press, Pune; "
                f"Public Domain PD-old-70-expired via Wikimedia Commons). Ground truth extracted "
                f"deterministically by n391_mr_mahabaleshwar_1902_tables.py from Marathi Wikisource "
                f"ProofreadPage q={qlevel} revision {ws_json['revid']}."
            ),
            "document_date": "1902",
            "document_type": (
                "Printed early-20th-century Marathi botanical/medicinal-plant index tables "
                "(1902 Pune movable type; 3-column ruled table with Devanagari numerals, "
                "alphabet section headers, Prakrit/Konkani & Sanskrit plant names, sparse cells, "
                "and introductory prose on p. 129)"
            ),
            "era": "1902 Dnyanprakash Press Pune edition",
            "era_bucket": "1900_1949",
            "height": height,
            "image_sha256": img_sha,
            "image_url": IMAGE_URL,
            "item_url": WORK_URL,
            "kind": "Early-20th-century printed Marathi botanical index tables (1902)",
            "language": "Marathi",
            "licence": "Public Domain (PD-old-70-expired, 1902 publication; mr.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "page_id": page_id,
            "pdf_page": djvu_page,
            "printed_page": printed_page,
            "publication_city": "Pune",
            "publication_country": "India",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Deva",
            "source": SOURCE_KEY,
            "source_filename": f"File:{COMMONS_FILE}#page={djvu_page}",
            "source_pdf_sha256": djvu_sha256,
            "stratum": STRATUM,
            "table_count": n_tables,
            "table_rows_total": n_rows,
            "track": "tables-ledgers",
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "truth_sha256": txt_sha,
            "width": width,
            "work_url": WORK_URL,
            "ws_qlevel": qlevel,
            "ws_revid": ws_json["revid"],
            "ws_user": ws_json["user"],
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
                "language": "Marathi",
                "script": "Deva",
                "title": f"Mahabaleshwar (1902) p.{djvu_page} ({desc})",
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
        "chars": total_chars,
        "lines": total_lines,
        "draw_sha256": draw_sha256,
        "tables_sha256": tables_sha256,
        "script_sha256": script_sha256,
        "source_pdf_sha256": djvu_sha256,
    }
    (STAGE_DIR / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
