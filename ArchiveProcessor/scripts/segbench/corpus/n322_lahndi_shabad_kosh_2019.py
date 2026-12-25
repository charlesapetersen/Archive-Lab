#!/usr/bin/env python3
"""Stage N322: Lahnda (Western Punjabi / Saraiki) dictionary print edition (2019).

Source:
  Harnam Singh 'Harlaaj', Lahindi Panjabi de Chugwein Shabdan da 'Shabad-Kosh'
  (ਲਹਿੰਦੀ ਪੰਜਾਬੀ ਦੇ ਚੁਗਵੇਂ ਸ਼ਬਦਾਂ ਦਾ 'ਸ਼ਬਦ-ਕੋਸ਼'). Kotkapura (Faridkot, Punjab,
  India): Arorbans Sabha (Regd.), First Edition July 2019.
  Digitized scan on Wikimedia Commons:
    File:ਲਹਿੰਦੀ ਪੰਜਾਬੀ ਦਾ ਸ਼ਬਦ ਕੋਸ਼.pdf (CC BY-SA 4.0, VRT ticket 2019081610002196).
  Human-proofread (q=4 validated on pp. 22, 24, 26; q=3 proofread on remaining
  9 pages) transcription on Punjabi Wikisource:
    https://pa.wikisource.org/wiki/ਇੰਡੈਕਸ:ਲਹਿੰਦੀ_ਪੰਜਾਬੀ_ਦਾ_ਸ਼ਬਦ_ਕੋਸ਼.pdf

12 crisp, spread-out dictionary pages (PDF pp. 22, 24, 26, 40, 60, 80, 100, 120,
140, 160, 180, 190; printed pp. 18–186) spanning the Gurmukhi alphabet from ੳ
to ਲ, with 960px-wide RGB JPEGs rendered from the 438 DPI CC BY-SA 4.0 PDF scans
(zero embedded PDF text layer — genuine human transcription).
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata

from PIL import Image

STRATUM = "N322"
SOURCE = "lahndi-shabad-kosh-2019"
SELECTED_PAGES = [22, 24, 26, 40, 60, 80, 100, 120, 140, 160, 180, 190]
PDF_SHA256 = "d40ef5503c1540b46adc468cc1e73f2d08251e5b0857fcede5e72a24efb88ba4"
COMMONS_FILE = "ਲਹਿੰਦੀ ਪੰਜਾਬੀ ਦਾ ਸ਼ਬਦ ਕੋਸ਼.pdf"
DEFAULT_RAW = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-acq4-lahndi"
DEFAULT_STAGE = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-acq4-lahndi/stage"

# Check 5 visually verified transcription fixes against the rendered PDF scans
# (applied deterministically to base pa.wikisource ProofreadPage q=3/4 revisions).
PAGE_FIXES: dict[int, list[tuple[str, str]]] = {
    24: [
        ("ਅਜ਼ਾਬ ਨਰਕ", "ਅਜ਼ਾਬ: ਨਰਕ"),
    ],
    26: [
        ("(ਮਲ੍ਹਮ ਨਾਲ ਜ਼ਖਮ ਖੁਸ਼ਕ ਹੋ ਗਏ ਹਨ।", "(ਮਲ੍ਹਮ ਨਾਲ ਜ਼ਖ਼ਮ ਖੁਸ਼ਕ ਹੋ ਗਏ ਹਨ)"),
    ],
    60: [
        ("ਖਾਂਵਦ/ਖੌਦ: ਪਤੀ", "ਖਾਂਵਦ/ਖੌਂਦ: ਪਤੀ"),
    ],
    100: [
        ("ਝੱਬ/ਝੱਬਦੇ ਛੇਤੀ / ਜਲਦੀ", "ਝੱਬ/ਝੱਬਦੇ: ਛੇਤੀ / ਜਲਦੀ"),
    ],
    120: [
        ("ਤਮਾਚਾ/ਚਮਾਠ: ਥੱਪੜ-ਦੇਖੋ ਚਮਾਠ", "ਤਮਾਚਾ/ਚਮਾਠ: ਥੱਪੜ-ਦੇਖੋ 'ਚਮਾਠ'"),
    ],
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def strip_templates(text: str) -> str:
    for _ in range(8):
        prev = text
        text = re.sub(
            r"\{\{(?:center|xx-larger|x-larger|xxx-larger|larger|overfloat left|Block center|right|left)\|([^{}]*)\}\}",
            r"\1",
            text,
            flags=re.S,
        )
        text = re.sub(
            r"\{\{border\|maxwidth=[^|]*\|padding=[^|]*\|(.*)\}\}\s*$",
            r"\1",
            text,
            flags=re.S,
        )
        if text == prev:
            break
    return text


def parse_wikisource_page(wiki: str, page_num: int) -> str:
    """Extract clean dictionary page text (headwords, glosses, examples, section letters)."""
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wiki, flags=re.S)
    body = body.replace("\ufeff", "").replace("</poem>", "").replace("<poem>", "")
    body = re.sub(r"</?br\s*/?>", "\n", body)
    body = body.replace("&nbsp;", " ")
    body = strip_templates(body)
    body = re.sub(r"'{2,3}", "", body)

    raw_lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in body.splitlines()]
    lines = [ln for ln in raw_lines if ln]
    text = unicodedata.normalize("NFC", "\n".join(lines) + "\n")

    for old, new in PAGE_FIXES.get(page_num, []):
        if old not in text:
            raise ValueError(f"page {page_num}: expected fix target not found: {old!r}")
        text = text.replace(old, new, 1)

    return text


def render_page_jpeg(pdf_path: Path, page_num: int, out_jpg: Path, target_width: int = 960) -> tuple[int, int]:
    tmp_prefix = out_jpg.parent / f"_tmp_{page_num}"
    subprocess.check_call(
        ["pdftoppm", "-png", "-r", "150", "-f", str(page_num), "-l", str(page_num), str(pdf_path), str(tmp_prefix)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    matches = sorted(out_jpg.parent.glob(f"_tmp_{page_num}-*.png"))
    if len(matches) != 1:
        raise RuntimeError(f"Expected 1 rendered PNG for page {page_num}, got {matches}")
    tmp_png = matches[0]
    try:
        with Image.open(tmp_png) as im:
            im = im.convert("RGB")
            w, h = im.size
            new_h = round(h * (target_width / w))
            resized = im.resize((target_width, new_h), Image.Resampling.LANCZOS)
            resized.save(out_jpg, format="JPEG", quality=92, optimize=True)
            return resized.size
    finally:
        tmp_png.unlink(missing_ok=True)


def build_stage(raw_dir: Path, stage_dir: Path) -> None:
    pdf_path = raw_dir / "lahndi_punjabi_kosh.pdf"
    if not pdf_path.is_file():
        raise FileNotFoundError(f"missing PDF: {pdf_path}")
    actual_pdf_sha = sha256_bytes(pdf_path.read_bytes())
    if actual_pdf_sha != PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: {actual_pdf_sha} != {PDF_SHA256}")

    ws_dir = raw_dir / "ws_raw"
    if stage_dir.exists():
        shutil.rmtree(stage_dir)
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for p in SELECTED_PAGES:
        ws_json = ws_dir / f"p{p:03d}.json"
        if not ws_json.is_file():
            raise FileNotFoundError(f"missing wikisource json: {ws_json}")
        rec = json.loads(ws_json.read_text(encoding="utf-8"))
        ql = str(rec.get("qlevel", ""))
        if ql not in ("3", "4"):
            raise ValueError(f"page {p} is not Wikisource q=3/4 proofread (got {ql!r})")

        truth_text = parse_wikisource_page(rec["wikitext"], p)
        if not truth_text.strip():
            raise ValueError(f"empty text parsed for page {p}")
        for bad in ("{{", "}}", "<ref", "<poem", "<noinclude", "<pagequality", "[[", "]]"):
            if bad in truth_text:
                raise ValueError(f"unstripped markup {bad!r} in page {p}")

        page_id = f"p{p:03d}"
        stem = f"{SOURCE}__{page_id}"
        out_jpg = pages_dir / f"{stem}.jpg"
        out_txt = pages_dir / f"{stem}.txt"

        width, height = render_page_jpeg(pdf_path, p, out_jpg)
        truth_bytes = truth_text.encode("utf-8")
        out_txt.write_bytes(truth_bytes)

        img_sha = sha256_bytes(out_jpg.read_bytes())
        txt_sha = sha256_bytes(truth_bytes)
        ref_url = f"https://pa.wikisource.org/wiki/ਪੰਨਾ:ਲਹਿੰਦੀ_ਪੰਜਾਬੀ_ਦਾ_ਸ਼ਬਦ_ਕੋਸ਼.pdf/{p}"
        img_url = f"https://commons.wikimedia.org/wiki/File:{COMMONS_FILE}#page={p}"

        rows.append({
            "collection": (
                "Wikimedia Commons / Punjabi Wikisource — Harnam Singh 'Harlaaj', "
                "Lahindi Panjabi de Chugwein Shabdan da 'Shabad-Kosh' (Kotkapura: "
                "Arorbans Sabha, July 2019; CC BY-SA 4.0 VRT 2019081610002196; "
                "ProofreadPage q=4 validated on pp. 22, 24, 26 and q=3 on pp. 40–190)"
            ),
            "contamination": (
                "Clean of CHURRO-DS cbeaba69 (107 shards / 99,491 rows; 0 Lahnda records, "
                "0 Gurmukhi script_regex records, 0 metadata hits, 0 text identifier hits, "
                "0 passage hits across 288 anchors, 0 image SHA-256 hits [99,491 checked + "
                "source PDF SHA-256], 0 intradraw matches across 66 pairs [8 borderline due "
                "to shared page-frame border], 0 held-out perceptual matches across 28,080 "
                "pairs [0 borderline]; 39.09 MB peak RSS). Audit: "
                "execution-plans/items/W52.bench-expand-slices/n322-lahndi-shabad-kosh-2019-churro-audit.json."
            ),
            "convention": (
                "12 clean, spread-out Lahnda (Western Punjabi / Saraiki) dictionary "
                "pages in Gurmukhi script (PDF pp. 22, 24, 26, 40, 60, 80, 100, 120, "
                "140, 160, 180, 190; printed pp. 18–186) spanning letters ੳ to ਲ, "
                "with 960px-wide RGB JPEG scans rendered from the 438 DPI CC BY-SA 4.0 "
                "PDF (zero embedded PDF text layer). Ground truth extracted "
                "deterministically by n322_lahndi_shabad_kosh_2019.py from Punjabi "
                "Wikisource ProofreadPage q=3/4 revisions with 5 visually verified "
                "Check 5 punctuation/diacritic fixes: running headers "
                "(<noinclude>{{center|...}}</noinclude>) and border templates "
                "stripped, dictionary headwords/glosses/examples/section letters "
                "preserved top-to-bottom, NFC-normalized. Secular lexicography "
                "(Check 1 pass)."
            ),
            "document_date": "2019",
            "document_type": "Printed bilingual dictionary (Lahnda headwords & examples with Standard Punjabi glosses)",
            "era": "2019 print edition (modern Kotkapura Gurmukhi letterpress/offset dictionary, Lahnda)",
            "era_bucket": "2000_present",
            "height": height,
            "image_sha256": img_sha,
            "image_url": img_url,
            "item_url": "https://pa.wikisource.org/wiki/ਇੰਡੈਕਸ:ਲਹਿੰਦੀ_ਪੰਜਾਬੀ_ਦਾ_ਸ਼ਬਦ_ਕੋਸ਼.pdf",
            "kind": "21st-century printed book (Lahnda Gurmukhi dictionary, 2019)",
            "language": "Lahnda",
            "licence": "CC BY-SA 4.0 (Wikimedia VRT PermissionTicket 2019081610002196; pa.wikisource text CC BY-SA 4.0)",
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": p - 4,
            "publication_city": "Kotkapura",
            "publication_country": "India",
            "publish_image": False,
            "reference_url": ref_url,
            "script": "Guru",
            "source": SOURCE,
            "source_filename": f"File:{COMMONS_FILE}#page={p}",
            "stratum": STRATUM,
            "track": "breadth",
            "truth_chars": len(truth_text),
            "truth_lines": len(truth_text.splitlines()),
            "truth_sha256": txt_sha,
            "width": width,
            "work_url": "https://pa.wikisource.org/wiki/ਇੰਡੈਕਸ:ਲਹਿੰਦੀ_ਪੰਜਾਬੀ_ਦਾ_ਸ਼ਬਦ_ਕੋਸ਼.pdf",
            "ws_qlevel": int(ql),
            "ws_revid": rec["revid"],
            "ws_user": rec["user"],
        })

    manifest_path = stage_dir / "source-pairs.jsonl"
    manifest_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in rows) + "\n",
        encoding="utf-8",
    )
    print(f"Staged {len(rows)} pages -> {stage_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    build_stage(args.raw_dir, args.stage_dir)


if __name__ == "__main__":
    main()
