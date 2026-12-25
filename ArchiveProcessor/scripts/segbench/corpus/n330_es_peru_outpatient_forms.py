#!/usr/bin/env python3
"""Stage 12 Spanish outpatient care form pages from Zenodo 24510659.

Source:
  - Zenodo DOI: `10.5281/zenodo.24510659` (published 2026-11-24, CC BY 4.0)
  - Title: *Synthetic corpus of paper-based outpatient care forms from Peruvian primary care* (v1.0)
  - Authors: J. A. Vega Montes, A. J. Yauri Alcahuaman, P. Castañeda
  - File: `synthetic_outpatient_forms_peru_v1.0.zip`
  - Pinned SHA-256: `b2ae124bc55dd082e85d487a54efc8a2fdcb2076c1c4bb343af2286158e69ab6`
  - Note: Forms are synthetic (machine-filled, single layout, no handwriting/stamps),
    printed on real A4 paper and captured as 300 dpi flatbed scans (`escaneados/`)
    and handheld Samsung Galaxy A35 5G photographs (`fotografiados/`). All persons
    and identifiers are fictitious.

Fixed non-text selection rule:
  - Draw from the 20 base stems present in both `fotografiados/` and `escaneados/`
    (one document per distinct synthetic patient `C01..C20`).
  - Group by facility (`cschavín`, `csrahuapampa`, `cssanmarcos`, `psmasín`),
    sort alphabetically within each facility, and take the first 3 distinct patients
    per facility (12 pages total).
  - Assign capture mode by global index `i`: even `i` -> handheld phone photo
    (`fotografiados/`, EXIF-transposed upright), odd `i` -> 300 dpi flatbed scan
    (`escaneados/`). Yields 6 flatbed scans + 6 handheld phone photographs.
  - Resize images to max long edge 2048 px (JPEG q88, RGB).
  - Preserve exact UTF-8 NFC reference text from `referencia_texto/`.

Requires `Pillow` (e.g. `segbench/torch-env.sh`).
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import hashlib
import io
import json
from pathlib import Path
import re
import unicodedata

from PIL import Image, ImageOps

ZENODO_ID = "24510659"
DOI_URL = f"https://doi.org/10.5281/zenodo.{ZENODO_ID}"
ZIP_URL = f"https://zenodo.org/api/records/{ZENODO_ID}/files/synthetic_outpatient_forms_peru_v1.0.zip/content"
EXPECTED_ZIP_SHA256 = "b2ae124bc55dd082e85d487a54efc8a2fdcb2076c1c4bb343af2286158e69ab6"

STRATUM = "N330"
SOURCE = "zenodo-24510659-es-peru-outpatient-forms"
MAX_LONG_EDGE = 2048
JPEG_QUALITY = 88
PER_FACILITY = 3

LICENCE = (
    "CC BY 4.0 — J. A. Vega Montes, A. J. Yauri Alcahuaman, and P. Castañeda (2026), "
    "Synthetic corpus of paper-based outpatient care forms from Peruvian primary care (v1.0), "
    "Zenodo DOI 10.5281/zenodo.24510659. All patients and personal identifiers are fictitious."
)

CONVENTION = (
    "Full single-page capture (300 dpi flatbed scan or handheld phone photograph) of a printed "
    "Peruvian primary care outpatient form (NTS N.° 139-MINSA/2018/DGAIN, Annex 5; synthetic "
    "machine-filled patient records). Transcribe all text in reading order matching the exact "
    "published UTF-8 NFC reference text (`referencia_texto/`), preserving Spanish diacritics, "
    "degree/em-dash punctuation, units, and codes."
)

CONTAMINATION = (
    "Published 2026-11-24 (post-CHURRO-DS; audited via freeze_stratum.py). "
    "Note: synthetic single-layout machine-filled forms (no handwriting or stamps)."
)

FACILITY_LABELS = {
    "cschavín": "C.S. Chavín (I-3, RENIPRESS 00001824)",
    "csrahuapampa": "C.S. Rahuapampa (I-2, RENIPRESS 00001836)",
    "cssanmarcos": "C.S. San Marcos (I-3, RENIPRESS 00001819)",
    "psmasín": "P.S. Masín (I-2, RENIPRESS 00001840)",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ascii_slug(text: str) -> str:
    norm = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9._-]+", "_", norm).strip("_").lower()


def encode_resized_jpeg(path: Path, max_long_edge: int = MAX_LONG_EDGE) -> tuple[bytes, int, int]:
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        w, h = im.size
        long_edge = max(w, h)
        if long_edge > max_long_edge:
            scale = max_long_edge / float(long_edge)
            w = max(1, int(round(w * scale)))
            h = max(1, int(round(h * scale)))
            im = im.resize((w, h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        return buf.getvalue(), w, h


def stage(zip_path: Path, extracted_root: Path, out_dir: Path, stratum: str = STRATUM) -> list[dict]:
    actual_sha = sha256_file(zip_path)
    if actual_sha != EXPECTED_ZIP_SHA256:
        raise SystemExit(
            f"SHA-256 mismatch for {zip_path}: got {actual_sha}, expected {EXPECTED_ZIP_SHA256}"
        )

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    fotos_dir = extracted_root / "fotografiados"
    scans_dir = extracted_root / "escaneados"
    truth_dir = extracted_root / "referencia_texto"

    by_fac: dict[str, list[tuple[str, str, str, Path]]] = defaultdict(list)
    for fp in sorted(fotos_dir.glob("*.jpg")):
        stem = unicodedata.normalize("NFC", fp.stem)
        m = re.match(r"^(C\d+)_(doc\d+)_(.+)$", stem)
        if not m:
            continue
        cid, doc, fac = m.groups()
        by_fac[fac].append((stem, cid, doc, fp))

    selected: list[tuple[str, str, str, str]] = []
    for fac in sorted(by_fac.keys()):
        for stem, cid, doc, _fp in sorted(by_fac[fac], key=lambda t: t[0])[:PER_FACILITY]:
            selected.append((stem, cid, doc, fac))

    rows: list[dict] = []
    mode_counts = defaultdict(int)
    for idx, (stem, cid, doc, fac) in enumerate(selected):
        capture_mode = "photo" if (idx % 2 == 0) else "scan"
        mode_counts[capture_mode] += 1

        if capture_mode == "photo":
            src_img = next(p for p in fotos_dir.glob("*.jpg") if unicodedata.normalize("NFC", p.stem) == stem)
        else:
            src_img = next(p for p in scans_dir.glob("*.jpeg") if unicodedata.normalize("NFC", p.stem) == stem)
        src_txt = next(p for p in truth_dir.glob("*.txt") if unicodedata.normalize("NFC", p.stem) == stem)

        raw_txt = src_txt.read_text(encoding="utf-8")
        truth = unicodedata.normalize("NFC", raw_txt).strip("\r\n")
        # Normalize line endings to \n and strip trailing spaces per line
        truth = "\n".join(line.rstrip() for line in truth.replace("\r\n", "\n").split("\n"))
        txt_bytes = (truth + "\n").encode("utf-8")

        img_bytes, width, height = encode_resized_jpeg(src_img)
        page_id = f"peru-form-{ascii_slug(cid)}-{doc}-{ascii_slug(fac)}-{capture_mode}"

        (pages_dir / f"{SOURCE}__{page_id}.jpg").write_bytes(img_bytes)
        (pages_dir / f"{SOURCE}__{page_id}.txt").write_bytes(txt_bytes)

        rows.append(
            {
                "stratum": stratum,
                "source": SOURCE,
                "track": "breadth",
                "page_id": page_id,
                "source_page_id": f"{'fotografiados' if capture_mode == 'photo' else 'escaneados'}/{src_img.name}",
                "source_page": idx + 1,
                "source_zip_sha256": EXPECTED_ZIP_SHA256,
                "capture_mode": capture_mode,
                "facility": FACILITY_LABELS.get(fac, fac),
                "language": "Spanish",
                "iso_639_3": "spa",
                "script": "Latn",
                "kind": (
                    f"Printed Peruvian outpatient care form ({capture_mode}, synthetic machine-filled; "
                    f"NTS 139-MINSA/2018/DGAIN)"
                ),
                "collection": "Synthetic corpus of paper-based outpatient care forms from Peruvian primary care (v1.0)",
                "document_date": "2026",
                "era": "2026 (synthetic printed medical outpatient forms, scanned & photographed)",
                "publication_city": "Huari, Áncash",
                "publication_country": "Peru",
                "image_url": ZIP_URL,
                "item_url": DOI_URL,
                "reference_url": DOI_URL,
                "licence": LICENCE,
                "licence_permits_images": True,
                "publish_image": False,
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": width,
                "height": height,
                "image_sha256": sha256_bytes(img_bytes),
                "truth_sha256": sha256_bytes(txt_bytes),
                "truth_chars": len(truth),
                "truth_lines": len(truth.splitlines()),
            }
        )

    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
    )
    print(
        f"Staged {stratum} ({SOURCE}): {len(rows)} pages "
        f"(photo={mode_counts['photo']}, scan={mode_counts['scan']}), "
        f"{sum(r['truth_lines'] for r in rows)} lines, "
        f"{sum(r['truth_chars'] for r in rows)} chars -> {out_dir}"
    )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zip", type=Path, required=True)
    ap.add_argument("--extracted", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stratum", default=STRATUM)
    args = ap.parse_args()
    stage(args.zip, args.extracted, args.out, stratum=args.stratum)


if __name__ == "__main__":
    main()
