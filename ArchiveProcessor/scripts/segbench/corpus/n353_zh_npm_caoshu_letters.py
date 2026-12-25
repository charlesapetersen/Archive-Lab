#!/usr/bin/env python3
"""Stage 14 Ming/Qing grass-script & running-grass letter leaves (N353).

Slot: `zh-hw-caoshu-cursive` (Tier 1.a, Chinese, `Hant`, handwriting, 1600-1940).

Sources:
  - National Palace Museum (Taipei) Open Data (CC BY 4.0) high-resolution
    (300 ppi, 2290x3056 / 3056x2290 / 3058x2289 px) RGB JPEG scans and
    institutional human-curated transcriptions (釋文), archived as bookget-py
    PDFs on Wikimedia Commons.
  - Zero overlap with N349 (Qing semi-cursive/cursive letters).
  - 14 clean single-leaf archival private letters across Ming & Qing authors:
    10 pure `草書` (grass-script) leaves + 4 `行草書` (running-grass) leaves,
    including aged brown paper, bamboo-illustrated stationery, gold-flecked
    ruled paper, and bright magenta stationery.

Image cropping policy:
  - Crop tightly to the historical letter sheet only, removing modern
    museum accession plaques, label stickers, and Kodak color charts.

GT normalization policy (original-script Traditional Chinese Hant Unicode):
  - Transcriptions are extracted deterministically from each PDF's embedded
    National Palace Museum `釋文（各記錄）` field.
  - Inline editorial bracket notes `（小字）` are stripped; all original
    characters and punctuation from NPM's `釋文` are preserved in NFC Unicode.
  - Zero `□` missing-character placeholders allowed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

STRATUM = "N353"
SOURCE = "npm-taipei-caoshu-chidu"
DEFAULT_RAW_IMGS = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/tmp-zh-npm-caoshu/imgs"
DEFAULT_RAW_PDFS = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/zh-npm-caoshu-letters"
DEFAULT_OUT = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n353-stage"

LICENCE = (
    "CC BY 4.0 — National Palace Museum, Taipei Open Data (書畫類, "
    "archived via bookget-py on Wikimedia Commons). "
    "Institutional human-curated 釋文 transcriptions."
)

# (page_id, pdf_stem, img_name, object_no, author, dynasty, script_style, crop_ltrb_frac)
PAGES: list[tuple[str, str, str, str, str, str, str, tuple[float, float, float, float]]] = [
    (
        "p01_ming_anon_062",
        "npm_ming_anon_062",
        "img-000.jpg",
        "購書000062N000000000",
        "明人 (anonymous Ming)",
        "Ming",
        "草書 (cursive)",
        (0.240, 0.220, 0.755, 0.855),
    ),
    (
        "p02_ming_anon_064",
        "npm_ming_anon_064",
        "img-000.jpg",
        "購書000064N000000000",
        "明人 (anonymous Ming)",
        "Ming",
        "草書 (cursive)",
        (0.555, 0.215, 0.735, 0.800),
    ),
    (
        "p03_ming_anon_066",
        "npm_ming_anon_066",
        "img-000.jpg",
        "購書000066N000000000",
        "明人 (anonymous Ming)",
        "Ming",
        "草書 (cursive)",
        (0.335, 0.215, 0.695, 0.790),
    ),
    (
        "p04_ming_ruhan_052",
        "npm_ming_ruhan_052",
        "img-000.jpg",
        "購書000052N000000000",
        "□如翰 (Ming Ruhan)",
        "Ming",
        "草書 (cursive)",
        (0.260, 0.195, 0.765, 0.840),
    ),
    (
        "p05_ming_ruhan_053",
        "npm_ming_ruhan_053",
        "img-000.jpg",
        "購書000053N000000000",
        "□如翰 (Ming Ruhan)",
        "Ming",
        "草書 (cursive)",
        (0.305, 0.205, 0.705, 0.815),
    ),
    (
        "p06_qing_jiang_xizhe_151",
        "npm_qing_jiang_xizhe_151",
        "img-000.jpg",
        "購書000151N000000000",
        "姜希轍 (Jiang Xizhe)",
        "Qing",
        "草書 (cursive)",
        (0.050, 0.045, 0.675, 0.905),
    ),
    (
        "p07_qing_jiang_xizhe_152",
        "npm_qing_jiang_xizhe_152",
        "img-000.jpg",
        "購書000152N000000000",
        "姜希轍 (Jiang Xizhe)",
        "Qing",
        "草書 (cursive)",
        (0.345, 0.045, 0.940, 0.895),
    ),
    (
        "p08_qing_jiang_xizhe_153",
        "npm_qing_jiang_xizhe_153",
        "img-000.jpg",
        "購書000153N000000000",
        "姜希轍 (Jiang Xizhe)",
        "Qing",
        "草書 (cursive)",
        (0.500, 0.055, 0.905, 0.860),
    ),
    (
        "p09_qing_liao_lun_246",
        "npm_qing_liao_lun_246",
        "img-000.jpg",
        "購書000246N000000000",
        "廖綸 (Liao Lun)",
        "Qing",
        "草書 (cursive)",
        (0.155, 0.045, 0.720, 0.840),
    ),
    (
        "p10_qing_ma_yang_154",
        "npm_qing_ma_yang_154",
        "img-000.jpg",
        "購書000154N000000000",
        "馬陽 (Ma Yang)",
        "Qing",
        "草書 (cursive)",
        (0.500, 0.055, 0.880, 0.790),
    ),
    (
        "p11_ming_hu_zongdao_007",
        "npm_ming_hu_zongdao_007",
        "img-000.jpg",
        "購書000007N000000000",
        "胡宗道 (Hu Zongdao)",
        "Ming",
        "行草書 (semi-cursive/cursive)",
        (0.330, 0.145, 0.775, 0.815),
    ),
    (
        "p12_qing_liu_mingchuan_696",
        "npm_qing_liu_mingchuan_696",
        "img-000.jpg",
        "購書000696N000000000",
        "劉銘傳 (Liu Mingchuan)",
        "Qing",
        "行草書 (semi-cursive/cursive)",
        (0.140, 0.045, 0.774, 0.840),
    ),
    (
        "p13_qing_liu_bingzhang_173",
        "npm_qing_liu_bingzhang_173",
        "img-000.jpg",
        "購書000173N000000000",
        "劉秉璋 (Liu Bingzhang)",
        "Qing",
        "行草書 (semi-cursive/cursive)",
        (0.285, 0.055, 0.920, 0.895),
    ),
    (
        "p14_qing_hui_shiqi_258",
        "npm_qing_hui_shiqi_258",
        "img-000.jpg",
        "購書000258N000000000",
        "惠士奇 (Hui Shiqi)",
        "Qing",
        "行草書 (semi-cursive/cursive)",
        (0.215, 0.080, 0.880, 0.855),
    ),
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_pdf_transcription(pdf_path: Path) -> str:
    txt = subprocess.check_output(["pdftotext", str(pdf_path), "-"], text=True)
    idx = txt.find("釋文（各記錄）")
    if idx == -1:
        raise ValueError(f"Missing 釋文（各記錄） in {pdf_path}")
    end = txt.find("授權與引用", idx)
    block = txt[idx:end] if end != -1 else txt[idx:]
    lines = [l.strip() for l in block.splitlines() if l.strip()]
    body_lines: list[str] = []
    started = False
    for line in lines:
        if re.match(r"^(?:購書|故書)\s*\d+N\d+$", line):
            started = True
            continue
        if not started:
            continue
        if line in {"i", "I"}:
            continue
        body_lines.append(line)
    if not body_lines:
        raise ValueError(f"Empty 釋文 body in {pdf_path}")
    raw = "".join(body_lines)
    raw = re.sub(r"（小字注）\s*。?", "", raw)
    raw = re.sub(r"（小字）\s*。?", "", raw)
    raw = raw.replace("（", "").replace("）", "")
    raw = re.sub(r"\s+", "", raw)
    return unicodedata.normalize("NFC", raw)


def stage(raw_imgs: Path, raw_pdfs: Path, out_dir: Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    records: list[dict] = []

    for pid, stem, img_name, obj_no, author, dynasty, script_style, crop_frac in PAGES:
        pdf_path = raw_pdfs / f"{stem}.pdf"
        img_path = raw_imgs / stem / img_name
        gt = extract_pdf_transcription(pdf_path)
        pdf_sha = sha256_file(pdf_path)

        gt = gt.strip()
        assert len(gt) >= 20, f"GT too short for {pid}: {gt!r}"
        assert "□" not in gt, f"Missing-char placeholder in {pid}: {gt!r}"
        assert "（" not in gt and "）" not in gt, f"Unstripped paren in {pid}: {gt!r}"

        im = Image.open(img_path).convert("RGB")
        w, h = im.size
        l, t, r, b = crop_frac
        box = (int(round(l * w)), int(round(t * h)), int(round(r * w)), int(round(b * h)))
        cropped = im.crop(box)

        base = f"{SOURCE}__{pid}"
        out_png = pages_dir / f"{base}.png"
        out_txt = pages_dir / f"{base}.txt"
        cropped.save(out_png, format="PNG", optimize=True)
        out_txt.write_text(gt + "\n", encoding="utf-8")

        records.append({
            "stratum": STRATUM,
            "page_id": pid,
            "source": SOURCE,
            "source_pdf": f"{stem}.pdf",
            "source_pdf_sha256": pdf_sha,
            "object_number": obj_no,
            "author": author,
            "dynasty": dynasty,
            "script_style": script_style,
            "crop_box_px": list(box),
            "image": f"pages/{out_png.name}",
            "image_sha256": sha256_file(out_png),
            "image_width": cropped.width,
            "image_height": cropped.height,
            "text": f"pages/{out_txt.name}",
            "text_sha256": sha256_file(out_txt),
            "text_chars": len(gt),
            "licence": LICENCE,
            "publish_image": True,
            "gt_tier": "external-human-unreviewed",
        })
        print(f"staged {pid}: {cropped.width}x{cropped.height}px, {len(gt)} chars ({dynasty}, {script_style})")

    sp_path = out_dir / "source-pairs.jsonl"
    with sp_path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    total_chars = sum(r["text_chars"] for r in records)
    print(f"Wrote {len(records)} pages ({total_chars} chars) and {sp_path.name} to {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-imgs", type=Path, default=DEFAULT_RAW_IMGS)
    ap.add_argument("--raw-pdfs", type=Path, default=DEFAULT_RAW_PDFS)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    stage(args.raw_imgs, args.raw_pdfs, args.out)


if __name__ == "__main__":
    main()
