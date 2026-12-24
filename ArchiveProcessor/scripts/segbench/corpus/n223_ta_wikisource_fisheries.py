#!/usr/bin/env python3
"""Stage 12 proofread pages of the 1921 Madras aquarium guide from Tamil Wikisource (Tier 2).

Fixed, non-text selection: every ProofreadPage level 3 or 4 page of the index that carries
transcribed text (the level 3 title page is an image crop only). Images are the JPEGs embedded
in the Commons scan PDF, unchanged.
"""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import unicodedata

import common as C
import extension_manifest as E

STRATUM = "N223"
SOURCE = "ta-wikisource-madras-aquarium-1921"
INDEX = "1921-சென்னை மீன் செய்குளங்களின் அறிவிப்பு புஸ்தகம்.pdf"
PDF_SHA256 = "c5e6526e0bd3defde2313b56a664525fd25946e4df6b645ba34544091f017669"
TEXT_SHA256 = "c362de57b670a3ba9ef5367eba40900fdf0bf64fb6f72aa84c9a9e0d5812e5e8"
REVISIONS = {4: 1473886, 5: 1509130, 6: 1518364, 13: 1509132, 17: 1471051, 18: 1467845,
             20: 1507554, 21: 1507461, 22: 1509129, 24: 1507462, 28: 1507463, 31: 1468119}


def proofread_body(wikitext: str) -> tuple[int, str]:
    quality = re.search(r'<pagequality\s+level="(\d)"', wikitext)
    if not quality or quality.group(1) not in ("3", "4"):
        raise ValueError("page is not proofread or validated")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    # An OCR-export separator (and page number) the proofreaders left at the head of some pages.
    text = re.sub(r"\ufeff_{8,}\s*(?:\d{1,2}(?=\n))?", "", text)
    text = text.replace("''", "")  # MediaWiki italics, as the rendered page shows
    text = re.sub(r"\{\{Css image crop\s*\|[^{}]*\}\}", "", text)
    text = text.replace("{{block_center|<poem></poem>}}", "")
    text = re.sub(r"\{\{center\|\{\{larger\|<b>([^{}<>|]*)</b>\}\}\}\}", r"\1", text)
    text = html.unescape(text)
    if re.search(r"[<>{}\[\]|_\ufeff]", text):
        raise ValueError(f"leftover markup: {text[:300]!r}")
    lines = [re.sub(r"[ \t\u00a0]+", " ", line).strip() for line in text.splitlines()]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    return int(quality.group(1)), unicodedata.normalize("NFC", text)


def stage(pdf: Path, dump: Path, out_dir: Path) -> None:
    for path, pinned in ((pdf, PDF_SHA256), (dump, TEXT_SHA256)):
        if hashlib.sha256(path.read_bytes()).hexdigest() != pinned:
            raise ValueError(f"{path.name} does not match its pinned SHA-256")
    revisions = {int(p["title"].rsplit("/", 1)[1]): p["revisions"][0]
                 for p in json.loads(dump.read_text(encoding="utf-8"))["query"]["pages"]}
    pages = []
    for number, revid in REVISIONS.items():
        rev = revisions[number]
        if rev["revid"] != revid:
            raise ValueError(f"page {number}: revision {rev['revid']}, pinned {revid}")
        content = rev.get("slots", {}).get("main", {}).get("content", rev.get("content"))
        level, truth = proofread_body(content)
        pages.append(E.StagedPage(f"p{number:02d}", C.pdf_extract_jpegs(pdf, number)[0], truth, {
            "source_page": number,
            "source_reference": f"{INDEX}/{number}@{revid}",
            "reference_url": f"https://ta.wikisource.org/wiki/Special:PermanentLink/{revid}",
            "proofread_level": level,
        }))
    E.stage_stratum(out_dir, pages, fields=dict(
        stratum=STRATUM, track="breadth", source=SOURCE, iso_639_3="tam", language="Tamil", script="Taml",
        era="1921 (early 20th c. government printing)",
        kind="Early 20th-century Tamil letterpress government guidebook",
        document_date="1921", document_type="printed museum guidebook",
        publication_city="Chennai", publication_country="India",
        collection="James Hornell, Madras Aquarium guide booklet (Government Press, Madras, 1921)",
        item_url="https://commons.wikimedia.org/wiki/File:" + INDEX.replace(" ", "_"),
        licence="Scan: 1921 Government Press, Madras, marked public domain on Wikimedia Commons. "
                "Transcription: Tamil Wikisource, CC BY-SA 4.0.",
        licence_permits_images=True,
        convention="Original spelling as transcribed, including apparent transcription slips; one printed quotation "
                   "pair that the wikitext renders as italics has no quote marks. Running "
                   "heads and printed page numbers excluded; figure captions and parenthesised English "
                   "glosses included; line breaks as proofread (often rejoined into paragraphs). NFC.",
        contamination="Public Tamil Wikisource text of a little-mirrored government booklet; a general "
                      "model may have seen it.",
        truth_tier="external-human-unreviewed",
    ))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf", type=Path)
    ap.add_argument("dump", type=Path, help="MediaWiki revisions JSON (formatversion=2)")
    ap.add_argument("out_dir", type=Path)
    args = ap.parse_args()
    stage(args.pdf, args.dump, args.out_dir)


if __name__ == "__main__":
    main()
