#!/usr/bin/env python3
"""Stage N345: Ukrainian 1932 printed transport statistical tables.

Source:
  Ye. I. Miloslavskyi (Є. І. Мілославський),
  *Transport Ukrayiny v zavershalnomu rotsi p'yatyrichky*
  («Транспорт України в завершальному році п’ятирічки» /
  Transport of Ukraine in the Final Year of the Five-Year Plan).
  Kharkiv: State Planning and Economic Publishing House "Hospodarstvo Ukrayiny",
  1932. (Google Books scan; Public Domain on Wikimedia Commons.)
  File:Є. І. Мілославський. Транспорт України в завершальному році п’ятирічки. 1932.pdf
  Human-proofread (q=3) structured wikitable transcriptions on Ukrainian Wikisource:
    https://uk.wikisource.org/wiki/Індекс:Є._І._Мілославський._Транспорт_України_в_завершальному_році_п’ятирічки._1932.pdf

12 table-rich pages (PDF pp. 16, 19, 21, 22, 30, 31, 32, 37, 42, 43, 46, 49;
printed pp. 12, 15, 17, 18, 26, 27, 28, 33, 38, 39, 42, 45) covering rail, river,
road, and air transport statistics with multi-level spanned headers
(colspan/rowspan), rotated vertical sub-headers, dot leaders, ditto marks,
stacked fraction cells, footnotes, and 1932 Kharkiv orthography. PDF p. 16
(landscape table printed sideways in the book) is rotated 90° clockwise to
upright reading orientation.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

STRATUM = "N345"
SOURCE = "uk-transport-1932"
SELECTED_PAGES = [16, 19, 21, 22, 30, 31, 32, 37, 42, 43, 46, 49]
ROTATE_CW_PAGES = {16}
PDF_SHA256 = "a750de1eea81e4e3ae4a80b74e76f528073c0a8d4813ce8250bb3c4a95ab78a0"
COMMONS_FILE = (
    "Є. І. Мілославський. Транспорт України в завершальному році п’ятирічки. 1932.pdf"
)
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/4/40/"
    "%D0%84._%D0%86._%D0%9C%D1%96%D0%BB%D0%BE%D1%81%D0%BB%D0%B0%D0%B2%D1%81%D1%8C"
    "%D0%BA%D0%B8%D0%B9._%D0%A2%D1%80%D0%B0%D0%BD%D1%81%D0%BF%D0%BE%D1%80%D1%82_"
    "%D0%A3%D0%BA%D1%80%D0%B0%D1%97%D0%BD%D0%B8_%D0%B2_%D0%B7%D0%B0%D0%B2%D0%B5"
    "%D1%80%D1%88%D0%B0%D0%BB%D1%8C%D0%BD%D0%BE%D0%BC%D1%83_%D1%80%D0%BE%D1%86%D1%96_"
    "%D0%BF%E2%80%99%D1%8F%D1%82%D0%B8%D1%80%D1%96%D1%87%D0%BA%D0%B8._1932.pdf"
)
WORK_URL = (
    "https://uk.wikisource.org/wiki/"
    "Індекс:Є._І._Мілославський._Транспорт_України_в_завершальному_році_п’ятирічки._1932.pdf"
)
DEFAULT_RAW = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-5-transport-1932"
)
DEFAULT_STAGE = DEFAULT_RAW / "stage"

# Visually verified diplomatic fixes against the rendered 1932 scans (applied
# after wikitable conversion to base uk.wikisource ProofreadPage q=3 revisions).
PAGE_FIXES: dict[int, list[tuple[str, str]]] = {
    19: [
        (
            "Разом | 37,8 | 55,2 | 48,1 | 69,3",
            "Разом | 37,8 | 55,2 | 40,1 | 69,3",
        ),
    ],
    30: [
        (
            "XI | „ВОЛТ“ | 5,0 | — | - | 5,0",
            "XI | „ВОЛТ“ | 5,0 | — | — | 5,0",
        ),
        (
            " | 390,5 1 | 147,5 | 78,7 | 78,3",
            " | 390,5 | 147,5 | 78,7 | 78,3",
        ),
    ],
    32: [
        ("Олександрівське–Федорівна", "Олександрівське–Федорівка"),
    ],
    43: [
        ("Шляхи Союзи. знач.", "Шляхи Союзн. знач."),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def clean_inline(text: str) -> str:
    """Resolve inline Wikisource templates and markup diplomatically."""
    # {{errata|printed|corrected}} -> keep printed diplomatic form
    text = re.sub(r"\{\{errata\|([^|}]*)\|[^}]*\}\}", r"\1", text)
    # {{gap|...}} -> single space
    text = re.sub(r"\{\{gap(?:\|[^}]*)?\}\}", " ", text)
    # {{rule|...}} -> drop decorative rule
    text = re.sub(r"\{\{rule(?:\|[^}]*)?\}\}", "", text)
    # Inline wrapper templates that keep their inner text
    for _ in range(5):
        prev = text
        text = re.sub(
            r"\{\{(?:c|fine|sp|sp-l|larger|smaller|right|center|left)\|([^{}]*)\}\}",
            r"\1",
            text,
            flags=re.S,
        )
        if text == prev:
            break
    # Block/layout wrappers
    text = re.sub(
        r"\{\{(?:block center|fine block|smaller block)/(?:s|e)\}\}", "", text
    )
    text = re.sub(r"\{\{nop\}\}", "", text)
    # HTML line breaks inside cells/headers -> space
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.I)
    # Strip wiki italics/bold markers
    text = text.replace("'''", "").replace("''", "")
    # Unescape HTML entities and normalize NBSP
    text = html.unescape(text).replace("\u00a0", " ")
    # Collapse horizontal whitespace
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def parse_wikitable(block: str) -> tuple[str | None, list[list[dict]]]:
    """Parse a single MediaWiki {| ... |} block into (caption, rows of cells)."""
    body = block.strip()
    if body.startswith("{|"):
        body = body[2:]
    if body.endswith("|}"):
        body = body[:-2]
    # Drop table attributes on first line
    if "\n" in body:
        body = body.split("\n", 1)[1]
    caption = None
    m_cap = re.match(r"^\s*\|\+\s*(.+)$", body, flags=re.M)
    if m_cap:
        caption = clean_inline(m_cap.group(1))
        body = body[: m_cap.start()] + body[m_cap.end() :]

    rows: list[list[dict]] = []
    current: list[dict] = []

    def flush_row() -> None:
        nonlocal current
        if current:
            rows.append(current)
            current = []

    for raw_line in body.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("|-"):
            flush_row()
            continue
        if line.startswith("|") or line.startswith("!"):
            sep = "||" if line.startswith("|") else "!!"
            content = line[1:]
            parts = content.split(sep)
            for part in parts:
                part = part.strip()
                attrs = ""
                cell_text = part
                # Split attribute prefix `style="..." | text` (single pipe)
                if "|" in part:
                    left, right = part.split("|", 1)
                    if re.search(
                        r"\b(?:rowspan|colspan|style|align|class|width)\s*=",
                        left,
                        flags=re.I,
                    ):
                        attrs = left
                        cell_text = right
                rs_m = re.search(r'rowspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                cs_m = re.search(r'colspan\s*=\s*"?(\d+)"?', attrs, flags=re.I)
                current.append(
                    {
                        "text": clean_inline(cell_text),
                        "rowspan": int(rs_m.group(1)) if rs_m else 1,
                        "colspan": int(cs_m.group(1)) if cs_m else 1,
                    }
                )
    flush_row()
    return caption, rows


def wikitable_to_text(block: str) -> tuple[str, dict]:
    caption, rows = parse_wikitable(block)
    lines: list[str] = []
    if caption:
        lines.append(caption)
    for row in rows:
        cells = [c["text"] for c in row]
        # Skip completely empty separator rows
        if not any(cells):
            continue
        lines.append(" | ".join(cells))
    meta = {"caption": caption, "row_count": len(rows), "rows": rows}
    return "\n".join(lines), meta


def convert_page(wikitext: str) -> tuple[str, list[dict]]:
    """Convert ProofreadPage wikitext to diplomatic plain text + structured tables."""
    # Extract quality level before stripping <noinclude>
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    # Extract <ref>...</ref> footnotes (keep text at bottom)
    footnotes: list[str] = []

    def _ref_sub(m: re.Match) -> str:
        fn = clean_inline(m.group(1))
        if fn:
            footnotes.append(fn)
        return ""

    text = re.sub(r"<ref[^>]*>(.*?)</ref>", _ref_sub, text, flags=re.S | re.I)
    text = re.sub(r"<ref[^>]*/\s*>", "", text, flags=re.I)

    tables_meta: list[dict] = []
    out_parts: list[str] = []
    pos = 0
    for m in re.finditer(r"\{\|.*?\|\}", text, flags=re.S):
        before = text[pos : m.start()]
        for ln in before.splitlines():
            cleaned = clean_inline(ln)
            if cleaned:
                out_parts.append(cleaned)
        tbl_txt, tbl_meta = wikitable_to_text(m.group(0))
        tables_meta.append(tbl_meta)
        if tbl_txt:
            out_parts.append(tbl_txt)
        pos = m.end()
    after = text[pos:]
    for ln in after.splitlines():
        cleaned = clean_inline(ln)
        if cleaned:
            out_parts.append(cleaned)
    for fn in footnotes:
        out_parts.append(fn)

    final = "\n".join(out_parts)
    final = unicodedata.normalize("NFC", final).strip() + "\n"
    return final, tables_meta


def find_pdf(raw_dir: Path) -> Path:
    candidate = raw_dir / "source.pdf"
    if candidate.exists() and sha256_bytes(candidate.read_bytes()) == PDF_SHA256:
        return candidate
    for pdf in sorted(raw_dir.glob("*.pdf")):
        if sha256_bytes(pdf.read_bytes()) == PDF_SHA256:
            return pdf
    raise FileNotFoundError(f"No PDF matching SHA-256 {PDF_SHA256} in {raw_dir}")


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    pdf_path = find_pdf(raw_dir)
    revs = json.loads((raw_dir / "revisions.json").read_text(encoding="utf-8"))
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    tmp_dir = stage_dir / "_tmp_render"
    tmp_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    all_tables: dict[str, list[dict]] = {}

    for p in SELECTED_PAGES:
        wt_path = raw_dir / "wikitext" / f"p{p:03d}.wiki"
        wikitext = wt_path.read_text(encoding="utf-8")
        qm = re.search(r'<pagequality level="(\d+)"', wikitext)
        qlevel = int(qm.group(1)) if qm else -1
        assert qlevel >= 3, f"Page {p} qlevel={qlevel} < 3"
        meta = revs[str(p)]

        prefix = tmp_dir / f"p{p:03d}"
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-r",
                "200",
                "-f",
                str(p),
                "-l",
                str(p),
                str(pdf_path),
                str(prefix),
            ],
            check=True,
        )
        rendered = sorted(tmp_dir.glob(f"p{p:03d}-*.png"))
        assert len(rendered) == 1, f"Expected 1 PNG for page {p}, got {rendered}"
        img = Image.open(rendered[0]).convert("RGB")
        if p in ROTATE_CW_PAGES:
            img = img.transpose(Image.Transpose.ROTATE_270)
        target_w = 1280
        if img.width > target_w:
            target_h = round(img.height * target_w / img.width)
            img = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
        if max(img.size) > 1600:
            scale = 1600 / max(img.size)
            img = img.resize(
                (round(img.width * scale), round(img.height * scale)),
                Image.Resampling.LANCZOS,
            )

        page_id = f"{STRATUM}-p{p:03d}"
        jpg_path = pages_dir / f"{page_id}.jpg"
        txt_path = pages_dir / f"{page_id}.txt"
        img.save(jpg_path, format="JPEG", quality=92, optimize=False)
        img_bytes = jpg_path.read_bytes()

        truth_text, tables_meta = convert_page(wikitext)
        for old, new in PAGE_FIXES.get(p, []):
            assert old in truth_text, f"Fix target not found on p{p}: {old!r}"
            truth_text = truth_text.replace(old, new, 1)
        # Keep structured tables.json consistent with visually verified text fixes.
        if p == 19:
            for tbl in tables_meta:
                for row in tbl["rows"]:
                    if [c["text"] for c in row] == ["Разом", "37,8", "55,2", "48,1", "69,3"]:
                        row[3]["text"] = "40,1"
        elif p == 30:
            for tbl in tables_meta:
                for row in tbl["rows"]:
                    if [c["text"] for c in row] == ["XI", "„ВОЛТ“", "5,0", "—", "-", "5,0"]:
                        row[4]["text"] = "—"
                    if [c["text"] for c in row] == ["", "390,5 1", "147,5", "78,7", "78,3"]:
                        row[1]["text"] = "390,5"
        elif p == 32:
            for tbl in tables_meta:
                for row in tbl["rows"]:
                    for c in row:
                        c["text"] = c["text"].replace("Олександрівське–Федорівна", "Олександрівське–Федорівка")
        elif p == 43:
            for tbl in tables_meta:
                for row in tbl["rows"]:
                    for c in row:
                        c["text"] = c["text"].replace("Шляхи Союзи. знач.", "Шляхи Союзн. знач.")

        # Assert no leaked wiki/XML artifacts
        for bad in (
            "{{",
            "}}",
            "<ref",
            "<noinclude",
            "<pagequality",
            "class=",
            "style=",
            "rowspan",
            "colspan",
            "&#x",
            "'''",
        ):
            assert bad not in truth_text, (
                f"Leaked markup {bad!r} on page {p}:\n{truth_text[:400]}"
            )
        assert len(tables_meta) >= 1, f"No wikitable parsed on page {p}"

        txt_path.write_text(truth_text, encoding="utf-8")
        txt_bytes = txt_path.read_bytes()
        all_tables[page_id] = tables_meta
        rendered[0].unlink()

        rows.append(
            {
                "collection": "Ukrainian Wikisource / Wikimedia Commons (Google Books scan)",
                "commons_file": COMMONS_FILE,
                "contamination": (
                    "CHURRO-DS cbeaba69 clean (0 Ukrainian records, 0 metadata/text "
                    "identifier hits, 0/533 passage hits, 0/99,491 exact image SHA-256 "
                    "hits including source PDF SHA-256, 0/28,080 held-out perceptual "
                    "matches, 0/66 intradraw matches, 0 manifest duplicates)."
                ),
                "convention": (
                    "Ukrainian Wikisource ProofreadPage q=3 diplomatic prose + wikitable "
                    "transcriptions (table cells joined with ' | '; {{errata}} keeps printed "
                    "diplomatic form; footnotes appended at bottom; running page numbers and "
                    "Google Books watermark excluded; 4 visually verified OCR fixes applied "
                    "on p019, p030, p032, p043; NFC-normalized). Structured cell/span "
                    "representation saved alongside in tables.json."
                ),
                "source_pdf_sha256": PDF_SHA256,
                "data_source": (
                    "Ye. I. Miloslavskyi, Transport Ukrayiny v zavershalnomu rotsi p'yatyrichky "
                    "(Kharkiv: Hospodarstvo Ukrayiny, 1932; Google Books scan, Public Domain on "
                    "Wikimedia Commons). Ground truth extracted deterministically by "
                    "n345_uk_transport_1932.py from Ukrainian Wikisource ProofreadPage "
                    f"q={qlevel} revision {meta['revid']}. "
                    + (
                        "Rotated 90° clockwise to upright reading orientation."
                        if p in ROTATE_CW_PAGES
                        else "Upright scan orientation."
                    )
                ),
                "document_date": "1932",
                "document_type": (
                    "Printed economic/transport statistical tables (rail, river, road, "
                    "and air transport plan vs execution, multi-level headers, dot leaders, "
                    "ditto marks, footnotes)"
                ),
                "era": "1932 print edition (interwar Ukrainian SSR letterpress, Kharkiv orthography)",
                "era_bucket": "1900_1949",
                "height": img.height,
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": COMMONS_URL,
                "item_url": WORK_URL,
                "kind": "20th-century printed statistical tables (Ukrainian Cyrillic, 1932)",
                "language": "Ukrainian",
                "licence": "Public Domain (1932 Ukrainian SSR publication; Google Books scan; uk.wikisource CC BY-SA 4.0 text)",
                "licence_permits_images": False,
                "page_id": page_id,
                "pdf_page": p,
                "printed_page": p - 4,
                "publication_city": "Kharkiv",
                "publication_country": "Ukrainian SSR (Ukraine)",
                "publish_image": False,
                "reference_url": f"https://uk.wikisource.org/wiki/{meta['title'].replace(' ', '_')}",
                "rotated_cw_90": p in ROTATE_CW_PAGES,
                "script": "Cyrl",
                "source": SOURCE,
                "source_filename": f"File:{COMMONS_FILE}#page={p}",
                "stratum": STRATUM,
                "table_count": len(tables_meta),
                "table_rows_total": sum(t["row_count"] for t in tables_meta),
                "track": "tables-ledgers",
                "truth_chars": len(truth_text),
                "truth_lines": len(truth_text.splitlines()),
                "truth_sha256": sha256_bytes(txt_bytes),
                "width": img.width,
                "work_url": WORK_URL,
                "ws_qlevel": qlevel,
                "ws_revid": meta["revid"],
                "ws_user": meta["user"],
            }
        )

    if tmp_dir.exists() and not any(tmp_dir.iterdir()):
        tmp_dir.rmdir()

    (stage_dir / "source-pairs.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8",
    )
    (stage_dir / "tables.json").write_text(
        json.dumps(all_tables, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    total_tables = sum(r["table_count"] for r in rows)
    total_rows = sum(r["table_rows_total"] for r in rows)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(
        f"Staged {len(rows)} pages -> {stage_dir} "
        f"(tables={total_tables}, rows={total_rows}, chars={total_chars}, lines={total_lines})"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    build_stage(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
