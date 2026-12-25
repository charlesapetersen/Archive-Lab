#!/usr/bin/env python3
"""Stage N336 (Tohoku University Archives postwar Japanese ephemera, Zenodo 25528414).

Acquires 12 visually verified CC0-1.0 postwar Japanese student-movement and
university-bulletin pages (1969–1976) from the Koichi Sugiyama Collection
(Set A of v1.2.0, published 2026-12-23, doi:10.5281/zenodo.25528414) for the
Tier 4 `forms-mixed-ephemera` benchmark format track.

Every page combines printed/typewritten/mimeographed Japanese text with
handwritten collector annotations (and on `sugiyamako-02-0065`, a full 3-line
handwritten event invitation), spanning vertical, horizontal, two-tier,
boxed-callout, wavy-bordered, reversed-out banner, faded carbon-copy /
stencil mimeograph, bleed-through, and punch-holed bulletin layouts.

Third-party rights notice in LICENSE.txt: Tohoku University dedicates its
rights in the images and annotations under CC0-1.0 while reserving any
third-party rights in the underlying 1969–1976 source ephemera. We set
`publish_image=false` accordingly.

Reading order is NOT encoded by array order in Set A JSONs (per
`data_dictionary_set_a.md` §8), so this script orders blocks explicitly per
page and sorts lines inside each block by writing direction (`横書き`:
top-to-bottom; `縦書き`: right-to-left).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import unicodedata
import zipfile
from pathlib import Path

from PIL import Image

STRATUM = "N336"
SOURCE = "tohoku-postwar-ephemera-2026"
EDITION_URL = "https://zenodo.org/records/25528414"
DOI_URL = "https://doi.org/10.5281/zenodo.25528414"
LICENCE = "CC0-1.0 (dataset & images; third-party underlying ephemera rights reserved)"
CONTAMINATION = (
    "None expected: Zenodo 25528414 v1.2.0 published 2026-12-23 (post-CHURRO-DS "
    "and post-2025/2026 model cutoffs). Verified by CHURRO-DS audit."
)
CONVENTION = (
    "UTF-8 NFC Japanese transcribed from Tohoku University Archives Set A JSON "
    "(human-produced line transcriptions, published 2026-12-23). Inline markup "
    "brackets stripped (［特徴=...］, ［字色=...］, ［傍線色=...］, ［特殊文字］). "
    "Historical kana/kanji forms preserved as printed. Blocks ordered in visual "
    "reading order (printed document first, handwritten collector note appended "
    "last); lines sorted top-to-bottom (横書き) or right-to-left (縦書き)."
)

MAX_LONG_EDGE = 2048
JPEG_QUALITY = 88

# (pair_id, document_date, short_desc, block_order, horizontal_override_blocks)
SELECTED_PAGES = [
    (
        "sugiyamako-02-0002",
        "1969-06-03",
        "vertical faded typewritten/carbon-copy memo on yellowed paper + pencil note",
        ["1", "2", "3"],
        set(),
    ),
    (
        "sugiyamako-02-0014",
        "1969-06-13",
        "horizontal faded stencil mimeograph double-page spread + ink note",
        ["1", "2", "3", "4", "5", "6-1", "6-2", "7", "8", "9"],
        set(),
    ),
    (
        "sugiyamako-02-0065",
        "1969-07-13",
        "two-tier vertical printed pamphlet + 3-line handwritten invitation + pencil note",
        ["1", "2", "3", "4", "5", "6-1", "6-2", "7", "8", "9"],
        set(),
    ),
    (
        "sugiyamako-03-0004",
        "1969-07-16",
        "vertical declaration on fibrous tan paper with red underlines + red note",
        ["1", "2", "3", "4", "5"],
        set(),
    ),
    (
        "sugiyamako-04-0020",
        "1969-10-22",
        "vertical printed political leaflet with heavy bleed-through + red lines & note",
        ["1", "2", "3"],
        set(),
    ),
    (
        "sugiyamako-04-0080",
        "1969-11-10",
        "mixed horizontal banner + vertical multi-column blue-ink rally flyer + boxed schedule",
        ["1", "2", "3", "4", "5-1", "5-2", "6", "7", "8"],
        set(),
    ),
    (
        "sugiyamako-05-0064",
        "1969-12-03",
        "vertical stencil mimeograph on fibrous tan paper + postal account numbers & red note",
        ["1", "2", "3", "4", "5"],
        set(),
    ),
    (
        "sugiyamako-05-0070",
        "1969-12-15",
        "vertical stencil mimeograph with reversed-out white-on-black hand-drawn banner",
        ["1", "2", "3", "4", "5", "6"],
        set(),
    ),
    (
        "sugiyamako-06-0049",
        "1971-07-02",
        "mixed horizontal+vertical Seikyo News with wavy borders, boxed callout & pencil note",
        ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10-1", "10-2", "11", "12", "13", "14"],
        set(),
    ),
    (
        "sugiyamako-07-0035",
        "1975-08-28",
        "horizontal Koho No. 77 bulletin with punch holes, show-through & disciplinary list",
        ["1", "2", "3", "4", "5", "6", "7", "8", "9-1", "9-2", "10", "11-1", "11-2", "12"],
        set(),
    ),
    (
        "sugiyamako-07-0045",
        "1975-10-09",
        "horizontal Koho No. 78 bulletin with punch holes, boxed footer table & red note",
        ["1", "2", "3", "4", "5", "6", "7-1", "7-2", "8", "9-1", "9-2", "10", "11", "12-1", "12-2", "13", "14", "15"],
        {"10"},  # mislabeled 縦書き in Set A JSON; visually 2-line horizontal paragraph
    ),
    (
        "sugiyamako-07-0090",
        "1976-01-17",
        "horizontal Kyoyobuho Extra bulletin with punch holes, show-through & red note",
        ["1", "2", "3", "4", "5", "6", "7", "8", "9", "10", "11"],
        set(),
    ),
]

MARKUP_RE = re.compile(r"［[^］]*］")
# Visually verified minor annotator typos in Set A JSON (exact line replacement)
LINE_FIXES = {
    ("sugiyamako-05-0064", "仙台市民救援会（準）より東北大堂の先生方への呼びかけ"): (
        "仙台市民救援会（準）より東北大学の先生方への呼びかけ"
    ),
    ("sugiyamako-06-0049", "46-11-2"): "46-7-2",
    ("sugiyamako-05-0070", "40-12-15"): "44-12-15",
}


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def clean_line(text: str, pair_id: str) -> str:
    s = MARKUP_RE.sub("", text)
    s = unicodedata.normalize("NFC", s).strip()
    if (pair_id, s) in LINE_FIXES:
        s = LINE_FIXES[(pair_id, s)]
    return s


def extract_page_text(j: dict, pair_id: str, block_order: list[str], horiz_override: set[str]) -> tuple[str, int]:
    by_id = {str(b["ID"]): b for b in j["ブロックリスト"]}
    missing = [bid for bid in block_order if bid not in by_id]
    if missing:
        raise ValueError(f"{pair_id}: missing block IDs {missing} (have {sorted(by_id)})")
    extra = [bid for bid in by_id if bid not in block_order]
    if extra:
        raise ValueError(f"{pair_id}: unlisted block IDs {extra}")

    out_lines: list[str] = []
    for bid in block_order:
        blk = by_id[bid]
        direction = "横書き" if bid in horiz_override else blk.get("書字方向", "横書き")
        lines = list(blk.get("行リスト", []))
        if direction == "縦書き":
            # Right-to-left columns, top-to-bottom within tied column
            lines.sort(key=lambda ln: (-(ln["x"] + ln["w"] / 2.0), ln["y"]))
        else:
            # Top-to-bottom rows, left-to-right within tied row
            lines.sort(key=lambda ln: (ln["y"] + ln["h"] / 2.0, ln["x"]))
        for ln in lines:
            c = clean_line(ln["テキスト"], pair_id)
            if c:
                out_lines.append(c)
    text = "\n".join(out_lines)
    if "［" in text or "］" in text or "〓" in text:
        raise ValueError(f"{pair_id}: residual markup or unreadable marker in text")
    return text, len(out_lines)


def stage(cache_dir: Path, out_dir: Path, stratum: str = STRATUM) -> list[dict]:
    meta_path = cache_dir / "metadata.csv"
    ann_zip = cache_dir / "annotations.zip"
    img_dir = cache_dir / "selected_images"

    with meta_path.open(encoding="utf-8-sig") as f:
        meta = {r["pair_id"]: r for r in csv.DictReader(f)}

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    with zipfile.ZipFile(ann_zip) as zf:
        for pair_id, doc_date, desc, block_order, horiz_override in SELECTED_PAGES:
            m = meta[pair_id]
            src_img = img_dir / m["image_filename"]
            raw_bytes = src_img.read_bytes()
            actual_sha = sha256_bytes(raw_bytes)
            if actual_sha != m["image_sha256"]:
                raise SystemExit(
                    f"SHA-256 mismatch for {pair_id}: got {actual_sha}, expected {m['image_sha256']}"
                )

            j = json.loads(zf.read(m["annotation_path"]).decode("utf-8"))
            text, n_lines = extract_page_text(j, pair_id, block_order, horiz_override)
            truth_bytes = (text + "\n").encode("utf-8")

            with Image.open(io.BytesIO(raw_bytes)) as im:
                im = im.convert("RGB")
                im.thumbnail((MAX_LONG_EDGE, MAX_LONG_EDGE), Image.Resampling.LANCZOS)
                w, h = im.size
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
                jpg_bytes = buf.getvalue()

            page_id = pair_id
            img_name = f"{SOURCE}__{page_id}.jpg"
            txt_name = f"{SOURCE}__{page_id}.txt"
            (pages_dir / img_name).write_bytes(jpg_bytes)
            (pages_dir / txt_name).write_bytes(truth_bytes)

            rows.append({
                "stratum": stratum,
                "source": SOURCE,
                "page_id": page_id,
                "language": "Japanese",
                "script": "Jpan",
                "doc_type": "mixed",
                "kind": f"Postwar Japanese archival ephemera ({desc})",
                "document_date": doc_date,
                "era": "Postwar Japan (1969–1976 student movement & university ephemera)",
                "collection": "Tohoku University Archives — Koichi Sugiyama Collection (Zenodo 25528414 v1.2.0 Set A).",
                "source_work": f"Tohoku University Archives {pair_id} — {desc}",
                "source_filename": m["image_filename"],
                "source_page": f"{pair_id} ({m['image_path']})",
                "publication_city": "Sendai",
                "publication_country": "Japan",
                "image_url": f"{EDITION_URL}/files/images.zip/content#{m['image_path']}",
                "item_url": m["touda_record_url"] or EDITION_URL,
                "reference_url": f"{EDITION_URL}/files/annotations.zip/content#{m['annotation_path']}",
                "edition_url": EDITION_URL,
                "doi_url": DOI_URL,
                "licence": LICENCE,
                "licence_permits_images": False,
                "publish_image": False,
                "gt_origin": "external-human-unreviewed",
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": w,
                "height": h,
                "image_sha256": sha256_bytes(jpg_bytes),
                "source_image_sha256": actual_sha,
                "truth_sha256": sha256_bytes(truth_bytes),
                "truth_chars": len(text),
                "truth_lines": n_lines,
                "tier4_track": "forms-mixed-ephemera",
            })

    pairs_path = out_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--stratum", default=STRATUM)
    args = ap.parse_args()
    rows = stage(args.cache_dir, args.out_dir, stratum=args.stratum)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(f"Staged {len(rows)} pages ({total_lines} lines, {total_chars} chars) -> {args.out_dir}")
    for r in rows:
        print(f"  {r['page_id']:20s} {r['width']}x{r['height']} lines={r['truth_lines']:2d} chars={r['truth_chars']:4d}  {r['document_date']}")


if __name__ == "__main__":
    main()
