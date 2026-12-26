#!/usr/bin/env python3
"""Deterministic extractor & stager for N436: Royal Thai Government Gazette, Vol. 25 Special Issue (1908).

Source:
  Thai Wikisource ProofreadPage quality level 4 (two-contributor human validation,
  หมวดหมู่:ตรวจสอบแล้ว), paired with the Wikimedia Commons DjVu scan
  ``File:Kot Mai 2450-04-15.djvu`` (82 pp., 2433x3533, public domain, Bangkok 1908 /
  R.S. 127 / B.E. 2451).
  Caches downloaded by click-through lead ``th-ws-kot-mai-1907``.

Selection (fixed, non-text criteria — all 19 q4-validated two-column body pages,
excluding cover/title page p. 1 which carries the royal coat of arms and a vertical
marginal printer imprint outside the wikitext):
  DjVu pages 3, 4, 7, 9, 11, 13, 15, 17, 20, 21, 24, 26, 28, 30, 32, 38, 40, 42, 46.

Fills Tier 1.b open slot ``th-type-20c-news`` (early-mid 20c Thai periodical/gazette)
with a two-column official government gazette issue (Royal Thai Government Gazette,
Vol. 25, Special Issue, 1 June R.S. 127 / 1908 CE — promulgating the Siamese Penal
Code, กฎหมายลักษณะอาญา ร.ศ. ๑๒๗) featuring wavy vertical column dividers, running heads,
and pre-modern Thai orthography (เปน, ปรากฎ, เสพย์, อาฆาฎ, รวางโทษ, ชีวิตร์).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import unicodedata
from html import unescape
from pathlib import Path

from PIL import Image

DEFAULT_CACHE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/th-ws-kot-mai-1907"
    )
)
DEFAULT_STAGE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-acq5-n436-ratchakitcha-1908/stage_N436"
    )
)

STRATUM = "N436"
SOURCE = "th-wikisource-ratchakitcha-1908"
CLUSTER_ID = "th-wikisource-ratchakitcha-1908"
WORK_TITLE = "ราชกิจจานุเบกษา เล่ม ๒๕ ฉบับพิเศษ (Royal Thai Government Gazette, 1 June 1908 / R.S. 127)"
ITEM_URL = "https://commons.wikimedia.org/wiki/File:Kot_Mai_2450-04-15.djvu"

# All 19 q4-validated two-column body pages (excludes cover page 1)
SELECTED_PAGES: list[int] = [
    3, 4, 7, 9, 11, 13, 15, 17, 20, 21, 24, 26, 28, 30, 32, 38, 40, 42, 46
]

NOINCLUDE_RE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
SECTION_RE = re.compile(r"<section\s+(?:begin|end)=[^>]*/>", re.I)
QUALITY_RE = re.compile(r'<pagequality\s+level="(\d)"')
BR_RE = re.compile(r"<br\s*/?>", re.I)
WS_RE = re.compile(r"[ \t\u00a0\u2009\u202f]+")

# Simple non-nested Thai Wikisource templates in this gazette
KM_SECTION_RE = re.compile(r"\{\{กม\|ม3\|([^{}|]+)\}\}")
KM_CLAUSE_RE = re.compile(r"\{\{กม\|วล\|([^{}|]+)\}\}")
KM_CHAPTER_RE = re.compile(
    r"\{\{กม\|หม1\|([^{}|]+)\|([^{}|]+)\|([^{}|]+)\|a=([^{}|]+)\|b=([^{}|]+)\}\}"
)
KM_HEAD1_RE = re.compile(r"\{\{กม\|ห1\|[^{}|]+\|([^{}]+)\}\}")
FONT_SCALE_RE = re.compile(r"\{\{ขนอ\|[^|{}]+\|([^{}]+)\}\}")
SPACE_RE = re.compile(r"\{\{ชว\|[^{}]+\}\}")
NOP_RE = re.compile(r"\{\{มปก\}\}")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_wikitext(raw: str, page_num: int) -> str:
    m = QUALITY_RE.search(raw)
    if not m or m.group(1) != "4":
        raise ValueError(f"Page {page_num} is not ProofreadPage quality level 4: {m}")

    text = NOINCLUDE_RE.sub("", raw)
    text = SECTION_RE.sub("", text)
    text = unescape(text)

    # Expand nested font-scale template before outer heading template
    text = FONT_SCALE_RE.sub(r"\1", text)
    text = KM_HEAD1_RE.sub(r"\1", text)
    text = KM_CHAPTER_RE.sub(lambda m: f"หมวด{m.group(4)} {m.group(1)}\n{m.group(2)}", text)
    text = KM_SECTION_RE.sub(lambda m: f"มาตรา {m.group(1)}", text)
    text = KM_CLAUSE_RE.sub(lambda m: f"({m.group(1)})", text)
    text = SPACE_RE.sub(" ", text)
    text = NOP_RE.sub("", text)
    text = BR_RE.sub("\n", text)

    lines: list[str] = []
    for line in text.splitlines():
        line = WS_RE.sub(" ", line).strip()
        if line:
            lines.append(line)

    out = unicodedata.normalize("NFC", "\n".join(lines)) + "\n"
    for bad in ("{{", "}}", "<", ">", "[[", "]]"):
        if bad in out:
            raise ValueError(f"Leftover markup {bad!r} on page {page_num}: {out[:200]!r}")
    return out


def render_djvu_page(djvu_path: Path, page_num: int, out_jpg: Path, max_dim: int = 2000) -> tuple[int, int]:
    with tempfile.NamedTemporaryFile(suffix=".tif", delete=False) as tf:
        tif_path = Path(tf.name)
    try:
        subprocess.run(
            ["ddjvu", "-format=tiff", f"-page={page_num}", "-size=2000x3000", str(djvu_path), str(tif_path)],
            check=True,
            capture_output=True,
        )
        with Image.open(tif_path) as im:
            im = im.convert("L")
            im.thumbnail((max_dim, int(max_dim * 1.6)), Image.Resampling.LANCZOS)
            w, h = im.size
            im.save(out_jpg, format="JPEG", quality=92, optimize=True)
            return w, h
    finally:
        if tif_path.exists():
            tif_path.unlink()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()

    djvu_path = args.cache_dir / "source.djvu"
    gt_json_path = args.cache_dir / "pages_gt.json"
    if not djvu_path.is_file() or not gt_json_path.is_file():
        raise FileNotFoundError(f"Missing cache files in {args.cache_dir}")

    djvu_sha = sha256_file(djvu_path)
    gt_data = json.loads(gt_json_path.read_text(encoding="utf-8"))
    by_page: dict[int, dict] = {}
    for pg in gt_data["pages"]:
        num = int(pg["title"].rsplit("/", 1)[1])
        by_page[num] = pg

    if args.stage_dir.exists():
        shutil.rmtree(args.stage_dir)
    pages_dir = args.stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    gt_json_sha = sha256_file(gt_json_path)
    script_sha = sha256_file(Path(__file__))

    source_pairs: list[dict] = []
    total_chars = 0
    total_lines = 0
    thai_chars = 0

    for num in SELECTED_PAGES:
        if num not in by_page:
            raise KeyError(f"Missing page {num} in {gt_json_path}")
        pg = by_page[num]
        gt_text = clean_wikitext(pg["wikitext"], num)
        pid = f"p{num:03d}"
        stem = f"{SOURCE}__{pid}"
        img_path = pages_dir / f"{stem}.jpg"
        gt_path = pages_dir / f"{stem}.txt"

        w, h = render_djvu_page(djvu_path, num, img_path)
        gt_bytes = gt_text.encode("utf-8")
        gt_path.write_bytes(gt_bytes)
        img_sha = sha256_file(img_path)
        truth_sha = sha256_bytes(gt_bytes)
        n_chars = len(gt_text)
        n_lines = len([ln for ln in gt_text.splitlines() if ln.strip()])
        n_thai = len(re.findall(r"[\u0E00-\u0E7F]", gt_text))
        total_chars += n_chars
        total_lines += n_lines
        thai_chars += n_thai

        title_enc = pg["title"].replace(" ", "_")
        source_pairs.append(
            {
                "stratum": STRATUM,
                "cluster_id": CLUSTER_ID,
                "source": SOURCE,
                "page_id": pid,
                "source_page": num,
                "source_reference": f"{pg['title']} (DjVu p.{num})",
                "source_metadata_sha256": gt_json_sha,
                "source_archive_sha256": djvu_sha,
                "source_djvu_sha256": djvu_sha,
                "collection": WORK_TITLE,
                "language": "Thai",
                "script": "Thai",
                "era": "Early 20th century (1908)",
                "document_date": "1908-06-01",
                "document_type": "official government gazette",
                "publication_city": "Bangkok",
                "publication_country": "Thailand",
                "kind": "Official government gazette (two-column printed legal text)",
                "item_url": f"{ITEM_URL}?page={num}",
                "image_url": gt_data.get("url", ITEM_URL),
                "reference_url": f"https://th.wikisource.org/wiki/{title_enc}",
                "reference_quality": 4,
                "licence": (
                    "1908 scan: public domain in Thailand and the United States "
                    "(Wikimedia Commons File:Kot_Mai_2450-04-15.djvu). "
                    "Transcription: Thai Wikisource, CC BY-SA 4.0."
                ),
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "Two-column Thai Wikisource q4-validated body text (left column then right column). "
                    "Templates expanded deterministically (มาตรา, หมวดที่, clause numerals, heading text, nop stripped). "
                    "Running headers and page numbers excluded. Original 1908 Thai orthography preserved in NFC Unicode."
                ),
                "contamination": (
                    "Public Wikisource text; a general model may have seen it. CHURRO-DS "
                    "overlap audit run at freeze; readers trained on Thai Wikisource pages "
                    "need a membership check before scoring."
                ),
                "width": w,
                "height": h,
                "image_sha256": img_sha,
                "truth_sha256": truth_sha,
                "truth_chars": n_chars,
                "truth_lines": n_lines,
                "thai_chars": n_thai,
                "extraction_script_sha256": script_sha,
                "gt_quality": "wikisource-proofread-level-4",
            }
        )

    pairs_path = args.stage_dir / "source-pairs.jsonl"
    pairs_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in source_pairs) + "\n",
        encoding="utf-8",
    )

    digest_input = "\n".join(
        f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}" for r in source_pairs
    ).encode("utf-8")
    draw_digest = sha256_bytes(digest_input)
    pairs_sha = sha256_file(pairs_path)

    print(json.dumps({
        "stratum": STRATUM,
        "pages": len(source_pairs),
        "total_chars": total_chars,
        "thai_chars": thai_chars,
        "thai_share": round(thai_chars / max(total_chars, 1), 4),
        "total_lines": total_lines,
        "source_djvu_sha256": djvu_sha,
        "source_pairs_sha256": pairs_sha,
        "draw_digest": draw_digest,
        "stage_dir": str(args.stage_dir),
    }, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
