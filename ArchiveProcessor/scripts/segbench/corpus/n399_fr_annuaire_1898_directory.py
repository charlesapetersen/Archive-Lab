#!/usr/bin/env python3
"""Deterministic builder for N399: Annuaire des propriétaires et des propriétés de
Paris et du département de la Seine (1898, BnF Gallica scans; Paris Time Machine /
EHESS HTRCatalogs v4.1).

Source (pinned to exact GitHub commit, original untouched BnF Gallica scans):
- Juliettejns/cataloguesSegmentationOCR @ e08074c7e44ed5cac69ea599b636a637e4e2ab92
  (Zenodo DOI 10.5281/zenodo.5458350, CC-BY 4.0 annotations; Gallica PD-1898 scans).
  Manual Transkribus diplomatic transcription by Gabriela Elgarrista (Paris Time
  Machine / Adresses et Annuaires group, EHESS) — excludes Transkribus HTR+ model
  trained on the full 169-page Nakala deposit (F-bf4fc050).

Fills Tier 4 track `tier4:complex-layout-marginalia` (dense two-column structured
urban real-estate directory layout, distinct from prose book print E4/E24 and
newspaper prose E28).

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/fr-annuaire-1898-directory/
"""
from __future__ import annotations

import argparse
import hashlib
import json
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

Image.MAX_IMAGE_PIXELS = 200_000_000

STRATUM = "N399"
SOURCE = "fr-annuaire-1898-directory"
REPO_COMMIT = "e08074c7e44ed5cac69ea599b636a637e4e2ab92"
REPO_URL = "https://github.com/Juliettejns/cataloguesSegmentationOCR"
ZENODO_DOI = "10.5281/zenodo.5458350"
NAKALA_DOI = "10.34847/nkl.acb724xs"

# 12 clean, brace-mark-free pages evenly distributed across the 1898 directory
# (avoiding 1043, 778, and 1123 which contain brace-grouped multi-address entries).
SELECTED_PAGES: list[str] = [
    "674",
    "825",
    "846",
    "889",
    "933",
    "955",
    "975",
    "1138",
    "1159",
    "1236",
    "1283",
    "1400",
]

DEFAULT_RAW_ROOT = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-annuaire1898/raw"
)
DEFAULT_STAGE_DIR = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/staging/fr-annuaire-1898-directory"
)


def extract_alto_lines(xml_path: Path) -> tuple[str, int]:
    """Extract ALTO v4 TextLine/String CONTENT in document order, NFC-normalized."""
    root = ET.parse(xml_path).getroot()
    lines: list[str] = []
    for tl in root.iter():
        if tl.tag.endswith("TextLine"):
            parts: list[str] = []
            for s in tl.iter():
                if s.tag.endswith("String"):
                    content = s.attrib.get("CONTENT", "")
                    if content:
                        parts.append(content)
            if parts:
                line = " ".join(parts).strip()
                if line:
                    lines.append(line)
    text = unicodedata.normalize("NFC", "\n".join(lines) + ("\n" if lines else ""))
    return text, len(lines)


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_stage(raw_root: Path, stage_dir: Path) -> None:
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    for pnum in SELECTED_PAGES:
        stem = f"Annuaire_1898_{pnum}"
        src_tif = raw_root / f"{stem}.tif"
        src_xml = raw_root / f"{stem}.xml"
        if not src_tif.is_file() or not src_xml.is_file():
            raise FileNotFoundError(f"Missing source pair: {src_tif} / {src_xml}")

        truth, n_lines = extract_alto_lines(src_xml)
        if "\ufffd" in truth:
            raise ValueError(f"Replacement char found in {stem}")
        if "{" in truth or "}" in truth:
            raise ValueError(f"Unexpected brace mark in {stem}")

        out_pid = f"p{pnum}"
        img_name = f"{SOURCE}__{out_pid}.png"
        txt_name = f"{SOURCE}__{out_pid}.txt"
        dst_png = pages_dir / img_name
        dst_txt = pages_dir / txt_name

        with Image.open(src_tif) as im:
            w, h = im.size
            if not dst_png.is_file():
                im.save(dst_png, format="PNG", optimize=True)
        dst_txt.write_text(truth, encoding="utf-8")

        img_sha = _sha256_file(dst_png)
        txt_sha = _sha256_file(dst_txt)
        xml_url = (
            f"{REPO_URL}/blob/{REPO_COMMIT}/1_Data/Annuaires/alto_eScriptorium/"
            f"Annuaire_1898%20{pnum}.xml"
        )
        img_url = (
            f"{REPO_URL}/blob/{REPO_COMMIT}/1_Data/Annuaires/images/"
            f"Annuaire_1898%20{pnum}.tif"
        )
        item_url = f"{REPO_URL}/tree/{REPO_COMMIT}/1_Data/Annuaires"

        rows.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": out_pid,
                "image_file": f"pages/{img_name}",
                "truth_file": f"pages/{txt_name}",
                "image_sha256": img_sha,
                "truth_sha256": txt_sha,
                "width": w,
                "height": h,
                "truth_chars": len(truth),
                "truth_lines": n_lines,
                "image_url": img_url,
                "item_url": item_url,
                "reference_url": xml_url,
                "language": "French",
                "script": "Latn",
                "document_date": "1898",
                "era": "1898 Belle Époque urban property directory",
                "era_bucket": "1750_1900",
                "kind": "Dense two-column printed Paris property & address directory (Annuaire des propriétaires, 1898)",
                "document_type": "Printed two-column urban real-estate directory",
                "publication_city": "Paris",
                "publication_country": "France",
                "collection": "Paris Time Machine / Adresses et Annuaires (EHESS), HTRCatalogs v4.1 (BnF Gallica scans)",
                "contamination": (
                    "CHURRO-DS cbeaba69 train-only overlap (`fondue-cat`, `train-00036-of-00101`; "
                    "0 dev, 0 test). Exclude CHURRO-3B and the Transkribus HTR+ model trained on the "
                    "169-page Nakala deposit (10.34847/nkl.acb724xs). See N399-churro-audit.json."
                ),
                "licence": "CC-BY-4.0 (annotations); BnF Gallica 1898 public domain scan",
                "licence_permits_images": False,
                "publish_image": False,
                "convention": (
                    "Manual Transkribus diplomatic ALTO v4 transcription by Gabriela Elgarrista extracted "
                    "in document order (TextLine/String CONTENT), NFC-normalized; plain normalization of "
                    "superscripts (Mme/Vve/Cie/Hers) and soft line-break mark ¬ preserved where present."
                ),
                "data_source": (
                    f"Annuaire des propriétaires et des propriétés de Paris (1898, p. {pnum}), "
                    f"via Juliettejns/cataloguesSegmentationOCR @ {REPO_COMMIT[:8]} "
                    f"(DOI {ZENODO_DOI} / Nakala {NAKALA_DOI})."
                ),
            }
        )

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(f"Staged {len(rows)} pages for {STRATUM} ({SOURCE}) at {stage_dir}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw-root", type=Path, default=DEFAULT_RAW_ROOT)
    parser.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    args = parser.parse_args()
    build_stage(args.raw_root, args.stage_dir)


if __name__ == "__main__":
    main()
