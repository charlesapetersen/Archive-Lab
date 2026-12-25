#!/usr/bin/env python3
"""Deterministic builder for N291 — Ofo-English Dictionary & Index (Dorsey & Swanton 1912, BAE Bull. 47).

Slices 15 crisp, footnote-free, two-column dictionary pages (pp. 319–325 Ofo–English
and pp. 332–339 Index to the Ofo Dictionary / English–Ofo) from:
  - Public-domain scan: Internet Archive `dictionaryofbilo0047dors.pdf`
    (offset PDF page = printed page + 12; 300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 10157ee4ac9bf9e6207c9929ace6586852f3ae7df3e34f3aa13e4ace329fe3d8)
  - Human-proofread transcription: English Wikisource
    `Index:A Dictionary of the Biloxi and Ofo Languages.djvu` (quality level 3,
    proofread by Pamputt; offset djvu page = printed page + 6)

Ground-truth convention per page:
  - Two-column dictionary reading order: left column top-to-bottom, then right column
    top-to-bottom (running headers and page numbers excluded).
  - Opening pages (pp. 319, 332) include the dictionary title and introductory NOTE
    above the two columns.
  - Boasian phonetic Unicode preserved verbatim (ạ ĕ ĭ ô û ä ⁿ ᵐ ᵃ ˊ x̣ ñ), NFC normalized
    with trailing newline.
  - Verified visual Check 1 typo fixes applied to pp. 332 and 339.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-ofo-biloxi"
PDF_PATH = SCRATCH / "dictionaryofbilo0047dors.pdf"
WS_RAW_PATH = SCRATCH / "wikisource_raw.json"
PACK_DIR = SCRATCH / "pack" / "N291"
PDF_OFFSET = 12
DJVU_OFFSET = 6

# 15 full, footnote-free two-column Ofo dictionary pages:
# 7 Ofo-English (pp. 319-325) + 8 English-Ofo Index (pp. 332-339)
PRINTED_PAGES: list[int] = [
    319, 320, 321, 322, 323, 324, 325,
    332, 333, 334, 335, 336, 337, 338, 339,
]

# Verified visual Check 1 typo fixes against the 1912 Smithsonian letterpress scans.
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    332: [
        ("blue, itoˊhi.", "blue, ithoˊhi."),
        ("bluejay, itoˊhi.", "bluejay, ithoˊhi."),
    ],
    339: [
        ("sweat, to, phûˊki..", "sweat, to, phûˊki."),
        ("throw away, to, ạteˊwa, nuti.", "throw away, to, ạteˊue, nuti."),
        ("tie, to, nạˊftạˊki.", "tie, to, nạˊftạki."),
    ],
}

# Unicode characters distinctive of Boasian/Ofo phonetic notation.
OFO_MARKERS = set("ạĕĭôûäⁿᵐᵃˊ′̣ñâî")


def clean_wikitext(wt: str, pnum: int) -> str:
    # Remove ProofreadPage header/footer metadata
    s = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    s = re.sub(r"</?section[^>]*>", "", s)
    # Remove column layout templates (preserving reading order: left then right)
    s = re.sub(r"\{\{Multicol(?:-break|-end)?(?:\|[^}]*)?\}\}", "\n", s)
    # Unwrap simple inline/block formatting templates (innermost first)
    for _ in range(6):
        prev = s
        s = re.sub(
            r"\{\{(?:center|c|sc|sm|smaller|asc|sup|sub|nowrap|nw|larger)\|([^{}]*)\}\}",
            r"\1",
            s,
        )
        if s == prev:
            break
    # Strip MediaWiki bold/italic apostrophe markup (preserving typographic quotes/primes)
    s = s.replace("'''", "").replace("''", "")
    # Remove HTML tags if any (e.g. <br />)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"</?(?:ref|small|sup|sub|span|div)[^>]*>", "", s, flags=re.I)

    # Normalize lines and NFC
    lines = []
    for line in s.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)
    text = unicodedata.normalize("NFC", "\n".join(lines))

    # Apply visually verified Check 1 typo fixes
    for old, new in CHECK1_FIXES.get(pnum, []):
        old_n = unicodedata.normalize("NFC", old)
        new_n = unicodedata.normalize("NFC", new)
        if old_n in text:
            text = text.replace(old_n, new_n)

    # Sanity check: no residual MediaWiki/HTML markers
    for bad in ("{{", "}}", "<noinclude", "<section", "<ref"):
        if bad in text:
            raise AssertionError(f"p{pnum:03d}: residual markup {bad!r} in cleaned text")

    return text + "\n"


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
    cached_jpg = SCRATCH / "pages_jpg" / f"p{pnum:03d}.jpg"
    if cached_jpg.exists():
        jpg.write_bytes(cached_jpg.read_bytes())
        return jpg
    raw_dir = SCRATCH / "pages_raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    pdf_p = pnum + PDF_OFFSET
    stem = raw_dir / f"p{pnum:03d}"
    subprocess.run(
        ["pdftoppm", "-r", "300", "-png", "-f", str(pdf_p), "-l", str(pdf_p), str(PDF_PATH), str(stem)],
        check=True,
    )
    png = next(raw_dir.glob(f"p{pnum:03d}-*.png"))
    im = Image.open(png).convert("RGB")
    w, h = im.size
    scale = 2000.0 / max(w, h)
    im = im.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
    im.save(jpg, "JPEG", quality=92, optimize=True)
    return jpg


def main() -> None:
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    ws_raw = json.loads(WS_RAW_PATH.read_text(encoding="utf-8"))
    pdf_sha = sha256_file(PDF_PATH)

    total_chars = 0
    total_ofo_markers = 0
    pairs = []

    for pnum in PRINTED_PAGES:
        djvu_p = pnum + DJVU_OFFSET
        entry = ws_raw[str(djvu_p)]
        wt = entry["wikitext"]
        quality = entry.get("proofread", {}).get("quality")
        assert quality in (3, 4), f"p{pnum:03d} (djvu/{djvu_p}): unexpected quality {quality}"

        txt = clean_wikitext(wt, pnum)
        jpg_path = ensure_jpg(pnum)
        txt_path = PACK_DIR / f"p{pnum:03d}.txt"
        txt_path.write_text(txt, encoding="utf-8")

        n_chars = len(txt.rstrip("\n"))
        n_markers = sum(1 for c in txt if c in OFO_MARKERS)
        total_chars += n_chars
        total_ofo_markers += n_markers

        section = "ofo-english" if pnum <= 325 else "english-ofo-index"
        pairs.append(
            {
                "id": f"p{pnum:03d}",
                "printed_page": pnum,
                "pdf_page": pnum + PDF_OFFSET,
                "djvu_page": djvu_p,
                "section": section,
                "image": f"p{pnum:03d}.jpg",
                "image_sha256": sha256_file(jpg_path),
                "text": f"p{pnum:03d}.txt",
                "text_sha256": sha256_file(txt_path),
                "chars": n_chars,
                "ofo_phonetic_markers": n_markers,
                "source_pdf": "https://archive.org/details/dictionaryofbilo0047dors",
                "source_pdf_sha256": pdf_sha,
                "source_gt_url": f"https://en.wikisource.org/wiki/Page:A_Dictionary_of_the_Biloxi_and_Ofo_Languages.djvu/{djvu_p}",
                "source_gt_revid": entry["revid"],
                "source_gt_quality": quality,
            }
        )
        print(f"p{pnum:03d} ({section:17s}): {n_chars:4d} chars, {n_markers:3d} phonetic markers, rev={entry['revid']}")

    pairs_path = PACK_DIR / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in pairs) + "\n",
        encoding="utf-8",
    )
    print(f"\nBuilt {len(pairs)} pages in {PACK_DIR}")
    print(f"Total chars: {total_chars} (mean {total_chars / len(pairs):.1f}/page)")
    print(f"Total Ofo phonetic markers: {total_ofo_markers}")


if __name__ == "__main__":
    main()
