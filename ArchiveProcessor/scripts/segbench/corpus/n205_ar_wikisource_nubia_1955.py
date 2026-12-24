#!/usr/bin/env python3
"""Stage N205: thirty Arabic prose pages of the 1955 Egyptian Antiquities Department
report on the monuments of Nubia threatened by the Aswan High Dam.

Truth is Arabic Wikisource ProofreadPage level 4 (two human contributors, validated
November 2026), taken from a saved MediaWiki API response of the pinned revisions.
Layout markup is stripped by fixed rules; nothing is read from or corrected against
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

STRATUM = "N205"
SOURCE = "ar-wikisource-nubia-monuments-1955"
INDEX = "تقرير عن أثار بلاد النوبة المهددة بالغرق لمناسبة مشروع السد العالي.pdf"
PDF_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/9/9e/"
    "%D8%AA%D9%82%D8%B1%D9%8A%D8%B1_%D8%B9%D9%86_%D8%A3%D8%AB%D8%A7%D8%B1_"
    "%D8%A8%D9%84%D8%A7%D8%AF_%D8%A7%D9%84%D9%86%D9%88%D8%A8%D8%A9_"
    "%D8%A7%D9%84%D9%85%D9%87%D8%AF%D8%AF%D8%A9_%D8%A8%D8%A7%D9%84%D8%BA%D8%B1%D9%82_"
    "%D9%84%D9%85%D9%86%D8%A7%D8%B3%D8%A8%D8%A9_%D9%85%D8%B4%D8%B1%D9%88%D8%B9_"
    "%D8%A7%D9%84%D8%B3%D8%AF_%D8%A7%D9%84%D8%B9%D8%A7%D9%84%D9%8A.pdf"
)
PDF_SHA256 = "b028f91d4d4ff3a26beb5ca42fb46aed2ca1a56b740a0d06a83293569c1e2be7"
RAW_SHA256 = "b704dbad71f3293c2eda4512cd5c507ae1425981ce7bef5d93b44b33afed3345"

# All 30 pure-Arabic prose ProofreadPage level-4 pages (no tables, footnotes, or Latin).
REVISIONS = {
    9: 645152,
    10: 642523,
    11: 645153,
    12: 642510,
    15: 645155,
    16: 642504,
    17: 642506,
    18: 642508,
    20: 642553,
    21: 642554,
    23: 642557,
    24: 642558,
    25: 643001,
    26: 643716,
    27: 644270,
    28: 643718,
    29: 643719,
    30: 643948,
    31: 645157,
    32: 643950,
    33: 643951,
    35: 643952,
    36: 644715,
    37: 644716,
    38: 644717,
    39: 644718,
    53: 645149,
    54: 644723,
    55: 644724,
    56: 645151,
}
BASMALA = "بسم الله الرحمن الرحيم"

LICENCE = (
    "Page scans: public domain (Egyptian Antiquities Department / Ministry of Education, "
    "Cairo 1955; Wikimedia Commons PDF). Transcription: Arabic Wikisource, ProofreadPage "
    "level 4 (validated November 2026), CC BY-SA 4.0."
)
CONVENTION = (
    "Single-page scan of a 1955 Cairo government archaeological report on Nubian monuments "
    "(Arabic movable-type Naskh print with Eastern Arabic numerals). Read top to bottom; "
    "headings and body paragraphs preserved as printed, running page numbers, rules and "
    "printer signatures omitted. NFC Unicode, blank lines removed."
)
CONTAMINATION = (
    "The Arabic Wikisource transcription was proofread and validated in November 2026, "
    "and the 1955 official report is not mirrored on Hindawi or Shamela, so pretraining "
    "exposure is low though undisclosed web scrapes cannot be excluded. See the CHURRO-DS "
    "audit n205-ar-wikisource-nubia-1955-churro-audit.json."
)


def clean(wikitext: str) -> str:
    body = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    body = body.replace("__NOTOC__", "").replace("'''", "")
    body = body.replace("{{بسملة}}", BASMALA + "\n")
    body = re.sub(r"\{\{nop\}\}", "", body)
    body = re.sub(r"\{\{فراغات\}\}", "", body)
    body = re.sub(r"\{\{سطر\|[^{}]*\}\}", "", body)
    body = re.sub(r"<br\s*/?>", "\n", body, flags=re.I)
    inner = re.compile(
        r"\{\{(?:أكبر(?:-1|-2|-3)?|وسط|يمين|يسار|عنوان|ع2|ع3)\|([^{}|]*)\}\}"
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
            "collection": "Egyptian Antiquities Department, Report on the Monuments of Nubia Threatened by the High Dam (Cairo, 1955)",
            "language": "Arabic",
            "script": "Arab",
            "era": "Mid-20th century (1955 Egyptian government archaeological report on Nubia)",
            "era_bucket": "1900_present",
            "document_date": "1955 CE",
            "publication_city": "Cairo",
            "publication_country": "Egypt",
            "kind": "Printed government archaeological survey report (Nubia / Nile Valley)",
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
