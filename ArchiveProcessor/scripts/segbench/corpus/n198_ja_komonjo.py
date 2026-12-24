#!/usr/bin/env python3
"""Stage 1456-1563 Japanese letters, deeds and oaths published on komonjo.princeton.edu.

The reference is the Japanese transcription on each document page. Editorial material is removed
by the source's own markup and brackets only: nothing is added, corrected or judged against a scan.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
from pathlib import Path

import extension_manifest as E

SITE = "https://komonjo.princeton.edu"
# doc: (saved page, path, image file, family, date)
DOCS = {
    "tannowa-3-16": ("3-16", "tannowa/3-16/", "3_16.jpg", "Tannowa", "1460"),
    "tannowa-3-17": ("3-17", "tannowa/3-17/", "3_17.jpg", "Tannowa", "1467"),
    "tannowa-3-18": ("3-18", "tannowa/3-18/", "3_18.jpg", "Tannowa", "1517"),
    "kozuki-01": ("document1.html", "regalia/document1.html", "document1__0.jpg", "Kozuki", "1456"),
    "kozuki-02": ("document2.html", "regalia/document2.html", "document2__0.jpg", "Kozuki", "1456"),
    "kozuki-03": ("document3.html", "regalia/document3.html", "document3__0.jpg", "Kozuki", "1478"),
    "madarajima-05": ("document-05.html", "madarajima/document-05.html", "document-05__0.jpg", "Madarajima", "1508-1525"),
    "madarajima-09": ("document-09.html", "madarajima/document-09.html", "document-09__0.jpg", "Madarajima", "1517"),
    "madarajima-10": ("document-10.html", "madarajima/document-10.html", "document-10__0.jpg", "Madarajima", "1541-1551"),
    # Each composite image holds both sheets that the page transcribes.
    "saji-oath-1": ("oath1", "kishomon/oath1/", "oath1__0.jpg", "Saji", "1556"),
    "saji-oath-2": ("oath2", "kishomon/oath2/", "oath2__0.jpg", "Saji", "1563"),
    "ouchi-letter": ("ouchi", "ouchi/", "ouchi__0.jpg", "Ouchi", "1527"),
    "ouchi-praise": ("ouchipraise", "ouchipraise/", "ouchipraise__0.jpg", "Ouchi", "1511"),
}
ANNOTATION = re.compile(r"^[ \t　]*「[^「」]*」[ \t　]*$", re.M)
EDITORIAL = re.compile(r"〔[^〔〕]*〕|[（(](?:後筆|裏?花押)[）)]")
CJK = re.compile(r"[぀-ヿ㐀-鿿豈-﫿\U00020000-\U0002ffff]")
FIELDS = {
    "track": "depth",
    "source": "princeton-komonjo",
    "language": "Japanese",
    "script": "Jpan",
    "kind": "Handwritten Japanese letters, deeds and oaths, 1456-1563 (sorobun and kana)",
    "publication_city": "not applicable (manuscript)",
    "publication_country": "Japan",
    "licence": (
        "Reproduction restricted: (c) Trustees of Princeton University and Thomas Conlan; "
        "photographs published by permission of the holding families and museums. Private benchmark use only."
    ),
    "licence_permits_images": False,
    "convention": (
        "Site transcription in manuscript line order. Removed by markup or brackets: document titles, "
        "notes, wholly corner-bracketed annotations, sheet separators, bracketed editorial readings, "
        "later-hand and monogram markers, and remaining corner brackets. The reverse-side block of the "
        "1511 commendation is omitted. Whitespace runs collapsed; NFC."
    ),
    "contamination": (
        "Some of these documents may also be printed in modern scholarly editions or collections; "
        "no CHURRO-DS pre-check match."
    ),
}


def extract(name: str, page: str) -> list[str]:
    if name == "ouchi":
        start = page.index('<div class="entry-content">')
        block = page[start:page.index("</article>", start)]
    elif name == "ouchipraise":
        start = page.index('<div class="fullwidthColumn vert">')
        block = page[start:page.index('<div class="fullwidthColumn vert">', start + 1)]
    else:
        start = page.index(">", page.index('id="transcription"')) + 1
        block = page[start:page.index("</div>", start)]
    block = re.sub(r"<!--.*?-->", "", block, flags=re.S)
    block = re.sub(r"<span class=['\"]note['\"]>.*?</span>", "", block, flags=re.S)
    paragraphs = []
    for para in re.findall(r"<p\b[^>]*>(.*?)</p>", block, re.S):
        text = re.sub(r"<br\s*/?>", "\n", " ".join(para.split("\n")))
        text = html.unescape(re.sub(r"<[^>]+>", "", text)).replace("﻿", "")
        if CJK.search(text):
            paragraphs.append(text)
    if name not in ("ouchi", "ouchipraise"):
        paragraphs = paragraphs[1:]  # the site's own title paragraph
    body = ANNOTATION.sub("", "\n".join(paragraphs))
    body = EDITORIAL.sub("", body).replace("「", "").replace("」", "")
    return [s for raw in body.split("\n") if (s := " ".join(raw.split())) and CJK.search(s)]


def build(source: Path, out: Path, stratum: str) -> list[dict]:
    """`source` holds pages/<name> (saved HTML), img/<file> and images.json (the image URLs)."""
    urls = {i["filename"]: i["url"] for i in json.loads((source / "images.json").read_text())}
    pages = []
    for doc, (name, path, image, family, date) in DOCS.items():
        raw = (source / "pages" / name).read_bytes()
        lines = extract(name, raw.decode("utf-8"))
        url = f"{SITE}/{path}"
        pages.append(E.StagedPage(
            doc,
            (source / "img" / image).read_bytes(),
            "\n".join(lines),
            fields={
                "collection": f"Komonjo (Princeton): {family} documents",
                "era": f"{date} (medieval Japan)",
                "document_date": date,
                "document_type": "documentary manuscript",
                "item_url": url,
                "reference_url": url,
                "image_url": urls[image],
                "source_reference": doc,
                "source_metadata_sha256": hashlib.sha256(raw).hexdigest(),
                "truth_lines": len(lines),
            },
            suffix=".jpg",
        ))
    return E.stage_stratum(out, pages, fields={**FIELDS, "stratum": stratum}, normalize="NFC")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--stratum", required=True)
    args = ap.parse_args()
    build(args.source, args.out, args.stratum)
