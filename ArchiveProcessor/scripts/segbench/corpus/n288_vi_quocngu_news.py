#!/usr/bin/env python3
"""Deterministic builder for N288: Vietnamese historical multi-column newspapers (Quoc ngu, 1929-1936).

Source:
  Hugging Face dataset `GiangLuu/historical-vietnamese-newspaper-ocr`
  (created 2026-12-24, CC BY-NC 4.0 project contributions; scans courtesy of
  Huynh Chieu Dang, *Quan Ven Duong - Kho Sach Xua*, permission by email for
  non-commercial study/research).
  - *Phong Hoa* (Hanoi, 3-column satirical/literary weekly, 1932-1936): 10 pages
  - *Phu Nu Tan Van* (Saigon, 2-column women's weekly, 1929-1934): 10 pages

Selection rule:
  Strictly clean pages only (zero `[...]` unreadable markers and zero
  `[reconstructed]` brackets), distinct issue numbers, preferring the release's
  `test` split topped up with crisp high-resolution `dev` pages to form a
  balanced 10 + 10 = 20 page stratum spanning 1929-1936.

Requires `pyarrow` and `Pillow` (e.g. `uv run --no-project --with pyarrow --with pillow python3 ...`).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import unicodedata
from pathlib import Path

import pyarrow.parquet as pq
from PIL import Image

DATASET_REPO = "GiangLuu/historical-vietnamese-newspaper-ocr"
DATASET_URL = f"https://huggingface.co/datasets/{DATASET_REPO}"

PINNED_SHA256 = {
    "dev.parquet": "23a0dbb0ff6a2a05f8a7e23a5f18143dcfdeb453dbb59650a3047a10a0f5224c",
    "test.parquet": "cff62aedefecd152e710706d2caf0870a75bec36c3dad9e6764165be9ecd513f",
}

SELECTED_IDS = [
    # Phong Hoa (Hanoi, 1932-1936, 10 pages: 5 test + 5 dev)
    "PH_001_p010",
    "PH_045_p002",
    "PH_048_p008",
    "PH_063_p007",
    "PH_080_p006",
    "PH_097_p009",
    "PH_122_p008",
    "PH_170_p010",
    "PH_185_p002",
    "PH_186_p004",
    # Phu Nu Tan Van (Saigon, 1929-1934, 10 pages: 7 test + 3 dev)
    "PNTV_020_p002_R",
    "PNTV_028_p012_L",
    "PNTV_059_p013_L",
    "PNTV_061_p017",
    "PNTV_091_p008_L",
    "PNTV_100_p015_R",
    "PNTV_168_p014_R",
    "PNTV_219_p014",
    "PNTV_223_p008_R",
    "PNTV_255_p011_R",
]

MAX_LONG_EDGE = 2400
JPEG_QUALITY = 90

SOURCE_COLLECTIONS = {
    "Phong Hóa": {
        "source": "vi-phong-hoa-giangluu",
        "city": "Hanoi",
        "url": "http://ndclnh-mytho-usa.org/Tuan%20Bao%20Phong%20Hoa.htm",
    },
    "Phụ Nữ Tân Văn": {
        "source": "vi-phu-nu-tan-van-giangluu",
        "city": "Saigon",
        "url": "http://ndclnh-mytho-usa.org/phu_nu_tan_van.htm",
    },
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def normalize_truth(raw: str) -> str:
    text = unicodedata.normalize("NFC", raw or "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip(" \t") for line in text.split("\n")]
    return "\n".join(lines).strip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--raw-dir",
        type=Path,
        default=Path.home() / "Library/Caches/ArchiveSuiteRehearsal/vi-type-quocngu-news/raw",
    )
    ap.add_argument(
        "--out-dir",
        type=Path,
        default=Path.home() / "Models/archive-suite/bench-corpus/extension-v1/kept/N288",
    )
    args = ap.parse_args()

    for fn, expected in PINNED_SHA256.items():
        p = args.raw_dir / fn
        if not p.exists():
            raise FileNotFoundError(f"Missing raw file: {p}")
        got = sha256_file(p)
        if got != expected:
            raise ValueError(f"SHA-256 mismatch for {fn}: expected {expected}, got {got}")

    want = set(SELECTED_IDS)
    records: dict[str, dict] = {}
    for split in ("dev", "test"):
        table = pq.read_table(args.raw_dir / f"{split}.parquet")
        for i in range(table.num_rows):
            image_id = table.column("image_id")[i].as_py()
            if image_id not in want:
                continue
            if image_id in records:
                raise ValueError(f"Duplicate image_id {image_id}")
            img_obj = table.column("image")[i].as_py()
            img_bytes = img_obj["bytes"] if isinstance(img_obj, dict) else img_obj
            records[image_id] = {
                "split": split,
                "image_bytes": img_bytes,
                "text": table.column("text")[i].as_py(),
                "newspaper": table.column("newspaper")[i].as_py(),
                "year": int(table.column("year")[i].as_py()),
                "issue_number": int(table.column("issue_number")[i].as_py()),
                "pdf_page_number": int(table.column("pdf_page_number")[i].as_py()),
                "crop_side": str(table.column("crop_side")[i].as_py()),
                "orig_width": int(table.column("width")[i].as_py()),
                "orig_height": int(table.column("height")[i].as_py()),
            }

    missing = sorted(want - set(records))
    if missing:
        raise ValueError(f"Missing selected IDs: {missing}")

    # Enforce distinct (newspaper, issue_number)
    seen_issues = set()
    for pid in SELECTED_IDS:
        rec = records[pid]
        key = (rec["newspaper"], rec["issue_number"])
        if key in seen_issues:
            raise ValueError(f"Duplicate (newspaper, issue): {key}")
        seen_issues.add(key)

    pages_dir = args.out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    pairs = []
    total_chars = 0
    for pid in SELECTED_IDS:
        rec = records[pid]
        truth = normalize_truth(rec["text"])
        if "[...]" in truth:
            raise ValueError(f"{pid} contains '[...]' marker")
        if re.search(r"\[[^\]]+\]", truth):
            raise ValueError(f"{pid} contains bracketed reconstruction marker")
        if len(truth.strip()) < 500:
            raise ValueError(f"{pid} too short: {len(truth)} chars")

        src_sha = sha256_bytes(rec["image_bytes"])
        im = Image.open(io.BytesIO(rec["image_bytes"])).convert("RGB")
        if max(im.size) > MAX_LONG_EDGE:
            im.thumbnail((MAX_LONG_EDGE, MAX_LONG_EDGE), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        im.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
        jpg_bytes = buf.getvalue()
        img_sha = sha256_bytes(jpg_bytes)
        txt_bytes = truth.encode("utf-8")
        txt_sha = sha256_bytes(txt_bytes)

        page_id = pid.lower()
        img_path = pages_dir / f"{page_id}.jpg"
        txt_path = pages_dir / f"{page_id}.txt"
        img_path.write_bytes(jpg_bytes)
        txt_path.write_bytes(txt_bytes)

        paper = rec["newspaper"]
        meta = SOURCE_COLLECTIONS[paper]
        total_chars += len(truth)
        pairs.append(
            {
                "stratum": "N288",
                "page_id": page_id,
                "source": meta["source"],
                "language": "Vietnamese",
                "script": "Latn",
                "track": "depth",
                "era": f"{rec['year']} CE",
                "era_bucket": "1850_1950",
                "newspaper": paper,
                "publication_city": meta["city"],
                "publication_country": "Vietnam",
                "issue_number": rec["issue_number"],
                "pdf_page_number": rec["pdf_page_number"],
                "crop_side": rec["crop_side"],
                "source_split": rec["split"],
                "kind": f"Printed multi-column newspaper ({paper}, #{rec['issue_number']}, {rec['year']})",
                "collection": f"{DATASET_REPO} (scans courtesy of Huỳnh Chiếu Đẳng, Quán Ven Đường – Kho Sách Xưa)",
                "host": "huggingface.co",
                "item_url": meta["url"],
                "image_url": f"{DATASET_URL}/resolve/main/{rec['split']}.parquet",
                "reference_url": DATASET_URL,
                "licence": "Project contributions CC BY-NC 4.0 (GiangLuu/historical-vietnamese-newspaper-ocr); scans shared by email permission from Huỳnh Chiếu Đẳng for non-commercial study/research. Research holdout only (publish_image: false).",
                "licence_permits_images": False,
                "publish_image": False,
                "material": "paper",
                "gt_origin": "external-human-verified",
                "contamination": "Released 2026-12-24 on Hugging Face (post-cutoff for existing VLM checkpoints). Scans from Quán Ven Đường – Kho Sách Xưa; not a CHURRO-DS source.",
                "convention": "Single printed page (or cropped single-page side) of early-mid 20c Vietnamese Quốc ngữ multi-column newspaper (*Phong Hóa* 1932–1936, 3-column Hanoi weekly; *Phụ Nữ Tân Văn* 1929–1934, 2-column Saigon weekly). Manually reviewed by a Vietnamese-speaking annotator preserving historical spelling, diacritics, printed hyphens, punctuation, capitalization, headings, captions, and advertisements in reading order. Strictly clean subset: zero `[...]` unreadable markers and zero `[reconstructed]` brackets. NFC-normalized UTF-8; trailing line spaces stripped. Images capped at 2400px long edge (LANCZOS, JPEG q=90).",
                "width": im.width,
                "height": im.height,
                "orig_width": rec["orig_width"],
                "orig_height": rec["orig_height"],
                "image_file": f"pages/{page_id}.jpg",
                "truth_file": f"pages/{page_id}.txt",
                "image_sha256": img_sha,
                "source_image_sha256": src_sha,
                "truth_sha256": txt_sha,
                "truth_chars": len(truth),
                "truth_lines": truth.count("\n"),
            }
        )

    sp_path = args.out_dir / "source-pairs.jsonl"
    sp_text = "\n".join(json.dumps(p, ensure_ascii=False, sort_keys=True) for p in pairs) + "\n"
    sp_path.write_text(sp_text, encoding="utf-8")
    sp_sha = sha256_bytes(sp_text.encode("utf-8"))
    print(f"Wrote {len(pairs)} pages ({total_chars} chars) to {args.out_dir}")
    print(f"source-pairs.jsonl sha256: {sp_sha}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
