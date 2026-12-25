#!/usr/bin/env python3
"""Deterministic builder for L190 — Mutsun grammar (Arroyo de la Cuesta, 1861).

Slices 11 consecutive crisp single-column pages (printed pp. 38–48; PDF pp. 48–58;
end of Cap. VII through Cap. XIV, y ultimo) from:
  - Public-domain scan: Internet Archive `extractodelagram00arro.pdf`
    (Nueva-York: Cramoisy Press, 1861; Shea's Library of American Linguistics IV;
     offset PDF page = printed page + 10; 300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 a905b9ab9f41052b6a7bc91e7965acaa9c911f4251880283001df31aa9c0a6a2)
  - Companion public-domain text: Project Gutenberg #11081 (`pg11081.txt`,
    SHA-256 6c1ab15d0c191a250b260eca4bd5a7eaf0c633cfeafb39ad0a9658e8e09e68c2),
    produced by PG Distributed Proofreaders (updated 2024-10-28).

Ground-truth convention per page:
  - Running headers ("GRAMATICA MUTSUN.") and printed page numbers excluded.
  - Printer's signature mark ("6" at bottom of p. 41) excluded.
  - PG italic markup underscores (`_..._`) stripped; PG superscript `^a` / `^o`
    normalized to Unicode `ª` / `º`.
  - Typographic dot-leaders (`......`) normalized to a single space (" ").
  - Original 1861 printer orthography and accents preserved faithfully.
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

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-mutsun-1861"
PDF_PATH = SCRATCH / "extractodelagram00arro.pdf"
PG_TXT_PATH = SCRATCH / "pg11081.txt"
PACK_DIR = SCRATCH / "pack" / "L190"
RAW_DIR = SCRATCH / "raw300"
PDF_OFFSET = 10

# Exact contiguous page start markers in the extracted PG body (printed pp. 38–48).
START_MARKER = "muches veces en la latina lo mismo suena,"
END_MARKER = "castellano por medio de tantas figuras."

PAGE_STARTS: list[tuple[int, str]] = [
    (38, "muches veces en la latina lo mismo suena,"),
    (39, "CAPITULO IX."),
    (40, "CAPITULO XI."),
    (41, "De la Figura Elipis."),
    (42, "Adjetivo; de relativo, y antecedente."),
    (43, "No quiero omitir aqui sobre esta palabra que"),
    (44, "que llaman neutros, ò mejor intransitivos;"),
    (45, "ni tampoco para el tiempo presente de indicativo,"),
    (46, "esto es: Bailan todos ellos, muchachos,"),
    (47, "lo dicho hasta aqui, especialmente en la formacion"),
    (48, "las de este, como consta de los dos Capitulos antecedentes."),
]

# Visually verified Check 1 restorations against the 1861 Cramoisy Press scans.
CHECK1_FIXES: dict[int, list[tuple[str, str]]] = {
    40: [
        ("de _El_", "de El"),
    ],
    41: [
        ("Sección 1.", "§ 1."),
    ],
    42: [
        ("Sección 2.", "§ 2."),
        ("Sección 3.", "§ 3."),
    ],
    46: [
        ("¿_Pinasset cus camnes cánna_?", "¿Pinasset cus cames cánna?"),
    ],
    48: [
        ("Cati al irugmin", "Cati at irugmin"),
        ("¿Pinasset cus camnes cánna?", "¿Pinasset cus cames cánna?"),
        ("como consta de los dos Capitulos antecedentes.", "las de este, como consta de los dos Capitulos antecedentes."),
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_pg(raw: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    # Convert PG superscript ordinals to Unicode ordinal indicators
    text = text.replace("^a", "ª").replace("^o", "º")
    # Strip PG italics markers
    text = text.replace("_", "")
    # Replace typographic dot leaders with single space
    text = re.sub(r"[ \t]*\.{3,}[ \t]*", " ", text)
    # Collapse internal multi-spaces on lines (preserving paragraph breaks)
    out_lines: list[str] = []
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln:
            if out_lines and out_lines[-1] != "":
                out_lines.append("")
            continue
        ln = re.sub(r"[ \t]{2,}", " ", ln)
        out_lines.append(ln)
    while out_lines and out_lines[-1] == "":
        out_lines.pop()
    return "\n".join(out_lines)


def load_body() -> str:
    raw = PG_TXT_PATH.read_text(encoding="utf-8")
    norm = normalize_pg(raw)
    # Flatten line breaks inside paragraphs so page breaks land cleanly on exact words
    paras = norm.split("\n\n")
    joined_paras = [" ".join(p.splitlines()) for p in paras]
    full = "\n\n".join(joined_paras)
    i0 = full.index(START_MARKER)
    i1 = full.index(END_MARKER, i0) + len(END_MARKER)
    return full[i0:i1]


def slice_pages(body: str) -> list[tuple[int, str]]:
    positions: list[tuple[int, int]] = []
    cursor = 0
    for printed, marker in PAGE_STARTS:
        idx = body.find(marker, cursor)
        if idx < 0:
            raise ValueError(f"Could not find marker for printed p.{printed}: {marker!r}")
        positions.append((printed, idx))
        cursor = idx + len(marker)

    pages: list[tuple[int, str]] = []
    for i, (printed, start) in enumerate(positions):
        end = positions[i + 1][1] if i + 1 < len(positions) else len(body)
        chunk = body[start:end].strip()
        # Preserve clean one-sentence/line-block spacing per paragraph
        chunk = "\n".join(p.strip() for p in chunk.split("\n\n") if p.strip())
        for old, new in CHECK1_FIXES.get(printed, []):
            if old in chunk and new not in chunk:
                chunk = chunk.replace(old, new)
        chunk = unicodedata.normalize("NFC", chunk.strip())
        pages.append((printed, chunk))
    return pages


def build_images() -> list[Path]:
    img_dir = PACK_DIR / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for idx, (printed, _) in enumerate(PAGE_STARTS, 1):
        dst = img_dir / f"L190_p{idx:02d}.jpg"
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
    body = load_body()
    pages = slice_pages(body)

    pages_meta = []
    total_chars = 0
    total_lines = 0
    for idx, ((printed, text), img_path) in enumerate(zip(pages, img_paths), 1):
        gt_path = out_gt_dir / f"L190_p{idx:02d}.txt"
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
        print(f"L190_p{idx:02d} (pp.{printed:2d}, PDF {printed+PDF_OFFSET:2d}): {len(text):4d} chars, {len(out_lines):2d} lines")

    meta = {
        "stratum": "L190",
        "title": "Extracto de la gramatica mutsun (Felipe Arroyo de la Cuesta, 1861)",
        "language": "Mutsun / Southern Costanoan / Ohlone (css), Spanish (spa)",
        "script": "Latin",
        "date": "1861 (printed from 1816 manuscript)",
        "source_pdf": "https://archive.org/download/extractodelagram00arro/extractodelagram00arro.pdf",
        "source_pdf_sha256": sha256_file(PDF_PATH),
        "source_gt": "https://www.gutenberg.org/ebooks/11081",
        "source_gt_txt_sha256": sha256_file(PG_TXT_PATH),
        "gt_origin": "external-human-unreviewed (Project Gutenberg #11081, Check 1 verified against 1861 Cramoisy Press scans)",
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
