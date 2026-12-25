#!/usr/bin/env python3
"""Deterministic builder for N306 — Dictionnaire françois-onontagué (John Gilmary Shea, 1859).

Slices 12 consecutive crisp two-column French–Onondaga (ISO 639-3: ono, Iroquoian)
dictionary pages (printed pp. 11–22; PDF pp. 27–38) from:
  - Public-domain scan: Internet Archive `dictionnairefran00shea.pdf`
    (Shea's Library of American Linguistics, Vol. I; New York: Cramoisy Press, 1859;
     edited from a 17th-century manuscript; Library of Congress copy;
     offset PDF page = printed page + 16; 300 DPI -> 2,000 px long edge RGB JPEG q=92;
     PDF SHA-256 77191b9856cc573c7762e0ecf4ae7313f65806e2a62772a426dbced37545cf11)
  - Human-proofread transcription: Project Gutenberg #15310 (PGDP;
    HTML SHA-256 19db380f311ead5bb01decc4c770b8fe0ec7b6ea947727bfd74b5388eacbd79e)

Ground-truth convention per page:
  - Reading order: left column top-to-bottom, then right column top-to-bottom,
    then page footnotes (* / †) at bottom on pp. 12 and 13.
  - Running headers and page numbers excluded (e.g. "ABO", "11", "ABS").
  - Restores the printed 17th-century Jesuit Latin small letter OU ligature
    `ȣ` (U+0223) wherever PG #15310 encoded it as ASCII digit `8` (0 actual
    digits `8` occur in printed pp. 11–22).
  - Kept conservatively at Tier 2 (external-human-unreviewed); boundaries
    visually verified against all 12 1859 Cramoisy Press scans.
  - NFC Unicode normalized.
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

SCRATCH = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/onondaga_shea_1859"
PDF_PATH = SCRATCH / "dictionnairefran00shea.pdf"
HTML_PATH = SCRATCH / "pg15310.html"
PACK_DIR = SCRATCH / "pack" / "N306"
RAW_DIR = SCRATCH / "raw300"
PDF_OFFSET = 16

OU_LIGATURE = "\u0223"  # ȣ — LATIN SMALL LETTER OU

# Exact printed-page boundaries verified visually against PDF pp. 27–38.
# Each tuple: (page_idx, printed_page, start_substr, end_substr_inclusive)
PAGE_SPECS: list[tuple[int, int, str, str]] = [
    (1, 11, "abordé, ong8ahonhadihi;", "hiaté henderon."),
    (2, 12, "Absent, hiate henderon,", "J'accompagne,"),
    (3, 13, "kuenondadié;", "serai accoutumé, ——."),
    (4, 14, "Accroc, 8teradzion.", "gari8anôron."),
    (5, 15, "Affaire, j'ai affaire,", "tu, ischkoanen;"),
    (6, 16, "ils est, ahonrh8a hakoanen;", "il a aimé, chagonon8èhi;"),
    (7, 17, "nous, ag8anon8ehi;", "tu alarme, cheyatterong8ach;"),
    (8, 18, "il alarme, chagoyatterong8ach;", "nous, ag8atchiehtontha;"),
    (9, 19, "vous, s8atchiehtonta;", "tous les an, hadeyoguenhaguek; de"),
    (10, 20, "trois ans en trois ans, hachenni8ken,", "Applati, de8atag8enten. J'ap-"),
    (11, 21, "platis, dektag8entenha;", "Qui a de longues noix, dziocho8es."),
    (12, 22, "Noyer amer, ganerasse.", "Pluriel, ag8a-"),
]

# Footnotes placed at bottom of printed pp. 12 and 13 (excluded from inline body
# if embedded mid-stream, or appended cleanly after the right column).
FOOTNOTES: dict[int, list[str]] = {
    2: [
        "* Quoique je ne mette point le duel a chaq verbe que je conjugue néanmoins comme il differe toujours du pluriel, il faut y prendre garde dans le discours. Ex : au lieu du pluriel agȣa, nous, il faut, hagui; vous. sȣa, il faut, dzi; hati, il faut, hi, et chacun pourra facilement le conjuguer.",
        "† Les verbes qui se terminent en hach font hagui au prétérit parfait.",
    ],
    3: [
        "* Voyez le supplement.",
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_pg_stream() -> str:
    raw = HTML_PATH.read_text(encoding="utf-8")
    m_start = raw.index("<b>Aborder</b>")
    m_end = raw.index("<b>Arriv") + 600
    seg = raw[m_start:m_end]
    # Preserve paragraph breaks while stripping HTML markup
    seg = re.sub(r"<br\s*/?>", "\n", seg)
    seg = re.sub(r"</p>", "\n", seg)
    seg = re.sub(r"<[^>]+>", "", seg)
    seg = htmllib.unescape(seg)
    seg = seg.replace("\r\n", "\n").replace("\r", "\n")
    # Collapse inline whitespace inside lines
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in seg.splitlines()]
    text = "\n".join(l for l in lines if l)
    return text


def normalize_ou(text: str) -> str:
    return unicodedata.normalize("NFC", text.replace("8", OU_LIGATURE))


def find_marker(stream: str, marker: str, start: int = 0) -> int:
    idx = stream.find(marker, start)
    if idx >= 0:
        return idx
    # Relax whitespace/newline differences
    pat = re.escape(marker).replace(r"\ ", r"\s+")
    m = re.search(pat, stream[start:])
    if m:
        return start + m.start()
    raise ValueError(f"Marker not found after offset {start}: {marker!r}")


def find_marker_end(stream: str, marker: str, start: int = 0) -> int:
    idx = stream.find(marker, start)
    if idx >= 0:
        return idx + len(marker)
    pat = re.escape(marker).replace(r"\ ", r"\s+")
    m = re.search(pat, stream[start:])
    if m:
        return start + m.end()
    raise ValueError(f"End marker not found after offset {start}: {marker!r}")


def strip_embedded_footnotes(page_idx: int, text: str) -> str:
    # Remove PG #15310 inline "Footnote N: (return) ..." blocks
    text = re.sub(
        r"Footnote\s+\d+:\s*\(return\)\s*.*?(?=\n(?:[A-ZÀ-Ü]|$)|$)",
        "",
        text,
        flags=re.S,
    )
    if page_idx == 2:
        text = re.sub(
            r"Quoique je ne mette point le duel.*?facilement le conjuguer\.",
            "",
            text,
            flags=re.S,
        )
        text = re.sub(
            r"Les verbes qui se terminent en hach.*?parfait\.",
            "",
            text,
            flags=re.S,
        )
    elif page_idx == 3:
        text = re.sub(r"Voyez le supplement\.", "", text, flags=re.S)
    # Remove stray footnote reference tags like [3], [4], [5], [*], [†]
    text = re.sub(r"\[(?:[*\u2020]|\d+)\]", "", text)
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in text.splitlines()]
    return "\n".join(l for l in lines if l)


def build_images() -> list[Path]:
    img_dir = PACK_DIR / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for idx, printed, _, _ in PAGE_SPECS:
        dst = img_dir / f"N306_p{idx:02d}.jpg"
        if not dst.exists():
            pdf_p = printed + PDF_OFFSET
            RAW_DIR.mkdir(parents=True, exist_ok=True)
            prefix = RAW_DIR / "p"
            subprocess.run(
                ["pdftoppm", "-png", "-r", "300", "-f", str(pdf_p), "-l", str(pdf_p),
                 str(PDF_PATH), str(prefix)],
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
    img_paths = build_images()
    stream = load_pg_stream()

    cursor = 0
    pages_meta = []
    total_chars = 0
    total_ou = 0

    # Flexible anchor for page boundaries that differ only in punctuation/spacing
    alt_starts = {
        1: "abordé, ong8ahonhadihi;",
        2: "Absent,",
        3: "kuenondadié;",
        4: "Accroc,",
        5: "Affaire, j'ai affaire,",
        6: "ahonrh8a hakoanen;",
        7: "nous, ag8anon8ehi;",
        8: "il alarme, chagoyatterong8ach;",
        9: "vous, s8atchiehtonta;",
        10: "trois ans en trois ans,",
        11: "dektag8entenha;",
        12: "Noyer amer, ganerasse.",
    }
    alt_ends = {
        1: "hiaté henderon.",
        2: "J'accompagne,",
        3: "serai accoutumé,",
        4: "gari8anôron.",
        5: "tu, ischkoanen;\nils est,",
        6: "il a aimé, chagonon8èhi;",
        7: "tu alarme, cheyatterong8ach;",
        8: "nous, ag8atchiehtontha;",
        9: "tous les an, hadeyoguenhaguek;",
        10: "Applati, de8atag8enten.",
        11: "Qui a de longues noix, dziocho8es.",
        12: "Pluriel, ag8a",
    }

    for (idx, printed, _, _), img_path in zip(PAGE_SPECS, img_paths):
        s = find_marker(stream, alt_starts[idx], cursor)
        e = find_marker_end(stream, alt_ends[idx], s)
        cursor = e
        chunk = stream[s:e]

        # Handle exact two-page word splits verified on scans
        if idx == 10:
            chunk = chunk.rstrip() + "\nJ'ap-"
        elif idx == 11:
            chunk = "platis, " + chunk.lstrip()
        elif idx == 9:
            chunk = chunk.rstrip() + " de"
        elif idx == 3:
            chunk = chunk.rstrip() + " ——."
        elif idx == 12:
            chunk = chunk.rstrip() + "-"

        chunk = strip_embedded_footnotes(idx, chunk)
        chunk = normalize_ou(chunk)
        if idx in FOOTNOTES:
            chunk = chunk + "\n\n" + "\n".join(unicodedata.normalize("NFC", fn) for fn in FOOTNOTES[idx])

        gt_path = out_gt_dir / f"N306_p{idx:02d}.txt"
        gt_path.write_text(chunk + "\n", encoding="utf-8")

        ou_count = chunk.count(OU_LIGATURE)
        total_chars += len(chunk)
        total_ou += ou_count
        pages_meta.append({
            "page": idx,
            "printed_page": printed,
            "pdf_page": printed + PDF_OFFSET,
            "image": f"images/{img_path.name}",
            "image_sha256": sha256_file(img_path),
            "gt": f"gt/{gt_path.name}",
            "gt_sha256": sha256_file(gt_path),
            "chars": len(chunk),
            "ou_ligature_count": ou_count,
        })
        print(f"N306_p{idx:02d} (pp.{printed}, PDF {printed+PDF_OFFSET}): {len(chunk):4d} chars, {ou_count:2d} ȣ | first={chunk.splitlines()[0][:40]!r} | last={chunk.splitlines()[-1][:40]!r}")

    meta = {
        "stratum": "N306",
        "title": "Dictionnaire françois-onontagué, édité d'après un manuscrit du 17e siècle (John Gilmary Shea, 1859)",
        "language": "Onondaga (ono), French (fra)",
        "script": "Latin (with 17th-century Jesuit ȣ U+0223 ou-ligature)",
        "date": "1859 (from 17th-century manuscript)",
        "source_pdf": "https://archive.org/download/dictionnairefran00shea/dictionnairefran00shea.pdf",
        "source_pdf_sha256": sha256_file(PDF_PATH),
        "source_gt": "https://www.gutenberg.org/ebooks/15310",
        "source_gt_html_sha256": sha256_file(HTML_PATH),
        "gt_origin": "external-human-unreviewed (Project Gutenberg #15310 PGDP, 8 -> ȣ U+0223 restored)",
        "pages": len(pages_meta),
        "total_chars": total_chars,
        "total_ou_ligature": total_ou,
        "page_records": pages_meta,
    }
    meta_path = PACK_DIR / "pack_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"DONE: {len(pages_meta)} pages, {total_chars:,} chars, {total_ou} ȣ ligatures -> {PACK_DIR}")


if __name__ == "__main__":
    main()
