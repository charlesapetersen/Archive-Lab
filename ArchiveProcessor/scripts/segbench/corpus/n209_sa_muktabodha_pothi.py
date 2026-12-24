#!/usr/bin/env python3
"""Stage 35 Sanskrit manuscript pages (Muktabodha transcriptions, tadad/midf-egangotri-sanskrit)."""
import argparse
from pathlib import Path
import re

import pyarrow.parquet as pq

import extension_manifest as ext

STRATUM = "N209"
SOURCE = "muktabodha-egangotri-pothi"
DATASET = "https://huggingface.co/datasets/tadad/midf-egangotri-sanskrit"
REVISION = "pages-reviewed-v0.5"
# Commentary and ritual manuals only; the dataset's scriptural works (M00640, M00661) are left out.
QUOTA = {"M00631": 10, "M00633": 11, "M00635": 10, "M00664": 4}


def eligible(row) -> bool:
    """Script-only rule: human-reviewed, unmodified alignment, text with no editorial or other-script marks."""
    text = row["transcription_devanagari"]
    return (row["manuscript_id"] in QUOTA
            and row["review_method"] == "human_alignment_review"
            and row["assignment_source"] == "automatic_candidate"
            and not row["review_notes"]
            and len(text) >= 200
            and not re.search(r"[^ऀ-ॿ |\n]", text))


def read_rows(folder: Path):
    files = sorted(folder.glob("*-of-00003.parquet"))
    if len(files) != 6:
        raise ValueError(f"expected the 3 test and 3 validation shards, found {len(files)}")
    return [row for path in files for row in pq.read_table(path).to_pylist() if eligible(row)]


def stage(folder: Path, output: Path, *, verify: bool = False):
    rows = read_rows(folder)
    pages = []
    for manuscript, count in QUOTA.items():
        pool = sorted((r for r in rows if r["manuscript_id"] == manuscript), key=lambda r: r["pdf_page_number"])
        if len(pool) < count:
            raise ValueError(f"{manuscript}: {len(pool)} eligible pages, {count} needed")
        for row in ext.even_sample(pool, count):
            data = row["image"]["bytes"]
            suffix = ".png" if data.startswith(b"\x89PNG") else ".jpg"
            pages.append(ext.StagedPage(row["page_id"], data, row["transcription_devanagari"].strip(), {
                "source_page": row["pdf_page_number"],
                "item_url": row["source_url"],
                "reference_url": f"{DATASET}/tree/{REVISION}/data/reviewed_pages/v0.5/pages",
                "collection": f"{row['title']} ({manuscript}), Raghunatha Temple MSS Library, Jammu",
            }, suffix=suffix))
    return ext.stage_stratum(output, pages, fields={
        "stratum": STRATUM,
        "source": SOURCE,
        "track": "depth",
        "language": "Sanskrit",
        "script": "Deva",
        "era": "undated manuscripts",
        "kind": "Handwritten Devanagari pothi folios: a commentary and ritual manuals",
        "work_url": DATASET,
        "edition_url": "https://muktabodha.org",
        "publication_city": "not published (manuscripts)",
        "publication_country": "India",
        "licence": (
            "Muktabodha diplomatic transcriptions CC BY-NC 4.0; eGangotri manuscript scans, no licence stated. "
            "Private evaluation, publish_image=false."
        ),
        "convention": (
            "Image: the dataset's page image, unchanged. Truth: Muktabodha staff's diplomatic transcription as "
            "aligned to the page, NFC, line breaks and dandas as published. Only pages whose alignment a person "
            "accepted unchanged, with no review note, under 200 characters excluded, and with nothing outside "
            "Devanagari, space, newline and the vertical bar. The reference is the main text block: margin labels, folio "
            "numbers, side notes and the printed eGangotri footer visible on some pages are not in it."
        ),
        "contamination": (
            "Pages come from the dataset's validation and test splits, so models fine-tuned on its train split "
            "do not see these pages unless trained on the whole deposit. "
            "Proprietary model exposure is unknown."
        ),
    }, image_checks={"min_side": 600}, verify=verify)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--shards", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    stage(args.shards, args.output, verify=args.verify)
