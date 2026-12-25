#!/usr/bin/env python3
"""Stage 15 Song-dynasty semi-cursive, cursive & running-regular letter leaves (N354).

Slot: `zh-hw-song-letters-chidu` (Tier 1.a, Chinese, `Hant`, handwriting, 960-1279 CE).

Sources:
  - National Palace Museum (Taipei) Open Data (CC BY 4.0) high-resolution
    (300 ppi, 3058x2289 px) RGB JPEG scans and institutional human-curated
    transcriptions (釋文), archived as bookget-py PDFs on Wikimedia Commons:
      * `Category:宋賢牋牘` (`NPM-故書000241 宋賢牋牘 冊.pdf`, 20p)
      * `Category:宋人牋牘` (`NPM-故書000248 宋人牋牘 冊.pdf`, 27p)
  - 15 clean single-leaf letter sheets across 10 distinct Song authors:
      Su Shi (蘇軾, 行書, 2 sheets), Xue Shaopeng (薛紹彭, 草書),
      Ye Mengding (葉夢鼎, 行書, 2-leaf letter), Chen Cun (陳存, 行書, 2-leaf letter),
      Xu Xuan (徐鉉, 行書), Mi Fu (米芾, 行書), Shen Liao (沈遼, 行書, 2 letters),
      Sun Di (孫覿, 行書), Zhang Xiaobo (張孝伯, 行楷書, 2-leaf letter),
      Huo Duanyou (霍端友, 行書).
  - Skipped items with missing-character placeholders (`□`):
      Cheng Yuanfeng (`故書000241N000000003`), Su Shi (`故書000248N000000003`),
      Lü Gongchuo (`故書000248N000000009`), and duplicate/older photographs or
      standalone colophons (`241/img-001`, `003`, `004`; `248/img-002`, `007`,
      `010`, `011`, `012`).

Image cropping policy:
  - Crop tightly to the historical letter sheet only, removing album mounts,
    external title slips, adjacent colophons, museum accession plaques, and
    Kodak color charts.

GT normalization policy (original-script Traditional Chinese Hant Unicode):
  - Transcriptions are extracted deterministically from each PDF's embedded
    National Palace Museum `釋文（各記錄）` field via `pdftotext`.
  - For the three two-leaf letters (`ye_mengding_241_04`, `chen_cun_241_10`,
    `zhang_xiaobo_248_10`), the exact PDF transcription string is asserted to
    equal `part_a + part_b` split at the visually verified leaf boundary.
  - All original characters and punctuation from NPM's `釋文` are preserved
    in NFC Unicode with whitespace stripped.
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

STRATUM = "N354"
SOURCE = "npm-taipei-song-chidu"
DEFAULT_RAW_IMGS = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/tmp-zh-npm-song/imgs"
DEFAULT_RAW_PDFS = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/zh-npm-song-letters"
DEFAULT_OUT = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-n354-stage"

LICENCE = (
    "CC BY 4.0 — National Palace Museum, Taipei Open Data (書畫類, "
    "archived via bookget-py on Wikimedia Commons Category:宋賢牋牘 & "
    "Category:宋人牋牘). Institutional human-curated 釋文 transcriptions."
)

# (page_id, pdf_name, album_dir, img_name, object_no, author, script_style,
#  crop_ltrb_frac, split_mode, split_marker)
PAGES: list[tuple[str, str, str, str, str, str, str, tuple[float, float, float, float], str, str | None]] = [
    (
        "p01_su_shi_241_01",
        "npm_song_000241_xian_jiandu.pdf",
        "241",
        "img-000.png",
        "故書000241N000000001",
        "蘇軾 (Su Shi)",
        "行書 (semi-cursive)",
        (0.280, 0.145, 0.720, 0.760),
        "full",
        None,
    ),
    (
        "p02_xue_shaopeng_241_02",
        "npm_song_000241_xian_jiandu.pdf",
        "241",
        "img-002.png",
        "故書000241N000000002",
        "薛紹彭 (Xue Shaopeng)",
        "草書 (cursive)",
        (0.240, 0.140, 0.760, 0.770),
        "full",
        None,
    ),
    (
        "p03_ye_mengding_241_04a",
        "npm_song_000241_xian_jiandu.pdf",
        "241",
        "img-006.png",
        "故書000241N000000004",
        "葉夢鼎 (Ye Mengding)",
        "行書 (semi-cursive)",
        (0.180, 0.115, 0.820, 0.805),
        "prefix",
        "持荷之武。",
    ),
    (
        "p04_ye_mengding_241_04b",
        "npm_song_000241_xian_jiandu.pdf",
        "241",
        "img-007.png",
        "故書000241N000000004",
        "葉夢鼎 (Ye Mengding)",
        "行書 (semi-cursive)",
        (0.210, 0.115, 0.790, 0.805),
        "suffix",
        "持荷之武。",
    ),
    (
        "p05_chen_cun_241_10a",
        "npm_song_000241_xian_jiandu.pdf",
        "241",
        "img-012.png",
        "故書000241N000000010",
        "陳存 (Chen Cun)",
        "行書 (semi-cursive)",
        (0.130, 0.080, 0.870, 0.840),
        "prefix",
        "使事底績。",
    ),
    (
        "p06_chen_cun_241_10b",
        "npm_song_000241_xian_jiandu.pdf",
        "241",
        "img-013.png",
        "故書000241N000000010",
        "陳存 (Chen Cun)",
        "行書 (semi-cursive)",
        (0.180, 0.080, 0.820, 0.840),
        "suffix",
        "使事底績。",
    ),
    (
        "p07_xu_xuan_248_01",
        "npm_song_000248_ren_jiandu.pdf",
        "248",
        "img-000.png",
        "故書000248N000000001",
        "徐鉉 (Xu Xuan)",
        "行書 (semi-cursive)",
        (0.165, 0.095, 0.850, 0.840),
        "full",
        None,
    ),
    (
        "p08_su_shi_248_02",
        "npm_song_000248_ren_jiandu.pdf",
        "248",
        "img-001.png",
        "故書000248N000000002",
        "蘇軾 (Su Shi)",
        "行書 (semi-cursive)",
        (0.175, 0.145, 0.875, 0.750),
        "full",
        None,
    ),
    (
        "p09_mi_fu_248_04",
        "npm_song_000248_ren_jiandu.pdf",
        "248",
        "img-004.png",
        "故書000248N000000004",
        "米芾 (Mi Fu)",
        "行書 (semi-cursive)",
        (0.255, 0.105, 0.715, 0.805),
        "full",
        None,
    ),
    (
        "p10_shen_liao_248_05",
        "npm_song_000248_ren_jiandu.pdf",
        "248",
        "img-005.png",
        "故書000248N000000005",
        "沈遼 (Shen Liao)",
        "行書 (semi-cursive)",
        (0.215, 0.100, 0.758, 0.795),
        "full",
        None,
    ),
    (
        "p11_shen_liao_248_06",
        "npm_song_000248_ren_jiandu.pdf",
        "248",
        "img-006.png",
        "故書000248N000000006",
        "沈遼 (Shen Liao)",
        "行書 (semi-cursive)",
        (0.265, 0.145, 0.735, 0.750),
        "full",
        None,
    ),
    (
        "p12_sun_di_248_08",
        "npm_song_000248_ren_jiandu.pdf",
        "248",
        "img-008.png",
        "故書000248N000000008",
        "孫覿 (Sun Di)",
        "行書 (semi-cursive)",
        (0.220, 0.105, 0.765, 0.825),
        "full",
        None,
    ),
    (
        "p13_zhang_xiaobo_248_10a",
        "npm_song_000248_ren_jiandu.pdf",
        "248",
        "img-013.png",
        "故書000248N000000010",
        "張孝伯 (Zhang Xiaobo)",
        "行楷書 (running-regular)",
        (0.235, 0.130, 0.715, 0.815),
        "prefix",
        "不甚豐也。",
    ),
    (
        "p14_zhang_xiaobo_248_10b",
        "npm_song_000248_ren_jiandu.pdf",
        "248",
        "img-014.png",
        "故書000248N000000010",
        "張孝伯 (Zhang Xiaobo)",
        "行楷書 (running-regular)",
        (0.275, 0.145, 0.740, 0.790),
        "suffix",
        "不甚豐也。",
    ),
    (
        "p15_huo_duanyou_248_12",
        "npm_song_000248_ren_jiandu.pdf",
        "248",
        "img-015.png",
        "故書000248N000000012",
        "霍端友 (Huo Duanyou)",
        "行書 (semi-cursive)",
        (0.165, 0.105, 0.850, 0.835),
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


def extract_album_transcriptions(pdf_path: Path) -> dict[str, str]:
    """Parse every object_number -> concatenated NFC 釋文 from an NPM album PDF."""
    txt = subprocess.check_output(["pdftotext", str(pdf_path), "-"], text=True)
    idx = txt.find("釋文（各記錄）")
    if idx == -1:
        raise ValueError(f"Missing 釋文（各記錄） in {pdf_path}")
    end = len(txt)
    for stop in ("印記資料", "題跋資料", "授權與引用"):
        pos = txt.find(stop, idx)
        if pos != -1 and pos < end:
            end = pos
    block = txt[idx:end]
    # Remove page break footers like roman numerals and repeated table headers
    lines = [l.strip() for l in block.splitlines()]
    out: dict[str, list[str]] = {}
    cur_obj: str | None = None
    roman_re = re.compile(r"^[ivxlc]+$")
    obj_re = re.compile(r"^故書\s*(\d+N\d+)$")
    for line in lines:
        if not line:
            continue
        if line in ("釋文（各記錄） Transcriptions", "文物統一編號", "釋文"):
            continue
        if roman_re.match(line):
            continue
        m = obj_re.match(line)
        if m:
            cur_obj = f"故書{m.group(1)}"
            out.setdefault(cur_obj, [])
            continue
        if cur_obj is not None:
            out[cur_obj].append(line)
    result: dict[str, str] = {}
    for obj, parts in out.items():
        joined = re.sub(r"\s+", "", "".join(parts))
        result[obj] = unicodedata.normalize("NFC", joined)
    return result


def stage(raw_imgs: Path, raw_pdfs: Path, out_dir: Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pdf_trans_cache: dict[str, dict[str, str]] = {}
    pdf_sha_cache: dict[str, str] = {}
    records: list[dict] = []

    for pid, pdf_name, album_dir, img_name, obj_no, author, script_style, crop_frac, split_mode, split_marker in PAGES:
        pdf_path = raw_pdfs / pdf_name
        img_path = raw_imgs / album_dir / img_name
        if pdf_name not in pdf_trans_cache:
            pdf_trans_cache[pdf_name] = extract_album_transcriptions(pdf_path)
            pdf_sha_cache[pdf_name] = sha256_file(pdf_path)
        if obj_no not in pdf_trans_cache[pdf_name]:
            raise KeyError(f"Missing {obj_no} in {pdf_name}; have {sorted(pdf_trans_cache[pdf_name])}")
        full_gt = pdf_trans_cache[pdf_name][obj_no]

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
            "source_pdf": pdf_name,
            "source_pdf_sha256": pdf_sha_cache[pdf_name],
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
    print(f"Total chars: {sum(r['text_chars'] for r in records)}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-imgs", type=Path, default=DEFAULT_RAW_IMGS)
    ap.add_argument("--raw-pdfs", type=Path, default=DEFAULT_RAW_PDFS)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = ap.parse_args()
    stage(args.raw_imgs, args.raw_pdfs, args.out)


if __name__ == "__main__":
    main()
