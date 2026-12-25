#!/usr/bin/env python3
"""Deterministic builder for L179 — Salt (1814) Horn & East African Vocabularies.

Slices 12 consecutive, human-proofread (Wikisource quality level 3) multi-column
vocabulary tables (printed pp. 403–414 / DjVu pages 411–422) from:
  - Public-domain scan: Wikimedia Commons
    `File:A voyage to Abyssinia (Salt).djvu` (Henry Salt, *A Voyage to Abyssinia*,
    F. C. and J. Rivington, London, 1814; served at 1200x2042 RGB JPEG)
  - Human-proofread transcription: English Wikisource
    `Index:A voyage to Abyssinia (Salt).djvu` (quality level 3, proofread by
    Sp1nd01; offset DjVu page = printed page + 8)

Languages covered across pp. 411–422:
  - p411–p412: Danakil (Afar)
  - p412–p414: Arkeeko (Tigre) and Shiho (Saho)
  - p415: Takué & Boja, Barea (Nara), Adareb & Bishareen (Beja)
  - p416: Adareb & Bishareen (Beja), Darfoor (Fur)
  - p417–p418: Darfoor (Fur), Amharic / Tigre / Agow (Agaw)
  - p419–p421: Amharic, Tigre, Agow (Agaw)
  - p422: Dar-mitchequa / Shangalla (Gumuz)

Ground-truth convention per page:
  - Column-by-column reading order matching Wikisource `{{Multicol}}` layout
    (running headers `APPENDIX I. | 403` and signature marks excluded).
  - Headings (`VOCABULARY of the Danakil Language.`, etc.) and column headers
    (`English.`, `Danakil.`, etc.) retained in reading order.
  - Inline `<ref>...</ref>` footnotes stripped from body lines and appended at
    the bottom of the page in reading order (matching the printed footnote block).
  - Diplomatic to the 1814 London print (macrons, acute/grave accents, hyphens,
    apostrophes, `æ` ligature preserved verbatim).
  - NFC normalized with trailing newline.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/l179_salt_1814"
RAW_TXT_DIR = SCRATCH / "raw_txt"
RAW_IMG_DIR = SCRATCH / "raw_img"
PACK_DIR = SCRATCH / "pack" / "L179"
DJVU_OFFSET = 8  # printed p. 403 == DjVu p. 411

SCAN_PAGES: list[int] = list(range(411, 423))  # 12 consecutive pages: 411..422

# Verified visual Check 1 typo fixes against the 1814 London letterpress scans
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    411: [
        ("Arré, or burra.", "Arré, or bura."),
    ],
}


def clean_wikitext(wt: str, scan_p: int) -> str:
    # Strip ProofreadPage header/footer metadata
    s = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    # Extract footnotes to append at bottom of page
    refs: list[str] = []

    def _collect_ref(m: re.Match[str]) -> str:
        note = re.sub(r"\s+", " ", m.group(1)).strip()
        if note:
            refs.append(note)
        return ""

    s = re.sub(r"<ref[^>]*>(.*?)</ref>", _collect_ref, s, flags=re.S)
    s = re.sub(r"<references\s*/?>", "", s, flags=re.I)

    # Remove layout/rule/smallrefs templates
    s = re.sub(r"\{\{(?:Multicol|Multicol-break|Multicol-end|rule|smallrefs)(?:\|[^{}]*)?\}\}", "\n", s)

    # Unwrap {{center|...}} and {{sc|...}} (may be nested)
    for _ in range(5):
        prev = s
        s = re.sub(r"\{\{(?:center|sc)\|([^{}]*)\}\}", r"\1", s)
        if s == prev:
            break

    # Convert HTML line breaks to newlines
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)

    # Strip MediaWiki bold/italic apostrophe markup (preserve single apostrophes!)
    s = s.replace("'''", "").replace("''", "")

    # Normalize lines and drop empties
    lines = []
    for line in s.splitlines():
        line = re.sub(r"[ \t]+", " ", line).strip()
        if line:
            lines.append(line)

    if refs:
        lines.extend(refs)

    text = unicodedata.normalize("NFC", "\n".join(lines))

    # Apply visually verified Check 1 typo fixes
    for old, new in CHECK1_FIXES.get(scan_p, []):
        assert old in text, f"p{scan_p:03d}: Check 1 target not found: {old!r}"
        text = text.replace(old, new)

    # Sanity check: no residual MediaWiki/HTML markers
    for bad in ("{{", "}}", "{|", "|}", "<noinclude", "<ref", "<br", "[[", "]]", "<", ">"):
        if bad in text:
            raise AssertionError(f"p{scan_p:03d}: residual markup {bad!r} in cleaned text")

    return text + "\n"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    pairs = []
    total_chars = 0

    for scan_p in SCAN_PAGES:
        wt_path = RAW_TXT_DIR / f"p{scan_p}.wiki"
        wt = wt_path.read_text(encoding="utf-8")
        m_q = re.search(r'quality\s+level="(\d)"(?:\s+user="([^"]*)")?', wt)
        quality = int(m_q.group(1)) if m_q else -1
        user = m_q.group(2) if m_q and m_q.group(2) else ""
        assert quality in (3, 4), f"p{scan_p:03d}: unexpected quality {quality}"

        txt = clean_wikitext(wt, scan_p)
        txt_path = PACK_DIR / f"p{scan_p}.txt"
        txt_path.write_text(txt, encoding="utf-8")

        src_jpg = RAW_IMG_DIR / f"p{scan_p}.jpg"
        dst_jpg = PACK_DIR / f"p{scan_p}.jpg"
        dst_jpg.write_bytes(src_jpg.read_bytes())
        with Image.open(dst_jpg) as im:
            w, h = im.size

        n_chars = len(txt.rstrip("\n"))
        n_lines = len(txt.rstrip("\n").splitlines())
        total_chars += n_chars
        printed_p = scan_p - DJVU_OFFSET

        pairs.append(
            {
                "id": f"p{scan_p}",
                "printed_page": printed_p,
                "scan_page": scan_p,
                "width": w,
                "height": h,
                "image": f"p{scan_p}.jpg",
                "image_sha256": sha256_file(dst_jpg),
                "text": f"p{scan_p}.txt",
                "text_sha256": sha256_file(txt_path),
                "chars": n_chars,
                "lines": n_lines,
                "source_commons_djvu": "https://commons.wikimedia.org/wiki/File:A_voyage_to_Abyssinia_(Salt).djvu",
                "source_gt_url": f"https://en.wikisource.org/wiki/Page:A_voyage_to_Abyssinia_(Salt).djvu/{scan_p}",
                "source_gt_user": user,
                "source_gt_quality": quality,
            }
        )
        print(f"p{scan_p} (printed p.{printed_p:3d}): {n_chars:4d} chars, {n_lines:3d} lines, {w}x{h}, q={quality} ({user})")

    pairs_path = PACK_DIR / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(p, ensure_ascii=False) for p in pairs) + "\n",
        encoding="utf-8",
    )
    print(f"\nBuilt {len(pairs)} pages in {PACK_DIR}")
    print(f"Total chars: {total_chars} (mean {total_chars / len(pairs):.1f}/page)")


if __name__ == "__main__":
    main()
