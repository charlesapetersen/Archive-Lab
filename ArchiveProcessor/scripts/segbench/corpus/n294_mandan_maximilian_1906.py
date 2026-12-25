#!/usr/bin/env python3
"""Deterministic builder for N294 — Mandan–English Vocabulary (Maximilian 1833–34 / Thwaites 1906).

Slices 14 consecutive, crisp, footnote-free, two-column Mandan–English (ISO 639-3: mhq)
vocabulary pages (printed pp. 236–249) from:
  - Public-domain scan: Internet Archive `earlywesterntr24thwa.pdf`
    (Early Western Travels 1748–1846, Vol. XXIV, Part III of Maximilian, Prince of Wied's
     Travels in the Interior of North America, 1832–1834, ed. Reuben Gold Thwaites,
     Cleveland: Arthur H. Clark Co., 1906; offset PDF page = printed page + 6;
     300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 ce1bd3950f443555a3ad88abd5dbdbf47efc2f4302714113bf4c98e99a081771)
  - Human-proofread transcription: Project Gutenberg #48235
    (HTML SHA-256 c2a89583f2701438c417bd528d539f289fac0d228346d36466115b58458365b8)

Excluded p. 234 (footnote tail/intro) and p. 235 (bottom footnote continuation from p. 234)
so every frozen page is pure, footnote-free two-column Mandan–English vocabulary.

Ground-truth convention per page:
  - Two-column dictionary reading order (column 1 top-to-bottom, then column 2
    top-to-bottom), running headers and printed page numbers excluded, topical
    subheadings preserved (Animals, Plants, Clothing and Implements, Kinship,
    Names of Rivers, Names of Tribes).
  - Maximilian's phonetic orthography preserved verbatim, NFC normalized, including
    combining vertical line above (U+030D) and accented/umlaut vowels.
  - PGDP `----` ditto prefix normalized to printed `——` (U+2014 U+2014).
  - Visually verified against the 1906 letterpress scans.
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

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/mandan-maximilian-1906"
PDF_PATH = SCRATCH / "earlywesterntr24thwa.pdf"
HTML_PATH = SCRATCH / "pg48235-images.html"
PACK_DIR = SCRATCH / "pack" / "N294"
PDF_OFFSET = 6

# 14 consecutive, clean, footnote-free Mandan–English vocabulary pages
PRINTED_PAGES: list[int] = list(range(236, 250))

# Visually verified Check 1 typo fixes against the 1906 letterpress scans (none needed so far).
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {}

# Characters distinctive of Maximilian's Mandan phonetic orthography.
MANDAN_MARKERS = set("áäåéèàíïóôöúüÄ\u030d")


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
    pos_start = anchors[str(pnum)]
    pos_end = anchors[str(pnum + 1)]
    seg = raw_html[pos_start:pos_end]

    # Strip the opening anchor fragment `id="Page_NNN">[Pg NNN]</a></span>`
    seg = re.sub(rf'^id="Page_{pnum}">\[Pg\s+{pnum}\]</a></span>', "", seg)
    # Strip trailing <span class="pagenum">... opening tag for next page
    seg = re.sub(r'<span[^>]*class="pagenum"[^>]*>\s*<a\s*$', "", seg, flags=re.S)

    lines: list[str] = []
    for m in re.finditer(r"<(p|h[1-6])[^>]*>(.*?)</\1>", seg, re.S):
        inner = m.group(2)
        # Drop any embedded pagenum spans inside paragraph
        inner = re.sub(r'<span[^>]*class="pagenum"[^>]*>.*?</span>', "", inner, flags=re.S)
        # Convert HTML to plain text
        txt = re.sub(r"<[^>]+>", "", inner)
        txt = htmllib.unescape(txt)
        txt = txt.replace("\xa0", " ")
        txt = re.sub(r"\s+", " ", txt).strip()
        if not txt:
            continue
        # Normalize PGDP ASCII ditto dashes to typographic em-dashes
        txt = re.sub(r"^-{4}\s*", "—— ", txt)
        lines.append(txt)

    # Also capture any leading text before the first <p> or <h*> tag (continued entry across page break)
    first_tag = re.search(r"<(?:p|h[1-6])\b", seg)
    lead_raw = seg[: first_tag.start()] if first_tag else seg
    lead_raw = re.sub(r"</p>\s*", "", lead_raw)
    lead_raw = re.sub(r'<span[^>]*class="pagenum"[^>]*>.*?</span>', "", lead_raw, flags=re.S)
    lead = htmllib.unescape(re.sub(r"<[^>]+>", "", lead_raw)).replace("\xa0", " ")
    lead = re.sub(r"\s+", " ", lead).strip()
    if lead:
        lines.insert(0, lead)

    # Capture any trailing text after the last </p> or </h*> tag (entry split across page break)
    last_close = None
    for m in re.finditer(r"</(?:p|h[1-6])>", seg):
        last_close = m.end()
    if last_close is not None:
        tail_raw = seg[last_close:]
        tail_raw = re.sub(r'<span[^>]*class="pagenum"[^>]*>.*?</span>.*', "", tail_raw, flags=re.S)
        tail_raw = re.sub(r"</?div[^>]*>", "", tail_raw)
        tail = htmllib.unescape(re.sub(r"<[^>]+>", "", tail_raw)).replace("\xa0", " ")
        tail = re.sub(r"\s+", " ", tail).strip()
        if tail:
            lines.append(tail)

    text = unicodedata.normalize("NFC", "\n".join(lines))

    for old, new in CHECK1_FIXES.get(pnum, []):
        old_n = unicodedata.normalize("NFC", old)
        new_n = unicodedata.normalize("NFC", new)
        assert old_n in text, f"p{pnum:03d}: expected fix target {old_n!r} not found"
        text = text.replace(old_n, new_n)

    for bad in ("<", ">", "&#", "&amp;", "&nbsp;"):
        assert bad not in text, f"p{pnum:03d}: leaked markup {bad!r}"

    return text + "\n"


def build_pack() -> dict:
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    raw_html = HTML_PATH.read_text(encoding="utf-8", errors="replace")
    anchors = {m.group(1): m.start() for m in re.finditer(r'id="Page_(\w+)"', raw_html)}

    records = []
    total_chars = 0
    total_markers = 0

    for pnum in PRINTED_PAGES:
        jpg = ensure_jpg(pnum)
        txt = PACK_DIR / f"p{pnum:03d}.txt"
        content = extract_page_text(raw_html, anchors, pnum)
        txt.write_text(content, encoding="utf-8")

        chars = len(content)
        markers = sum(1 for ch in content if ch in MANDAN_MARKERS)
        total_chars += chars
        total_markers += markers

        with Image.open(jpg) as im:
            w, h = im.size

        records.append(
            {
                "id": f"N294_p{pnum:03d}",
                "stratum": "N294",
                "printed_page": pnum,
                "pdf_page": pnum + PDF_OFFSET,
                "image": jpg.name,
                "text": txt.name,
                "width": w,
                "height": h,
                "chars": chars,
                "mandan_markers": markers,
                "image_sha256": sha256_file(jpg),
                "text_sha256": sha256_file(txt),
            }
        )

    digest_input = "\n".join(
        f"{r['id']}:{r['image_sha256']}:{r['text_sha256']}" for r in records
    )
    draw_digest = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()

    meta = {
        "stratum": "N294",
        "title": "Early Western Travels, Vol. XXIV (Maximilian 1833–1834): Mandan–English Vocabulary",
        "language": "Mandan",
        "iso639_3": "mhq",
        "pages": len(records),
        "total_chars": total_chars,
        "total_mandan_markers": total_markers,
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
        f"N294 built cleanly: {m1['pages']} pages, {m1['total_chars']} chars, "
        f"{m1['total_mandan_markers']} Mandan phonetic markers, "
        f"draw_digest={m1['draw_digest']}"
    )
