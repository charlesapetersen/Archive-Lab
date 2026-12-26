#!/usr/bin/env python3
"""Deterministic builder for N428 — The Antiphonary of Bangor (CLA III.311, 680–691 CE).

Stages 12 clean, visually verified, non-scriptural 7th-century Irish Insular
half-uncial / majuscule parchment folio sides from Milan, Biblioteca Ambrosiana,
MS C.5.inf. (CLA III.311; written at Bangor Abbey, Co. Down, 680–691 CE):

  - Facsimile collotype plates (by W. Griggs) & facing scholarly transcriptions:
    F. E. Warren (ed.), *The Antiphonary of Bangor: An Early Irish Manuscript
    in the Ambrosian Library at Milan*, Part I, Henry Bradshaw Society Vol. IV
    (London: Harrison and Sons, 1893), Public Domain.
    Internet Archive identifier: `antiphonaryofban01cath`
    (full-tone photographic page scans via `page/n<leaf>.jpg`, no MRC binarization).

Selected 12 non-scriptural folio sides (excluding all Biblical canticles):
  - ff. 14r, 14v, 15r, 15v: *Ymnum S. Patrici magister Scotorum* (end on 15v)
  - ff. 15v–17v: *Ymnum S. Comgilli abbatis nostri* (Bangor founder hymn)
  - f. 17v: *Ymnum S. Camelaci* & *Collectio ad secundam*
  - f. 18r: Collects for the canonical hours (tertia, sexta, nona, uespertina,
    initium noctis, nocturno, matutina)
  - f. 30r: *Versiculi familiae Benchuir* (poem on the Rule of Bangor Abbey)
  - f. 30v: *Versiculi* (end) & *Collectio super hominem qui habet diabulum*
  - f. 36v: *In memoriam abbatum nostrorum* (Bangor abbot list dating the MS to
    680–691 CE, written in a distinct second Insular hand)

Ground-truth convention (matching N313 Edictum Rothari):
  - Transcribed from Warren (1893) facing transcriptions, visually cross-checked
    against every W. Griggs collotype plate; stored as external per-page UTF-8
    `.txt` files under `GT_DIR` (SHA-256 pinned below) and mirrored into `kept/N428/pages/`.
  - Column 1 top-to-bottom, then column 2 top-to-bottom, preserving physical
    line breaks.
  - Keeps Warren's expanded abbreviations (italics in print, plain Unicode here)
    and exact 7th-century Hiberno-Latin orthography (u for v, ae/e, ymnum, kasta,
    karitatis, diabulum, tempra, cremina, kapud, etc.).
  - Strips editorial footnote superscripts, page headers (`[Fol. X recto.]`),
    editorial asterisks/brackets for minor edge wear, and decorative multi-dot
    medieval punctuation flourishes (:, :·, .,, ..).
  - NFC-normalized; 0 PUA glyphs asserted.
  - Tier 2 (`external-human-unreviewed`): peer-reviewed 1893 Henry Bradshaw
    Society scholarly diplomatic edition, Public Domain.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import unicodedata
from pathlib import Path

SCRATCH_SRC = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-acq2-bangor"
GT_DIR = SCRATCH_SRC / "gt"
STAGE_DIR = SCRATCH_SRC / "stage"

STRATUM = "N428"
SOURCE = "ia-antiphonaryofban01cath-warren-1893"
IA_ID = "antiphonaryofban01cath"

# (folio_slug, plate_filename, plate_leaf, trans_leaf, label, expected_gt_sha256_prefix)
PAGES: list[tuple[str, str, int, int, str, str]] = [
    ("f14r", "chk_14r_plate_n89.jpg", 89, 90, "Fol. 14r — Hymnus S. Patricii (1/4)", "f2d6f339c5b36c95"),
    ("f14v", "chk_14v_plate_n91.jpg", 91, 92, "Fol. 14v — Hymnus S. Patricii (2/4)", "ed136b5eb8c8b11a"),
    ("f15r", "chk_15r_plate_n93.jpg", 93, 94, "Fol. 15r — Hymnus S. Patricii (3/4)", "3fe55b2aa7637544"),
    ("f15v", "chk_15v_plate_n95.jpg", 95, 96, "Fol. 15v — Hymnus S. Patricii (end) & Hymnus S. Comgilli (1/5)", "f21233a85d7874ed"),
    ("f16r", "chk_16r_plate_n97.jpg", 97, 98, "Fol. 16r — Hymnus S. Comgilli (2/5)", "45dcd44d14185bbe"),
    ("f16v", "chk_16v_plate_n99.jpg", 99, 100, "Fol. 16v — Hymnus S. Comgilli (3/5)", "20668c9376d08135"),
    ("f17r", "chk_17r_plate_n101.jpg", 101, 102, "Fol. 17r — Hymnus S. Comgilli (4/5)", "7bc419a4291dfa21"),
    ("f17v", "chk_17v_plate_n103.jpg", 103, 104, "Fol. 17v — Hymnus S. Comgilli (end), Hymnus S. Camelaci & Collectio", "91a589de48078ddf"),
    ("f18r", "chk_18r_plate_n105.jpg", 105, 106, "Fol. 18r — Collects for the Canonical Hours", "8da3237a240daeef"),
    ("f30r", "chk_extra_n151.jpg", 151, 152, "Fol. 30r — Versiculi familiae Benchuir", "4624e676b19dcc50"),
    ("f30v", "chk_30r_plate_n153.jpg", 153, 154, "Fol. 30v — Versiculi (end) & Collectio super hominem qui habet diabulum", "87e31457d8cc620b"),
    ("f36v", "chk_extra_n177.jpg", 177, 178, "Fol. 36v — In memoriam abbatum nostrorum (680–691 CE, 2nd hand)", "f0dedd5ef0f910e3"),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def image_dims(path: Path) -> tuple[int, int]:
    out = subprocess.check_output(
        ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)], text=True
    )
    w = h = 0
    for line in out.splitlines():
        if "pixelWidth:" in line:
            w = int(line.split(":")[1].strip())
        elif "pixelHeight:" in line:
            h = int(line.split(":")[1].strip())
    return w, h


def main() -> None:
    pages_dir = STAGE_DIR / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pairs_path = STAGE_DIR / "source-pairs.jsonl"

    rows = []
    total_chars = 0
    total_lines = 0

    for slug, src_name, plate_leaf, trans_leaf, label, sha_prefix in PAGES:
        src_img = SCRATCH_SRC / src_name
        src_txt = GT_DIR / f"{slug}.txt"
        if not src_img.exists():
            raise FileNotFoundError(src_img)
        if not src_txt.exists():
            raise FileNotFoundError(src_txt)

        text = unicodedata.normalize("NFC", src_txt.read_text(encoding="utf-8").strip())
        pua = [ch for ch in text if 0xE000 <= ord(ch) <= 0xF8FF or ord(ch) >= 0xF0000]
        if pua:
            raise RuntimeError(f"PUA chars in {slug}: {pua}")

        page_id = f"bangor-c5inf-{slug}"
        dst_img = pages_dir / f"{SOURCE}__{page_id}.jpg"
        dst_txt = pages_dir / f"{SOURCE}__{page_id}.txt"
        shutil.copy2(src_img, dst_img)
        dst_txt.write_text(text, encoding="utf-8")

        txt_sha = sha256_file(dst_txt)
        if not txt_sha.startswith(sha_prefix):
            raise RuntimeError(f"GT sha mismatch for {slug}: got {txt_sha}, expected prefix {sha_prefix}")

        w, h = image_dims(dst_img)
        img_sha = sha256_file(dst_img)
        n_lines = len(text.splitlines())
        total_chars += len(text)
        total_lines += n_lines

        row = {
            "stratum": STRATUM,
            "page_id": page_id,
            "source": SOURCE,
            "cluster_id": f"{STRATUM}:bangor-c5inf",
            "collection": "Milan, Biblioteca Ambrosiana, MS C.5.inf. (CLA III.311); F. E. Warren (ed.), Henry Bradshaw Society Vol. IV (1893); Internet Archive antiphonaryofban01cath",
            "language": "Latin",
            "script": "Latn",
            "modality": "handwriting",
            "acquisition_medium": "direct_scan",
            "era": "680-691 CE",
            "kind": "7th-century Irish Insular half-uncial & majuscule Latin manuscript (non-scriptural monastic hymns, collects & historical abbot list; CLA III.311)",
            "label": label,
            "work": "The Antiphonary of Bangor (Milan, Biblioteca Ambrosiana, MS C.5.inf., 680–691 CE)",
            "work_id": "antiphonary-of-bangor-ambrosiana-c5inf",
            "edition_id": "warren-hbs-vol4-1893",
            "image": f"pages/{dst_img.name}",
            "image_sha256": img_sha,
            "image_url": f"https://archive.org/download/{IA_ID}/page/n{plate_leaf}.jpg",
            "item_url": f"https://archive.org/details/{IA_ID}",
            "reference_url": f"https://archive.org/download/{IA_ID}/page/n{trans_leaf}.jpg",
            "reference_title": f"Warren (1893), Antiphonary of Bangor Vol. I, {label}",
            "width": w,
            "height": h,
            "ground_truth": text,
            "truth_chars": len(text),
            "truth_lines": n_lines,
            "truth_sha256": txt_sha,
            "gt_origin": "external-human-unreviewed",
            "licence": "Public domain (c. 680–691 CE manuscript; F. E. Warren 1893 HBS Vol. IV collotype facsimile and transcription, Princeton Theological Seminary Library scan via Internet Archive).",
            "licence_permits_images": True,
            "publish_image": False,
            "convention": "Witness-faithful single-page diplomatic-interpretative transcription from F. E. Warren (1893) facing transcriptions, visually cross-checked against W. Griggs collotype plates. Column 1 top-to-bottom then column 2 top-to-bottom; physical line breaks preserved; expanded abbreviations (italics in print) rendered in plain Latin Unicode (matching N313 Edictum Rothari); original 7th-c. Hiberno-Latin orthography preserved; editorial footnote markers, folio headers, decorative multi-dot flourishes, and bracketed edge-wear markers omitted; NFC normalized; 0 PUA.",
            "contamination": "Public 1893 facsimile edition on Internet Archive. Opaque LLM pretraining exposure for famous Bangor hymns is unknown; verified clean against CHURRO-DS via pinned streaming audit.",
        }
        rows.append(row)
        print(f"{STRATUM} {page_id}: {w}x{h}, {len(text):4d} chars, {n_lines:2d} lines")

    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"STAGED: {len(rows)} pages, {total_chars:,} chars, {total_lines} lines -> {STAGE_DIR}")


if __name__ == "__main__":
    main()
