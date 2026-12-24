#!/usr/bin/env python3
"""Stage N199: ten pages of an 1298 AH (c. 1881) Tunisian State Press Arabic verse print.

Truth is Arabic Wikisource ProofreadPage level 4 (two contributors), taken from a
saved API response of the pinned revisions. Markup is stripped by fixed rules;
nothing is read from or corrected against the scans. All ten PDF pages are taken.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import shutil
import subprocess
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "N199"
SOURCE = "ar-wikisource-tunis-state-press-1881"
INDEX = "نظم السوسي في علم الفلك.pdf"
PDF_URL = (
    "https://upload.wikimedia.org/wikisource/ar/0/0c/"
    "%D9%86%D8%B8%D9%85_%D8%A7%D9%84%D8%B3%D9%88%D8%B3%D9%8A_%D9%81%D9%8A_"
    "%D8%B9%D9%84%D9%85_%D8%A7%D9%84%D9%81%D9%84%D9%83.pdf"
)
PDF_SHA256 = "e2d747773fe882d3135fc1fb619f68b7845a663ae095bf5ec4dd4fc8c5f6239c"
RAW_SHA256 = "a9496db208656f61c00565cdb0ec34b5f9c0a8e64e75a540cd7dd36a6fe98640"
# The revision at which the second contributor last validated each page. Later
# edits (bot, anonymous, and a proofreader's added hamza) are not taken.
REVISIONS = {1: 484282, 2: 484280, 3: 484279, 4: 484278, 5: 484283,
             6: 484284, 7: 484285, 8: 484286, 9: 484288, 10: 484290}
BASMALA = "بسم الله الرحمن الرحيم"  # the alt text of {{بسملة}}

LICENCE = (
    "Page scans: public domain (Tunisian State Press, 1298 AH; Arabic Wikisource PDF). "
    "Transcription: Arabic Wikisource, ProofreadPage level 4, CC BY-SA 4.0."
)
CONVENTION = (
    "Single-page scan of an 1298 AH (c. 1881) Tunisian movable-type Arabic verse print with "
    "Maghrebi letter dotting. Read the page top to bottom; each verse is one line, first "
    "hemistich then second, separated by one space. Letter numerals are written as printed "
    "letters without their overline. Page numbers, catchwords and ornaments are omitted. "
    "NFC Unicode, blank lines removed."
)
CONTAMINATION = (
    "The Wikisource transcription of this edition is public and mirrored (mawsoati.com), and "
    "the poem circulates in manuscripts, commentaries and uploads, so model exposure to the "
    "text cannot be excluded. It is not scripture or a mass-mirrored classic. See the "
    "CHURRO-DS audit n199-ar-wikisource-tunis-1881-churro-audit.json."
)


def clean(wikitext: str) -> str:
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    body = body.replace("__NOTOC__", "").replace("'''", "")
    body = body.replace("{{بسملة}}", BASMALA + "\n")
    body = re.sub(r"\{\{سج\|\d+\}\}", "\n", body)
    body = body.replace("\\\\", " ")
    inner = re.compile(
        r"\{\{(?:أحمر|عدجمل مغربي|تنصيص1\|?|عنوان|ع2|ع3|وسط|أكبر-2|أكبر-3|أبيات)\|([^{}|]*)\}\}"
    )
    n = 1
    while n:
        body, n = inner.subn(r"\1", body)
    if re.search(r"[{}|<>\[\]=_\\A-Za-z']", body):
        raise ValueError(f"unhandled markup: {body[:200]!r}")
    body = unicodedata.normalize("NFC", body)
    lines = (re.sub(r"\s+", " ", ln).strip() for ln in body.splitlines())
    return "\n".join(ln for ln in lines if ln)


def stage(pdf_path: Path, raw_json: Path, out_dir: Path) -> list[dict]:
    for path, want in ((pdf_path, PDF_SHA256), (raw_json, RAW_SHA256)):
        if corpus.sha256(path) != want:
            raise ValueError(f"SHA-256 mismatch: {path}")
    pages = {}
    for rec in json.loads(raw_json.read_text(encoding="utf-8"))["query"]["pages"].values():
        pages[int(rec["title"].rsplit("/", 1)[1])] = rec
    if out_dir.exists():
        raise FileExistsError(out_dir)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True)

    rows: list[dict] = []
    for p, revid in REVISIONS.items():
        rec = pages[p]
        rev = rec["revisions"][0]
        wikitext = rev["slots"]["main"]["*"]
        if rev["revid"] != revid or '<pagequality level="4"' not in wikitext:
            raise ValueError(f"page {p}: unexpected revision or quality level")
        text = clean(wikitext)
        pid = f"p{p:03d}"
        prefix = pages_dir / f"_tmp_{pid}"
        subprocess.check_call([
            "pdftoppm", "-jpeg", "-jpegopt", "quality=95", "-r", "400",
            "-f", str(p), "-l", str(p), str(pdf_path), str(prefix),
        ])
        [rendered] = pages_dir.glob(f"_tmp_{pid}-*.jpg")
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        rendered.rename(image)
        truth = pages_dir / f"{SOURCE}__{pid}.txt"
        truth.write_text(text, encoding="utf-8")
        with Image.open(image) as im:
            width, height = im.size
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": p,
            "source_filename": INDEX,
            "collection": "al-Sūsī al-Mirghitī, versified astronomy (Tunisian State Press, 1298 AH)",
            "language": "Arabic",
            "script": "Arab",
            "era": "Late 19th century (1298 AH / c. 1881 Tunisian movable-type print)",
            "era_bucket": "1750_1900",
            "document_date": "1298 AH / c. 1881 CE",
            "publication_city": "Tunis",
            "publication_country": "Tunisia",
            "kind": "Printed verse booklet (Tunisian State Press movable type; calendar astronomy)",
            "item_url": f"https://ar.wikisource.org/wiki/فهرس:{INDEX}",
            "image_url": f"{PDF_URL}#page={p}",
            "reference_url": f"https://ar.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "wikisource_page_title": rec["title"],
            "wikisource_revision_id": revid,
            "wikisource_quality_level": 4,
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(text.splitlines()),
            "truth_chars": len(text),
            "arabic_chars": sum(1 for ch in text if "؀" <= ch <= "ۿ"),
            "image_sha256": corpus.sha256(image),
            "truth_sha256": corpus.sha256(truth),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_lines'] for r in rows)} lines, "
          f"{sum(r['truth_chars'] for r in rows)} chars -> {out_dir}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--raw-json", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    stage(args.pdf, args.raw_json, args.out)


if __name__ == "__main__":
    main()
