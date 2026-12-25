#!/usr/bin/env python3
"""Stage N309: Balochi Nastaliq printed book pages (Balochi Academy / BalOCR v2).

Source:
  Balochi OCR Ground Truth Dataset v1.0 (Balochi Academy NLP Ecosystem / Thaheer Production,
  https://balochiacademy.com, created 2026-05-01), redistributed in the curated CC BY 4.0 release
  shah-bakhsh/BalDataset (ocr/canonical/parts/BalOCR-Dataset-v2.zip, archive SHA-256
  c1ecdbfb0e1f09c7058d7d4c25a43d1e5cbc311107cbbc6e81a0d9286717c26a).
  License: CC BY 4.0 (publish_image=true, licence_permits_images=true).

12 spotless, multi-paragraph Balochi Nastaliq pages (b1, b68, b75, b77, b82, b90, b101, b103,
b107, b109, b121, b123) from a Balochi translation of African folktales (~24.5k chars, 156 paras,
zero digital spellcheck squiggles, exact original_path_and_dimension_check mapping). First Balochi
(bal) stratum in ArchiveOCRBench.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import unicodedata
import zipfile

from PIL import Image

STRATUM = "N309"
SOURCE = "balochi-academy-nastaliq"
SELECTED_FILES = [
    "b1", "b68", "b75", "b77", "b82", "b90",
    "b101", "b103", "b107", "b109", "b121", "b123",
]
ARCHIVE_SHA256 = "c1ecdbfb0e1f09c7058d7d4c25a43d1e5cbc311107cbbc6e81a0d9286717c26a"
DATASET_URL = "https://huggingface.co/datasets/shah-bakhsh/BalDataset/tree/main/ocr"
WORK_URL = "https://huggingface.co/datasets/shah-bakhsh/BalDataset/resolve/main/ocr/canonical/release.json"
DEFAULT_ZIP = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/balochi-balocr-v2/BalOCR-Dataset-v2.zip"
DEFAULT_STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/balochi-balocr-v2/stage"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_truth(text: str) -> tuple[str, int]:
    """Strip leading paragraph tabs / trailing spaces, preserve lines, NFC-normalize."""
    lines = [unicodedata.normalize("NFC", ln.strip()) for ln in text.splitlines() if ln.strip()]
    return "\n".join(lines) + "\n", len(lines)


def build_stage(zip_path: Path, stage_dir: Path) -> None:
    if not zip_path.is_file():
        raise FileNotFoundError(f"missing archive: {zip_path}")
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
        tr_name = next(n for n in names if n.endswith("train.jsonl"))
        by_fn: dict[str, dict] = {}
        for line in zf.read(tr_name).decode("utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            if r.get("script") != "arabic":
                continue
            if r.get("mapping_method") != "original_path_and_dimension_check":
                continue
            orig = r.get("original_file_name") or ""
            stem = Path(orig).stem
            if stem in SELECTED_FILES:
                by_fn[stem] = r

        for stem in SELECTED_FILES:
            if stem not in by_fn:
                raise KeyError(f"missing selected record {stem} in {tr_name}")
            r = by_fn[stem]
            img_rel = r["image"]
            match = next((n for n in names if n.endswith(img_rel)), None)
            if not match:
                raise FileNotFoundError(f"missing image member {img_rel} in zip")

            img_bytes = zf.read(match)
            truth_text, n_lines = normalize_truth(r["text"])
            truth_bytes = truth_text.encode("utf-8")

            page_id = stem
            out_stem = f"{SOURCE}__{page_id}"
            out_img = pages_dir / f"{out_stem}.png"
            out_txt = pages_dir / f"{out_stem}.txt"
            out_img.write_bytes(img_bytes)
            out_txt.write_bytes(truth_bytes)

            with Image.open(out_img) as im:
                width, height = im.size

            img_sha = sha256_bytes(img_bytes)
            txt_sha = sha256_bytes(truth_bytes)

            rows.append({
                "collection": (
                    "Balochi Academy NLP Ecosystem / Thaheer Production — Balochi OCR Ground Truth "
                    "Dataset v1.0 (2026-05-01), redistributed in shah-bakhsh/BalDataset "
                    "BalOCR-Dataset-v2.zip (CC BY 4.0)"
                ),
                "contamination": (
                    "Clean of CHURRO-DS cbeaba69 (107 shards / 99,491 rows; 0 Balochi records, "
                    "0 metadata hits, 0 text identifier hits, 0 passage hits across 821 anchors, "
                    "0 image SHA-256 hits, 0 intradraw matches across 66 pairs, 0 held-out "
                    "perceptual matches across 28,080 pairs [0 borderline], 0 manifest duplicates; "
                    "53.5 MB peak RSS). Audit: "
                    "execution-plans/items/W52.bench-expand-slices/n309-balochi-academy-nastaliq-churro-audit.json. "
                    "NOTE: shah-bakhsh/BalOCR LoRA adapter was trained on academy_ocr_v1 train split, "
                    "so BalOCR must NOT be evaluated as an unseen model on N309; only untrained "
                    "generalists/VLMs are clean comparators."
                ),
                "convention": (
                    "12 spotless, multi-paragraph Balochi Nastaliq printed book pages (b1, b68, b75, "
                    "b77, b82, b90, b101, b103, b107, b109, b121, b123) from an undated modern "
                    "Balochi translation of African folktales with occasional English story titles "
                    "and parenthetical teller names. Selected from BalOCR-Dataset-v2.zip strictly "
                    "from exact original_path_and_dimension_check records with zero red/blue digital "
                    "spellcheck squiggles (excluding garbled 1000412*.png PDF extractions and "
                    "English-only 1000414477.png). Leading paragraph tabs stripped and NFC-normalized. "
                    "Provider human-verified claim by Balochi Academy; project_native_reviewed=false. "
                    "First Balochi (bal) stratum in ArchiveOCRBench. Non-scriptural (Check 1 pass)."
                ),
                "dataset_record_id": r["id"],
                "document_date": "undated (modern Balochi Nastaliq book; dataset released 2026-05-01)",
                "document_type": "Printed Balochi Nastaliq literary prose (folktale anthology)",
                "era": "Modern Balochi Nastaliq print (book undated; dataset 2026-05-01)",
                "era_bucket": "1950_present",
                "height": height,
                "image_sha256": img_sha,
                "image_url": DATASET_URL,
                "item_url": DATASET_URL,
                "kind": "Modern printed book page (Balochi Nastaliq Arabic-script literary prose)",
                "language": "Balochi",
                "licence": "CC BY 4.0 (Balochi Academy NLP Ecosystem / Thaheer Production via shah-bakhsh/BalDataset)",
                "licence_permits_images": True,
                "page_id": page_id,
                "publication_country": "Pakistan",
                "publish_image": False,
                "reference_url": WORK_URL,
                "script": "Arab",
                "source": SOURCE,
                "source_archive_sha256": ARCHIVE_SHA256,
                "source_filename": r["original_file_name"],
                "stratum": STRATUM,
                "track": "breadth",
                "truth_chars": len(truth_text),
                "truth_lines": n_lines,
                "truth_sha256": txt_sha,
                "width": width,
                "work_url": DATASET_URL,
            })

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")

    print(f"Staged {len(rows)} pages for {STRATUM} at {stage_dir}")
    print(f"Total chars: {sum(r['truth_chars'] for r in rows)}, total paras: {sum(r['truth_lines'] for r in rows)}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--zip", type=Path, default=DEFAULT_ZIP)
    parser.add_argument("--stage", type=Path, default=DEFAULT_STAGE)
    args = parser.parse_args()
    build_stage(args.zip, args.stage)


if __name__ == "__main__":
    main()
