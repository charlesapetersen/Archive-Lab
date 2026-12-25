#!/usr/bin/env python3
"""Deterministic builder for N310 — Aleutian Indian and English Dictionary (Charles A. Lee, 1896).

Slices 12 consecutive crisp single-column English–Central Alaskan Yup'ik
(Bristol Bay / Alaska Peninsula dialects: Ugashik, Egegik, Egashik, Anangashuk,
Misremie; ISO 639-3: esu, historically titled "Aleutian Indian") dictionary pages
(printed pp. 5–16; PDF pp. 7–18; A through S) from:
  - Public-domain scan: Internet Archive `aleutianindianen00leec.pdf`
    (Queen's University Library, W.D. Jordan Special Collections copy;
     offset PDF page = printed page + 2; 300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 af303a78e85bbfccaad5692e835ef27963ace1d4294c64b9173d0527a3230507)
  - Companion public-domain text: Project Gutenberg #10040 (pg10040.txt),
    parsed deterministically by contiguous line range with visually verified
    Check 1 typo/punctuation restorations against all 12 Queen's University scans.

Ground-truth convention per page:
  - Running headers and page numbers excluded (e.g. "ALASKA INDIAN DICTIONARY.",
    "6", "7", ...); p. 5 opening title block ("ALASKA INDIAN DICTIONARY.") included.
  - Letter headings ("A", "B", ...) included.
  - Typographic dot/dash leaders between English headword and Yup'ik equivalent
    normalized to a single space (" ").
  - Multi-line wrapped and curly-brace entries joined on one line in reading order.
  - Original 1896 printer spellings preserved faithfully (e.g. "Molosses",
    "Moon, mouth").
  - Kept conservatively at Tier 2 (external-human-unreviewed).
  - NFC Unicode normalized.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-aleutian-lee-1896"
PDF_PATH = SCRATCH / "aleutianindianen00leec.pdf"
PG_TXT_PATH = SCRATCH / "pg10040.txt"
PACK_DIR = SCRATCH / "pack" / "N310"
RAW_DIR = SCRATCH / "raw300"
PDF_OFFSET = 2

# Exact contiguous non-empty line slices in pg10040.txt (after "Alaska Indian Dictionary.")
PAGE_SLICES: list[tuple[int, int, int]] = [
    (5, 0, 19),     # Title + A .. Bread
    (6, 19, 47),    # Breast .. Cartridge
    (7, 47, 75),    # Cover .. Dance, festivity
    (8, 75, 102),   # Dislike .. Father
    (9, 102, 129),  # Finger .. Gong
    (10, 129, 153), # Go ahead more .. Hunting
    (11, 153, 178), # Hat .. Jacket
    (12, 178, 204), # K .. Look, to see
    (13, 204, 231), # Look here, listen .. Moose
    (14, 231, 256), # N .. Plenty, great number
    (15, 256, 283), # Pot cooking .. Rope
    (16, 284, 309), # Shut up .. Sit down (line 283 is stray 'S' heading handled below)
]

# Visually verified Check 1 typo, punctuation, and dash-leader fixes against
# all 12 Queen's University 1896 letterpress scans (PDF pp. 7–18).
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    5: [
        ("Alaska Indian Dictionary.", "ALASKA INDIAN DICTIONARY."),
        ("Beer--made of flour", "Beer—made of flour"),
        ("Bul-shoi.", "Bul-shoi"),
        ("Cla-oahk", "Cla-pahk"),
    ],
    8: [
        ("U na-nie.", "U na nie."),
        ("Sa-baccca.", "Sa-bacca."),
        ("Engine, machinery, reloading tools\nMa-shin-ak.", "Engine, machinery, reloading tools Ma-shin-ak."),
    ],
    9: [
        ("Siabna.", "Slabna."),
    ],
    10: [
        ("Alat-jes.", "Alat-jes"),
        ("Copt-jinik\n", "Copt-jinik.\n"),
    ],
    11: [
        ("Comak luk.", "Comak-tuk."),
    ],
    12: [
        ("Slades.", "Stades."),
        ("O-ka-ja.", "O-ka ja."),
        ("E-rut.", "E-ruk."),
        ("Emerk-tuk\n", "Emerk-tuk.\n"),
        ("Lengen-aka\n", "Lengen-aka.\n"),
    ],
    13: [
        ("Much, Many, very Men-nuco, also Au-gte.", "Much, many, very Men-nuco, also An-gte."),
        ("Molasses", "Molosses"),
        ("Moon, Mouth", "Moon, mouth"),
        ("Many years to you, a new year's greeting\nMen-nuco-elatta.", "Many years to you, a new year's greeting Men-nuco-elatta."),
        ("Machinery, engine, reloading gear\nMashin ak.", "Machinery, engine, reloading gear Mashin ak."),
    ],
    14: [
        ("Native--", "Native—"),
        ("Cia-luten.", "Cia-luten"),
        ("Noo-lun.", "Noo-tun."),
        ("In-lika.", "In-liku."),
    ],
    15: [
        ("As juk.", "As-juk."),
        ("Be tuska.", "Be-tuska."),
        ("Cal-rek.", "Cal rek."),
        ("Pain, sick", "Pain sick"),
        ("Tick-hue.", "Tlek-hue."),
        ("Al-tierie-kuk.", "At-tierie-kuk."),
    ],
    16: [
        ("Cayaki-yui.", "Cayaka-yui."),
        ("Rap kie.", "Rap kie"),
        ("Tarik-uk.", "Tarie-uk."),
        ("Sal-ka-ya.", "Sol-ka-ya."),
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_pg_lines() -> list[str]:
    txt = PG_TXT_PATH.read_text(encoding="utf-8")
    i0 = txt.index("Alaska Indian Dictionary.")
    i1 = txt.index("NUMBERS", i0)
    raw = [ln.strip() for ln in txt[i0:i1].splitlines() if ln.strip()]
    return [re.sub(r"\.{2,}", " ", ln) for ln in raw]


def build_images() -> list[Path]:
    img_dir = PACK_DIR / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for printed, _, _ in PAGE_SLICES:
        idx = printed - 4
        dst = img_dir / f"N310_p{idx:02d}.jpg"
        if not dst.exists():
            pdf_p = printed + PDF_OFFSET
            RAW_DIR.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                ["pdftoppm", "-png", "-r", "300", "-f", str(pdf_p), "-l", str(pdf_p),
                 str(PDF_PATH), str(RAW_DIR / "p")],
                check=True,
            )
            src = RAW_DIR / f"p-{pdf_p:02d}.png"
            if not src.exists():
                src = RAW_DIR / f"p-{pdf_p:03d}.png"
            im = Image.open(src).convert("RGB")
            w, h = im.size
            scale = 2000.0 / max(w, h)
            im = im.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
            im.save(dst, format="JPEG", quality=92, optimize=True)
        paths.append(dst)
    return paths


def main() -> None:
    out_gt_dir = PACK_DIR / "gt"
    out_gt_dir.mkdir(parents=True, exist_ok=True)
    img_paths = build_images()
    pg_lines = load_pg_lines()

    pages_meta = []
    total_chars = 0
    total_lines = 0
    for idx, ((printed, start, end), img_path) in enumerate(zip(PAGE_SLICES, img_paths), 1):
        lines = pg_lines[start:end]
        if printed == 16 and lines and lines[0] != "S":
            lines = ["S"] + lines
        text = "\n".join(lines) + "\n"
        for old, new in CHECK1_FIXES.get(printed, []):
            text = text.replace(old, new)
        text = unicodedata.normalize("NFC", text.strip())

        gt_path = out_gt_dir / f"N310_p{idx:02d}.txt"
        gt_path.write_text(text, encoding="utf-8")
        out_lines = text.splitlines()
        total_chars += len(text)
        total_lines += len(out_lines)
        pages_meta.append({
            "page": idx,
            "printed_page": printed,
            "pdf_page": printed + PDF_OFFSET,
            "image": f"images/{img_path.name}",
            "image_sha256": sha256_file(img_path),
            "gt": f"gt/{gt_path.name}",
            "gt_sha256": sha256_file(gt_path),
            "chars": len(text),
            "lines": len(out_lines),
        })
        print(f"N310_p{idx:02d} (pp.{printed:2d}, PDF {printed+PDF_OFFSET:2d}): {len(text):4d} chars, {len(out_lines):2d} lines")

    meta = {
        "stratum": "N310",
        "title": "Aleutian Indian and English Dictionary (Charles A. Lee, 1896)",
        "language": "Central Alaskan Yup'ik (esu, Bristol Bay / Alaska Peninsula dialects; historically titled Aleutian Indian), English (eng)",
        "script": "Latin",
        "date": "1896",
        "source_pdf": "https://archive.org/download/aleutianindianen00leec/aleutianindianen00leec.pdf",
        "source_pdf_sha256": sha256_file(PDF_PATH),
        "source_gt": "https://www.gutenberg.org/ebooks/10040",
        "source_gt_txt_sha256": sha256_file(PG_TXT_PATH),
        "gt_origin": "external-human-unreviewed (Project Gutenberg #10040, Check 1 verified against 1896 Queen's University scans)",
        "pages": len(pages_meta),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "page_records": pages_meta,
    }
    meta_path = PACK_DIR / "pack_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"DONE: {len(pages_meta)} pages, {total_chars:,} chars, {total_lines} lines -> {PACK_DIR}")


if __name__ == "__main__":
    main()
