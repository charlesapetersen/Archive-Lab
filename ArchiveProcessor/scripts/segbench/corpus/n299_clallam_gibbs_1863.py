#!/usr/bin/env python3
"""Deterministic builder for N299 — Alphabetical Vocabularies of the Clallam and Lummi (George Gibbs, 1863).

Slices 12 consecutive, crisp, footnote-free Clallam (Klallam, ISO 639-3: clm, Central Salish)
two-column vocabulary and local nomenclature pages (printed pp. 9–20; PDF pp. 113–124) from:
  - Public-domain scan: Internet Archive `alphabeticalvoca00gibbrich.pdf`
    (Shea's Library of American Linguistics, Vol. XI; New York: Cramoisy Press, 1863;
     University of California Libraries copy; bound volume containing multiple Shea pamphlets;
     offset PDF page = printed page + 104;
     200 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 0518325ed934c91b29a30fae399718272d63f223b975afc2541b0b44c62fd20c)
  - Human-proofread transcription: Project Gutenberg #22228 (PGDP;
    HTML SHA-256 printed in pack_meta.json)

Ground-truth convention per page:
  - Running headers ("BIR 10 BYE", etc.), page digits, and printer signature marks ("2", "3")
    excluded; section headings ("VOCABULARY OF THE CLALLAM." on p. 9 and
    "LOCAL NOMENCLATURE OF THE CLALLAM TRIBE." on p. 20) included.
  - HTML tags stripped (italic phonetic vowels rendered as plain text), HTML entities decoded,
    preserving both elision/glottal apostrophes (') and raised acute stress marks (´) as well
    as all accented/macron/breve/circumflex phonetic letters, NFC normalized.
  - Kept conservatively at Tier 2 (external-human-unreviewed).
  - First Salishan-family stratum in ArchiveOCRBench.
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

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-clallam-lummi"
PDF_PATH = SCRATCH / "alphabeticalvoca00gibbrich.pdf"
HTML_PATH = SCRATCH / "pg22228.html"
PACK_DIR = SCRATCH / "pack" / "N299"
PDF_OFFSET = 104
PRINTED_PAGES = list(range(9, 21))  # pp. 9–19 Vocabulary + p. 20 Local Nomenclature (12 pages)

PHONETIC_MARKERS = set("´áâéíóúāăēōūŭ")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_pages() -> dict[int, str]:
    raw = HTML_PATH.read_text(encoding="utf-8")
    parts = re.split(
        r'<span class="pagenum"><a id="Page_([^"]+)">\[Pg [^\]]+\]</a></span>',
        raw,
    )
    out: dict[int, str] = {}
    for p in PRINTED_PAGES:
        idx = parts.index(str(p))
        body = parts[idx + 1]
        if "<hr" in body:
            body = body.split("<hr", 1)[0]
        s = re.sub(r"<br\s*/?>", "\n", body, flags=re.I)
        s = re.sub(r"</(?:h[1-4]|div|p)>", "\n", s, flags=re.I)
        s = re.sub(r"<[^>]+>", "", s)
        s = htmllib.unescape(s).replace("\xa0", " ")
        lines: list[str] = []
        for ln in s.splitlines():
            ln = " ".join(ln.split())
            if ln:
                lines.append(ln)
        out[p] = unicodedata.normalize("NFC", "\n".join(lines)) + "\n"
    return out


def render_page(printed_page: int, out_jpg: Path) -> tuple[int, int]:
    pdf_page = printed_page + PDF_OFFSET
    tmp_prefix = out_jpg.with_suffix("")
    subprocess.run(
        [
            "pdftoppm",
            "-png",
            "-r",
            "200",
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
    assert HTML_PATH.exists(), f"Missing HTML: {HTML_PATH}"

    img_dir = PACK_DIR / "images"
    out_gt = PACK_DIR / "gt"
    img_dir.mkdir(parents=True, exist_ok=True)
    out_gt.mkdir(parents=True, exist_ok=True)

    pages = extract_pages()
    pdf_sha = sha256_file(PDF_PATH)
    html_sha = sha256_file(HTML_PATH)

    manifest_rows: list[dict] = []
    digest_h = hashlib.sha256()
    total_chars = 0
    total_markers = 0

    for printed_page in PRINTED_PAGES:
        page_id = f"p{printed_page:02d}"
        text = pages[printed_page]
        gt_path = out_gt / f"{page_id}.txt"
        gt_path.write_text(text, encoding="utf-8")

        img_path = img_dir / f"{page_id}.jpg"
        w, h = render_page(printed_page, img_path)

        img_sha = sha256_file(img_path)
        gt_sha = sha256_file(gt_path)
        markers = sum(1 for c in text if c in PHONETIC_MARKERS)
        total_chars += len(text)
        total_markers += markers

        digest_h.update(f"{page_id}:{img_sha}:{gt_sha}\n".encode("utf-8"))

        manifest_rows.append(
            {
                "stratum": "N299",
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
                "phonetic_markers": markers,
                "source_id": "alphabeticalvoca00gibbrich",
                "source_pdf_sha256": pdf_sha,
                "gt_source": "pg22228",
                "gt_source_sha256": html_sha,
                "publish_image": False,
            }
        )

    draw_digest = digest_h.hexdigest()

    (PACK_DIR / "manifest.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in manifest_rows),
        encoding="utf-8",
    )

    pack_meta = {
        "stratum": "N299",
        "title": "Alphabetical Vocabularies of the Clallam and Lummi (George Gibbs, 1863) — Clallam section",
        "language": "Clallam / Klallam (ISO 639-3: clm, Central Salish)",
        "script": "Latin (19c Cramoisy Press two-column phonetic vocabulary)",
        "pages": len(manifest_rows),
        "printed_pages": "9-20",
        "pdf_pages": "113-124",
        "total_chars": total_chars,
        "total_phonetic_markers": total_markers,
        "draw_digest": draw_digest,
        "source_pdf": "alphabeticalvoca00gibbrich.pdf",
        "source_pdf_url": "https://archive.org/download/alphabeticalvoca00gibbrich/alphabeticalvoca00gibbrich.pdf",
        "source_pdf_sha256": pdf_sha,
        "gt_source": "pg22228.html",
        "gt_source_url": "https://www.gutenberg.org/cache/epub/22228/pg22228-images.html",
        "gt_source_sha256": html_sha,
        "license": "Public domain (1863 publication; University of California Libraries copy; PG #22228)",
        "publish_image": False,
    }
    (PACK_DIR / "pack_meta.json").write_text(
        json.dumps(pack_meta, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print(
        f"Staged N299: {len(manifest_rows)} pages, {total_chars} chars, "
        f"{total_markers} phonetic markers, draw_digest={draw_digest}"
    )


if __name__ == "__main__":
    main()
