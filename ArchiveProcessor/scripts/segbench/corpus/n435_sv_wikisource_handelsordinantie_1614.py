#!/usr/bin/env python3
"""Deterministic extractor & stager for N435: 1614 års Handelsordinantie (Stockholm, 1614).

Source:
  Swedish Wikisource ProofreadPage quality level 4 (two-contributor human validation,
  Kategori:Validerat), paired with the Wikimedia Commons 300 dpi color PDF scan
  ``File:1614 års Handelsordinantie.pdf`` (16 pp., public domain, Stockholm 1614).
  Caches downloaded by click-through lead ``sv-ws-handelsordinantie-1614``.

Selection (fixed, non-text criteria — all 13 q4-validated body pages, excluding
title page p. 1 and blank verso p. 2):
  PDF pages 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15.

Fills Tier 1.b open slot ``sv-type-16c-17c-blackletter`` (16c–17c Swedish Reformation
& Great Power blackletter / Fraktur print) with Gustav II Adolf's 1614 Örebro Riksdag
Trade Ordinance (Fraktur body text with mixed Antiqua Latin loanwords and section numerals).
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
        "~/Library/Caches/ArchiveSuiteRehearsal/clickthroughs/sv-ws-handelsordinantie-1614"
    )
)
DEFAULT_STAGE_DIR = Path(
    os.path.expanduser(
        "~/Library/Caches/ArchiveSuiteRehearsal/w52-acq3-n435-handelsordinantie/stage_N435"
    )
)

STRATUM = "N435"
SOURCE = "sv-wikisource-handelsordinantie-1614"
CLUSTER_ID = "sv-wikisource-handelsordinantie-1614"
WORK_TITLE = "1614 års Handelsordinantie (Örebro Riksdag, Stockholm 1614)"
ITEM_URL = "https://commons.wikimedia.org/wiki/File:1614_%C3%A5rs_Handelsordinantie.pdf"

# All 13 q4-validated body pages (PDF pp. 3-15; p. 1 is title page, p. 2 is blank verso)
SELECTED_PAGES: list[int] = list(range(3, 16))

NOINCLUDE_RE = re.compile(r"<noinclude>.*?</noinclude>", re.S)
QUALITY_RE = re.compile(r'<pagequality\s+level="(\d)"')
BR_RE = re.compile(r"<br\s*/?>", re.I)
SUP_RE = re.compile(r"</?sup>", re.I)
WS_RE = re.compile(r"[ \t\u00a0\u2009\u202f]+")

# Innermost-first template unwrap patterns for Swedish Wikisource ProofreadPage markup
TMPL_INITIAL_RE = re.compile(r"\{\{initial\|([^|{}]+)(?:\|[^{}]*)?\}\}")
TMPL_FORKORTNING_RE = re.compile(r"\{\{förkortning\|([^|{}]+)\|[^{}]*\}\}")
TMPL_SINGLE_ARG_RE = re.compile(r"\{\{(?:ant|ankare|sp|c)\|([^{}]*)\}\}")
TMPL_TOMRAD_RE = re.compile(r"\{\{tomrad\}\}")


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_wikitext(wikitext: str) -> str:
    m = QUALITY_RE.search(wikitext)
    if not m or m.group(1) != "4":
        raise ValueError(f"Page is not ProofreadPage quality level 4: {wikitext[:120]!r}")
    body = NOINCLUDE_RE.sub("", wikitext)
    body = BR_RE.sub("\n", body)
    body = SUP_RE.sub("", body)
    body = TMPL_TOMRAD_RE.sub("", body)

    # Iteratively unwrap nested templates from inside out
    for _ in range(10):
        prev = body
        body = TMPL_INITIAL_RE.sub(r"\1", body)
        body = TMPL_FORKORTNING_RE.sub(r"\1", body)
        body = TMPL_SINGLE_ARG_RE.sub(r"\1", body)
        if body == prev:
            break

    body = unescape(body)
    if re.search(r"[<>{}\[\]|]", body):
        raise ValueError(f"Leftover markup after cleaning: {body[:300]!r}")

    lines = [WS_RE.sub(" ", line).strip() for line in body.splitlines()]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return unicodedata.normalize("NFC", text)


def stage(cache_dir: Path, stage_dir: Path) -> None:
    pdf_path = cache_dir / "source.pdf"
    gt_path = cache_dir / "pages_gt.json"
    if not pdf_path.is_file():
        raise FileNotFoundError(f"Missing PDF: {pdf_path}")
    if not gt_path.is_file():
        raise FileNotFoundError(f"Missing GT JSON: {gt_path}")

    gt_data = json.loads(gt_path.read_text(encoding="utf-8"))
    gt_sha = sha256_file(gt_path)
    pdf_sha = sha256_file(pdf_path)
    image_url = str(gt_data["url"]).split("?")[0]

    pages_by_num: dict[int, dict[str, object]] = {}
    for entry in gt_data["pages"]:
        title = str(entry["title"])
        m = re.search(r"/(\d+)$", title)
        if not m:
            continue
        pages_by_num[int(m.group(1))] = entry

    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict[str, object]] = []
    total_chars = 0
    total_lines = 0

    with tempfile.TemporaryDirectory(prefix="n435-pdfimages-") as tmp:
        tmp_dir = Path(tmp)
        for idx, pnum in enumerate(SELECTED_PAGES, 1):
            if pnum not in pages_by_num:
                raise KeyError(f"PDF page {pnum} missing from {gt_path}")
            entry = pages_by_num[pnum]
            title = str(entry["title"])
            truth = clean_wikitext(str(entry["wikitext"]))
            if len(truth) < 1000:
                raise ValueError(f"p{pnum:03d}: text too short ({len(truth)} chars)")

            pid = f"p{pnum:03d}"
            page_tmp = tmp_dir / pid
            page_tmp.mkdir()
            subprocess.run(
                [
                    "pdfimages",
                    "-j",
                    "-f",
                    str(pnum),
                    "-l",
                    str(pnum),
                    str(pdf_path),
                    str(page_tmp / "img"),
                ],
                check=True,
            )
            extracted = sorted(page_tmp.glob("img-*"))
            if len(extracted) != 1 or extracted[0].suffix.lower() not in (".jpg", ".jpeg"):
                raise RuntimeError(f"p{pnum:03d}: expected 1 native JPEG, got {extracted}")

            img_name = f"{SOURCE}__{pid}.jpg"
            txt_name = f"{SOURCE}__{pid}.txt"
            img_path = pages_dir / img_name
            txt_path = pages_dir / txt_name

            shutil.copy2(extracted[0], img_path)
            with Image.open(img_path) as im:
                width, height = im.size

            txt_path.write_bytes((truth + "\n").encode("utf-8"))
            nlines = sum(1 for line in truth.splitlines() if line.strip())
            total_chars += len(truth)
            total_lines += nlines

            slug = title.replace(" ", "_")
            ref_url = f"https://sv.wikisource.org/wiki/{slug}"

            rows.append(
                {
                    "stratum": STRATUM,
                    "track": "depth",
                    "source": SOURCE,
                    "cluster_id": CLUSTER_ID,
                    "page_id": pid,
                    "source_page": idx,
                    "source_reference": f"{title} (PDF p.{pnum})",
                    "source_metadata_sha256": gt_sha,
                    "source_archive_sha256": pdf_sha,
                    "collection": WORK_TITLE,
                    "language": "Swedish",
                    "script": "Latn",
                    "era": "1614 (early 17c Fraktur)",
                    "document_date": "1614",
                    "document_type": "printed royal trade ordinance",
                    "publication_city": "Stockholm",
                    "publication_country": "Sweden",
                    "kind": "17c Swedish Great Power blackletter (Fraktur) print",
                    "item_url": ITEM_URL,
                    "image_url": image_url,
                    "reference_url": ref_url,
                    "licence": (
                        "Scan: 1614 Stockholm edition on Wikimedia Commons (public domain). "
                        "Transcription: Swedish Wikisource, CC BY-SA 4.0."
                    ),
                    "licence_permits_images": True,
                    "publish_image": False,
                    "convention": (
                        "1614 Early Modern Swedish spelling and punctuation as transcribed on "
                        "sv.wikisource (commas for printed virgules '/', modern 's' for long-s "
                        "'ſ', Antiqua Latin loanwords and Roman section numerals preserved); "
                        "signatures and bottom catchwords excluded; NFC Unicode."
                    ),
                    "contamination": (
                        "Public Wikisource text; a general model may have seen it. CHURRO-DS "
                        "overlap audit run at freeze; readers trained on Swedish Wikisource "
                        "pages need a membership check before scoring."
                    ),
                    "width": width,
                    "height": height,
                    "image_sha256": sha256_file(img_path),
                    "truth_sha256": sha256_file(txt_path),
                    "truth_chars": len(truth),
                    "truth_lines": nlines,
                    "extraction_script_sha256": sha256_file(Path(__file__)),
                    "gt_quality": "wikisource-proofread-level-4",
                }
            )

    pairs_path = stage_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

    print(
        f"Staged {len(rows)} pages to {stage_dir} "
        f"({total_chars} chars, {total_lines} non-empty lines); "
        f"source-pairs.jsonl sha256={sha256_file(pairs_path)}"
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE_DIR)
    ap.add_argument("--stage-dir", type=Path, default=DEFAULT_STAGE_DIR)
    args = ap.parse_args()
    stage(args.cache_dir, args.stage_dir)


if __name__ == "__main__":
    main()
