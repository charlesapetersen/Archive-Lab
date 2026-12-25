#!/usr/bin/env python3
"""Stage 13 Qing-dynasty semi-cursive & cursive letter leaves (N349).

Slot: `zh-hw-xingshu` (Tier 1.a, Chinese, `Hant`, handwriting, Qing dynasty).

Sources:
  - National Palace Museum (Taipei) Open Data (CC BY 4.0) high-resolution
    (300 ppi, 2290x3056 / 3056x2290 px) RGB JPEG scans and institutional
    human-curated transcriptions (釋文), archived as bookget-py PDFs on
    Wikimedia Commons (`Category:清人尺牘`).
  - 13 clean single-leaf letter sheets across 8 distinct Qing authors:
    Jiang Biao (江標, 行書), Lu Runxiang (陸潤庠, 草書 / 行草書),
    Peng Yulin (彭玉麐, 行草書), Wang Boxin (王柏心, 行草書),
    Wang Shizhen (王士禎, 草書), Xiao Mu (蕭穆, 行書 / 草書),
    Zeng Guoquan (曾國荃, 行書), Zhang Zhiwan (張之萬, 行楷書).

Image cropping policy:
  - Crop tightly to the historical letter sheet only, removing modern
    museum accession plaques, label stickers, and Kodak color charts.

GT normalization policy (original-script Traditional Chinese Hant Unicode):
  - Transcriptions are extracted deterministically from each PDF's embedded
    National Palace Museum `釋文（各記錄）` field.
  - For the three two-leaf letters (`npm_lu_runxiang_782`, `npm_wang_boxin_457`,
    `npm_zeng_guoquan_094`), the exact PDF transcription string is asserted to
    equal `part_a + part_b` (after whitespace normalization) split at the
    visually verified leaf boundary.
  - Inline editorial bracket notes `(小字注)` and `(以上二箋。上下缺。所言為一事)`
    are stripped; all original characters and punctuation from NPM's `釋文`
    are preserved in NFC Unicode.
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

STRATUM = "N349"
SOURCE = "npm-taipei-qing-chidu"
DEFAULT_RAW_IMGS = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/tmp-zh-npm-qing/imgs"
DEFAULT_RAW_PDFS = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/zh-npm-qing-letters"
DEFAULT_OUT = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n349-stage"

LICENCE = (
    "CC BY 4.0 — National Palace Museum, Taipei Open Data (書畫類, "
    "archived via bookget-py on Wikimedia Commons Category:清人尺牘). "
    "Institutional human-curated 釋文 transcriptions."
)

# (page_id, pdf_stem, img_name, object_no, author, script_style,
#  crop_ltrb_frac, split_mode, split_marker)
# split_mode: "full" | "prefix" | "suffix"
# For two-leaf PDFs, split_marker is the exact substring starting leaf B.
PAGES: list[tuple[str, str, str, str, str, str, tuple[float, float, float, float], str, str | None]] = [
    (
        "p01_jiang_biao_464",
        "npm_jiang_biao_464",
        "img-000.png",
        "購書000464N000000000",
        "江標 (Jiang Biao)",
        "行書 (semi-cursive)",
        (0.115, 0.055, 0.725, 0.875),
        "full",
        None,
    ),
    (
        "p02_lu_runxiang_780",
        "npm_lu_runxiang_780",
        "img-000.png",
        "購書000780N000000000",
        "陸潤庠 (Lu Runxiang)",
        "草書 (cursive)",
        (0.145, 0.085, 0.775, 0.895),
        "full",
        None,
    ),
    (
        "p03_lu_runxiang_782a",
        "npm_lu_runxiang_782",
        "img-000.png",
        "購書000782N000000000",
        "陸潤庠 (Lu Runxiang)",
        "行草書 (semi-cursive/cursive)",
        (0.195, 0.050, 0.825, 0.870),
        "prefix",
        "書局恐在裁撤之列。",
    ),
    (
        "p04_lu_runxiang_782b",
        "npm_lu_runxiang_782",
        "img-001.png",
        "購書000782N000000000",
        "陸潤庠 (Lu Runxiang)",
        "行草書 (semi-cursive/cursive)",
        (0.065, 0.085, 0.700, 0.855),
        "suffix",
        "書局恐在裁撤之列。",
    ),
    (
        "p05_peng_yulin_186",
        "npm_peng_yulin_186",
        "img-000.png",
        "購書000186N000000000",
        "彭玉麐 (Peng Yulin)",
        "行草書 (semi-cursive/cursive)",
        (0.095, 0.080, 0.925, 0.855),
        "full",
        None,
    ),
    (
        "p06_wang_boxin_457a",
        "npm_wang_boxin_457",
        "img-000.png",
        "購書000457N000000000",
        "王柏心 (Wang Boxin)",
        "行草書 (semi-cursive/cursive)",
        (0.105, 0.105, 0.765, 0.860),
        "prefix",
        "必樂受也。",
    ),
    (
        "p07_wang_boxin_457b",
        "npm_wang_boxin_457",
        "img-001.png",
        "購書000457N000000000",
        "王柏心 (Wang Boxin)",
        "行草書 (semi-cursive/cursive)",
        (0.240, 0.070, 0.850, 0.830),
        "suffix",
        "必樂受也。",
    ),
    (
        "p08_wang_shizhen_114",
        "npm_wang_shizhen_114",
        "img-000.png",
        "購書000114N000000000",
        "王士禎 (Wang Shizhen)",
        "草書 (cursive)",
        (0.200, 0.115, 0.870, 0.925),
        "full",
        None,
    ),
    (
        "p09_xiao_mu_194",
        "npm_xiao_mu_194",
        "img-000.png",
        "購書000194N000000000",
        "蕭穆 (Xiao Mu)",
        "行書 (semi-cursive)",
        (0.205, 0.045, 0.795, 0.805),
        "full",
        None,
    ),
    (
        "p10_xiao_mu_195",
        "npm_xiao_mu_195",
        "img-000.png",
        "購書000195N000000000",
        "蕭穆 (Xiao Mu)",
        "草書 (cursive)",
        (0.245, 0.110, 0.775, 0.815),
        "full",
        None,
    ),
    (
        "p11_zeng_guoquan_094a",
        "npm_zeng_guoquan_094",
        "img-000.png",
        "購書000094N000000000",
        "曾國荃 (Zeng Guoquan)",
        "行書 (semi-cursive)",
        (0.220, 0.085, 0.790, 0.845),
        "prefix",
        "柳營。",
    ),
    (
        "p12_zeng_guoquan_094b",
        "npm_zeng_guoquan_094",
        "img-001.png",
        "購書000094N000000000",
        "曾國荃 (Zeng Guoquan)",
        "行書 (semi-cursive)",
        (0.215, 0.085, 0.795, 0.835),
        "suffix",
        "柳營。",
    ),
    (
        "p13_zhang_zhiwan_903",
        "npm_zhang_zhiwan_903",
        "img-000.png",
        "購書000903N000000000",
        "張之萬 (Zhang Zhiwan)",
        "行楷書 (semi-cursive/regular)",
        (0.320, 0.145, 0.690, 0.770),
        "full",
        None,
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
    # Strip table header lines and object number line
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
    # Remove modern museum editorial parenthetical notes (keep actual letter text)
    raw = re.sub(r"（小字注）\s*。?", "", raw)
    raw = re.sub(r"（以上二箋[^）]*）", "", raw)
    raw = raw.replace("（", "").replace("）", "")
    raw = re.sub(r"\s+", "", raw)
    return unicodedata.normalize("NFC", raw)


def stage(raw_imgs: Path, raw_pdfs: Path, out_dir: Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pdf_trans_cache: dict[str, str] = {}
    pdf_sha_cache: dict[str, str] = {}
    records: list[dict] = []

    for pid, stem, img_name, obj_no, author, script_style, crop_frac, split_mode, split_marker in PAGES:
        pdf_path = raw_pdfs / f"{stem}.pdf"
        img_path = raw_imgs / stem / img_name
        if stem not in pdf_trans_cache:
            pdf_trans_cache[stem] = extract_pdf_transcription(pdf_path)
            pdf_sha_cache[stem] = sha256_file(pdf_path)
        full_gt = pdf_trans_cache[stem]

        if split_mode == "full":
            gt = full_gt
        elif split_mode == "prefix":
            assert split_marker and split_marker in full_gt, f"{split_marker!r} not in {full_gt!r}"
            gt = full_gt[: full_gt.index(split_marker)]
        elif split_mode == "suffix":
            assert split_marker and split_marker in full_gt, f"{split_marker!r} not in {full_gt!r}"
            gt = full_gt[full_gt.index(split_marker) :]
        else:
            raise ValueError(f"Unknown split_mode: {split_mode}")

        gt = gt.strip()
        assert len(gt) >= 20, f"GT too short for {pid}: {gt!r}"
        assert "□" not in gt, f"Missing-char placeholder in {pid}: {gt!r}"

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
            "source_pdf_sha256": pdf_sha_cache[stem],
            "object_number": obj_no,
            "author": author,
            "script_style": script_style,
            "split_mode": split_mode,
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

    sp_path = out_dir / "source-pairs.jsonl"
    with sp_path.open("w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    print(f"Staged {len(records)} pages to {out_dir}")
    total_chars = sum(r["text_chars"] for r in records)
    print(f"Total chars: {total_chars}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-imgs", type=Path, default=DEFAULT_RAW_IMGS)
    ap.add_argument("--raw-pdfs", type=Path, default=DEFAULT_RAW_PDFS)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    stage(args.raw_imgs, args.raw_pdfs, args.out)


if __name__ == "__main__":
    main()
