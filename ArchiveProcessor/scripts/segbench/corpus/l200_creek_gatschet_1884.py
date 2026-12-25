#!/usr/bin/env python3
"""Deterministic builder for L200 — A Migration Legend of the Creek Indians, vol. 1
(Albert S. Gatschet, 1884) — The Creek Dialect (Muscogee / Muskogean).

Slices 12 crisp, 100% secular Muscogee / Creek (ISO 639-3: mus, Muskogean) grammar
and paradigm pages from Albert S. Gatschet, *A Migration Legend of the Creek Indians,
with a Linguistic, Historic and Ethnographic Introduction*, Vol. I (Brinton's Library
of Aboriginal American Literature, No. IV, Philadelphia: D. G. Brinton, 1884):
  - Printed pp. 199–201, 203–211 (PDF pp. 207–209, 211–219; PDF = printed + 8).
  - Skipping p. 202 (Numerals multi-column table) and p. 212 (Syntax, mostly English).
  - Public-domain scan: Internet Archive `migrationcreek00gatsrich.pdf`
    (300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 55ecd1c45334166d504f821c1c058a5be37d12ac5de070e99a86ef35678dbf75)
  - Human-proofread transcription: Project Gutenberg #49031 (PGDP;
    TXT SHA-256 d7864563c81c06ccf00e8d0104cd3d63ab88ea818892097986ee87885137ff11)

Ground-truth convention per page:
  - Main body text and Creek/English paradigm lines kept in exact PGDP reading order,
    with multi-space alignment padding collapsed to single spaces.
  - Running headers ("THE CREEK DIALECT.", "THE CREEK INDIANS."), page digits,
    printer signature ("14" on p. 201), footnote blocks, and inline PG footnote
    markers `[N]` excluded.
  - Cross-page sentence splits verified against the rendered 1884 scans (pp. 204/205,
    211/212).
  - Underscores used by PGDP for italics stripped; double hyphens normalized to em
    dash; NFC normalized.
  - Kept conservatively at Tier 2 (external-human-unreviewed).
  - First Muscogee / Creek (`mus`, Muskogean) stratum in ArchiveOCRBench.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import unicodedata
from pathlib import Path

from PIL import Image

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-creek-gatschet-1884"
PDF_PATH = SCRATCH / "migrationcreek00gatsrich.pdf"
TXT_PATH = SCRATCH / "pg49031.txt"
STRATUM = "L200"
PACK_DIR = SCRATCH / "pack" / STRATUM
PDF_OFFSET = 8


def build_page_texts(all_lines: list[str]) -> dict[int, str]:
    def slice_lines(a: int, b: int) -> list[str]:
        return list(all_lines[a - 1 : b])

    def split_line(line: str, needle: str) -> tuple[str, str]:
        idx = line.index(needle)
        return line[:idx], line[idx:]

    # Cross-page splits verified against the 1884 scans:
    # p. 204 ends "...hauha'kis _they are hollow_."; p. 205 begins "No real"
    # Wait: line 7603 is "haúkis _it is hollow_, hauhákis _they are hollow_. No real"
    l7603_a, l7603_b = split_line(all_lines[7602], "No real")

    # p. 211 ends "...many co-ordinate"; p. 212 begins "principal sentences..."
    l7972_a, l7972_b = split_line(all_lines[7971], "principal sentences")

    pages_raw: dict[int, list[str]] = {
        199: slice_lines(7329, 7366),
        200: slice_lines(7367, 7412),
        201: slice_lines(7414, 7456),
        203: slice_lines(7502, 7563),
        204: slice_lines(7565, 7602) + [l7603_a],
        205: [l7603_b] + slice_lines(7604, 7646),
        206: slice_lines(7648, 7703),
        207: slice_lines(7705, 7744),
        208: slice_lines(7746, 7801),
        209: slice_lines(7803, 7848),
        210: slice_lines(7850, 7911),
        211: slice_lines(7913, 7971) + [l7972_a],
    }

    out: dict[int, str] = {}
    for p, raw in pages_raw.items():
        cleaned: list[str] = []
        skip_footnotes = False
        for ln in raw:
            s = ln.strip()
            if not s:
                if skip_footnotes:
                    skip_footnotes = False
                continue
            # Exclude PG footnote blocks like "[Footnote 132: ...]"
            if re.match(r"^\[Footnote\s+\d+:", s):
                skip_footnotes = not s.endswith("]")
                continue
            if skip_footnotes:
                if s.endswith("]"):
                    skip_footnotes = False
                continue
            # Strip inline PG footnote markers like [132], [133]
            s = re.sub(r"\[\d+\]", "", s)
            # Strip PG italic underscores (including multi-line spans)
            s = s.replace("_", "")
            # Collapse alignment padding to single spaces
            s = " ".join(s.split())
            # Double hyphens -> em dash
            s = s.replace("--", "—")
            # Normalize to NFC
            s = unicodedata.normalize("NFC", s)
            if s:
                cleaned.append(s)
        out[p] = "\n".join(cleaned) + "\n"
    return out


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def render_page(printed_page: int, out_path: Path) -> tuple[int, int]:
    pdf_page = printed_page + PDF_OFFSET
    tmp_prefix = SCRATCH / f"_tmp_render_{printed_page}"
    subprocess.run(
        [
            "pdftoppm",
            "-r",
            "300",
            "-png",
            "-singlefile",
            "-f",
            str(pdf_page),
            "-l",
            str(pdf_page),
            str(PDF_PATH),
            str(tmp_prefix),
        ],
        check=True,
    )
    png_path = tmp_prefix.with_suffix(".png")
    with Image.open(png_path) as im:
        rgb = im.convert("RGB")
        w, h = rgb.size
        scale = 2000.0 / max(w, h)
        if scale < 1.0:
            rgb = rgb.resize((round(w * scale), round(h * scale)), Image.Resampling.LANCZOS)
        rgb.save(out_path, format="JPEG", quality=92, optimize=True)
        size = rgb.size
    png_path.unlink(missing_ok=True)
    return size


def main() -> None:
    assert PDF_PATH.exists(), f"Missing PDF: {PDF_PATH}"
    assert TXT_PATH.exists(), f"Missing TXT: {TXT_PATH}"

    img_dir = PACK_DIR / "images"
    out_gt = PACK_DIR / "gt"
    img_dir.mkdir(parents=True, exist_ok=True)
    out_gt.mkdir(parents=True, exist_ok=True)

    all_lines = TXT_PATH.read_text(encoding="utf-8-sig").splitlines()
    page_texts = build_page_texts(all_lines)
    pdf_sha = sha256_file(PDF_PATH)
    txt_sha = sha256_file(TXT_PATH)

    manifest_rows: list[dict] = []
    digest_h = hashlib.sha256()
    total_chars = 0
    total_lines = 0

    for printed_page in sorted(page_texts):
        page_id = f"p{printed_page:03d}"
        text = page_texts[printed_page]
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
                "source_id": "migrationcreek00gatsrich",
                "source_pdf_sha256": pdf_sha,
                "gt_source": "pg49031",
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
        "title": "A Migration Legend of the Creek Indians, vol. 1 — The Creek Dialect (Albert S. Gatschet, 1884)",
        "language": "Muscogee / Creek (ISO 639-3: mus, Muskogean)",
        "script": "Latin (19c phonetic orthography, 1884 letterpress grammar and verb paradigms)",
        "pages": len(manifest_rows),
        "printed_pages": "199-201, 203-211",
        "pdf_pages": "207-209, 211-219",
        "total_chars": total_chars,
        "total_lines": total_lines,
        "draw_digest": draw_digest,
        "source_pdf": "migrationcreek00gatsrich.pdf",
        "source_pdf_url": "https://archive.org/download/migrationcreek00gatsrich/migrationcreek00gatsrich.pdf",
        "source_pdf_sha256": pdf_sha,
        "gt_source": "pg49031.txt",
        "gt_source_url": "https://www.gutenberg.org/cache/epub/49031/pg49031.txt",
        "gt_source_sha256": txt_sha,
        "license": "Public domain (1884 D. G. Brinton, Library of Aboriginal American Literature No. IV; PG #49031)",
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
