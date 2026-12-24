#!/usr/bin/env python3
"""Stage 25 validated pages of "Pamagconserva at Pamaglutung Filipino" (Manila, 1934) from Wikisource.

Fixed, non-text selection: 25 evenly spaced ProofreadPage level-4 (Validated) body pages across
PDF pp. 5–164 (excluding covers, copyright, ToC, index, advert, level-1/3 pages, and multicol tables).
Images are rendered at native scan width (1000 px height-matched via pdftoppm) from the pinned
Wikimedia Commons PDF (same scan as Internet Archive item pamagconserva-at-pamaglutung-filipino).
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

from PIL import Image

import common as C  # noqa: F401  (path setup shared by the stratum scripts)
import extension_manifest as E

STRATUM = "N244"
SOURCE = "mul-wikisource-pamagconserva-1934"
INDEX = "1934 Pamagconserva at Pamaglutung Filipino.pdf"
TEXT_SHA256 = "b9235284d7afa91c7db821c907d34638ec18f857a11e05f524fd3d0f1f41420f"
PDF_SHA256 = "53716d27b972225e45422ee37a510ae7c4afc1578991c10746df44595d7bb44e"
SELECTED_PAGES = [5, 14, 20, 35, 41, 46, 52, 58, 63, 69, 76, 83, 90, 95, 100, 106, 112, 120, 128, 135, 140, 146, 153, 159, 164]

# Templates whose visible content is their positional argument(s).
WRAPPERS = {"c", "larger", "x-larger", "xx-larger", "smaller", "ppoem"}
DROPPED = {"rule", "custom rule"}  # drawn rules
TEMPLATE = re.compile(r"\{\{([^{}|]*)((?:\|[^{}]*)?)\}\}")


def expand(match: re.Match) -> str:
    name = match.group(1).strip().lower()
    if name in DROPPED:
        return ""
    if name == "gap":
        return " "
    if name not in WRAPPERS:
        raise ValueError(f"unknown template: {name}")
    args = match.group(2).split("|")[1:]
    return "|".join(a for a in args if not re.match(r"\s*(position|compact)=", a))


def strip_running_page_number(text: str, pdf_page: int) -> str:
    expected = str(pdf_page - 4)  # PDF p. 5 = printed p. 1
    lines = text.splitlines()
    if lines and lines[-1].strip() == expected:
        lines.pop()
    elif lines and lines[0].strip() == expected:
        lines.pop(0)
    return "\n".join(lines)


def validated_body(wikitext: str, pdf_page: int) -> str:
    if not re.search(r'<pagequality\s+level="4"', wikitext):
        raise ValueError(f"page {pdf_page} is not validated")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wikitext, flags=re.S)
    text = text.replace("'''", "").replace("''", "")
    previous = None
    while text != previous:
        previous = text
        text = TEMPLATE.sub(expand, text)
    text = re.sub(r"<br\s*/?>\n?", "\n", text)
    text = re.sub(r"</?(?:div|big|small|center|span)\b[^<>]*>", "", text)
    text = re.sub(r"^[ \t]*:+", "", text, flags=re.M)  # wiki indentation
    text = re.sub(r"^――――+\s*$", "", text, flags=re.M)  # decorative divider under heading
    bad = re.search(r".{0,80}([<>{}|_]|\[\[|\]\]|(?m:^==.*==$)).{0,80}", text, re.S)
    if bad:
        raise ValueError(f"page {pdf_page} leftover markup: {bad.group(0)!r}")
    lines = [re.sub(r"[ \t\u00a0]+", " ", line).strip() for line in text.splitlines()]
    text = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
    text = strip_running_page_number(text, pdf_page).strip()
    return unicodedata.normalize("NFC", text)


def pinned(path: Path, digest: str) -> bytes:
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"{path.name} does not match its pinned SHA-256")
    return data


def render(pdf: Path, number: int, work: Path) -> bytes:
    subprocess.run(["pdftoppm", "-f", str(number), "-l", str(number), "-singlefile", "-png",
                    "-scale-to-y", "1099", "-scale-to-x", "-1", str(pdf), str(work / "page")], check=True)
    out = io.BytesIO()
    with Image.open(work / "page.png") as scan:
        scan.convert("RGB").save(out, "JPEG", quality=92)
    return out.getvalue()


def stage(fetched: Path, out_dir: Path) -> None:
    pinned(fetched / "pam.pdf", PDF_SHA256)
    dump = json.loads(pinned(fetched / "pam-revs.json", TEXT_SHA256))
    revisions = {int(p["title"].rsplit("/", 1)[1]): p["revisions"][0] for p in dump["query"]["pages"]}
    pages = []
    with tempfile.TemporaryDirectory() as tmp:
        for number in SELECTED_PAGES:
            if number not in revisions:
                raise ValueError(f"missing page {number} in revisions dump")
            rev = revisions[number]
            pages.append(E.StagedPage(
                f"p{number:03d}", render(fetched / "pam.pdf", number, Path(tmp)),
                validated_body(rev["slots"]["main"]["content"], number), {
                    "source_page": number,
                    "printed_page": number - 4,
                    "source_reference": f"Page:{INDEX}/{number}@{rev['revid']}",
                    "reference_url": f"https://wikisource.org/wiki/Special:PermanentLink/{rev['revid']}",
                    "proofread_level": 4,
                }))
    E.stage_stratum(out_dir, pages, fields=dict(
        stratum=STRATUM, track="breadth", source=SOURCE, iso_639_3="pam", language="Kapampangan", script="Latn",
        era="1934", kind="1934 Kapampangan printed cookbook (colour scan)",
        document_date="1934", document_type="printed cookbook",
        publication_city="Manila", publication_country="Philippines",
        collection="Wikimedia Commons / Internet Archive (pamagconserva-at-pamaglutung-filipino), "
                   "multilingual Wikisource ProofreadPage level 4",
        item_url="https://archive.org/details/pamagconserva-at-pamaglutung-filipino",
        licence="Work: published 1934 (Manila, Philippines; author Pura Villanueva Kalaw d. 1954), "
                "public domain (Commons & Internet Archive CC0 Public Domain Mark 1.0). "
                "Transcription: Wikisource, CC BY-SA 4.0.",
        licence_permits_images=True,
        convention="Original 1930s Spanish-influenced Kapampangan orthography (e.g. qñg, c/qu, ñg) as transcribed. "
                   "Running page numbers, drawn/typographic rules, and wiki indentation excluded; italics and bold "
                   "dropped. Printed line breaks mostly kept as transcribed. NFC.",
        contamination="Public Wikisource text of a relatively obscure 1934 Kapampangan cookbook; "
                      "a general model may have seen it.",
        truth_tier="external-human-verified",
    ))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetched", type=Path, required=True, help="Directory holding pam.pdf and pam-revs.json")
    ap.add_argument("--out", type=Path, required=True, help="Staging output directory")
    args = ap.parse_args()
    stage(args.fetched, args.out)


if __name__ == "__main__":
    main()
