#!/usr/bin/env python3
"""Deterministic builder for L192 — The Iroquois Book of Rites, Canienga (Mohawk) Book (Horatio Hale, 1883).

Slices all 12 pure Canienga (Mohawk, ISO 639-3 moh) letterpress pages
(printed even pp. 116, 118, 120, 122, 124, 126, 128, 130, 132, 134, 136, 138;
PDF pp. 124, 126, 128, 130, 132, 134, 136, 138, 140, 142, 144, 146) from:
  - Public-domain scan: Internet Archive `iroquoisbookofri00hale.pdf`
    (Philadelphia: D. G. Brinton, 1883; Library of Aboriginal American Literature No. II;
     300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 f60a50ff7bf285b125ae7524adddb4d987d29850f48151dbfff36dd531d5470e)
  - Companion public-domain text: Project Gutenberg #8567 (`pg8567.txt`,
    SHA-256 fee30abd2381d3ef7c24ada8fcb2496393a00cbce133232d93818f476221e9bc),
    produced by PG Distributed Proofreaders.

Ground-truth convention per page:
  - Running headers ("THE BOOK OF RITES.") and printed page numbers excluded.
  - Decorative horizontal rule / wavy line dividers and PG `* * * * *` dividers excluded.
  - Check 1 visual corrections applied against the 1883 Brinton scans (listed below).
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

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-mohawk-hale-1883"
PDF_PATH = SCRATCH / "iroquoisbookofri00hale.pdf"
PG_TXT_PATH = SCRATCH / "pg8567.txt"
PACK_DIR = SCRATCH / "pack" / "L192"
RAW_DIR = SCRATCH / "raw300"

# (printed_page, pdf_page, start_marker)
PAGE_SPECS: list[tuple[int, int, str]] = [
    (116, 124, "OKAYONDONGHSERA YONDENNASE."),
    (118, 126, "3. Niyawenhkowa kady nonwa onenh skennenjy"),
    (120, 128, "7. Onenh nene jadadeken roskerewake:"),
    (122, 130, "13. Onenh are oya, konyennethaghkwen."),
    (124, 132, '20. "Na-i Raxbottahyh!'),
    (126, 134, '25. "Onenh are oya eghdejisewayudoreghdonh,'),
    (128, 136, "Kanyadariyu; onenh nene yeshonarase Shadekaronyes;"),
    (130, 138, "OGHRENREGOWAH!"),
    (132, 140, "34. Jatthontenyonk!"),
    (134, 142, "DEHATKAHTHOS!"),
    (136, 144, "RASERHAGHRHONK!"),
    (138, 146, "47. KANOKARIH!"),
]

# Visually verified Check 1 restorations against the 1883 Brinton scans.
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    116: [
        ("DEYUGHNYOXKWARAKTA, RATIYATS.", "DEYUGHNYONKWARAKTA, RATIYATS."),
        ("katykcnh", "katykenh"),
        ("kenkaghnekdnyon", "kenkaghnekonyon"),
    ],
    118: [
        ("niyuiterenhhatye", "niyuterenhhatye"),
        ("Dhogvvenyoh.", "Dhogwenyoh."),
    ],
    120: [
        ('"Konyennedaghkwen; onenh', '"Konyennedaghkwen, onenh'),
        ("oaghwenjakonh", "onghwenjakonh"),
    ],
    122: [
        ("dcskenonghweronne;", "deskenonghweronne;"),
        ("enyairon.", "enyairon:"),
    ],
    124: [
        ("Raxbottahyh!", "Raxhottahyh!"),
        ("enjonkwanckheren.", "enjonkwanekheren."),
        ("none ronenh,", "nene ronenh,"),
    ],
    128: [
        ("oknejoskawayendon.", "okne joskawayendon."),
        ("DEKARIHAOKESH!", "DEKARIHAOKENH!"),
        ("Sewarihwisaanonghkwe.\nKayanerenhkowah.", "Sewarihwisaanonghkwe,\nKayanerenhkowah."),
    ],
    132: [
        ("Jatakweniyosaon.\nATYATONNENHTHA!", "Jatakweniyosaon,\nATYATONNENHTHA!"),
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_mohawk_body() -> str:
    raw = PG_TXT_PATH.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")
    i0 = raw.index("OKAYONDONGHSERA YONDENNASE.")
    i1 = raw.index("Kanikonrakeh.", i0) + len("Kanikonrakeh.")
    body = raw[i0:i1]
    # Remove PG asterisk divider lines
    lines = []
    for ln in body.splitlines():
        if re.fullmatch(r"[\s\*]+", ln) and "*" in ln:
            continue
        # Remove inline hyphenation across line breaks in PG prose? Keep single-space clean lines.
        lines.append(ln.strip())
    # Collapse multiple blank lines to single blank line
    cleaned: list[str] = []
    for ln in lines:
        if not ln:
            if cleaned and cleaned[-1] != "":
                cleaned.append("")
        else:
            cleaned.append(ln)
    return "\n".join(cleaned).strip()


def slice_pages(body: str) -> list[tuple[int, int, str]]:
    positions: list[tuple[int, int, int]] = []
    cursor = 0
    for printed, pdf_p, marker in PAGE_SPECS:
        idx = body.find(marker, cursor)
        if idx < 0:
            raise ValueError(f"Could not find marker for printed p.{printed}: {marker!r}")
        positions.append((printed, pdf_p, idx))
        cursor = idx + len(marker)

    pages: list[tuple[int, int, str]] = []
    for i, (printed, pdf_p, start) in enumerate(positions):
        end = positions[i + 1][2] if i + 1 < len(positions) else len(body)
        chunk = body[start:end].strip()
        # Normalize internal blank lines to single newline
        lines = [re.sub(r"[ \t]{2,}", " ", ln.strip()) for ln in chunk.splitlines() if ln.strip()]
        chunk = "\n".join(lines)
        for old, new in CHECK1_FIXES.get(printed, []):
            if old in chunk:
                chunk = chunk.replace(old, new)
        chunk = unicodedata.normalize("NFC", chunk.strip())
        pages.append((printed, pdf_p, chunk))
    return pages


def ensure_images() -> list[Path]:
    img_dir = PACK_DIR / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for idx, (_, pdf_p, _) in enumerate(PAGE_SPECS, 1):
        dst = img_dir / f"L192_p{idx:02d}.jpg"
        if not dst.exists():
            RAW_DIR.mkdir(parents=True, exist_ok=True)
            subprocess.run(
                ["pdftoppm", "-png", "-r", "300", "-f", str(pdf_p), "-l", str(pdf_p),
                 str(PDF_PATH), str(RAW_DIR / "p")],
                check=True,
            )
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
    img_paths = ensure_images()
    body = load_mohawk_body()
    pages = slice_pages(body)

    page_records = []
    total_chars = 0
    total_lines = 0
    for idx, ((printed, pdf_p, text), img_path) in enumerate(zip(pages, img_paths), 1):
        gt_path = out_gt_dir / f"L192_p{idx:02d}.txt"
        gt_path.write_text(text, encoding="utf-8")
        n_lines = len(text.splitlines())
        total_chars += len(text)
        total_lines += n_lines
        page_records.append({
            "page": idx,
            "printed_page": printed,
            "pdf_page": pdf_p,
            "image": f"images/{img_path.name}",
            "image_sha256": sha256_file(img_path),
            "gt": f"gt/{gt_path.name}",
            "gt_sha256": sha256_file(gt_path),
            "chars": len(text),
            "lines": n_lines,
        })
        print(f"L192_p{idx:02d} (pp.{printed}, PDF {pdf_p}): {len(text):4d} chars, {n_lines:2d} lines")

    meta = {
        "stratum": "L192",
        "title": "The Iroquois Book of Rites — Canienga (Mohawk) Book (Horatio Hale, 1883)",
        "language": "Mohawk / Canienga (moh)",
        "script": "Latin",
        "date": "1883",
        "source_pdf": "https://archive.org/download/iroquoisbookofri00hale/iroquoisbookofri00hale.pdf",
        "source_pdf_sha256": sha256_file(PDF_PATH),
        "source_gt": "https://www.gutenberg.org/ebooks/8567",
        "source_gt_txt_sha256": sha256_file(PG_TXT_PATH),
        "gt_origin": "external-human-unreviewed (Project Gutenberg #8567, Check 1 verified against 1883 Brinton scans)",
        "pages": len(page_records),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "page_records": page_records,
    }
    (PACK_DIR / "pack_meta.json").write_text(
        json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"DONE: {len(page_records)} pages, {total_chars:,} chars, {total_lines} lines -> {PACK_DIR}")


if __name__ == "__main__":
    main()
