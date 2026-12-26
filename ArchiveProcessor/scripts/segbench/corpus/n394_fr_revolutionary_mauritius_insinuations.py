#!/usr/bin/env python3
"""Deterministic builder for N394: French Revolutionary-era administrative
registres d'insinuations (National Archives of Mauritius, Île de France, 1792–1794).

Source (pinned to exact GitHub commit, original untouched archival images):
- FoNDUE-HTR/FONDUE-FR-MSS-18 @ e07c45a6ca0a5ba6a479d216f6d3eaf17a458d76
  (annotations CC BY 4.0, transcribed by L. Chappuis; images belong to the
  National Archives of Mauritius -> publish_image=false).

Fills Tier 1.a slot `fr-hw-revolutionary-napoleonic`.

CHURRO-DS cbeaba69 overlap:
- All 12 selected pages occur ONLY in `train-00055-of-00101` (0 dev, 0 test).
  Exclude CHURRO-3B and any CHURRO-DS / FONDUE-FR-MSS-18-trained model from
  scoring on N394.

Stages pages/ and source-pairs.jsonl under:
  ~/Library/Caches/ArchiveSuiteRehearsal/staging/fr-revolutionary-mauritius-insinuations/
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

STRATUM = "N394"
SOURCE = "fr-revolutionary-mauritius-insinuations"
PRIMARY_SLOT = "fr-hw-revolutionary-napoleonic"
FONDUE_COMMIT = "e07c45a6ca0a5ba6a479d216f6d3eaf17a458d76"
REPO_URL = "https://github.com/FoNDUE-HTR/FONDUE-FR-MSS-18"

# 12 cleanest full-page administrative records (zero [[...]] editorial brackets):
# 1 page from JK10_4 (1792) + 11 pages from JK11_1 (1793–1794 / an II).
SELECTED_PAGES: list[tuple[str, str, str, str]] = [
    ("JK10_4_p01", "mauritius_JK10_4", "JK10_4.pdf_page_1", "1792"),
    ("JK11_1_p02", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_2", "1794"),
    ("JK11_1_p03", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_3", "1794"),
    ("JK11_1_p04", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_4", "1794"),
    ("JK11_1_p05", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_5", "1794"),
    ("JK11_1_p06", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_6", "1793"),
    ("JK11_1_p07", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_7", "1794"),
    ("JK11_1_p09", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_9", "1794"),
    ("JK11_1_p10", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_10", "1794"),
    ("JK11_1_p12", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_12", "1794"),
    ("JK11_1_p13", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_13", "1794"),
    ("JK11_1_p14", "mauritius_JK11_1", "JK11_1__recadre1.pdf_page_14", "1794"),
]

DEFAULT_RAW_ROOT = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-2-cremma18/FONDUE-FR-MSS-18"
)
DEFAULT_STAGE_DIR = (
    Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/staging/fr-revolutionary-mauritius-insinuations"
)


def extract_alto_lines(xml_path: Path) -> tuple[str, int]:
    """Extract ALTO XML TextLine/String CONTENT in document order, NFC-normalized."""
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

    for out_pid, folder, stem, doc_date in SELECTED_PAGES:
        src_png = raw_root / "data" / folder / f"{stem}.png"
        src_xml = raw_root / "data" / folder / f"{stem}.xml"
        if not src_png.is_file() or not src_xml.is_file():
            raise FileNotFoundError(f"Missing source pair: {src_png} / {src_xml}")

        truth, n_lines = extract_alto_lines(src_xml)
        if "\ufffd" in truth:
            raise ValueError(f"Replacement char found in {out_pid}")
        if "[[" in truth or "]]" in truth:
            raise ValueError(f"Unexpected editorial bracket in {out_pid}")

        img_name = f"{SOURCE}__{out_pid}.png"
        txt_name = f"{SOURCE}__{out_pid}.txt"
        dst_png = pages_dir / img_name
        dst_txt = pages_dir / txt_name
        shutil.copy2(src_png, dst_png)
        dst_txt.write_text(truth, encoding="utf-8")

        with Image.open(dst_png) as im:
            w, h = im.size

        img_sha = _sha256_file(dst_png)
        txt_sha = _sha256_file(dst_txt)
        blob_url = (
            f"{REPO_URL}/blob/{FONDUE_COMMIT}/data/{folder}/{stem}.xml"
        )
        img_url = (
            f"{REPO_URL}/blob/{FONDUE_COMMIT}/data/{folder}/{stem}.png"
        )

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
                "item_url": f"{REPO_URL}/tree/{FONDUE_COMMIT}/data/{folder}",
                "reference_url": blob_url,
                "language": "French",
                "script": "Latn",
                "document_date": doc_date,
                "era": "1792–1794 French Revolutionary administrative registers (an II)",
                "era_bucket": "1750_1900",
                "kind": "French Revolutionary-era administrative registres d'insinuations (civil/notarial acts, manumissions, donations)",
                "document_type": "Official handwritten administrative register (Île de France / Mauritius)",
                "publication_city": "Port-Louis",
                "publication_country": "Mauritius",
                "collection": f"National Archives of Mauritius ({folder}, via FoNDUE-HTR/FONDUE-FR-MSS-18 @ {FONDUE_COMMIT[:8]})",
                "contamination": (
                    "CHURRO-DS cbeaba69 train-only overlap (`fondue-fr-mss-18`, `train-00055-of-00101`; "
                    "0 dev, 0 test). Exclude CHURRO-3B and any CHURRO-DS / FONDUE-FR-MSS-18-trained "
                    "model from scoring on N394. See N394-churro-audit.json."
                ),
                "licence": "CC-BY 4.0 (transcriptions by L. Chappuis / FoNDUE-HTR); images belong to National Archives of Mauritius",
                "licence_permits_images": False,
                "publish_image": False,
                "convention": (
                    "Published FoNDUE SegmOnto ALTO-XML human transcriptions by L. Chappuis extracted "
                    "in document order (TextLine/String CONTENT), NFC-normalized; diplomatic 18c French "
                    "spelling, capitalization, and '^' superscript abbreviation markers preserved untouched."
                ),
                "data_source": (
                    f"National Archives of Mauritius ({folder}: {stem}), via FoNDUE-HTR/FONDUE-FR-MSS-18 "
                    f"@ {FONDUE_COMMIT[:8]} (DOI 10.5281/zenodo.10668574)."
                ),
            }
        )

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"Staged {len(rows)} pages under {stage_dir}")
    print(f"Total chars: {sum(r['truth_chars'] for r in rows)}")
    print(f"source-pairs.jsonl sha256: {_sha256_file(pairs_path)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-root", type=Path, default=DEFAULT_RAW_ROOT)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    build_stage(args.raw_root, args.stage_dir)


if __name__ == "__main__":
    main()
