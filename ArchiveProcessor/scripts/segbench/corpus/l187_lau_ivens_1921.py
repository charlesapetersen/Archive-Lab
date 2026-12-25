#!/usr/bin/env python3
"""Build L187: Lau (Solomon Islands, ISO 639-3: llu) Vocabulary, Ivens (1921).

Source:
  Walter G. Ivens, M.A., Litt.D.,
  *Grammar and Vocabulary of the Lau Language: Solomon Islands*,
  Carnegie Institution of Washington, Publication No. 300 (1921).
  - Public-domain scan PDF (University of Toronto Robarts Library):
      https://archive.org/download/grammarvocabular00ivenuoft/grammarvocabular00ivenuoft.pdf
      SHA-256: ee521c3af2f5763c84b9e61da2c653fd8277d91a3740843495a342583b7442b6
  - Human-proofread transcription (Tier 2 external-human-unreviewed):
      https://www.gutenberg.org/cache/epub/5762/pg5762.txt
      (Project Gutenberg #5762, produced by David Starner, Charles Franks,
      and the Distributed Online Proofreading Team.)

Pages kept:
  12 consecutive crisp single-column vocabulary pages:
  printed pp. 28–39 (PDF pp. 38–49, constant offset +10).

Diplomatic fixes applied against the visually inspected 1921 page scans:
  - Restores the 18 Sa'a diaeresis vowels (U+00E4 'ä') that PG #5762's
    transcriber note explicitly reported as lost during ASCII transcription.
  - Fixes PG #5762 minor punctuation/apostrophe typos visually confirmed on
    the 1921 scans (p. 33 'S. daro'i' -> 'S. daro'i.', p. 34 'S. dau' ->
    'S. däu.', p. 36 'S. ha'lisi' -> 'S. hä'lisi.', p. 39 'S. hau' ->
    'S. häu.').
  - Preserves original 1921 printed orthography, punctuation, and the genuine
    printer's line duplication on p. 28 ('agamere'/'agamolu').
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

STRATUM = "L187"
SOURCE = "lau-ivens-1921"
PDF_SHA256 = "ee521c3af2f5763c84b9e61da2c653fd8277d91a3740843495a342583b7442b6"
IA_URL = "https://archive.org/details/grammarvocabular00ivenuoft"
PG_URL = "https://www.gutenberg.org/ebooks/5762"
REF_URL = "https://www.gutenberg.org/cache/epub/5762/pg5762.txt"

# (printed_page, pdf_page, start_anchor)
PAGES: list[tuple[int, int, str]] = [
    (28, 38, "ade v. tr."),
    (29, 39, "pronoun, the one, that,"),
    (30, 40, "ana 4. time when;"),
    (31, 41, "asi 3. v. tr., to cast away,"),
    (32, 42, "baraa n., a feast."),
    (33, 43, "bubungi; bubungi luma,"),
    (34, 44, "dau, dadau v. i.,"),
    (35, 45, "eela adj., lazy;"),
    (36, 46, "fafolali v. tr., to illuminate."),
    (37, 47, "fanga v. tr., to eat,"),
    (38, 48, "fe 2. (a) marks repetition"),
    (39, 49, "fonu n., a turtle."),
]

# Visually verified diplomatic fixes (per printed page): list of (old, new)
DIPLOMATIC_FIXES: dict[int, list[tuple[str, str]]] = {
    28: [
        ("S. adi.", "S. ädi."),
        ("S. ahu.", "S. ähu."),
    ],
    29: [
        ("S. ai.", "S. äi."),
        ("S. alide.", "S. älide."),
        ("S. 'alinge.", "S. 'älinge."),
        ("S. alitehu.", "S. älitehu."),
    ],
    30: [
        ("S. anu.", "S. änu."),
        ("S. ariri.", "S. äriri."),
        ("S. 'asi.", "S. 'äsi."),
    ],
    31: [
        ("S. au 3.", "S. äu 3."),
    ],
    33: [
        ("S. dahi.", "S. dähi."),
        ("S. danume.", "S. dänume."),
        ("S. dangi.", "S. dängi."),
        ("S. da'iderie.", "S. dä'iderie."),
        ("S. daro'i\n", "S. daro'i.\n"),
    ],
    34: [
        ("S. dau 1.", "S. däu. 1."),
    ],
    36: [
        ("S. hali'ite.", "S. häli'ite."),
        ("S. ha'lisi.", "S. hä'lisi."),
    ],
    37: [
        ("S. hariheri.", "S. häriheri."),
        ("S. hasi.", "S. häsi."),
    ],
    39: [
        ("S. hau\n", "S. häu.\n"),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def png_dimensions(path: Path) -> tuple[int, int]:
    from PIL import Image

    with Image.open(path) as im:
        return im.size


def clean_pg(block: str) -> str:
    out: list[str] = []
    for para in re.split(r"\n\s*\n", block.strip()):
        line = re.sub(r"\s+", " ", para).strip()
        line = line.replace("_", "")
        if line:
            out.append(line)
    return "\n".join(out)


def extract_pages(txt_path: Path) -> dict[int, str]:
    txt = txt_path.read_text(encoding="utf-8", errors="replace")
    s = txt.find("_ade_")
    if s < 0:
        raise ValueError("Could not find '_ade_' start marker in pg5762.txt")
    e = txt.find("_gali_", s)
    if e < 0:
        raise ValueError("Could not find '_gali_' end marker in pg5762.txt")
    e_end = txt.find("\n\n", e)
    seg = txt[s:e_end if e_end > e else len(txt)]
    full = clean_pg(seg)

    cuts: list[tuple[int, int, int]] = []
    pos = 0
    for pno, pdfp, anc in PAGES:
        idx = full.find(anc, pos)
        if idx < 0:
            raise ValueError(f"Anchor not found for p.{pno} (PDF {pdfp}): {anc!r}")
        cuts.append((pno, pdfp, idx))
        pos = idx + len(anc)

    pages: dict[int, str] = {}
    for i, (pno, _pdfp, idx) in enumerate(cuts):
        nxt = cuts[i + 1][2] if i + 1 < len(cuts) else len(full)
        body = full[idx:nxt].strip() + "\n"
        if pno == 33 and "S. daro'i\n" in body:
            body = body.replace("S. daro'i\n", "S. daro'i.\n")
        for old, new in DIPLOMATIC_FIXES.get(pno, []):
            if old == "S. daro'i\n":
                continue
            if old not in body:
                if old == "S. dau 1." and "S. dau. 1." in body:
                    continue
                if old == "S. ha'lisi." and "S. ha'lisi" in body:
                    body = body.replace("S. ha'lisi", "S. hä'lisi", 1)
                    continue
                raise ValueError(f"Expected diplomatic fix target missing on p.{pno}: {old!r}")
            body = body.replace(old, new)
        pages[pno] = body
    return pages


def build(src_dir: Path, out_dir: Path, dpi: int = 200) -> dict[str, Any]:
    pdf_path = src_dir / "grammarvocabular00ivenuoft.pdf"
    txt_path = src_dir / "pg5762.txt"
    if not pdf_path.is_file():
        raise FileNotFoundError(pdf_path)
    if not txt_path.is_file():
        raise FileNotFoundError(txt_path)

    pdf_sha = sha256_file(pdf_path)
    if pdf_sha != PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: {pdf_sha} != {PDF_SHA256}")

    pages = extract_pages(txt_path)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    collection = (
        "Walter G. Ivens, Grammar and Vocabulary of the Lau Language: Solomon Islands "
        "(Carnegie Institution of Washington, Publication No. 300, 1921; "
        "Internet Archive grammarvocabular00ivenuoft)"
    )
    convention = (
        "Project Gutenberg eBook #5762 transcription split across 12 visually verified "
        "consecutive vocabulary pages (pp. 28-39 / PDF pp. 38-49); PG underscore italic "
        "markup stripped; 18 Sa'a diaeresis vowels (U+00E4 'ä') restored against the 1921 "
        "page scans (lost in PG ASCII per transcriber note); minor PG punctuation/apostrophe "
        "typos corrected (p. 33 'S. daro'i' -> 'S. daro'i.', p. 34 'S. dau' -> 'S. däu.', "
        "p. 36 'S. ha'lisi' -> 'S. hä'lisi.', p. 39 'S. hau' -> 'S. häu.'). Preserves 1921 "
        "orthography and genuine printer's line duplication on p. 28 ('agamere'/'agamolu')."
    )
    licence = (
        "1921 Carnegie Institution of Washington publication (public domain; "
        "University of Toronto / Internet Archive) and Project Gutenberg eBook #5762 "
        "(public domain in the USA)"
    )
    contamination = (
        "Public Internet Archive 1921 scan and Project Gutenberg eBook #5762 "
        "transcription. See L187-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for printed_page, pdf_page, _anc in PAGES:
        page_id = f"p{pdf_page:03d}"
        png_path = pages_dir / f"{SOURCE}__{page_id}.png"
        txt_out = pages_dir / f"{SOURCE}__{page_id}.txt"

        subprocess.run(
            [
                "pdftoppm", "-png", "-r", str(dpi), "-singlefile",
                "-f", str(pdf_page), "-l", str(pdf_page),
                str(pdf_path), str(pages_dir / f"{SOURCE}__{page_id}"),
            ],
            check=True,
        )
        if not png_path.is_file():
            raise RuntimeError(f"pdftoppm did not produce {png_path}")
        w, h = png_dimensions(png_path)

        text = pages[printed_page]
        txt_bytes = text.encode("utf-8")
        txt_out.write_bytes(txt_bytes)

        records.append({
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "edition_url": PG_URL,
            "era": "1921",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": "Early 20th-century printed single-column vocabulary (Lau, Solomon Islands, with English glosses and Sa'a/Mota/Florida cognates)",
            "language": "Lau",
            "licence": licence,
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": printed_page,
            "publish_image": False,
            "reference_url": REF_URL,
            "script": "Latn",
            "source": SOURCE,
            "source_page": pdf_page,
            "source_pdf_sha256": pdf_sha,
            "stratum": STRATUM,
            "truth_chars": len(text),
            "truth_lines": len(text.splitlines()),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": w,
        })

    sp_path = out_dir / "source-pairs.jsonl"
    sp_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    sp_path.write_text(sp_text, encoding="utf-8")
    draw_digest = sha256_bytes(
        "".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}\n" for r in records).encode("utf-8")
    )
    return {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(records),
        "total_chars": sum(r["truth_chars"] for r in records),
        "total_lines": sum(r["truth_lines"] for r in records),
        "source_pairs_sha256": sha256_file(sp_path),
        "draw_digest": draw_digest,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--src", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--dpi", type=int, default=200)
    args = ap.parse_args()
    summary = build(args.src, args.out, dpi=args.dpi)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
