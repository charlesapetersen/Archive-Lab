#!/usr/bin/env python3
"""Deterministic builder for N292 — Chippeway-English Vocabulary (John Long 1791 / Thwaites 1904).

Slices 16 crisp, footnote-free, two-column Chippeway–English (Ojibwe, ISO 639-3: ciw/oj)
dictionary pages (printed pp. 289–304) from:
  - Public-domain scan: Internet Archive `earlywesterntrav02thwauoft.pdf`
    (Early Western Travels 1748–1846, Vol. II, ed. Reuben Gold Thwaites, Cleveland:
     Arthur H. Clark, 1904; offset PDF page = printed page + 6;
     300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 dc76fe01274ec572e4575adc27044bd523b3ce3eae32ad878cc51265481a893e)
  - Human-proofread transcription: Project Gutenberg #75593 (released 2025-03-11;
    HTML SHA-256 e4d09fc616f67c09c535e8435c264f4714e0bbc038c7a81f041dfec315465168)

Ground-truth convention per page:
  - Two-column table reading order: left-to-right per entry row ("<Chippeway> <English>"),
    running headers and page numbers excluded, column header "Chippeway English" included
    (and "TABLE OF WORDS" on opening p. 289).
  - Embedded original 1791 bracketed page markers ([253]..[270]) preserved as printed.
  - Acute accent vowels preserved verbatim (á é í ó ô ú), NFC normalized.
  - PGDP acute-as-syllable-break `´` (U+00B4) normalized to typographic right single
    quote `’` (U+2019) to match the 1904 letterpress type.
  - Visually verified Check 1 typo fix on p. 293 (`Cwween` -> `Cáwween`).
"""

from __future__ import annotations

import hashlib
import html as htmllib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-ojibwe-long1904"
PDF_PATH = SCRATCH / "earlywesterntrav02thwauoft.pdf"
HTML_PATH = SCRATCH / "pg75593.htm"
PACK_DIR = SCRATCH / "pack" / "N292"
PDF_OFFSET = 6

# 16 consecutive, clean, footnote-free Chippeway–English vocabulary pages
PRINTED_PAGES: list[int] = list(range(289, 305))

# Visually verified Check 1 typo fixes against the 1904 letterpress scans.
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    293: [
        ("Cwween pestérquan", "Cáwween pestérquan"),
    ],
}

# Characters distinctive of Long's 1791/1904 Chippeway phonetic orthography.
OJIBWE_MARKERS = set("áéíóôú’")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_jpg(pnum: int) -> Path:
    jpg = PACK_DIR / f"p{pnum:03d}.jpg"
    if jpg.exists():
        return jpg
    pdf_page = pnum + PDF_OFFSET
    tmp_prefix = SCRATCH / f"_render_p{pnum:03d}"
    subprocess.check_call(
        [
            "pdftoppm",
            "-png",
            "-r",
            "300",
            "-f",
            str(pdf_page),
            "-l",
            str(pdf_page),
            "-singlefile",
            str(PDF_PATH),
            str(tmp_prefix),
        ]
    )
    png_path = tmp_prefix.with_suffix(".png")
    with Image.open(png_path) as im:
        im = im.convert("RGB")
        w, h = im.size
        long_edge = max(w, h)
        if long_edge > 2000:
            scale = 2000.0 / long_edge
            im = im.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
        im.save(jpg, format="JPEG", quality=92, optimize=True)
    png_path.unlink(missing_ok=True)
    return jpg


def extract_page_text(raw_html: str, anchors: dict[str, int], pnum: int) -> str:
    # Start right before the <tr> containing Page_{pnum} so we never drop the first row
    pos_start = anchors[str(pnum)]
    tr_start = raw_html.rfind("<tr", 0, pos_start)
    if tr_start == -1:
        tr_start = pos_start

    pos_end = anchors[str(pnum + 1)]
    tr_end = raw_html.rfind("<tr", 0, pos_end)
    if tr_end == -1 or tr_end <= tr_start:
        tr_end = pos_end

    seg = raw_html[tr_start:tr_end]

    lines: list[str] = []
    if pnum == 289:
        lines.append("TABLE OF WORDS")
    else:
        lines.append("Chippeway English")

    for m in re.finditer(r"<tr[^>]*>(.*?)</tr>", seg, re.S):
        row = m.group(1)
        # Skip the running page-number row that wraps <span class='pageno' id='Page_NNN'>
        if f"id='Page_{pnum}'" in row or f'id="Page_{pnum}"' in row:
            # Strip just the pageno span; if nothing else meaningful remains, skip row
            row_stripped = re.sub(r"<span[^>]*class=['\"]pageno['\"][^>]*>.*?</span>", "", row, flags=re.S)
            plain = htmllib.unescape(re.sub(r"<[^>]+>", "", row_stripped)).replace("\xa0", " ").strip()
            if not plain:
                continue
            row = row_stripped

        cells = re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)
        cleaned_cells: list[str] = []
        for c in cells:
            c = re.sub(r"<[^>]+>", "", c)
            c = htmllib.unescape(c)
            c = c.replace("\xa0", " ")
            c = re.sub(r"\s+", " ", c).strip()
            if c:
                cleaned_cells.append(c)
        if not cleaned_cells:
            continue
        line = " ".join(cleaned_cells)
        # Normalize PGDP acute-as-syllable-break to typographic right single quote
        line = line.replace("\u00b4", "\u2019")
        lines.append(line)

    text = unicodedata.normalize("NFC", "\n".join(lines))

    # Apply visually verified Check 1 typo fixes
    for old, new in CHECK1_FIXES.get(pnum, []):
        old_n = unicodedata.normalize("NFC", old)
        new_n = unicodedata.normalize("NFC", new)
        assert old_n in text, f"p{pnum:03d}: expected fix target {old_n!r} not found"
        text = text.replace(old_n, new_n)

    # Sanity check: no HTML entities or markup leaked
    for bad in ("<", ">", "&#", "&amp;", "&nbsp;"):
        assert bad not in text, f"p{pnum:03d}: leaked markup {bad!r}"

    return text + "\n"


def build_pack() -> dict:
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    raw_html = HTML_PATH.read_text(encoding="utf-8", errors="replace")
    anchors = {m.group(1): m.start() for m in re.finditer(r"id=['\"]Page_(\w+)['\"]", raw_html)}

    records = []
    total_chars = 0
    total_markers = 0

    for pnum in PRINTED_PAGES:
        jpg = ensure_jpg(pnum)
        txt = PACK_DIR / f"p{pnum:03d}.txt"
        content = extract_page_text(raw_html, anchors, pnum)
        txt.write_text(content, encoding="utf-8")

        chars = len(content)
        markers = sum(1 for ch in content if ch in OJIBWE_MARKERS)
        total_chars += chars
        total_markers += markers

        with Image.open(jpg) as im:
            w, h = im.size

        records.append(
            {
                "id": f"N292_p{pnum:03d}",
                "stratum": "N292",
                "printed_page": pnum,
                "pdf_page": pnum + PDF_OFFSET,
                "image": jpg.name,
                "text": txt.name,
                "width": w,
                "height": h,
                "chars": chars,
                "ojibwe_markers": markers,
                "image_sha256": sha256_file(jpg),
                "text_sha256": sha256_file(txt),
            }
        )

    digest_input = "\n".join(
        f"{r['id']}:{r['image_sha256']}:{r['text_sha256']}" for r in records
    )
    draw_digest = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()

    meta = {
        "stratum": "N292",
        "title": "Early Western Travels, Vol. II (John Long's Journal, 1791): Chippeway-English Vocabulary",
        "language": "Ojibwe (Chippeway)",
        "iso639_3": "ciw",
        "pages": len(records),
        "total_chars": total_chars,
        "total_ojibwe_markers": total_markers,
        "draw_digest": draw_digest,
        "pdf_sha256": sha256_file(PDF_PATH),
        "html_sha256": sha256_file(HTML_PATH),
        "records": records,
    }
    meta_path = PACK_DIR / "meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return meta


if __name__ == "__main__":
    m1 = build_pack()
    m2 = build_pack()
    assert m1["draw_digest"] == m2["draw_digest"], "Non-deterministic draw digest!"
    print(
        f"N292 built cleanly: {m1['pages']} pages, {m1['total_chars']} chars, "
        f"{m1['total_ojibwe_markers']} Ojibwe phonetic markers, "
        f"draw_digest={m1['draw_digest']}"
    )
