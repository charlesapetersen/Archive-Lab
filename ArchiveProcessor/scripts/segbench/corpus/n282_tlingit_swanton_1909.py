#!/usr/bin/env python3
"""Deterministic builder for N282 — Tlingit Myths and Texts (Swanton 1909, BAE Bull. 39).

Slices 12 crisp, footnote-free, interlinear Tlingit–English printed pages
(pp. 253, 257, 260, 262, 265, 268, 269, 270, 271, 272, 277, 278) from:
  - Public-domain scan: Internet Archive `tlingitmythstext00swanrich.pdf`
    (offset PDF leafNum = printed page + 14; 300 DPI -> 2,000 px long edge RGB JPEG q=92)
  - Human-proofread transcription: Project Gutenberg eBook #78871
    (`pg78871-images.html`, PGDP release 2026-06-14)

Ground-truth convention per page (matches L159 interlinear precedent):
  - Top free-translation English prose printed above the horizontal rule
    (running headers, marginal line numbers, and printer's signature line on p. 257 excluded).
  - Blank line separator.
  - Bottom interlinear section in exact phrase order: Tlingit Boasian phonetic
    line (Unicode preserved verbatim from PGDP, NFC normalized) followed by
    the corresponding English interlinear gloss line.
  - Note: PGDP #78871 shifts split-paragraph interlinear phrases across HTML
    `Page_N` markers to keep paragraphs intact, so this script slices each
    page by visually verified English word anchors and phrase indices.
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

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n282-tlingit"
HTML_PATH = SCRATCH / "pg78871-images.html"
PDF_PATH = SCRATCH / "tlingitmythstext00swanrich.pdf"
PACK_DIR = SCRATCH / "pack" / "N282"
PDF_OFFSET = 14

# (printed_page, eng_start, eng_end, tli_lo, tli_hi_inclusive)
PAGE_SPECS: list[tuple[int, str, str, int, int]] = [
    (253, "The people missed this woman.", "So next", 88, 194),
    (257, "her. She would catch first one", "close by the lake.", 536, 627),
    (260, "By and by the people began searching", "Then they", 844, 948),
    (262, "90. THE MAN WHO WAS ABANDONED", "Its teeth", 991, 1073),
    (265, "famine in the town whither the people", "Just where they lay, his uncle and", 1252, 1347),
    (268, "cried and said, “No.”", "At that time he took his whetstone", 1504, 1604),
    (269, "down into the creek, and it swam", "He did not say that his uncle’s wife had", 1605, 1707),
    (270, "scratched the inside of his cheek. Instead he said to his uncle:", "“Take off the hides.” He was singing for great", 1708, 1814),
    (271, "Nix̣âˊ. When the spirit came out", "They kept coming", 1815, 1921),
    (272, "inside. Suddenly a grizzly bear came in.", "In a single year there", 1922, 2020),
    (277, "Again he took his bow and arrows.", "They cut it up.", 2419, 2524),
    (278, "After two days he pulled down his canoe.", "This is why mosquitoes eat people. After", 2525, 2636),
]


def clean(s: str) -> str:
    s = re.sub(r'<span class="linenum">.*?</span>', "", s, flags=re.S)
    s = re.sub(r"<[^>]+>", "", s)
    s = htmllib.unescape(s)
    s = re.sub(r"\s+", " ", s).strip()
    return unicodedata.normalize("NFC", s)


def parse_stream(raw_html: str) -> tuple[str, list[tuple[str, str]]]:
    seg = raw_html[raw_html.index('id="Page_252"') : raw_html.index('id="Page_280"')]
    eng_blocks = []
    for m in re.finditer(r"<(?:p|h3)[^>]*>(.*?)</(?:p|h3)>", seg, re.S):
        txt = clean(m.group(1))
        if not txt or re.match(r"^\[\d+\]$", txt):
            continue
        eng_blocks.append(txt)
    eng_full = "\n".join(eng_blocks)

    phrs = []
    for m in re.finditer(
        r'<ol class="phrase">\s*<li class="tlingit"[^>]*>(.*?)</li>\s*'
        r'<li class="english"[^>]*>(.*?)</li>\s*</ol>',
        seg,
        re.S,
    ):
        phrs.append((clean(m.group(1)), clean(m.group(2))))
    return eng_full, phrs


def slice_eng(eng_full: str, start_s: str, end_s: str) -> str:
    i = eng_full.find(start_s)
    if i < 0:
        raise AssertionError(f"English start anchor not found: {start_s!r}")
    j = eng_full.find(end_s, i)
    if j < 0:
        raise AssertionError(f"English end anchor not found: {end_s!r}")
    return eng_full[i : j + len(end_s)].strip()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    PACK_DIR.mkdir(parents=True, exist_ok=True)
    raw_html = HTML_PATH.read_text(encoding="utf-8")
    eng_full, phrs = parse_stream(raw_html)

    # First ensure all JPGs exist (rendered previously at 300 DPI -> 2000px long edge q=92)
    stats = []
    total_chars = 0
    total_tli_chars = 0
    for pnum, es, ee, lo, hi in PAGE_SPECS:
        jpg = PACK_DIR / f"p{pnum:03d}.jpg"
        if not jpg.exists():
            raw_dir = SCRATCH / "pages_raw"
            raw_dir.mkdir(parents=True, exist_ok=True)
            pdf_p = pnum + PDF_OFFSET
            stem = raw_dir / f"p{pnum:03d}"
            subprocess.run(
                ["pdftoppm", "-png", "-r", "300", "-f", str(pdf_p), "-l", str(pdf_p), str(PDF_PATH), str(stem)],
                check=True,
            )
            png = next(raw_dir.glob(f"p{pnum:03d}-*.png"))
            im = Image.open(png).convert("RGB")
            w, h = im.size
            scale = 2000.0 / max(w, h)
            im = im.resize((int(round(w * scale)), int(round(h * scale))), Image.LANCZOS)
            im.save(jpg, "JPEG", quality=92)

        eng_text = slice_eng(eng_full, es, ee)
        chunk_phrs = phrs[lo : hi + 1]
        tli_line = " ".join(t for t, _ in chunk_phrs if t).strip()
        gloss_line = " ".join(e for _, e in chunk_phrs if e).strip()
        # Normalize any accidental double spaces
        tli_line = re.sub(r"\s+", " ", tli_line)
        gloss_line = re.sub(r"\s+", " ", gloss_line)
        gt = unicodedata.normalize("NFC", f"{eng_text}\n\n{tli_line}\n{gloss_line}\n")
        txt_path = PACK_DIR / f"p{pnum:03d}.txt"
        txt_path.write_text(gt, encoding="utf-8")

        im = Image.open(jpg)
        w, h = im.size
        total_chars += len(gt)
        total_tli_chars += len(tli_line)
        stats.append({
            "page_id": f"p{pnum:03d}",
            "printed_page": pnum,
            "source_page": pnum + PDF_OFFSET,
            "width": w,
            "height": h,
            "image_sha256": sha256_file(jpg),
            "truth_sha256": sha256_file(txt_path),
            "truth_chars": len(gt),
            "truth_lines": len(gt.splitlines()),
            "tli_chars": len(tli_line),
            "tli_first": tli_line[:35],
            "tli_last": tli_line[-35:],
        })
        print(
            f"p{pnum:03d}: {len(gt):4d} chars (tli={len(tli_line):4d}) | "
            f"{tli_line[:28]!r} ... {tli_line[-28:]!r}"
        )

    out_meta = SCRATCH / "n282_build_stats.json"
    out_meta.write_text(
        json.dumps(
            {
                "pages": len(stats),
                "total_chars": total_chars,
                "total_tli_chars": total_tli_chars,
                "source_scan_sha256": sha256_file(PDF_PATH),
                "source_html_sha256": sha256_file(HTML_PATH),
                "items": stats,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"\nDONE: {len(stats)} pages, {total_chars} total chars, {total_tli_chars} Tlingit chars")
    print(f"Stats written to {out_meta}")


if __name__ == "__main__":
    main()
