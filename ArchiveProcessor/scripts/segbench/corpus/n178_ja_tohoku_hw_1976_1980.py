#!/usr/bin/env python3
"""Stage 10 postwar (1976–1980) handwritten Japanese archival pages (horizontal & vertical)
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
UNRESOLVED_CHARACTER = re.compile(r"[\ue000-\uf8ff\ufffd□〓]")

# Ten handwritten (手書き) postwar Japanese pages across ten distinct archival records
# in both the Koichi Sugiyama (8) and Hitoshi Goto (2) collections (CC0-1.0).
# Modes:
#   h1 = single-column horizontal (top-to-bottom, left-to-right)
#   h2 = clean two-column horizontal (spanning header -> left col -> right col -> spanning footer)
#   v1 = single-row vertical (right-to-left columns, segments joined top-to-bottom)
PAGES = (
    ("sugiyamako-09-0027", "1976-06-08", "h1"),
    ("sugiyamako-11-0008", "1978-03-08", "h1"),
    ("sugiyamako-11-0048", "1980-11-29", "h1"),
    ("gotohito-01-0007-00009", "c. 1976", "h2"),
    ("sugiyamako-10-0020", "1976-02-14", "h2"),
    ("sugiyamako-11-0025", "1978-09-09", "h2"),
    ("sugiyamako-08-0039", "c. 1976", "v1"),
    ("gotohito-01-0016-00004--0002", "c. 1976", "v1"),
    ("sugiyamako-09-0034", "c. 1976", "v1"),
    ("sugiyamako-11-0027", "c. 1978", "v1"),
)


def _group_horiz_rows(seq: list[tuple[float, int, int, str, str]]) -> list[str]:
    """Cluster horizontal lines sharing a vertical band and join left-to-right."""
    seq = sorted(seq, key=lambda t: (t[0], t[1]))
    rows: list[list[tuple[float, int, int, str, str]]] = []
    for it in seq:
        if rows and abs(it[0] - rows[-1][-1][0]) < 0.45 * min(it[2], rows[-1][-1][2]):
            rows[-1].append(it)
        else:
            rows.append([it])
    out = []
    for row in rows:
        row.sort(key=lambda t: t[1])
        out.append(" ".join(t[4] for t in row))
    return out


def extract_ordered_text(annotation: dict, pair_id: str, mode: str) -> str:
    """Derive unambiguous reading order from verified line bounding boxes.

    The publisher explicitly states JSON array order is not reading order.
    Collector filing marks (追記メモ) are appended on their own lines at the end.
    """
    w = int(annotation["img_info"]["w"])
    h = int(annotation["img_info"]["h"])
    items = []
    notes = []

    expected_dirs = {"横組", "横書き"} if mode in {"h1", "h2"} else {"縦組", "縦書き"}
    for block in annotation.get("blocks", []):
        direction = block.get("direction", "")
        if direction not in expected_dirs:
            raise ValueError(f"{pair_id}: unexpected block direction {direction!r} for mode {mode}")
        el = block.get("element", "")
        for line in block.get("lines", []):
            txt = line.get("txt", "").strip()
            if not txt:
                continue
            if UNRESOLVED_CHARACTER.search(txt):
                raise ValueError(f"{pair_id}: unresolved character in line {txt!r}")
            x = int(line["x"])
            y = int(line["y"])
            lw = int(line["w"])
            lh = int(line["h"])
            if el == "追記メモ":
                notes.append((y + lh / 2.0, x, lh, el, txt))
            else:
                items.append((x, y, lw, lh, el, txt))

    if not items:
        raise ValueError(f"{pair_id}: no text lines found")

    lines_out: list[str] = []
    if mode == "h1":
        lines_out = _group_horiz_rows([(t[1] + t[3] / 2.0, t[0], t[3], t[4], t[5]) for t in items])
    elif mode == "h2":
        mid = w / 2.0
        top_span, bot_span, left_col, right_col = [], [], [], []
        for x, y, lw, lh, el, txt in items:
            xc = x + lw / 2.0
            row_item = (y + lh / 2.0, x, lh, el, txt)
            if x < 0.42 * w and (x + lw) > 0.58 * w:
                if y + lh / 2.0 < 0.45 * h:
                    top_span.append(row_item)
                else:
                    bot_span.append(row_item)
            elif xc < mid:
                left_col.append(row_item)
            else:
                right_col.append(row_item)
        lines_out.extend(_group_horiz_rows(top_span))
        lines_out.extend(_group_horiz_rows(left_col))
        lines_out.extend(_group_horiz_rows(right_col))
        lines_out.extend(_group_horiz_rows(bot_span))
    elif mode == "v1":
        # Cluster vertical segments belonging to the same column (horizontal center within 0.5 * min(w)),
        # order columns right-to-left, and join segments top-to-bottom within each column.
        items.sort(key=lambda t: -(t[0] + t[2] / 2.0))
        cols: list[list[tuple]] = []
        for it in items:
            xc = it[0] + it[2] / 2.0
            if cols:
                prev_xc = sum(s[0] + s[2] / 2.0 for s in cols[-1]) / len(cols[-1])
                min_w = min(it[2], min(s[2] for s in cols[-1]))
                if abs(xc - prev_xc) <= 0.5 * min_w:
                    cols[-1].append(it)
                    continue
            cols.append([it])
        for col in cols:
            col.sort(key=lambda t: t[1])
            lines_out.append("".join(t[5] for t in col))
    else:
        raise ValueError(f"{pair_id}: unknown mode {mode!r}")

    if notes:
        lines_out.extend(_group_horiz_rows(notes))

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
    seen_records = set()
    for pair_id, doc_date, mode in PAGES:
        row = meta[pair_id]
        if row["image_license"] != "CC0-1.0":
            raise ValueError(f"{pair_id}: unexpected image license {row['image_license']!r}")
        if row["printed_handwritten"] != "手書き":
            raise ValueError(f"{pair_id}: expected handwritten (手書き), got {row['printed_handwritten']!r}")
        rec = row["source_record_id"]
        if rec in seen_records:
            raise ValueError(f"{pair_id}: duplicate source_record_id {rec}")
        seen_records.add(rec)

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
            aw, ah = img.size
            if abs((aw / ah) - (expected_w / expected_h)) > 0.002:
                raise ValueError(f"{pair_id}: aspect ratio mismatch {img.size} vs {(expected_w, expected_h)}")

        text = extract_ordered_text(ann, pair_id, mode)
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
                    "source_record_id": rec,
                    "source_page": int(row["source_page_number"] or 1),
                    "document_date": doc_date,
                    "reading_mode": mode,
                    "source_scan_url": sample_urls[pair_id],
                    "source_scan_sha256": sha256(img_bytes).hexdigest(),
                    "annotation_sha256": ann_sha,
                    "touda_record_url": row["touda_record_url"],
                    "item_url": row["touda_record_url"],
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
            "source": "tohoku-student-movement-hw-1976-1980",
            "collection": "Tohoku University Archives postwar handwritten flyers, petitions, and briefs (1976–1980)",
            "language": "Japanese",
            "script": "Jpan",
            "era": "1976–1980",
            "document_date": "1976–1980",
            "kind": "Postwar Showa handwritten (horizontal and vertical) archival flyers, petitions, and legal briefs",
            "acquisition_medium": "digital-scan",
            "licence": "CC0 1.0 (images and annotations, to the extent of rights held by Tohoku University; third-party rights unaffected).",
            "licence_permits_images": True,
            "convention": (
                "Transcribe handwritten Japanese text in natural reading order: horizontal single-column "
                "top-to-bottom left-to-right, two-column horizontal left column then right column after spanning "
                "headers, and vertical right-to-left columns. Preserve original character forms, punctuation, "
                "and collector filing marks (追記メモ). Line order is derived spatially from verified bounding boxes."
            ),
            "contamination": (
                "Clean against CHURRO-DS (all 107 pinned shards, 99,491 records, release cbeaba69): "
                "zero manifest duplicates, zero intra-draw duplicates, zero image-byte SHA-256 matches, "
                "zero passage or text-identifier hits, and zero held-out perceptual matches "
                "(23,400 pairs checked against dev 1,170 + test 1,170). "
                "See n178-ja-tohoku-hw-churro.json."
            ),
            "source_zenodo_doi": ZENODO_DOI,
            "track": "depth",
        },
        image_checks={"fmt": "JPEG", "min_side": 1800},
        min_pages=10,
    )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", default="N178")
    args = parser.parse_args()
    stage(args.cache, args.out, args.stratum)


if __name__ == "__main__":
    main()
