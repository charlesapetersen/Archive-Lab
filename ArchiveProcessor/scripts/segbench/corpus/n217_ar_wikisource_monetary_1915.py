#!/usr/bin/env python3
"""Stage N217: twenty Arabic prose pages of the 1915 Cairo monograph
"Islah nizam al-naqd fi Misr" (Reform of the Monetary System in Egypt)
by Mustafa Badawi al-Shiti (1334 AH / 1915 CE).

Truth is Arabic Wikisource ProofreadPage level 4 (validated April-May 2026),
taken from a saved MediaWiki API response of the pinned revisions. Layout
markup is stripped by fixed rules; nothing is read from or corrected against
the scans.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "N217"
SOURCE = "ar-wikisource-egypt-monetary-1915"
INDEX = "إصلاح نظام النقد في مصر.pdf"
PDF_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/f/fe/"
    "%D8%A5%D8%B5%D9%84%D8%A7%D8%AD_%D9%86%D8%B8%D8%A7%D9%85_"
    "%D8%A7%D9%84%D9%86%D9%82%D8%AF_%D9%81%D9%8A_%D9%85%D8%B5%D8%B1.pdf"
)
PDF_SHA256 = "4089bb4753352ddffeb51955937c7490f05bb59cd7647b21e22fe60a7e6cd3b7"
RAW_SHA256 = "62561656d4c6ee110fdcb8b2f5165030d9793ee9c96f78cd0805c44d51b2bcf4"

# All 20 pure-Arabic prose ProofreadPage level-4 pages (no footnotes, fractions,
# tables, images, basmala template, or Latin text).
REVISIONS = {
    3: 608382,
    4: 608153,
    6: 608357,
    8: 608158,
    10: 608160,
    11: 608161,
    13: 608181,
    16: 608183,
    17: 608184,
    20: 608187,
    22: 608189,
    23: 608169,
    25: 608191,
    26: 608192,
    31: 608393,
    34: 608395,
    36: 608397,
    37: 608211,
    38: 608398,
    39: 608208,
}

LICENCE = (
    "Page scans: public domain (PD-Egypt / PD-old-assumed-expired; Matba'at Idarat "
    "Awqaf al-Hilmiyya bi-l-Madrasa al-Sina'iyya al-Ilhamiyya, Cairo 1915 / 1334 AH; "
    "Wikimedia Commons PDF). Transcription: Arabic Wikisource, ProofreadPage level 4 "
    "(validated April-May 2026), CC BY-SA 4.0."
)
CONVENTION = (
    "Single-page scan of a 1915 (1334 AH) Cairo printed Arabic economics monograph "
    "(movable-type Naskh print with Eastern Arabic numerals). Read top to bottom; "
    "headings and body paragraphs preserved as printed, running headers/page numbers "
    "omitted. NFC Unicode, blank lines removed. Two occurrences of U+06A9 (keheh) "
    "and one U+067E (peh) are retained as transcribed on Arabic Wikisource."
)
CONTAMINATION = (
    "The 1915 monograph is non-canonical Egyptian monetary policy prose not mirrored "
    "on Hindawi or Shamela, and the Arabic Wikisource ProofreadPage level-4 "
    "transcription was validated in April-May 2026. Pretraining exposure is low "
    "though undisclosed web scrapes cannot be excluded. See the CHURRO-DS audit "
    "n217-ar-wikisource-egypt-monetary-1915-churro-audit.json."
)


def clean(wikitext: str) -> str:
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    body = body.replace("'''", "")
    inner = re.compile(r"\{\{(?:ع|ع2|ع3|وسط)\|([^{}|]*)\}\}")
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
            raise ValueError(f"SHA-256 mismatch: {path} ({corpus.sha256(path)} != {want})")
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
            "pdftoppm", "-jpeg", "-jpegopt", "quality=95", "-r", "200",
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
            "collection": "Mustafa Badawi al-Shiti, Islah nizam al-naqd fi Misr (Cairo, 1915 / 1334 AH)",
            "language": "Arabic",
            "script": "Arab",
            "era": "Early 20th century (1915 Egyptian economics monograph)",
            "era_bucket": "1900_present",
            "document_date": "1915 CE",
            "publication_city": "Cairo",
            "publication_country": "Egypt",
            "kind": "Printed Arabic economics and monetary-reform monograph (Egypt / Nile Valley)",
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
            "arabic_chars": sum(1 for ch in text if "\u0600" <= ch <= "\u06ff"),
            "image_sha256": corpus.sha256(image),
            "truth_sha256": corpus.sha256(truth),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(
        f"Staged {len(rows)} pages, {sum(r['truth_lines'] for r in rows)} lines, "
        f"{sum(r['truth_chars'] for r in rows)} chars -> {out_dir}"
    )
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
