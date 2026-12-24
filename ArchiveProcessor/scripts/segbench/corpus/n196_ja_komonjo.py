#!/usr/bin/env python3
"""Stage the pre-Edo Japanese documents published on komonjo.princeton.edu.

The reference is the Japanese transcription on each document page. Editorial material is removed
by the source's own markup and labels only: nothing is added, corrected or judged against a scan.
Images are reassembled from each page's Zoomify tiles at full resolution.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import io
import json
import re
from pathlib import Path

from PIL import Image

import extension_manifest as E

SITE = "https://komonjo.princeton.edu"
# Migita 02 is left out: its text reads "as listed above" with no list. Awazu 15 is a 1733 colophon.
DOCS = ([f"kumagai-{n}" for n in range(1, 14)]
        + [f"migita-{n:02d}" for n in (1, 3, 4, 5, 6)]
        + [f"awazu-{n:02d}" for n in range(1, 15)]
        + [f"uesugi-{n:02d}" for n in range(1, 4)])
DATES = {"kumagai": "1332-1333", "migita": "1332-1333", "awazu": "1470-1546", "uesugi": "1559"}
VERSO = re.compile(r"^[（(]?(端裏書|端裏銘|端裏|包紙ウハ書|封紙ウワ書)[）)]?$")
WRAPPER = ("包紙", "封紙")
LABEL = re.compile(r"^([（(][^（()）]*[）)]|〈[^〉]*〉|⦗[^⦘]*⦘)$")
MONOGRAM = re.compile(r"[（(]裏?花押[）)]+")
CJK = re.compile(r"[぀-ヿ㐀-鿿豈-﫿\U00020000-\U0002ffff]")
FIELDS = {
    "track": "depth",
    "source": "princeton-komonjo",
    "language": "Japanese",
    "script": "Jpan",
    "kind": "Handwritten medieval Japanese documents (kanbun and kana)",
    "publication_city": "not applicable (manuscript)",
    "publication_country": "Japan",
    "licence": (
        "Reproduction restricted: (c) Trustees of Princeton University and Thomas Conlan; "
        "photographs published by permission of the holding families and museums. Private benchmark use only."
    ),
    "licence_permits_images": False,
    "convention": (
        "Site transcription in manuscript line order. Removed by markup or label: document titles, "
        "editorial notes and annotations, verso and wrapper inscriptions, parenthesised labels, "
        "monogram markers and corner brackets. Whitespace runs collapsed; NFC."
    ),
    "contamination": (
        "Several of these families' documents are also printed in modern scholarly editions; "
        "no CHURRO-DS pre-check match."
    ),
}


def extract(page: str) -> list[str]:
    start = page.index('<div class="entry-content">')
    body = page[start:page.index("</article>", start)]
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r'<div class="tippy".*?</div>', "", body, flags=re.S)
    body = re.sub(r"<span class=['\"]note['\"]>.*?</span>", "", body, flags=re.S)
    body = re.sub(r"\[note\].*?\[/note\]", "", body, flags=re.S)
    lines: list[str] = []
    for attrs, para in re.findall(r"<p\b([^>]*)>(.*?)</p>", body, re.S):
        if 'class="anno"' in attrs:
            continue
        title = not lines and re.match(r"\s*<(strong|b)>", para)
        text = html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<br\s*/?>", "\n", para)))
        solid = re.sub(r"\s", "", text)
        if title or not solid or len(CJK.findall(solid)) / len(solid) < 0.5:
            continue
        lines += [s for raw in text.split("\n") if (s := " ".join(raw.split())) and not s.startswith("[note]")]
    kept: list[str] = []
    verso = ""
    for line in lines:
        if m := VERSO.match(line):
            verso = m.group(1)
            continue
        if verso and (line.startswith("「") or verso.startswith(WRAPPER)):
            verso = ""
            continue
        verso = ""
        line = MONOGRAM.sub("", line).replace("「", "").replace("」", "").strip()
        if line and not LABEL.match(line):
            kept.append(line)
    return kept


def stitch(tiles: Path) -> bytes:
    props = (tiles / "ImageProperties.xml").read_text()
    width = int(re.search(r'WIDTH="(\d+)"', props).group(1))
    height = int(re.search(r'HEIGHT="(\d+)"', props).group(1))
    level = 0
    while 256 << level < max(width, height):
        level += 1
    image = Image.new("RGB", (width, height))
    for x in range((width + 255) // 256):
        for y in range((height + 255) // 256):
            image.paste(Image.open(tiles / f"{level}-{x}-{y}.jpg").convert("RGB"), (x * 256, y * 256))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=95)
    return out.getvalue()


def build(source: Path, out: Path, stratum: str) -> list[dict]:
    """`source` holds pages/<doc> (saved HTML) and tiles/<doc>/ (properties and full-level tiles)."""
    pages = []
    for doc in DOCS:
        raw = (source / "pages" / doc).read_bytes()
        family = doc.split("-")[0]
        url = f"{SITE}/{doc}/"
        lines = extract(raw.decode("utf-8"))
        pages.append(E.StagedPage(
            doc,
            stitch(source / "tiles" / doc),
            "\n".join(lines),
            fields={
                "collection": f"Komonjo (Princeton): {family.title()} documents",
                "era": f"{DATES[family]} (medieval Japan)",
                "document_date": DATES[family],
                "document_type": "documentary manuscript",
                "item_url": url,
                "reference_url": url,
                "image_url": url,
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
