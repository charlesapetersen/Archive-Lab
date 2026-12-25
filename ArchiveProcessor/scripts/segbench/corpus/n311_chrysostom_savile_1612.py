#!/usr/bin/env python3
"""Deterministic builder for N311 — John Chrysostom, Savile edition, Tom. V (Eton: John Norton, 1612).

Builds 12 full printed folio pages (pp. 649–652 and pp. 898–905; ~41–45 dense
lines per page, ~54,000 polytonic Greek chars) in Henry Savile's celebrated
17th-century Aldine/Grecs-du-Roi-style cursive Greek ligature typeface ("Silver
Letter" type, cut for Eton College Press / John Norton, 1612–1613):
  - Public-domain scans: Bayerische Staatsbibliothek München, Res/2 P.gr. 55-5
    (urn:nbn:de:bvb:12-bsb10870413-4, IIIF v2 bsb10870413, NoC-NC/1.0;
     1800 px wide RGB JPEG from native ~2475x3950 px IIIF canvases;
     canvases 662–665 for pp. 649–652 and 911–918 for pp. 898–905).
  - Human-verified line-level ground truth: pharos-alexandria/ocr-greek_cursive
    (`gt/Savile/000000.gt.txt`..`000578.gt.txt`, derived from the Patristic Text
    Archive / BBAW and aligned line-by-line to Savile Tom. V 1612).

Ground-truth convention per page:
  - Body text only: running headers, printed page numbers, left/right-margin
    textual variant notes (γρ.), biblical citations, 5-line gutter numbers
    (5, 10, 15, 20, 25, 30, 35, 40), catchwords, and bottom signatures
    (e.g. "Chrysoft. tom. 5.", "Iii") excluded.
  - Stray ASCII Latin homoglyphs in Greek words (A/I/O/o) normalized to true
    Greek code points (Α/Ι/Ο/ο).
  - Check 1 visual fixes applied against BSB Munich full-page scans:
      - p. 649 line 233: split merged "καὶτὴν" -> "καὶ τὴν" (and split physical lines).
      - p. 898 line 406: "ΣΤΑΥΡ-" -> "ΣΤΑΥ-" matching the printed end-of-line break.
  - NFC Unicode normalized; original-script polytonic Greek only.
  - Non-scriptural patristic homilies (Dubia / Panegyrica).
  - Kept at Tier 2 (external-human-unreviewed, Check 1 visually spot-checked
    against BSB Munich IIIF scans).
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/scratch-savile-1612"
GT_DIR = SCRATCH / "repo" / "gt" / "Savile"
PAGES_DIR = SCRATCH / "pages"
PACK_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-chrysostom-savile-1612/pack/N311"

# (printed_page, bsb_canvas_index, bsb_image_id, gt_start_inclusive, gt_end_exclusive)
PAGE_SPECS: list[tuple[int, int, str, int, int]] = [
    (649, 662, "bsb10870413_00663", 209, 252),
    (650, 663, "bsb10870413_00664", 254, 298),
    (651, 664, "bsb10870413_00665", 300, 344),
    (652, 665, "bsb10870413_00666", 346, 390),
    (898, 911, "bsb10870413_00912", 406, 448),
    (899, 912, "bsb10870413_00913", 450, 491),
    (900, 913, "bsb10870413_00914", 492, 536),
    (901, 914, "bsb10870413_00915", 538, 579),
    (902, 915, "bsb10870413_00916", 1, 45),
    (903, 916, "bsb10870413_00917", 47, 91),
    (904, 917, "bsb10870413_00918", 92, 136),
    (905, 918, "bsb10870413_00919", 138, 182),
]

HOMOGLYPHS = str.maketrans({
    "A": "Α",
    "B": "Β",
    "E": "Ε",
    "H": "Η",
    "I": "Ι",
    "K": "Κ",
    "M": "Μ",
    "N": "Ν",
    "O": "Ο",
    "P": "Ρ",
    "T": "Τ",
    "X": "Χ",
    "Y": "Υ",
    "Z": "Ζ",
    "o": "ο",
})

FIVE_LINE_NUMS = {"5", "10", "15", "20", "25", "30", "35", "40", "45"}

CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    233: [
        ("καὶτὴν", "καὶ τὴν"),
        ("ἀφανίζεσθαι. τὸ", "ἀφανίζεσθαι.\nτὸ"),
    ],
    406: [
        ("ΣΤΑΥΡ-", "ΣΤΑΥ-"),
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def strip_gutter_number(line: str) -> str:
    # Strip trailing or leading 5-line gutter numbers (5, 10, 15, ..., 45)
    m_lead = re.match(r"^(\d{1,2})\s+(.*)$", line)
    if m_lead and m_lead.group(1) in FIVE_LINE_NUMS:
        line = m_lead.group(2)
    m_trail = re.match(r"^(.*?)\s+(\d{1,2})$", line)
    if m_trail and m_trail.group(2) in FIVE_LINE_NUMS:
        line = m_trail.group(1)
    return line.strip()


def clean_line(idx: int, raw: str) -> str:
    text = unicodedata.normalize("NFC", raw.strip())
    for old, new in CHECK1_FIXES.get(idx, []):
        text = text.replace(old, new)
    out_parts = []
    for sub in text.splitlines():
        sub = sub.translate(HOMOGLYPHS)
        sub = strip_gutter_number(sub)
        if sub:
            out_parts.append(sub)
    return "\n".join(out_parts)


def main() -> None:
    img_dir = PACK_DIR / "images"
    gt_out = PACK_DIR / "gt"
    img_dir.mkdir(parents=True, exist_ok=True)
    gt_out.mkdir(parents=True, exist_ok=True)

    pages_meta = []
    total_chars = 0
    total_lines = 0

    for seq, (printed, canvas_idx, bsb_img_id, start, end) in enumerate(PAGE_SPECS, 1):
        src_img = PAGES_DIR / f"savile-p{printed}.jpg"
        dst_img = img_dir / f"N311_p{seq:02d}.jpg"
        if not dst_img.exists():
            im = Image.open(src_img).convert("RGB")
            w, h = im.size
            if max(w, h) > 2000:
                scale = 2000.0 / max(w, h)
                im = im.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
            im.save(dst_img, format="JPEG", quality=92, optimize=True)

        cleaned_lines: list[str] = []
        for idx in range(start, end):
            line_path = GT_DIR / f"{idx:06d}.gt.txt"
            c = clean_line(idx, line_path.read_text(encoding="utf-8"))
            if c:
                cleaned_lines.extend(c.splitlines())

        text = unicodedata.normalize("NFC", "\n".join(cleaned_lines).strip())
        # Verify zero ASCII Latin letters or stray digits remain
        assert not re.search(r"[A-Za-z]", text), f"Latin char left on p.{printed}"
        assert not re.search(r"\d", text), f"Digit left on p.{printed}"

        gt_path = gt_out / f"N311_p{seq:02d}.txt"
        gt_path.write_text(text, encoding="utf-8")
        total_chars += len(text)
        total_lines += len(cleaned_lines)
        pages_meta.append({
            "page": seq,
            "printed_page": printed,
            "bsb_canvas_index": canvas_idx,
            "bsb_image_id": bsb_img_id,
            "iiif_url": f"https://api.digitale-sammlungen.de/iiif/image/v2/{bsb_img_id}/full/1800,/0/default.jpg",
            "gt_line_range": [start, end - 1],
            "image": f"images/{dst_img.name}",
            "image_sha256": sha256_file(dst_img),
            "gt": f"gt/{gt_path.name}",
            "gt_sha256": sha256_file(gt_path),
            "chars": len(text),
            "lines": len(cleaned_lines),
        })
        print(f"N311_p{seq:02d} (p.{printed}, {bsb_img_id}): {len(text):4d} chars, {len(cleaned_lines):2d} lines")

    meta = {
        "stratum": "N311",
        "title": "John Chrysostom, Tōn heuriskomenōn tomos 5 (Savile edition, Eton: John Norton, 1612)",
        "language": "Greek (Ancient / Patristic, grc)",
        "script": "Grek",
        "date": "1612",
        "source_iiif_manifest": "https://api.digitale-sammlungen.de/iiif/presentation/v2/bsb10870413/manifest",
        "source_urn": "urn:nbn:de:bvb:12-bsb10870413-4",
        "source_gt": "https://github.com/pharos-alexandria/ocr-greek_cursive/tree/master/gt/Savile",
        "gt_origin": "external-human-unreviewed (pharos-alexandria/ocr-greek_cursive gt/Savile, derived from Patristic Text Archive / BBAW, Check 1 visually verified against BSB Munich IIIF scans)",
        "licence": "NoC-NC/1.0 (BSB Munich Res/2 P.gr. 55-5); Savile 1612 print public domain; GT attributed to pharos-alexandria/ocr-greek_cursive & Patristic Text Archive (BBAW)",
        "pages": len(pages_meta),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "page_records": pages_meta,
    }
    (PACK_DIR / "pack_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"DONE: {len(pages_meta)} pages, {total_chars:,} chars, {total_lines} lines -> {PACK_DIR}")


if __name__ == "__main__":
    main()
