#!/usr/bin/env python3
"""Freeze N102: 25 late-19th-century Cairo Bulaq Press Arabic printed pages (1305 AH / 1888 CE).

Pulls human-proofread ProofreadPage transcriptions from Arabic Wikisource
(`ar.wikisource.org`, 1 validated level-4 page + 24 single-reader proofread
level-3 pages) together with matching public-domain page scans rendered at
native 600 DPI (1,750 x 2,559 px) from the Wikimedia Commons PDF of:

    Maḥmūd Ḥamdī al-Falakī, *Natāʾij al-afhām fī taqwīm al-ʿArab qabl al-Islām*,
    trans. Aḥmad Zakī Bāshā (Cairo: Bulaq Press / al-Maṭbaʿa al-Kubrā al-Amīriyya,
    1305 AH / 1888 CE).

Selection rule (deterministic, non-text): all strictly pure-prose body pages
in PDF pp. 5–68 with ProofreadPage quality level 3 or 4, zero templates, zero
HTML tags, zero brackets, zero tables, zero Latin letters, and >=300 chars;
excluding pp. 21 and 37 (bottom quire signature marks in `<noinclude>`) and
p. 39 (inline `(١)` footnote callout). Yields 25 pure-prose pages in authentic
1888 Bulaq movable-type Arabic Naskh.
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

import common as corpus
import extension_manifest as ext

STRATUM = "N102"
SOURCE = "ar-wikisource-bulaq-print-1888"
WIKISOURCE_FILE = (
    "نتائج الأفهام في تقويم العرب قبل الإسلام (1305 هـ) -محمود باشا الفلكي، ترجمة-أحمد زكي أفندي.pdf"
)
COMMONS_PDF_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/0/09/"
    "%D9%86%D8%AA%D8%A7%D8%A6%D8%AC_%D8%A7%D9%84%D8%A3%D9%81%D9%87%D8%A7%D9%85_"
    "%D9%81%D9%8A_%D8%AA%D9%82%D9%88%D9%8A%D9%85_%D8%A7%D9%84%D8%B9%D8%B1%D8%A8_"
    "%D9%82%D8%A8%D9%84_%D8%A7%D9%84%D8%A5%D8%B3%D9%84%D8%A7%D9%85_%281305_%D9%87%D9%80%29_"
    "-%D9%85%D8%AD%D9%85%D9%88%D8%AF_%D8%A8%D8%A7%D8%B4%D8%A7_%D8%A7%D9%84%D9%81%D9%84%D9%83%D9%8A%D8%8C_"
    "%D8%AA%D8%B1%D8%AC%D9%85%D8%A9-%D8%A3%D8%AD%D9%85%D8%AF_%D8%B2%D9%83%D9%8A_%D8%A3%D9%81%D9%86%D8%AF%D9%8A.pdf"
)
COMMONS_PDF_SHA1 = "75a83ba84132f43ee65de0cbdfb02b2a6ce5392b"
REVISION_URL = "https://ar.wikisource.org/wiki/Special:PermanentLink/{revid}"

# Excluded after visual contact-sheet / markup inspection:
# - p.21, p.37: bottom quire signature marks (`(٢) - نتايج الافهام`, `(٣) - نتايج الافهام`)
# - p.39: inline `(١)` footnote marker without footnote text
EXCLUDE_PAGES = {21, 37, 39}

LICENCE = (
    "Page scans: Public domain (1305 AH / 1888 CE Cairo Bulaq Press edition on Wikimedia Commons, "
    "SHA-1 75a83ba84132f43ee65de0cbdfb02b2a6ce5392b). "
    "Transcriptions: Arabic Wikisource (ar.wikisource.org, ProofreadPage quality level 4 validated "
    "[p.8] and level 3 proofread [24 pages]), CC BY-SA 4.0."
)

CONVENTION = (
    "Single-page scan of a late-19th-century Cairo Bulaq Press (al-Maṭbaʿa al-Kubrā al-Amīriyya) "
    "movable-type Arabic printed book (1305 AH / 1888 CE, framed Naskh typography, non-canonical "
    "astronomy & pre-Islamic Arab calendar treatise). Read the main body text top-to-bottom verbatim "
    "as published on Arabic Wikisource (`<noinclude>` page numbers, headers, and bottom catchwords "
    "excluded). Original-script Arabic Unicode (NFC-normalized, blank lines collapsed to single "
    "newlines, trailing whitespace trimmed; zero transliteration, zero LLM edits). Retains Bulaq "
    "historical orthography as transcribed (e.g., dotless final ya, shadda, guillemets « »). "
    "Zero templates, zero HTML tags, zero brackets, zero tables, zero Latin letters. "
    "Rendered from the Commons PDF at native 600 DPI (1,750 x 2,559 px JPEG q95)."
)

CONTAMINATION = (
    "Clean of CHURRO-DS cbeaba69 (see n102-ar-wikisource-bulaq-print-churro-audit.json). "
    "Fills the open ar-type-bulaq-movable Tier 1 coverage slot (19c Bulaq Press movable-type "
    "Arabic printed book). Strictly disjoint from existing Arabic strata (E6, N1, N40, N44, N48, "
    "N49, N53, N59, N69, N81, N87, N95). Bench images stay outside the published repo "
    "(publish_image: false)."
)

QUALITY_RE = re.compile(r'<pagequality\s+level="(\d+)"\s+user="([^"]*)"')
NOINCLUDE_RE = re.compile(r"<noinclude>.*?</noinclude>", re.S)


def extract_clean_body(wikitext: str) -> tuple[int, str, str]:
    m = QUALITY_RE.search(wikitext)
    if not m:
        raise ValueError("Missing <pagequality> tag")
    lvl = int(m.group(1))
    q_user = m.group(2)
    body = NOINCLUDE_RE.sub("", wikitext).strip()
    body = unicodedata.normalize("NFC", body)
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in body.splitlines()]
    lines = [ln for ln in lines if ln]
    cleaned = "\n".join(lines)
    return lvl, q_user, cleaned


def stage(pdf_path: Path, raw_json: Path, out_dir: Path, *, keep: bool = False) -> list[dict]:
    pdf_bytes = pdf_path.read_bytes()
    pdf_sha1 = hashlib.sha1(pdf_bytes).hexdigest()
    if pdf_sha1 != COMMONS_PDF_SHA1:
        raise ValueError(f"PDF SHA-1 mismatch: got {pdf_sha1}, expected {COMMONS_PDF_SHA1}")

    raw = json.loads(raw_json.read_text(encoding="utf-8"))
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    kept_dir = ext.kept_root() / STRATUM
    if keep:
        kept_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    for p in range(5, 69):
        if p in EXCLUDE_PAGES:
            continue
        rec = raw.get(str(p))
        if not rec:
            continue
        lvl, q_user, text = extract_clean_body(rec["wikitext"])
        if lvl not in (3, 4):
            continue
        if any(ch in text for ch in "{}[]<>|="):
            continue
        if re.search(r"[A-Za-z]", text):
            continue
        if len(text) < 300:
            continue

        pid = f"p{p:03d}"
        tmp_prefix = pages_dir / f"_tmp_{pid}"
        subprocess.check_call([
            "pdftoppm", "-jpeg", "-jpegopt", "quality=95", "-r", "600",
            "-f", str(p), "-l", str(p), str(pdf_path), str(tmp_prefix),
        ])
        matches = sorted(pages_dir.glob(f"_tmp_{pid}-*.jpg"))
        if len(matches) != 1:
            raise RuntimeError(f"Expected 1 rendered image for page {p}, got {matches}")
        img_out = pages_dir / f"{SOURCE}__{pid}.jpg"
        matches[0].rename(img_out)

        with Image.open(img_out) as im:
            width, height = im.size

        txt_out = pages_dir / f"{SOURCE}__{pid}.txt"
        txt_out.write_text(text, encoding="utf-8")

        if keep:
            shutil.copy2(img_out, kept_dir / img_out.name)
            shutil.copy2(txt_out, kept_dir / txt_out.name)

        rev_id = rec["rev_id"]
        ar_chars = sum(1 for ch in text if "\u0600" <= ch <= "\u06FF")
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": p,
            "source_filename": WIKISOURCE_FILE,
            "collection": (
                "Maḥmūd Ḥamdī al-Falakī, Natāʾij al-afhām fī taqwīm al-ʿArab qabl al-Islām "
                "(trans. Aḥmad Zakī Bāshā; Cairo: Bulaq Press, 1305 AH / 1888 CE)"
            ),
            "language": "Arabic",
            "script": "Arab",
            "era": "Late 19th century (1305 AH / 1888 CE Bulaq Press movable-type Arabic print)",
            "era_bucket": "1750_1900",
            "document_date": "1305 AH / 1888 CE",
            "publication_city": "Bulaq, Cairo",
            "publication_country": "Egypt",
            "kind": "Printed book (Cairo Bulaq Press movable-type Naskh; historical astronomy & calendrics)",
            "item_url": f"https://ar.wikisource.org/wiki/فهرس:{WIKISOURCE_FILE}",
            "image_url": f"{COMMONS_PDF_URL}#page={p}",
            "reference_url": REVISION_URL.format(revid=rev_id),
            "wikisource_page_title": rec["title"],
            "wikisource_revision_id": rev_id,
            "wikisource_quality_level": lvl,
            "wikisource_proofreader": q_user,
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(text.splitlines()),
            "truth_chars": len(text),
            "arabic_chars": ar_chars,
            "image_sha256": corpus.sha256(img_out),
            "truth_sha256": corpus.sha256(txt_out),
        })

    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    digest = corpus.sha256(out_dir / "source-pairs.jsonl")
    total_lines = sum(r["truth_lines"] for r in rows)
    total_chars = sum(r["truth_chars"] for r in rows)
    print(f"Staged {len(rows)} pages, {total_lines} paragraphs/lines, {total_chars} chars -> {out_dir}")
    print(f"source-pairs.jsonl sha256: {digest}")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--raw-json", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()
    stage(args.pdf, args.raw_json, args.out, keep=args.keep)


if __name__ == "__main__":
    main()
