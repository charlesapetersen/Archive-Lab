#!/usr/bin/env python3
"""Stage 12 postwar (1976-1980) complex-layout mixed vertical+horizontal printed
Japanese archival broadsheets, bulletins, newspapers, and chronologies from the
Tohoku University Archives student-movement dataset (Zenodo 25528414 v1.2.0, CC0 1.0).

Fills Tier 4 track `complex-layout-marginalia` (Complex Layouts, Marginalia,
Multi-Column & Vertical Scripts — ArchiveOCR-Index Cat 1). Zero overlap with
N175 (single-column horizontal print) or N178 (handwriting).
"""

from argparse import ArgumentParser
import csv
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import zipfile

from PIL import Image

from extension_manifest import StagedPage, stage_stratum


ZENODO_DOI = "10.5281/zenodo.25528414"
ZENODO_URL = "https://doi.org/10.5281/zenodo.25528414"
UNRESOLVED_CHARACTER = re.compile(r"[\ue000-\uf8ff\ufffd□〓]")
TATECHUYOKO_TAG = re.compile(r"【([^|]+)\|縦中横】")

# Check 1 visual verification fixes (exact substring -> verified ink on scan).
VISUAL_FIXES: dict[str, tuple[tuple[str, str], ...]] = {
    # White-on-black banner literally reads 抹殺 (hand radical 扌+末), not vendor typo 株殺.
    "sugiyamako-11-0059": (("金大中氏株殺", "金大中氏抹殺"),),
}

# Twelve visually verified mixed vertical+horizontal printed/mimeographed pages
# spanning both the Hitoshi Goto and Koichi Sugiyama collections (9 distinct items).
# (pair_id, document_date, tier_split_y_or_none)
# tier_split_y separates upper and lower vertical column tiers on two-tier broadsheets
# so columns read upper-tier right-to-left, then lower-tier right-to-left.
PAGES: tuple[tuple[str, str, int | None], ...] = (
    ("gotohito-01-0002-00003", "1976-01", 1545),
    ("gotohito-01-0006--0001", "1976-03-10", 1445),
    ("gotohito-01-0006--0002", "1976-03-10", 1455),
    ("gotohito-01-0006--0003", "1976-03-10", 1455),
    ("gotohito-01-0006--0004", "1976-03-10", 1455),
    ("sugiyamako-08-0008", "1976-02-03", 1530),
    ("sugiyamako-08-0059_L", "c. 1976", None),
    ("sugiyamako-08-0059_R", "c. 1976", None),
    ("sugiyamako-08-0060_R", "c. 1976", None),
    ("sugiyamako-11-0035", "c. 1980", 2130),
    ("sugiyamako-11-0059", "1980-12-03", 1180),
    ("sugiyamako-12-0037", "1979-01-20", None),
)


def clean_line(text: str, pair_id: str) -> str:
    txt = TATECHUYOKO_TAG.sub(r"\1", text).strip()
    for old, new in VISUAL_FIXES.get(pair_id, ()):
        txt = txt.replace(old, new)
    if UNRESOLVED_CHARACTER.search(txt):
        raise ValueError(f"{pair_id}: unresolved character in line {txt!r}")
    return txt


def extract_complex_layout_text(
    annotation: dict, pair_id: str, tier_split_y: int | None
) -> str:
    """Serialize mixed vertical+horizontal complex-layout blocks in human reading order.

    - Collector filing marks (追記メモ) and page folios (ノンブル) are placed at the end
      on their own lines so they do not interrupt body column flow.
    - Vertical lines (縦組/縦書き) are assigned to a horizontal tier when tier_split_y is
      set (upper tier first, then lower tier) and ordered right-to-left (-x_center).
    - Horizontal lines (横組/横書き) are ordered top-to-bottom (y_center), left-to-right (x).
    - On mixed pages, lines are grouped by tier (when split) or by block direction/region
      in natural Japanese broadsheet order.
    """
    vertical_lines: list[tuple[int, float, float, str]] = []
    horizontal_lines: list[tuple[int, float, float, str]] = []
    margin_lines: list[tuple[float, float, str]] = []
    folio_lines: list[tuple[float, float, str]] = []

    for block in annotation.get("blocks", []):
        direction = block.get("direction", "")
        element = block.get("element", "")
        is_vert = "縦" in direction
        for line in block.get("lines", []):
            raw_txt = line.get("txt") or ""
            if not raw_txt.strip():
                continue
            txt = clean_line(raw_txt, pair_id)
            x = float(line["x"])
            y = float(line["y"])
            w = float(line["w"])
            h = float(line["h"])
            cx = x + w / 2.0
            cy = y + h / 2.0

            if element == "追記メモ":
                margin_lines.append((y, x, txt))
            elif element == "ノンブル":
                folio_lines.append((y, x, txt))
            elif is_vert:
                # Special handling for tall full-height headline/title lines on the right
                # of two-tier broadsheets: always place in tier 0 (top-right).
                if pair_id == "sugiyamako-08-0059_R":
                    if y < 1100:
                        tier = 0
                    elif y < 1970:
                        tier = 1
                    else:
                        tier = 2
                elif tier_split_y is None:
                    tier = 0
                elif element in {"見出し", "資料作成日時"} and h > 0.45 * tier_split_y * 2:
                    tier = 0
                elif element == "組織情報" and x > 0.72 * float(annotation["img_info"]["w"]):
                    tier = 0
                elif element == "本文" and h > 0.85 * float(annotation["img_info"]["h"]):
                    tier = 0
                elif pair_id == "sugiyamako-11-0059" and x > 1950:
                    tier = 0
                else:
                    tier = 0 if cy < tier_split_y else 1
                vertical_lines.append((tier, -cx, y, txt))
            else:
                if element == "見出し" and float(block.get("y", 0)) < 0.20 * float(annotation["img_info"]["h"]):
                    tier = -1  # Top full-width horizontal banner headline before vertical body.
                elif tier_split_y is None:
                    tier = 0
                elif cy < tier_split_y:
                    tier = 0
                else:
                    tier = 1
                horizontal_lines.append((tier, y, x, txt))

    out: list[str] = []

    # 1. Full-width top horizontal banner (tier == -1), e.g. Akahata extra / tuition rally.
    top_banners = [ln for ln in horizontal_lines if ln[0] == -1]
    if top_banners:
        top_banners.sort(key=lambda t: (t[1], t[2]))
        out.extend(t[3] for t in top_banners)

    # 2. Main body:
    if pair_id in {"sugiyamako-08-0059_L", "sugiyamako-08-0060_R"}:
        # Bordered horizontal chronology body first, then vertical marginal title/source.
        h_body = sorted(horizontal_lines, key=lambda t: (t[1], t[2]))
        v_margin = sorted(vertical_lines, key=lambda t: (t[1], t[2]))
        out.extend(t[3] for t in h_body)
        out.extend(t[3] for t in v_margin)
    elif pair_id == "sugiyamako-08-0059_R":
        # Upper vertical column -> horizontal caption -> pasted vertical newspaper clipping (upper then lower tier).
        v0 = sorted((ln for ln in vertical_lines if ln[0] == 0), key=lambda t: (t[1], t[2]))
        v1 = sorted((ln for ln in vertical_lines if ln[0] == 1), key=lambda t: (t[1], t[2]))
        v2 = sorted((ln for ln in vertical_lines if ln[0] == 2), key=lambda t: (t[1], t[2]))
        h_sorted = sorted(horizontal_lines, key=lambda t: (t[1], t[2]))
        out.extend(t[3] for t in v0)
        out.extend(t[3] for t in h_sorted)
        out.extend(t[3] for t in v1)
        out.extend(t[3] for t in v2)
    elif pair_id == "sugiyamako-11-0059":
        # Akahata: banner (tier -1) -> vertical headline & tier-0 cols -> tier-1 cols + horizontal masthead.
        v0 = sorted((ln for ln in vertical_lines if ln[0] == 0), key=lambda t: (t[1], t[2]))
        v1 = sorted((ln for ln in vertical_lines if ln[0] == 1), key=lambda t: (t[1], t[2]))
        h1 = sorted((ln for ln in horizontal_lines if ln[0] >= 0), key=lambda t: (t[1], t[2]))
        out.extend(t[3] for t in v0)
        out.extend(t[3] for t in v1)
        out.extend(t[3] for t in h1)
    else:
        # Standard two-tier or single-tier vertical broadsheet (with inline tatechuyoko/horiz markers).
        tiers = sorted({ln[0] for ln in vertical_lines} | {ln[0] for ln in horizontal_lines if ln[0] >= 0})
        for tr in tiers:
            v_tr = sorted((ln for ln in vertical_lines if ln[0] == tr), key=lambda t: (t[1], t[2]))
            h_tr = sorted((ln for ln in horizontal_lines if ln[0] == tr), key=lambda t: (t[1], t[2]))
            out.extend(t[3] for t in v_tr)
            out.extend(t[3] for t in h_tr)

    # 3. Folio and collector filing marks last.
    for _, _, txt in sorted(folio_lines):
        out.append(txt)
    for _, _, txt in sorted(margin_lines):
        out.append(txt)

    return "\n".join(out) + "\n"


def stage(cache: Path, output: Path, stratum: str) -> None:
    raw_tifs = cache / "raw_tifs"
    ann_zip = zipfile.ZipFile(cache / "tohoku_annotations.zip")
    meta: dict[str, dict[str, str]] = {}
    with (cache / "metadata.csv").open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            meta[row["pair_id"]] = row

    pages: list[StagedPage] = []
    for pair_id, doc_date, tier_split_y in PAGES:
        row = meta[pair_id]
        if row["printed_handwritten"] != "活字":
            raise ValueError(f"{pair_id}: expected printed (活字), got {row['printed_handwritten']!r}")

        ann_bytes = ann_zip.read(f"annotations/{pair_id}.json")
        ann_sha = sha256(ann_bytes).hexdigest()
        if ann_sha != row["annotation_sha256"]:
            raise ValueError(f"{pair_id}: annotation SHA-256 mismatch")
        ann = json.loads(ann_bytes.decode("utf-8"))

        tif_path = raw_tifs / f"{pair_id}.tif"
        tif_bytes = tif_path.read_bytes()
        expected_w = int(ann["img_info"]["w"])
        expected_h = int(ann["img_info"]["h"])
        with Image.open(BytesIO(tif_bytes)) as img:
            if img.size != (expected_w, expected_h):
                raise ValueError(f"{pair_id}: dimension mismatch {img.size} != {(expected_w, expected_h)}")
            buf = BytesIO()
            img.convert("RGB").save(buf, format="JPEG", quality=92, optimize=True)
            img_bytes = buf.getvalue()

        text = extract_complex_layout_text(ann, pair_id, tier_split_y)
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
                    "source_scan_url": f"https://zenodo.org/api/records/25528414/files/images.zip/content#{row['image_path']}",
                    "source_scan_sha256": sha256(img_bytes).hexdigest(),
                    "source_tif_sha256": sha256(tif_bytes).hexdigest(),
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
            "source": "tohoku-student-movement-complex-layout",
            "collection": "Tohoku University Archives postwar student-movement vertical+horizontal broadsheets, bulletins, newspapers & chronologies (1976-1980)",
            "language": "Japanese",
            "script": "Jpan",
            "era": "1976-1980",
            "document_date": "1976-1980",
            "kind": "Complex-layout mixed vertical+horizontal printed/mimeographed broadsheets, two-tier vertical bulletins, newspaper extra, pasted clipping, and bordered chronologies",
            "acquisition_medium": "digital-scan",
            "licence": "CC0 1.0 (images and annotations, to the extent of rights held by Tohoku University; third-party rights unaffected).",
            "licence_permits_images": True,
            "convention": (
                "Mixed vertical+horizontal Japanese layout reading order: full-width top horizontal "
                "banners first, then vertical column tiers ordered top-to-bottom with columns "
                "right-to-left (inline tatechuyoko markup 【...|縦中横】 unwrapped to plain text), "
                "followed by horizontal body/masthead blocks, folio numbers, and collector filing "
                "marks (追記メモ). Preserves original printing orthography and punctuation; Check 1 "
                "visual fix applied on sugiyamako-11-0059 banner (金大中氏株殺 -> 金大中氏抹殺)."
            ),
            "contamination": (
                "Clean against CHURRO-DS (all 107 pinned shards, 99,491 records, release cbeaba69); "
                "zero overlap with N175 (horizontal single-column print) or N178 (handwriting). "
                "Published 2026-12-23 on Zenodo (zero pre-training exposure). See N329-churro-audit.json."
            ),
            "source_zenodo_doi": ZENODO_DOI,
            "track": "tier4-complex-layout",
            "gt_tier": "Tier 1",
            "gt_origin": "external-human-verified",
        },
        image_checks={"fmt": "JPEG", "portrait": None, "min_side": 1800},
        min_pages=10,
    )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", default="N329")
    args = parser.parse_args()
    stage(args.cache, args.out, args.stratum)


if __name__ == "__main__":
    main()
