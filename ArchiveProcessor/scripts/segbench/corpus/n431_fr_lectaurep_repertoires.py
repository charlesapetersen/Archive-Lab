#!/usr/bin/env python3
"""Deterministic extractor & stager for N431: LECTAUREP Parisian notary tabular repertoires.

Source:
  Archives nationales de France (Minutier central des notaires de Paris) & Inria ALMAnaCH,
  *Notaires de Paris - Répertoires* (`HTR-United/lectaurep-repertoires`, CC BY 4.0).
  https://github.com/HTR-United/lectaurep-repertoires
  Pre-printed French tabular notarial registry sheets filled in by hand (1830–1930),
  spanning 4 sub-corpora (riant-4, rigault-6, random-set-1, random-set-2) and ~12 distinct
  openings / multiple notarial hands.

Ground truth:
  Human-transcribed eScriptorium PAGE-XML (`2019-07-15` schema) by Marc Durand,
  Aurélia Rostaing, and Alix Chagué (CC BY 4.0).
  Selected pages have:
    - explicit column regions (`regions >= 8`: header, Col_1..Col_7/8, optional marginal)
    - zero `XXX` unreadable markers
    - zero `^` superscript encoding markers
    - NFC-normalized Unicode preserving original French orthography, numbers, and symbols.

Tier / category:
  `tier4:tables-ledgers` (ArchiveOCR-Index Cat 3: Tables & Ledgers + Cat 7: mixed
  pre-printed form & handwriting).
  Licence permits images (CC BY 4.0), kept `publish_image=false` per bench policy until
  explicit release review.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

from PIL import Image

DEFAULT_CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/cat3-htr-united-lectaurep-repertoires/lectaurep-repertoires-main/data"
    )
)
DEFAULT_STAGE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-acq5-n431-lectaurep/stage_N431"
    )
)

STRATUM = "N431"
SOURCE = "fr-lectaurep-repertoires"
CLUSTER_ID = "fr-lectaurep-repertoires"
WORK_TITLE = "Archives nationales de France / Inria — LECTAUREP Notaires de Paris Répertoires (1830–1930)"
REPO_URL = "https://github.com/HTR-United/lectaurep-repertoires"

# 12 clean, multi-column (regions >= 8, XXX == 0, ^ == 0) pages from distinct physical openings
# (subset, stem, date_iso, notary_or_set, format_note).
SELECTED_PAGES: list[tuple[str, str, str, str, str]] = [
    ("lectaurep-riant-4", "DAFANCH96_048MIC06481_L-0", "1830-07", "Riant (microfilm)", "grayscale microfilm tabular register"),
    ("lectaurep-riant-4", "DAFANCH96_048MIC06485_L-1", "1830-08", "Riant (microfilm)", "grayscale microfilm tabular register"),
    ("lectaurep-random-set-1", "FRAN_0025_0149_L-0", "1907-10", "random-set-1", "color tabular ledger"),
    ("lectaurep-rigault-6", "FRAN_0187_16421_L-1", "1908-03", "Rigault", "color tabular ledger"),
    ("lectaurep-rigault-6", "FRAN_0187_16423_L-0", "1908-04", "Rigault", "color tabular ledger"),
    ("lectaurep-random-set-2", "FRAN_0025_2863_L-0", "1908-07", "random-set-2", "color tabular ledger"),
    ("lectaurep-random-set-1", "FRAN_0025_0183_L-1", "1909-06", "random-set-1", "color tabular ledger"),
    ("lectaurep-random-set-1", "FRAN_0025_0227_L-1", "1911-08", "random-set-1", "color tabular ledger w/ embossed stamp"),
    ("lectaurep-random-set-1", "FRAN_0025_0293_L-0", "1914-05", "random-set-1", "color tabular ledger"),
    ("lectaurep-random-set-1", "FRAN_0025_0316_L-0", "1915-11", "random-set-1", "color tabular ledger"),
    ("lectaurep-random-set-1", "FRAN_0025_0327_L-0", "1916-07", "random-set-1", "color tabular ledger"),
    ("lectaurep-random-set-2", "FRAN_0025_2674_L-1", "1930-06", "random-set-2", "color tabular ledger"),
]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def region_sort_key(custom: str) -> tuple[int, str]:
    c = custom.lower()
    if "header" in c:
        return (0, c)
    if "col_" in c:
        return (1, c)
    if "marginal" in c:
        return (2, c)
    return (3, c)


def extract_page_text(xml_path: Path) -> tuple[str, int, int, list[dict[str, object]]]:
    root = ET.parse(xml_path).getroot()
    regions_out: list[tuple[tuple[int, str], str, list[str]]] = []
    for el in root.iter():
        if el.tag.endswith("}TextRegion"):
            custom = el.attrib.get("custom", "")
            lines: list[str] = []
            for tl in el.iter():
                if tl.tag.endswith("}TextLine"):
                    for u in tl.iter():
                        if u.tag.endswith("}Unicode") and u.text:
                            t = unicodedata.normalize("NFC", u.text.strip())
                            if t:
                                lines.append(t)
                            break
            if lines:
                regions_out.append((region_sort_key(custom), custom, lines))
    regions_out.sort(key=lambda item: item[0])

    flat_lines: list[str] = []
    region_meta: list[dict[str, object]] = []
    for _, custom, lines in regions_out:
        flat_lines.extend(lines)
        region_meta.append({"custom": custom, "lines": len(lines)})
    text = "\n".join(flat_lines) + "\n"
    return text, len(regions_out), len(flat_lines), region_meta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()

    pages_dir = args.stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    script_sha = sha256_bytes(Path(__file__).read_bytes())
    pairs: list[dict[str, object]] = []

    for idx, (subset, stem, date_iso, notary_set, fmt_note) in enumerate(SELECTED_PAGES, 1):
        img_src = args.data_dir / subset / f"{stem}.jpg"
        xml_src = args.data_dir / subset / "page" / f"{stem}.xml"
        if not img_src.is_file():
            raise FileNotFoundError(img_src)
        if not xml_src.is_file():
            raise FileNotFoundError(xml_src)

        truth_text, n_regions, n_lines, region_meta = extract_page_text(xml_src)
        if n_regions < 7:
            raise ValueError(f"{stem}: expected >=7 non-empty regions, got {n_regions}")
        if "XXX" in truth_text:
            raise ValueError(f"{stem}: unexpected XXX marker")
        if "^" in truth_text:
            raise ValueError(f"{stem}: unexpected ^ superscript marker")

        # Keep full-resolution PNG/JPEG bytes lossless for OCR fidelity (resize nothing unless needed).
        # Save exact source JPEG bytes to avoid recompression loss.
        img_bytes = img_src.read_bytes()
        with Image.open(img_src) as im:
            w, h = im.width, im.height
            mode = im.mode

        pid = f"{idx:02d}_{stem}"
        out_img_name = f"{SOURCE}__{pid}.jpg"
        out_txt_name = f"{SOURCE}__{pid}.txt"
        (pages_dir / out_img_name).write_bytes(img_bytes)
        truth_bytes = truth_text.encode("utf-8")
        (pages_dir / out_txt_name).write_bytes(truth_bytes)

        raw_img_url = f"https://raw.githubusercontent.com/HTR-United/lectaurep-repertoires/main/data/{subset}/{stem}.jpg"
        raw_xml_url = f"https://raw.githubusercontent.com/HTR-United/lectaurep-repertoires/main/data/{subset}/page/{stem}.xml"

        pairs.append(
            {
                "collection": WORK_TITLE,
                "contamination": (
                    "CHURRO-DS cbeaba69 train-split overlap acknowledged: 12/12 exact image SHA-256 matches "
                    "in train-00055-of-00101 / train-00056-of-00101 (109 passage hits, 0/28,080 held-out dev/test "
                    "matches). Exclude CHURRO-3B and LECTAUREP-trained models when scoring N431; "
                    f"see {STRATUM}-churro-audit.json."
                ),
                "convention": (
                    "Transcribe the French Parisian notarial tabular repertoire page column-by-column "
                    "(pre-printed header, then Col_1..Col_N, then any marginalia) following the "
                    "LECTAUREP eScriptorium PAGE-XML ground truth. Preserve French diacritics (NFC), "
                    "abbreviations, numbers, and punctuation (including ditto marks). Score with extension-v1."
                ),
                "doc_type": "ledger_form",
                "document_date": date_iso,
                "edition_url": REPO_URL,
                "era": "19c–20c Parisian notarial tabular repertoires (1830–1930)",
                "extraction_script_sha256": script_sha,
                "gt_origin": "external-human-unreviewed",
                "has_mixed_print_hw": True,
                "has_tables": True,
                "height": h,
                "image": f"pages/{out_img_name}",
                "image_sha256": sha256_bytes(img_bytes),
                "image_url": raw_img_url,
                "item_url": REPO_URL,
                "kind": f"French notarial tabular repertoire ({notary_set}, {date_iso}, {fmt_note})",
                "language": "French",
                "licence": "CC BY 4.0 (Archives nationales de France / Inria ALMAnaCH / HTR-United)",
                "licence_permits_images": True,
                "mode": mode,
                "page_id": pid,
                "publication_country": "FR",
                "publish_image": False,
                "reference_url": raw_xml_url,
                "script": "Latn",
                "source": SOURCE,
                "source_archive_sha256": sha256_bytes(xml_src.read_bytes()),
                "source_cluster_id": CLUSTER_ID,
                "source_filename": out_img_name,
                "source_page": f"{subset}/{stem} ({date_iso}, {notary_set}, {n_regions} regions)",
                "source_work": WORK_TITLE,
                "stratum": STRATUM,
                "subset": subset,
                "regions_count": n_regions,
                "region_breakdown": region_meta,
                "truth": f"pages/{out_txt_name}",
                "truth_chars": len(truth_text.strip()),
                "truth_lines": n_lines,
                "truth_sha256": sha256_bytes(truth_bytes),
                "width": w,
            }
        )

    pairs_path = args.stage_dir / "source-pairs.jsonl"
    pairs_bytes = (
        "\n".join(json.dumps(r, ensure_ascii=False) for r in pairs) + "\n"
    ).encode("utf-8")
    pairs_path.write_bytes(pairs_bytes)

    digest_items = []
    for r in pairs:
        digest_items.append(f"{r['image']}:{r['image_sha256']}")
        digest_items.append(f"{r['truth']}:{r['truth_sha256']}")
    draw_sha = sha256_bytes(("\n".join(digest_items) + "\n").encode("utf-8"))

    print(f"Staged {len(pairs)} pages in {args.stage_dir}")
    print(f"Total chars: {sum(int(r['truth_chars']) for r in pairs):,}")
    print(f"Total lines: {sum(int(r['truth_lines']) for r in pairs):,}")
    print(f"draw_sha256: {draw_sha}")
    print(f"script_sha256: {script_sha}")
    for r in pairs:
        print(
            f"  {r['page_id']}: {r['width']}x{r['height']} {r['mode']:3s} | "
            f"{r['document_date']} | reg={r['regions_count']:2d} | "
            f"lines={r['truth_lines']:3d} | chars={r['truth_chars']:5d} | {r['subset']}"
        )


if __name__ == "__main__":
    main()
