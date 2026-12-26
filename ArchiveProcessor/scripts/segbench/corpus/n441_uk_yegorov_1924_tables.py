#!/usr/bin/env python3
"""Deterministic extractor & stager for N441: Prof. Yegorov 1924 Ukrainian agricultural tables.

Source:
  Проф. Єгоров (Prof. M. O. Yehorov / Yegorov), «Як збільшити врожай»
  (*How to Increase Crop Yield*), Черкаси (Cherkasy): Державне видавництво України
  (State Publishing House of Ukraine), 1924 (Public Domain on Wikimedia Commons):
  `File:Єгоров. Як збільшити врожай (Черкаси, 1924).djvu`
  (23 pp., 844,542 B, SHA-1 `8a20994caf453f7c91d04d410f0da1fe90055848`,
  publish_image=false conservatively).

Ground truth:
  Ukrainian Wikisource (`uk.wikisource.org`) ProofreadPage q=3/q=4 (human-proofread /
  validated; Index `Progress=V`) Ukrainian (`uk`, `Cyrl`) agricultural experiment
  station statistical yield tables:
  - Sumy, Nosivka & Ploty experimental station crop yield summaries
  - Multi-level `colspan`/`rowspan` ruled matrices comparing fallow timing, manure,
    superphosphate/Thomas slag, crop rotation, intercropping, sowing dates, and
    potato/maize variety trials (in *пудів на десятину*)
  - Includes a 9-column ruled matrix with rotated vertical header (p. 15) and a
    two-human-validated q=4 page (p. 8).

Diplomatic convention:
  - `{{errata|printed|corrected}}` -> `printed` (what is inked on the page)
  - `{{smaller|text}}`, `{{sp|text[|width]}}`, `{{c|text}}` -> `text`
  - `{{gap|...}}`, `{{dhr}}`, `{{nop}}`, `{{block center/s}}`, `{{block center/e}}`,
    `<noinclude>...</noinclude>` stripped
  - `<ref>...</ref>` formatted inline as `[...]` (bounded so unclosed refs never cross tables)
  - Structured row/cell/span sidecar saved alongside as `tables.json`.

Second Cyrillic (`Cyrl`) historical printed tabular cluster for
tier4:tables-ledgers (ArchiveOCR-Index Cat 3), completing the 2-cluster script
cap alongside N351 (1898 Russian imperial statistical tables).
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

STRATUM = "N441"
SOURCE_ID = "uk-yegorov-1924-tables"
COMMONS_FILE = "Єгоров. Як збільшити врожай (Черкаси, 1924).djvu"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/a/ab/"
    "%D0%84%D0%B3%D0%BE%D1%80%D0%BE%D0%B2._%D0%AF%D0%BA_%D0%B7%D0%B1%D1%96%D0%BB"
    "%D1%8C%D1%88%D0%B8%D1%82%D0%B8_%D0%B2%D1%80%D0%BE%D0%B6%D0%B0%D0%B9_%28%D0"
    "%A7%D0%B5%D1%80%D0%BA%D0%B0%D1%81%D0%B8%2C_1924%29.djvu"
)
REFERENCE_INDEX_URL = (
    "https://uk.wikisource.org/wiki/"
    + urllib.parse.quote("Індекс:" + COMMONS_FILE.replace(" ", "_"))
)
EXPECTED_DJVU_SIZE = 844542
EXPECTED_DJVU_SHA1 = "8a20994caf453f7c91d04d410f0da1fe90055848"

DEFAULT_CACHE_DIR = pathlib.Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-uk-yegorov-1924-tables"
    )
)
DEFAULT_STAGE_DIR = DEFAULT_CACHE_DIR / "stage_N441"

# 12 visually inspected, crisp, unclipped, table-dense pages (DjVu p. == book p.).
# Skipped p. 6 (heavy right-edge scanner speckle) and p. 22 (darkened right address column).
PAGES: list[tuple[int, str, str]] = [
    (5, "5", "Average regional crop yield table (10 crops, brace-grouped unit in poods/desyatina)"),
    (7, "7", "3 ruled multi-header tables comparing April vs late fallow and manured vs unmanured yield"),
    (8, "8", "6-column double-header winter rye/oats/total gain table with footnote (q=4 validated)"),
    (9, "9", "Superphosphate/Thomas slag comparison table + 6-column crop rotation brace table"),
    (10, "10", "Intercropping oats/poppy/carrot matrix + side-by-side early/late potato variety table"),
    (11, "11", "Side-by-side dent/flint maize variety table + 2-column Nosivka station rye/oats table"),
    (12, "12", "Clover superphosphate excess yield table + station-vs-peasant yield comparison table"),
    (13, "13", "Leader-dot mineral fertilizer excess table + ruled 5-crop phosphate gain table"),
    (14, "14", "Manure excess yield table + Ploty station 7-column winter/spring crop comparison table"),
    (15, "15", "Fallow timing table + 9-column matrix table with vertical rotated column header"),
    (16, "16", "6-column spring grain fallow-timing matrix + 2-year potato variety trial table"),
    (18, "18", "Manure effect on winter rye table + sowing-date winter rye/wheat yield table"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha1_bytes(data: bytes) -> str:
    return hashlib.sha1(data).hexdigest()


def _clean_inline(text: str) -> str:
    # Unwrap templates deterministically (diplomatic: printed text first arg)
    for _ in range(3):
        prev = text
        text = re.sub(r"\{\{errata\|([^}|]*)\|[^}]*\}\}", r"\1", text, flags=re.IGNORECASE)
        text = re.sub(r"\{\{smaller\|([^}]*)\}\}", r"\1", text, flags=re.IGNORECASE)
        text = re.sub(r"\{\{sp\|([^}|]*)(?:\|[^}]*)?\}\}", r"\1", text, flags=re.IGNORECASE)
        text = re.sub(r"\{\{c\|([^}]*)\}\}", r"\1", text, flags=re.IGNORECASE)
        text = re.sub(r"\{\{(?:gap|dhr|nop)(?:\|[^}]*)?\}\}", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"\{\{block center/[se]\}\}", "", text, flags=re.IGNORECASE)
        if text == prev:
            break
    # Remove wikilinks if any
    text = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    # Remove HTML formatting / breaks keeping text
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"<references\s*/?>", "", text, flags=re.IGNORECASE)
    text = re.sub(
        r"<ref[^>]*>(.*?)</ref>",
        lambda m: " [" + re.sub(r"\s+", " ", m.group(1)).strip() + "]",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    text = re.sub(
        r"</?(?:h\d|span|div|center|small|big|b|i|u)[^>]*>",
        "",
        text,
        flags=re.IGNORECASE,
    )
    # Strip wiki bold/italic markers
    text = text.replace("'''", "").replace("''", "")
    text = html.unescape(text)
    text = unicodedata.normalize("NFC", text)
    text = re.sub(r"[ \t\r\n]+", " ", text).strip()
    return text


def _split_attr_cell(raw_cell: str) -> tuple[dict[str, int], str]:
    spans: dict[str, int] = {}
    body = raw_cell.strip()
    if "|" in body and re.match(
        r"^(?:rowspan|colspan|style|class|align|valign|width)\b", body, re.IGNORECASE
    ):
        attr_part, body = body.split("|", 1)
        for m in re.finditer(
            r'(rowspan|colspan)\s*=\s*"?(\d+)"?', attr_part, re.IGNORECASE
        ):
            spans[m.group(1).lower()] = int(m.group(2))
    return spans, _clean_inline(body)


def parse_wikitext_page(wikitext: str) -> tuple[str, list[dict]]:
    # Strip all <noinclude>...</noinclude> blocks
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.DOTALL)
    # Collapse multi-line <ref>...</ref> blocks before line-by-line table parsing
    body = re.sub(
        r"<ref[^>]*>([^<{|}]*?)</ref>",
        lambda m: " [" + re.sub(r"\s+", " ", m.group(1)).strip() + "]",
        body,
        flags=re.DOTALL | re.IGNORECASE,
    )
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
                    cleaned_pt = pt.lstrip("|")
                    spans, txt = _split_attr_cell(cleaned_pt)
                    cur_row.append({"header": False, "text": txt, **spans})
                continue
            if cur_row:
                cont = _clean_inline(s)
                if cont:
                    cur_row[-1]["text"] = (cur_row[-1]["text"] + " " + cont).strip()
            continue

        cleaned = _clean_inline(s)
        if cleaned:
            lines_out.append(cleaned)

    if in_table:
        flush_row()
        if cur_table is not None:
            tables_meta.append(cur_table)

    for t in tables_meta:
        for r in t["rows"]:
            for c in r:
                c["text"] = unicodedata.normalize("NFC", c["text"].strip())

    plain = "\n".join(lines_out)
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
        # Resize deterministically to 1600 px width (matching N425/N439) for crisp OCR & compact storage
        if rgb.width > 1600:
            new_h = round(rgb.height * (1600 / rgb.width))
            rgb = rgb.resize((1600, new_h), Image.Resampling.LANCZOS)
        rgb.save(out_png, format="PNG", optimize=True)
        w, h = rgb.size
    tmp_tiff.unlink(missing_ok=True)
    return w, h


def build(cache_dir: pathlib.Path, stage_dir: pathlib.Path) -> None:
    djvu_path = cache_dir / "yegorov-1924.djvu"
    wt_dir = cache_dir / "wikitext"
    raw_bytes = djvu_path.read_bytes()
    got_sha1 = sha1_bytes(raw_bytes)
    if len(raw_bytes) != EXPECTED_DJVU_SIZE or got_sha1 != EXPECTED_DJVU_SHA1:
        raise ValueError(
            f"DjVu mismatch: size={len(raw_bytes)} (expected {EXPECTED_DJVU_SIZE}), "
            f"sha1={got_sha1} (expected {EXPECTED_DJVU_SHA1})"
        )
    djvu_sha256 = sha256_bytes(raw_bytes)
    meta_map = json.loads((wt_dir / "meta.json").read_text(encoding="utf-8"))

    pages_out = stage_dir / "pages"
    pages_out.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    tables_sidecar: dict[str, list[dict]] = {}
    total_chars = 0
    total_rows = 0
    total_cells = 0

    for djvu_page, book_page, kind in PAGES:
        ws_path = wt_dir / f"p{djvu_page:02d}.wiki"
        ws_raw = ws_path.read_bytes()
        wikitext = ws_raw.decode("utf-8")
        mq = re.search(r'<pagequality level="(\d)"', wikitext)
        qlevel = int(mq.group(1)) if mq else -1
        if qlevel not in (3, 4):
            raise ValueError(f"p{djvu_page:02d} quality={qlevel} is not q=3/4")
        ws_meta = meta_map[str(djvu_page)]

        truth_text, tables_meta = parse_wikitext_page(wikitext)
        stem = f"{SOURCE_ID}__p{djvu_page:02d}"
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
        tables_sidecar[f"p{djvu_page:02d}"] = tables_meta

        row = {
            "stratum": STRATUM,
            "source": SOURCE_ID,
            "page_id": f"p{djvu_page:02d}",
            "source_page": djvu_page,
            "source_reference": f"{COMMONS_FILE}, DjVu p. {djvu_page} (book p. {book_page}): {kind}",
            "collection": "Ukrainian Wikisource / Wikimedia Commons (Google Books scan, Public Domain)",
            "commons_file": COMMONS_FILE,
            "data_source": (
                "Проф. Єгоров, «Як збільшити врожай» (Черкаси: Державне видавництво України, 1924, "
                "Public Domain). Extracted deterministically by n441_uk_yegorov_1924_tables.py from "
                "uk.wikisource.org ProofreadPage q=3/q=4."
            ),
            "document_date": "1924",
            "document_type": "print",
            "era": "1920s Soviet Ukrainian letterpress agricultural bulletin",
            "era_bucket": "1900_1949",
            "kind": kind,
            "language": "Ukrainian",
            "script": "Cyrl",
            "track": "tables-ledgers",
            "publication_city": "Cherkasy",
            "publication_country": "Ukraine",
            "convention": (
                "uk.wikisource ProofreadPage q=3/q=4 (human-proofread / validated) Ukrainian (Cyrl) "
                "statistical agricultural yield tables. Diplomatic convention: {{errata|printed|corrected}} "
                "expands to printed; {{smaller|text}}, {{sp|text}}, {{c|text}} unwrap to text; "
                "{{gap}}, {{dhr}}, {{nop}}, {{block center/s|e}}, <noinclude> stripped; <ref> kept inline "
                "in brackets; HTML entities decoded; Unicode NFC. Structured row/cell/span sidecar saved "
                "alongside as tables.json."
            ),
            "contamination": (
                "Publicly hosted DjVu on Wikimedia Commons (Google Books scan) and proofread text on "
                "uk.wikisource.org. Verified via pinned CHURRO-DS cbeaba69 audit (N441-churro-audit.json). "
                "Images kept outside git (publish_image=false conservatively)."
            ),
            "licence": "Public domain (Wikimedia Commons; uk.wikisource CC BY-SA 4.0 text)",
            "licence_permits_images": True,
            "publish_image": False,
            "item_url": REFERENCE_INDEX_URL,
            "image_url": COMMONS_URL,
            "reference_url": f"https://uk.wikisource.org/wiki/Special:PermanentLink/{ws_meta['revid']}",
            "source_pdf_sha256": djvu_sha256,
            "source_raw_sha1": EXPECTED_DJVU_SHA1,
            "reference_sha256": sha256_bytes(ws_raw),
            "ws_revid": ws_meta["revid"],
            "ws_qlevel": qlevel,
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
