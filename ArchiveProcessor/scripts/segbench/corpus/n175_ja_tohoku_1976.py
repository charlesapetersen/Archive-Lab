#!/usr/bin/env python3
"""Stage 10 postwar (1976) horizontal printed/mimeographed Japanese archival pages
from the Tohoku University Archives student-movement dataset (Zenodo 25528414, CC0 1.0)."""

from argparse import ArgumentParser
import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re

from PIL import Image

from extension_manifest import StagedPage, stage_stratum


ZENODO_DOI = "10.5281/zenodo.25528414"
ZENODO_URL = "https://doi.org/10.5281/zenodo.25528414"
WORK_URL = "https://touda.tohoku.ac.jp/collection/database/archives/"
UNRESOLVED_CHARACTER = re.compile(r"[\ue000-\uf8ff\ufffd□〓]")

# Ten single-column horizontal printed/mimeographed pages across six distinct archival records
# in both the Koichi Sugiyama and Hitoshi Goto collections (CC0-1.0 image & annotation license).
# Pages with multi-column body flow, vertical text, rotated annotations, inline bracket markers,
# or known transcription omissions (e.g. sugiyamako-12-0038 missing 思想->思) are excluded.
PAGES = (
    ("sugiyamako-08-0002", "1976-01-28"),
    ("sugiyamako-08-0003", "1976-01-28"),
    ("sugiyamako-08-0004", "1976-01-30"),
    ("sugiyamako-08-0012", "1976-01-26"),
    ("sugiyamako-08-0013", "1976-01-26"),
    ("sugiyamako-08-0017", "1976-02-12"),
    ("sugiyamako-08-0018", "1976-02-12"),
    ("gotohito-01-0003-00002", "1976-02-20"),
    ("gotohito-01-0009-00001", "c. 1976"),
    ("gotohito-01-0016-00001", "1976-02-12"),
)


def extract_ordered_text(annotation: dict, pair_id: str) -> str:
    """Order horizontal line transcriptions top-to-bottom, left-to-right.

    The publisher explicitly states JSON array order is not reading order.
    Lines sharing a horizontal band (vertical centers within 0.45 * min height)
    are joined with a single ASCII space; handwritten collector filing marks
    (追記メモ) stay on their own line rather than merging into adjacent body text.
    """
    items = []
    for block in annotation.get("blocks", []):
        direction = block.get("direction", "")
        if direction not in {"横組", "横書き"}:
            raise ValueError(f"{pair_id}: unexpected non-horizontal block direction {direction!r}")
        element = block.get("element", "")
        for line in block.get("lines", []):
            txt = line.get("txt", "").strip()
            if not txt:
                continue
            if UNRESOLVED_CHARACTER.search(txt):
                raise ValueError(f"{pair_id}: unresolved character in line {txt!r}")
            x = int(line["x"])
            y = int(line["y"])
            h = int(line["h"])
            items.append((y + h / 2.0, x, h, element, txt))

    if not items:
        raise ValueError(f"{pair_id}: no text lines found")

    items.sort(key=lambda t: (t[0], t[1]))
    rows: list[list[tuple]] = []
    for it in items:
        if rows:
            prev = rows[-1][-1]
            same_kind = (it[3] == prev[3]) or (it[3] != "追記メモ" and prev[3] != "追記メモ")
            if same_kind and abs(it[0] - prev[0]) < 0.45 * min(it[2], prev[2]):
                rows[-1].append(it)
                continue
        rows.append([it])

    lines_out = []
    for row in rows:
        row.sort(key=lambda t: t[1])
        lines_out.append(" ".join(t[4] for t in row))
    text = "\n".join(lines_out)
    if len(text) < 300:
        raise ValueError(f"{pair_id}: unexpectedly short transcription ({len(text)} chars)")
    return text


def stage(cache_dir: Path, output: Path, stratum: str) -> None:
    meta_path = cache_dir / "metadata.csv"
    ann_dir = cache_dir / "annotations_extracted" / "annotations"
    scans_dir = cache_dir / "samples"
    urls_path = cache_dir / "sample_urls.json"

    with meta_path.open(encoding="utf-8-sig") as f:
        meta = {row["pair_id"]: row for row in csv.DictReader(f)}
    sample_urls = json.loads(urls_path.read_text(encoding="utf-8"))

    pages = []
    for pair_id, doc_date in PAGES:
        row = meta[pair_id]
        if row["image_license"] != "CC0-1.0":
            raise ValueError(f"{pair_id}: unexpected image license {row['image_license']!r}")
        if row["printed_handwritten"] != "活字":
            raise ValueError(f"{pair_id}: expected printed (活字), got {row['printed_handwritten']!r}")

        ann_bytes = (ann_dir / f"{pair_id}.json").read_bytes()
        ann_sha = sha256(ann_bytes).hexdigest()
        if ann_sha != row["annotation_sha256"]:
            raise ValueError(f"{pair_id}: annotation SHA-256 mismatch")
        ann = json.loads(ann_bytes.decode("utf-8"))

        img_bytes = (scans_dir / f"{pair_id}.jpg").read_bytes()
        expected_w = int(ann["img_info"]["w"])
        expected_h = int(ann["img_info"]["h"])
        with Image.open(BytesIO(img_bytes)) as img:
            if img.format != "JPEG":
                raise ValueError(f"{pair_id}: expected JPEG, got {img.format}")
            if img.size != (expected_w, expected_h):
                raise ValueError(f"{pair_id}: dimension mismatch {img.size} != {(expected_w, expected_h)}")

        text = extract_ordered_text(ann, pair_id)
        page_slug = pair_id.replace("--", "-")
        pages.append(
            StagedPage(
                page_slug,
                img_bytes,
                text,
                {
                    "pair_id": pair_id,
                    "collection_id": row["collection_id"],
                    "annotation_set": row["annotation_set"],
                    "source_record_id": row["source_record_id"],
                    "source_page": int(row["source_page_number"] or 1),
                    "document_date": doc_date,
                    "source_scan_url": sample_urls[pair_id],
                    "source_scan_sha256": sha256(img_bytes).hexdigest(),
                    "annotation_sha256": ann_sha,
                    "touda_record_url": row["touda_record_url"],
                    "iiif_manifest_uri": row["iiif_manifest_uri"],
                    "reference_url": f"{ZENODO_URL}#annotations/{pair_id}.json",
                },
                suffix=".jpg",
            )
        )

    stage_stratum(
        output,
        pages,
        fields={
            "stratum": stratum,
            "source": "tohoku-student-movement-1976-horiz",
            "collection": "Tohoku University Archives postwar student-movement bulletins and flyers (1976)",
            "language": "Japanese",
            "script": "Jpan",
            "era": "1976",
            "document_date": "1976",
            "kind": "Postwar horizontal printed and mimeographed/duplicated bulletins and flyers",
            "acquisition_medium": "digital-scan",
            "item_url": ZENODO_URL,
            "licence": "CC0 1.0 (images and annotations, to the extent of rights held by Tohoku University; third-party rights unaffected).",
            "licence_permits_images": True,
            "convention": (
                "Transcribe the horizontal printed Japanese page top-to-bottom, left-to-right, "
                "including headers, dates, colophons, and collector filing marks (追記メモ). "
                "Preserve original character forms, punctuation, and historical printing typos "
                "(e.g. 教養長部 on sugiyamako-08-0002). Line order is derived spatially from "
                "the publisher's verified bounding boxes."
            ),
            "contamination": (
                "Clean against CHURRO-DS (all 107 pinned shards, 99,491 records, release cbeaba69): "
                "zero manifest duplicates, zero intra-draw duplicates, zero image-byte SHA-256 matches, "
                "zero passage or text-identifier hits, and zero held-out perceptual matches "
                "(23,400 pairs checked against dev 1,170 + test 1,170). "
                "See n175-ja-tohoku-churro.json."
            ),
            "source_zenodo_doi": ZENODO_DOI,
            "track": "depth",
        },
        image_checks={"fmt": "JPEG", "portrait": True, "min_side": 1800},
        min_pages=10,
    )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", default="N175")
    args = parser.parse_args()
    stage(args.cache, args.out, args.stratum)


if __name__ == "__main__":
    main()
