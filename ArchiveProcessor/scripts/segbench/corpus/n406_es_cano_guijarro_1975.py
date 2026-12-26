#!/usr/bin/env python3
"""Deterministic extractor for N406: Manuel Cano Guijarro, Memorias (1975 typescript).

Pairs 12 crisp, legible pages from the original 1975 Spanish mechanical typescript
of Manuel Cano Guijarro's Civil War and Francoist prison memoirs (plus one 1969
signed resignation letter included in the spiral-bound typescript):
  Manuel Cano Guijarro (1907–1988), *Memorias Manuel Cano Guijarro Original
  Mecanografiado* (Barcelona, 1975-03-23; 247 leaves).
  Internet Archive: https://archive.org/details/memorias-manuel-cano-guijarro-orig-mecanografiado
  License: CC BY-NC-ND 4.0 (research/evaluation use only; publish_image=false).

Cross-referenced against the family's faithful 2024/2025 edited edition:
  José Manuel Cano Arias (ed.), *Manuel 1907-1988: Memorias de un campesino que
  no quiso ir a la guerra* (ISBN 978-952-94-9968-7, Helsinki, Jan 2025;
  https://archive.org/details/manuel-1907-1988-isbn-978-952-94-9968-7; CC BY-NC-ND 4.0).

Ground-truth convention: diplomatic line-for-line transcription directly verified
against each rendered 1975 typescript image (Unicode NFC). Preserves the author's
original orthography, pre-1952/idiosyncratic accents (`fué`, `fuímos`, `éste`,
`diá`/`día`), missing spaces (`viñade`, `lamañana`, `enlos`, `alobservar`,
`delos`, `laradio`, `loque`), real typewriter typos (`mecionado`, `Barceloa`,
`sercio`, `aquiénes`, `nunguno`, `moremo`, `exstían`), punctuation, quotation
marks, and line-break hyphenations. Preserves the typed leaf header (`Nº ###`)
and omits decorative `====` underlines beneath headers.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata

from PIL import Image

STRATUM = "N406"
SOURCE = "cano-guijarro-memorias-1975"
IA_IDENT = "memorias-manuel-cano-guijarro-orig-mecanografiado"
ITEM_URL = f"https://archive.org/details/{IA_IDENT}"
EDITED_URL = "https://archive.org/details/manuel-1907-1988-isbn-978-952-94-9968-7"
DEFAULT_IMG_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-2/raw"
DEFAULT_TRANSCRIPT_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-2/gt"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/n406-es-cano-guijarro-1975"
MAX_HEIGHT = 2000
JPEG_QUALITY = 88

# Tuple: (pdf_page_num, leaf_label, section_summary)
CHOSEN_PAGES = [
    (5,   "Nº 5",   "Guardia Civil shootout & Manzanares prison (early 20c narrative)"),
    (50,  "Nº 50",  "M.Z.A. rail worker move to Barcelona (June 1928)"),
    (80,  "Nº 80",  "Republican mobilization & Quinta del Biberón (May 29, 1938)"),
    (124, "Nº 124", "Consejo de Guerra of 57 prisoners, Manzanares (Jan 25, 1940)"),
    (132, "Nº 132", "Failed escape plot in Manzanares prison (1940)"),
    (136, "Nº 136", "Ley de Fugas executions, Manzanares (May 1940)"),
    (152, "Nº 152", "Commutation of death sentence signed by Franco (Oct 18, 1940)"),
    (160, "Nº 160", "Valdenoceda penal colony hunger and cold (1940–1942)"),
    (168, "Nº 168", "Villarcayo executions & Valdenoceda wounded prisoners (1940)"),
    (190, "Nº 190", "Burgos central prison censorship postcard (1944)"),
    (225, "Nº 225", "Signed resignation letter to DARSA / Radio Barcelona (Dec 22, 1969)"),
    (235, "Nº 235", "Radio Barcelona overtime & Conserje promotion (Jan 1, 1974)"),
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_stage(img_dir: pathlib.Path, transcript_dir: pathlib.Path, stage_dir: pathlib.Path) -> dict:
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    source_pairs = []
    manifest_rows = []
    total_chars = 0
    total_lines = 0

    for pdf_page, leaf_label, summary in CHOSEN_PAGES:
        page_id = f"p-{pdf_page:03d}"
        img_src = img_dir / f"{page_id}.jpg"
        txt_src = transcript_dir / f"{page_id}.txt"
        if not img_src.exists():
            raise FileNotFoundError(img_src)
        if not txt_src.exists():
            raise FileNotFoundError(txt_src)

        raw = txt_src.read_text(encoding="utf-8")
        lines = [ln.rstrip() for ln in raw.splitlines()]
        while lines and not lines[0].strip():
            lines.pop(0)
        while lines and not lines[-1].strip():
            lines.pop()
        text = unicodedata.normalize("NFC", "\n".join(lines)) + "\n"
        n_lines = len(text.rstrip("\n").splitlines())
        n_chars = len(text.rstrip("\n"))

        img_rel = f"pages/{SOURCE}__{page_id}.jpg"
        txt_rel = f"pages/{SOURCE}__{page_id}.txt"
        img_out = stage_dir / img_rel
        txt_out = stage_dir / txt_rel

        im = Image.open(img_src).convert("RGB")
        if im.height > MAX_HEIGHT:
            new_w = round(im.width * MAX_HEIGHT / im.height)
            im = im.resize((new_w, MAX_HEIGHT), Image.Resampling.LANCZOS)
        im.save(img_out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        txt_out.write_text(text, encoding="utf-8")

        img_sha = sha256_file(img_out)
        txt_sha = sha256_file(txt_out)

        total_chars += n_chars
        total_lines += n_lines

        source_pairs.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "image_file": img_rel,
            "truth_file": txt_rel,
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "width": im.width,
            "height": im.height,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "pdf_page": pdf_page,
            "leaf_label": leaf_label,
        })

        manifest_rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "image_file": img_rel,
            "truth_file": txt_rel,
            "image_sha256": img_sha,
            "truth_sha256": txt_sha,
            "width": im.width,
            "height": im.height,
            "truth_chars": n_chars,
            "truth_lines": n_lines,
            "image_url": f"https://iiif.archive.org/iiif/{IA_IDENT}${pdf_page}/full/1600,/0/default.jpg",
            "item_url": ITEM_URL,
            "reference_url": EDITED_URL,
            "language": "Spanish",
            "script": "Latn",
            "document_date": "1969–1975",
            "era": "1969–1975 (20c Spanish Civil War memoir typescript)",
            "era_bucket": "1900_present",
            "kind": "20c Spanish archival memoir typescript & correspondence (manual typewriter, uneven ribbon ink, verso bleed-through)",
            "document_type": "Original spiral-bound mechanical typescript of Spanish Civil War & Francoist prison memoirs (Manuel Cano Guijarro, 1975) + 1969 signed resignation letter",
            "publication_city": "Barcelona",
            "publication_country": "Spain",
            "collection": "Manuel Cano Guijarro family archive (via Internet Archive memorias-manuel-cano-guijarro-orig-mecanografiado; cross-checked with 2025 edition ISBN 978-952-94-9968-7)",
            "contamination": "Audited against CHURRO-DS cbeaba69; see N406-churro-audit.json.",
            "licence": "CC BY-NC-ND 4.0 (research/evaluation only; no commercial use or redistribution)",
            "licence_permits_images": False,
            "publish_image": False,
            "convention": "Diplomatic line-for-line transcription verified directly against each rendered 1975 typescript image (Unicode NFC). Preserves original typewriter orthography, accents (fué, fuímos, éste), missing spaces (viñade, lamañana, enlos, alobservar, delos, laradio, loque), original typos (mecionado, Barceloa, sercio, aquiénes, nunguno, moremo, exstían), punctuation, quotes, and line-break hyphenations. Keeps typed leaf header (Nº ###) and omits decorative === underlines beneath headers.",
            "data_source": f"Internet Archive {IA_IDENT} PDF page {pdf_page} ({leaf_label}: {summary}); cross-checked against {EDITED_URL}.",
        })

    pairs_path = stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n",
        encoding="utf-8",
    )
    mrows_path = stage_dir / "manifest_rows.jsonl"
    mrows_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in manifest_rows) + "\n",
        encoding="utf-8",
    )

    draw_sha = hashlib.sha256(
        "\n".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in source_pairs).encode("utf-8")
    ).hexdigest()
    summary_obj = {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(source_pairs),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "draw_sha256": draw_sha,
        "source_pairs_sha256": sha256_file(pairs_path),
    }
    (stage_dir / "summary.json").write_text(json.dumps(summary_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary_obj


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--img-dir", type=pathlib.Path, default=DEFAULT_IMG_DIR)
    ap.add_argument("--transcript-dir", type=pathlib.Path, default=DEFAULT_TRANSCRIPT_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    summary = build_stage(args.img_dir, args.transcript_dir, args.stage_dir)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
