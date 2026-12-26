#!/usr/bin/env python3
"""Deterministic extractor for N402: Juan Bautista, Advertencias (Mexico, 1600).

Pairs 12 crisp, Spanish-dominant leaf images from the Newberry Library copy of:
  Fray Juan Bautista (1555–ca. 1613), *Advertencias: para los confessores de los
  naturales* (En el Convento de Sanctiago Tlatilulco [Mexico City], Por Melchior
  Ocharte, 1600), VAULT Ayer 871 .A9545 B2 1600
  Internet Archive: https://archive.org/details/ayer_871_a9545_b2_1600_vol_00001
  Rights: Newberry Library Open Access Policy (https://www.newberry.org/policies#open-access)

with the matching line-for-line, print-run-identical diplomatic human ground truth
from Dan Garrette & Hannah Alpert-Abrams (NAACL 2015 / NAACL 2016):
  https://github.com/dhgarrette/ocr-evaluation-data (documents/bautista-advertencias/)

The UT Austin Benson copy (pl_blac_047) and the Newberry Library copy
(ayer_871_a9545_b2_1600_vol_00001) share the exact same 1600 Melchior Ocharte
typesetting at a constant leaf offset of -3 (verified visually across pages).

Ground-truth conversion deterministically decodes Ocular's ASCII escape sequences
into Unicode (NFC): `\\~X` -> X + U+0303 (combining tilde; precomposed where
defined: ã, ẽ, ñ, õ, ũ), ``\\`i`` -> ì, and `\\cc` -> ç. Preserves long-s (`ſ`),
pilcrow (`¶`), ligatures (`æ`, `œ`), historical orthography, line breaks, and
catchword/signature lines. Running headers/folio numbers are omitted in the source
GT (body text + bottom catchword/signature where transcribed).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import unicodedata

from PIL import Image

STRATUM = "N402"
SOURCE = "bautista-advertencias-1600-newberry"
IA_IDENT = "ayer_871_a9545_b2_1600_vol_00001"
ITEM_URL = f"https://archive.org/details/{IA_IDENT}"
GT_REPO_URL = "https://github.com/dhgarrette/ocr-evaluation-data"
DEFAULT_IMG_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/n398-bautista-1600/raw"
DEFAULT_REPO_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/primeros-libros-eval-data/documents/bautista-advertencias"
DEFAULT_STAGE_DIR = pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/staging/n402-es-colonial-bautista-1600"
MAX_HEIGHT = 2400
JPEG_QUALITY = 88

# 12 Spanish-dominant (89%-100% Spanish) pages from the exact 1600 Tlatelolco print run.
# Tuple: (gt_split, gt_filename, newberry_ia_leaf, folio_label)
CHOSEN_PAGES = [
    ("dev",   "pl_blac_047_00037-1000.txt",  34, "fol. 8r"),
    ("train", "pl_blac_047_00040-1000.txt",  37, "fol. 9v"),
    ("train", "pl_blac_047_00041-1000.txt",  38, "fol. 10r"),
    ("train", "pl_blac_047_00054-1000.txt",  51, "fol. 16v"),
    ("test",  "pl_blac_047_00091-1000.txt",  88, "fol. 35r"),
    ("test",  "pl_blac_047_00097-1000.txt",  94, "fol. 37r"),
    ("test",  "pl_blac_047_00127-1000.txt", 124, "fol. 52r"),
    ("test",  "pl_blac_047_00128-1000.txt", 125, "fol. 52v"),
    ("test",  "pl_blac_047_00129-1000.txt", 126, "fol. 53r"),
    ("test",  "pl_blac_047_00130-1000.txt", 127, "fol. 53v"),
    ("test",  "pl_blac_047_00131-1000.txt", 128, "fol. 54r"),
    ("test",  "pl_blac_047_00132-1000.txt", 129, "fol. 54v"),
]


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def decode_ocular_escapes(raw: str) -> str:
    text = raw.replace("\\cc", "ç")
    text = text.replace("\\`i", "ì")
    text = re.sub(r"\\~([A-Za-z])", lambda m: m.group(1) + "\u0303", text)
    if "\\" in text:
        leftover = re.findall(r"\\.{0,2}", text)
        raise ValueError(f"Undecoded backslash escape(s): {leftover}")
    lines = [ln.rstrip() for ln in text.splitlines()]
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return unicodedata.normalize("NFC", "\n".join(lines)) + "\n"


def build_stage(img_dir: pathlib.Path, repo_dir: pathlib.Path, stage_dir: pathlib.Path) -> dict:
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    source_pairs = []
    manifest_rows = []
    total_chars = 0
    total_lines = 0

    for gt_split, gt_fn, leaf, folio_label in CHOSEN_PAGES:
        txt_src = repo_dir / gt_split / gt_fn
        img_path = img_dir / f"leaf_{leaf:03d}.jpg"
        if not txt_src.exists():
            raise FileNotFoundError(txt_src)
        if not img_path.exists():
            raise FileNotFoundError(img_path)

        text = decode_ocular_escapes(txt_src.read_text(encoding="utf-8"))
        n_lines = len(text.rstrip("\n").splitlines())
        n_chars = len(text.rstrip("\n"))

        page_id = f"leaf_{leaf:03d}"
        img_rel = f"pages/{SOURCE}__{page_id}.jpg"
        txt_rel = f"pages/{SOURCE}__{page_id}.txt"
        img_out = stage_dir / img_rel
        txt_out = stage_dir / txt_rel

        im = Image.open(img_path).convert("RGB")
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
            "ia_leaf": leaf,
            "folio": folio_label,
            "gt_source_file": f"documents/bautista-advertencias/{gt_split}/{gt_fn}",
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
            "image_url": f"https://iiif.archive.org/iiif/{IA_IDENT}${leaf}/full/1600,/0/default.jpg",
            "item_url": ITEM_URL,
            "reference_url": f"{GT_REPO_URL}/blob/master/documents/bautista-advertencias/{gt_split}/{gt_fn}",
            "language": "Spanish",
            "script": "Latn",
            "document_date": "1600",
            "era": "1600 (Colonial New Spain / Mexico letterpress imprint)",
            "era_bucket": "1000_1750",
            "kind": "16c–17c Colonial New Spain letterpress manual (Spanish with occasional short Latin/Nahuatl citations)",
            "document_type": "Colonial Mexican printed confessor's manual (Juan Bautista, Advertencias, Santiago Tlatelolco, 1600)",
            "publication_city": "Mexico City (Santiago Tlatelolco)",
            "publication_country": "Mexico",
            "collection": "Newberry Library, VAULT Ayer 871 .A9545 B2 1600 (via Internet Archive ayer_871_a9545_b2_1600_vol_00001); GT via Garrette & Alpert-Abrams (NAACL 2015/2016)",
            "contamination": "Audited against CHURRO-DS cbeaba69; see N402-churro-audit.json.",
            "licence": "Public domain / Newberry Library Open Access Policy (images); academic open OCR evaluation data (GT: dhgarrette/ocr-evaluation-data)",
            "licence_permits_images": True,
            "publish_image": False,
            "convention": "Diplomatic human transcription (Garrette & Alpert-Abrams, Primeros Libros / Ocular evaluation data) with Ocular ASCII escapes deterministically decoded to Unicode NFC (\\~X -> X+U+0303, \\`i -> ì, \\cc -> ç). Preserves long-s (ſ), pilcrow (¶), ligatures (æ/œ), historical spelling, abbreviations, line breaks, and bottom catchword/signature where transcribed; running headers omitted in source GT.",
            "data_source": f"Internet Archive {IA_IDENT} leaf {leaf} ({folio_label}); GT documents/bautista-advertencias/{gt_split}/{gt_fn}.",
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
    summary = {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(source_pairs),
        "total_chars": total_chars,
        "total_lines": total_lines,
        "draw_sha256": draw_sha,
        "source_pairs_sha256": sha256_file(pairs_path),
    }
    (stage_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--img-dir", type=pathlib.Path, default=DEFAULT_IMG_DIR)
    ap.add_argument("--repo-dir", type=pathlib.Path, default=DEFAULT_REPO_DIR)
    ap.add_argument("--stage-dir", type=pathlib.Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    summary = build_stage(args.img_dir, args.repo_dir, args.stage_dir)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
