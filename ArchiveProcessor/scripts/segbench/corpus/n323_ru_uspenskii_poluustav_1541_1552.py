#!/usr/bin/env python3
"""Stage N323: 16th-century Muscovite poluustav (semi-uncial) — Velikie Minei Chetii, Uspenskii spisok (1541–1552).

Source:
  Hugging Face dataset `wjbmattingly/wjbmattingly-old-church-slavonic-mixed` (auto-gated, accessed
  2026-12-25 via authenticated owner account). Underlying manuscripts: State Historical Museum
  (GIM, Moscow), Synodal collection, *Velikie Minei Chetii* (Metropolitan Macarius's Great
  Menaion Reader), Uspenskii spisok, 1541–1552:
    - Sin. 992 (March volume, `Usp_Maerz_Sin_992`)
    - Sin. 994 (May volume, `Usp_Mai_Sin_994`)
    - Sin. 995 (June volume, `Usp_Juni_Sin_995`)

Selection (12 clean, visually verified spreads out of 14 Uspenskii spisok files in cache):
  - Sin. 992 (March): 3 spreads (05/594, 10/621 [blank verso + 2-col recto], 18/768)
  - Sin. 994 (May):   5 spreads (01/878, 02/111, 03/893, 09/930, 13/919)
  - Sin. 995 (June):  4 spreads (11/313, 14/677, 17/717, 19/515)
  Excluded:
    - `08_Usp_Mai_Sin_994-0529`: visually verified 4-column spread, but `.txt` covers only the
      right page (90 lines, starting at top of col 3).
    - `15_Usp_Mai_Sin_994-0272`: contains 3 mid-line `¬` artifacts (not needed for 12-page draw).
  All non-Uspenskii files in the mixed cache (Codex Suprasliensis, 11c Katechesen, etc.) are
  excluded so this stratum stays a coherent 16th-century Muscovite poluustav cohort.

Images:
  Unmodified 3999x2250 RGB JPEG landscape spreads copied verbatim from the click-through cache.
  Marked `publish_image: false` (gated HF source; faint archival/digital stamp on blank areas).

Truth:
  Diplomatic historical-Cyrillic Unicode transcriptions preserving Church Slavonic graphemes
  (ꙗ, ꙋ, ѣ, ѧ, ѫ, ѡ, ѕ, ї, ѿ), combining titlos/superscripts, and kendema (`̏` U+030F).
  Cleaned strictly of CRLF line endings, trailing whitespace, and editorial line-break markers
  (`¬` U+00AC at end of line, not inked in the manuscript). Kept conservatively at Tier 2
  (`external-human-unreviewed`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import shutil
from typing import Any

from PIL import Image

STRATUM = "N323"
SOURCE = "hf-wjbmattingly-vmc-uspenskii-poluustav-1541-1552"
CACHE_DEFAULT = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/ru-wjbmattingly-ocs-poluustav"
)
ITEM_URL = "https://huggingface.co/datasets/wjbmattingly/wjbmattingly-old-church-slavonic-mixed"
LICENCE = (
    "Hugging Face auto-gated dataset (underlying manuscripts: State Historical Museum GIM "
    "Sin. 992/994/995, 1541-1552; publish_image=false)"
)

# (page_id, cache_stem, shelfmark, month_label, scan_no, layout_note)
SPREADS: list[tuple[str, str, str, str, str, str]] = [
    ("sin994_0878", "01_Usp_Mai_Sin_994-0878",   "GIM Sin. 994", "May",   "0878", "4-col open spread (ascetic/monastic homily)"),
    ("sin994_0111", "02_Usp_Mai_Sin_994-0111",   "GIM Sin. 994", "May",   "0111", "4-col open spread (theological homily)"),
    ("sin994_0893", "03_Usp_Mai_Sin_994-0893",   "GIM Sin. 994", "May",   "0893", "4-col open spread (ascetic/monastic homily)"),
    ("sin992_0594", "05_Usp_Maerz_Sin_992-0594", "GIM Sin. 992", "March", "0594", "4-col open spread (short col 2 end of chapter + Annunciation homily)"),
    ("sin994_0930", "09_Usp_Mai_Sin_994-0930",   "GIM Sin. 994", "May",   "0930", "4-col open spread (ascetic/monastic homily)"),
    ("sin992_0621", "10_Usp_Maerz_Sin_992-0621", "GIM Sin. 992", "March", "0621", "blank verso + 2-col recto (Gregory of Nyssa homily on the Annunciation)"),
    ("sin995_0313", "11_Usp_Juni_Sin_995-0313",  "GIM Sin. 995", "June",  "0313", "4-col open spread (patristic commentary/homily)"),
    ("sin994_0919", "13_Usp_Mai_Sin_994-0919",   "GIM Sin. 994", "May",   "0919", "4-col open spread (ascetic/monastic homily)"),
    ("sin995_0677", "14_Usp_Juni_Sin_995-0677",  "GIM Sin. 995", "June",  "0677", "4-col open spread (commentary on Galatians)"),
    ("sin995_0717", "17_Usp_Juni_Sin_995-0717",  "GIM Sin. 995", "June",  "0717", "4-col open spread (commentary on Colossians)"),
    ("sin992_0768", "18_Usp_Maerz_Sin_992-0768", "GIM Sin. 992", "March", "0768", "4-col open spread (hagiography/vision narrative)"),
    ("sin995_0515", "19_Usp_Juni_Sin_995-0515",  "GIM Sin. 995", "June",  "0515", "4-col open spread (Chrysostom commentary on Acts)"),
]


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _clean_truth(raw: str, stem: str) -> str:
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    out_lines: list[str] = []
    for line in text.split("\n"):
        cleaned = line.rstrip()
        if cleaned.endswith("¬"):
            cleaned = cleaned[:-1].rstrip()
        if "¬" in cleaned:
            raise ValueError(f"Unexpected mid-line U+00AC in {stem}: {cleaned!r}")
        if cleaned:
            out_lines.append(cleaned)
    return "\n".join(out_lines) + "\n"


def stage(cache_dir: pathlib.Path, out_dir: pathlib.Path) -> list[dict[str, Any]]:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []

    for idx, (page_id, stem, shelfmark, month_label, scan_no, layout_note) in enumerate(SPREADS, start=1):
        src_img = cache_dir / f"{stem}.jpg"
        src_txt = cache_dir / f"{stem}.txt"
        if not src_img.is_file():
            raise FileNotFoundError(f"Missing cached image: {src_img}")
        if not src_txt.is_file():
            raise FileNotFoundError(f"Missing cached text: {src_txt}")

        dst_img = pages_dir / f"{SOURCE}__{page_id}.jpg"
        dst_txt = pages_dir / f"{SOURCE}__{page_id}.txt"
        shutil.copyfile(src_img, dst_img)

        img_bytes = dst_img.read_bytes()
        with Image.open(dst_img) as im:
            width, height = im.size

        raw_txt = src_txt.read_text(encoding="utf-8")
        cleaned_txt = _clean_truth(raw_txt, stem)
        txt_bytes = cleaned_txt.encode("utf-8")
        dst_txt.write_bytes(txt_bytes)

        rows.append(
            {
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "source_page": idx,
                "shelfmark": shelfmark,
                "scan_no": scan_no,
                "collection": f"State Historical Museum (GIM, Moscow), {shelfmark} (Velikie Minei Chetii, Uspenskii spisok, {month_label})",
                "kind": "16th-century Muscovite poluustav (semi-uncial) manuscript codex spread",
                "language": "Church Slavonic / Middle Russian",
                "script": "Cyrs",
                "era": "1541-1552",
                "convention": "diplomatic-historical-cyrillic-unicode",
                "gt_origin": "external-human-unreviewed",
                "contamination": "low",
                "licence": LICENCE,
                "licence_permits_images": False,
                "publish_image": False,
                "edition_url": ITEM_URL,
                "item_url": ITEM_URL,
                "image_url": ITEM_URL,
                "reference_url": ITEM_URL,
                "reference_title": f"Velikie Minei Chetii, Uspenskii spisok, {shelfmark} ({month_label}), scan {scan_no} — {layout_note}",
                "width": width,
                "height": height,
                "image_sha256": _sha256_bytes(img_bytes),
                "truth_sha256": _sha256_bytes(txt_bytes),
                "truth_chars": len(cleaned_txt),
                "truth_lines": len(cleaned_txt.splitlines()),
            }
        )

    pairs_path = out_dir / "source-pairs.jsonl"
    pairs_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)
    pairs_path.write_text(pairs_text, encoding="utf-8")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", type=pathlib.Path, default=CACHE_DEFAULT)
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    rows = stage(args.cache_dir, args.out_dir)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    print(f"Staged {len(rows)} pages for {STRATUM} ({total_chars} chars, {total_lines} lines) -> {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
