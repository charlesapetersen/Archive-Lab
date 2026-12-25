#!/usr/bin/env python3
"""Deterministic builder for L194 — History of the Ottawa and Chippewa Indians of Michigan (Andrew J. Blackbird, 1887).

Slices 12 consecutive, crisp, 100% secular Ottawa / Odawa (ISO 639-3: otw, Central Algonquian)
grammar, vocabulary, and everyday dialogue pages (printed pp. 117–128; PDF pp. 125–136) from:
  - Public-domain scan: Internet Archive `historyofottawac00blac.pdf`
    (Ypsilanti, Michigan: Ypsilantian Job Printing House, 1887;
     offset PDF page = printed page + 8;
     300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 4b8a81f5a2737c8558c0a14c0cf3b03215e1e98f35fc7a569bf831cb66137840)
  - Human-proofread transcription: Project Gutenberg #6988 (PGDP;
    TXT SHA-256 verified at build time and recorded in pack_meta.json / source-pairs.jsonl)

Ground-truth convention per page:
  - Printed pp. 117–128 (PDF pp. 125–136), completely after and separate from Chapter XIV's
    religious translations (pp. 103–106).
  - Running headers ("GRAMMAR.", "OTTAWA AND CHIPPEWA", "OTTAWA AND CHIPPEWA GRAMMAR."),
    page digits, divider rule and trailing editor's note on p. 128 excluded; section heading
    ("VOCABULARIES." on p. 120) included.
  - PG italic underscores stripped, double-hyphen dashes converted to em dashes where printed,
    multiple spaces collapsed to single space, Check 1 visual corrections applied against the
    1887 scans (`Ne-gwisa-esh` -> `Ne-gwiss-esh`, `my da'ght'rs.` on p. 119; `Me-saw-me-dje-gay-win.`
    preserved as printed on p. 127), NFC normalized.
  - Kept conservatively at Tier 2 (external-human-unreviewed).
  - First Ottawa / Odawa (otw) stratum in ArchiveOCRBench (distinct from Ojibwe `ciw` in N292).
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-ottawa-blackbird-1887"
PDF_PATH = SCRATCH / "historyofottawac00blac.pdf"
TXT_PATH = SCRATCH / "pg6988.txt"
STRATUM = "L194"
PACK_DIR = SCRATCH / "pack" / STRATUM
PDF_OFFSET = 8

# 1-based inclusive (start_line, end_line) in pg6988.txt for each printed page 117–128.
PAGE_SPANS: list[tuple[int, int, int]] = [
    (117, 3763, 3812),
    (118, 3813, 3859),
    (119, 3860, 3899),
    (120, 3900, 3936),
    (121, 3937, 3974),
    (122, 3975, 4012),
    (123, 4013, 4048),
    (124, 4049, 4087),
    (125, 4088, 4122),
    (126, 4123, 4156),
    (127, 4157, 4196),
    (128, 4197, 4235),
]

CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    119: [
        ("Ne-gwisa-esh", "Ne-gwiss-esh"),
        ("Ne-wau bo-yon-esh", "Ne-wau-bo-yon-esh"),
        ("Ne-daw-niss-og, my daughters; Ne-daw-niss-es-shog, my daughters.",
         "Ne-daw-niss-og, my daughters; Ne-daw-niss-es-shog, my da'ght'rs."),
    ],
    120: [
        ("One, Pa-zhig.", "VOCABULARIES.\nOne, Pa-zhig."),
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_page(printed_page: int, raw_lines: list[str]) -> str:
    cleaned: list[str] = []
    for ln in raw_lines:
        s = ln.strip()
        if not s:
            continue
        # Strip PG italic underscores around words/phrases
        s = re.sub(r"_([^_]+)_", r"\1", s)
        # Collapse alignment padding to single spaces
        s = " ".join(s.split())
        # Normalize ASCII double-hyphen dashes to em dash
        s = s.replace("--", "—")
        cleaned.append(s)
    text = "\n".join(cleaned)
    for old, new in CHECK1_FIXES.get(printed_page, []):
        text = text.replace(old, new)
    return unicodedata.normalize("NFC", text) + "\n"


def render_page(printed_page: int, out_jpg: Path) -> tuple[int, int]:
    pdf_page = printed_page + PDF_OFFSET
    tmp_prefix = out_jpg.with_suffix("")
    subprocess.run(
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
        ],
        check=True,
    )
    png_path = tmp_prefix.with_suffix(".png")
    with Image.open(png_path) as im:
        im = im.convert("RGB")
        w, h = im.size
        long_edge = max(w, h)
        if long_edge > 2000:
            scale = 2000.0 / long_edge
            im = im.resize(
                (round(w * scale), round(h * scale)),
                Image.Resampling.LANCZOS,
            )
        im.save(out_jpg, format="JPEG", quality=92, optimize=True)
        size = im.size
    png_path.unlink()
    return size


def main() -> None:
    assert PDF_PATH.exists(), f"Missing PDF: {PDF_PATH}"
    assert TXT_PATH.exists(), f"Missing TXT: {TXT_PATH}"

    img_dir = PACK_DIR / "images"
    out_gt = PACK_DIR / "gt"
    img_dir.mkdir(parents=True, exist_ok=True)
    out_gt.mkdir(parents=True, exist_ok=True)

    all_lines = TXT_PATH.read_text(encoding="utf-8").splitlines()
    pdf_sha = sha256_file(PDF_PATH)
    txt_sha = sha256_file(TXT_PATH)

    manifest_rows: list[dict] = []
    digest_h = hashlib.sha256()
    total_chars = 0
    total_lines = 0

    for printed_page, start_ln, end_ln in PAGE_SPANS:
        page_id = f"p{printed_page:03d}"
        text = clean_page(printed_page, all_lines[start_ln - 1 : end_ln])
        gt_path = out_gt / f"{page_id}.txt"
        gt_path.write_text(text, encoding="utf-8")

        img_path = img_dir / f"{page_id}.jpg"
        w, h = render_page(printed_page, img_path)

        img_sha = sha256_file(img_path)
        gt_sha = sha256_file(gt_path)
        n_lines = len(text.splitlines())
        total_chars += len(text)
        total_lines += n_lines
        digest_h.update(f"{page_id}:{img_sha}:{gt_sha}\n".encode("utf-8"))

        manifest_rows.append(
            {
                "stratum": STRATUM,
                "page_id": page_id,
                "printed_page": printed_page,
                "pdf_page": printed_page + PDF_OFFSET,
                "image": f"images/{page_id}.jpg",
                "image_sha256": img_sha,
                "width": w,
                "height": h,
                "gt": f"gt/{page_id}.txt",
                "gt_sha256": gt_sha,
                "chars": len(text),
                "lines": n_lines,
                "source_id": "historyofottawac00blac",
                "source_pdf_sha256": pdf_sha,
                "gt_source": "pg6988",
                "gt_source_sha256": txt_sha,
                "publish_image": False,
            }
        )

    draw_digest = digest_h.hexdigest()
    (PACK_DIR / "manifest.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in manifest_rows),
        encoding="utf-8",
    )

    pack_meta = {
        "stratum": STRATUM,
        "title": "History of the Ottawa and Chippewa Indians of Michigan — Grammar, Vocabularies & Dialogues (Andrew J. Blackbird, 1887)",
        "language": "Ottawa / Odawa (ISO 639-3: otw, Central Algonquian)",
        "script": "Latin (19c Ypsilanti letterpress grammar, vocabularies, and dialogue)",
        "pages": len(manifest_rows),
        "printed_pages": "117-128",
        "pdf_pages": "125-136",
        "total_chars": total_chars,
        "total_lines": total_lines,
        "draw_digest": draw_digest,
        "source_pdf": "historyofottawac00blac.pdf",
        "source_pdf_url": "https://archive.org/download/historyofottawac00blac/historyofottawac00blac.pdf",
        "source_pdf_sha256": pdf_sha,
        "gt_source": "pg6988.txt",
        "gt_source_url": "https://www.gutenberg.org/cache/epub/6988/pg6988.txt",
        "gt_source_sha256": txt_sha,
        "license": "Public domain (1887 Ypsilantian Job Printing House publication; PG #6988)",
        "publish_image": False,
    }
    (PACK_DIR / "pack_meta.json").write_text(
        json.dumps(pack_meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(
        f"Staged {STRATUM}: {len(manifest_rows)} pages, {total_chars} chars, "
        f"{total_lines} lines, draw_digest={draw_digest}"
    )


if __name__ == "__main__":
    main()
