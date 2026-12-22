#!/usr/bin/env python3
"""Stage a sealed draw of bilingual nineteenth-century Gaelic Journal pages."""
from __future__ import annotations

import argparse
from hashlib import sha256
from html import unescape
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import unicodedata
from urllib.parse import quote

from PIL import Image

import extension_manifest as ext

TITLE = "Irisleabhar na Gaedhilge / The Gaelic Journal"
SOURCE = "gaelic-journal-dublin"
ITEM_URL = "https://wikisource.org/wiki/Irisleabhar_na_Gaedhilge"
SCANS = {
    "v01": (
        "Irisleabhar na Gaedhilge vol 1 no 1.djvu",
        "959675c5d079b8050af8d915e88e580f5453d29b21675841993e9472c63e674f",
        "1882",
        {12: 748089, 13: 747930, 31: 778642, 34: 747954, 35: 747951},
    ),
    "v56": (
        "Irisleabhar na Gaedhilge vols 5+6.djvu",
        "01a89f0521fafb15f483e487878d60a9c7aed4a0bf671a393198fb15b94bce3f",
        "1894–1895",
        {
            10: 869621, 11: 869625, 12: 869624, 31: 869070, 33: 869148,
            35: 869044, 60: 868901, 76: 869401, 77: 869649, 78: 869650,
            91: 870581, 92: 870588, 166: 868537, 178: 869574, 179: 869575,
        },
    ),
}
QUALITY = re.compile(r'<pagequality\s+level="3"\s+user="[^"]+"\s*/>')
TEMPLATE = re.compile(r'\{\{([^{}]*)\}\}')
FORMATTING = {
    "insular", "c", "center", "center block", "right", "sc", "smaller",
    "small-caps", "blackletter", "gesperrt", "xxx-larger", "larger", "xx-larger", "x-larger", "outdent", "b", "i",
}
LAYOUT_PARAMETER = re.compile(r"^(?:[\w-]+\s*=|-?\d+(?:\.\d+)?\s*(?:em|px|pt|%|rem)\s*$)", re.I)
ESCAPED_EQUALS = "\ue000"
DOTTED_LETTERS = set("ḃċḋḟġṁṗṡṫḂĊḊḞĠṀṖṠṪ")


def expand_template(match: re.Match[str]) -> str:
    name, *args = match[1].split("|")
    name = name.strip().casefold()
    if name in FORMATTING and len(args) == 1 and not LAYOUT_PARAMETER.match(args[0].strip()):
        return args[0]
    if name == "=" and not args:
        # A printed equals sign supplied by this template is not a named parameter.
        return ESCAPED_EQUALS
    if name == "gap":
        return " "
    if name in {"anchor", "rule", "hr", "nop", "*"}:
        return ""
    raise ValueError(f"Unsupported Wikisource template: {name!r}")


def published_body(raw: str) -> str:
    if not QUALITY.search(raw):
        raise ValueError("Expected a human-proofread level-3 page revision")
    if ESCAPED_EQUALS in raw:
        raise ValueError("Unexpected private-use character in the published revision")
    text = re.sub(r"<noinclude>.*?</noinclude>", "", raw, flags=re.S)
    text = re.sub(r'<section\s+(?:begin|end)="[^"]*"\s*/>', "", text)
    text = re.sub(r"<!--.*?-->", "", text, flags=re.S)
    text = re.sub(r"</?small>", "", text, flags=re.I)
    text = re.sub(r"</?poem>|<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"'{2,5}", "", text)
    while TEMPLATE.search(text):
        text = TEMPLATE.sub(expand_template, text)
    text = unicodedata.normalize("NFC", unescape(text.replace(ESCAPED_EQUALS, "=")))
    if re.search(r"[<>{}\[\]|\ufffd]", text):
        raise ValueError("Unsupported Wikisource markup in selected body")
    text = "\n".join(" ".join(line.split()) for line in text.splitlines() if line.strip())
    if any(unicodedata.category(c).startswith("C") and c != "\n" for c in text):
        raise ValueError("Unsupported Unicode in selected body")
    if len(text) < 1000 or sum(c in DOTTED_LETTERS for c in text) < 20:
        raise ValueError("Expected substantial bilingual body with Gaelic type")
    return text


def render_page(scan: Path, leaf: int) -> bytes:
    pixels = subprocess.check_output([
        "ddjvu", "-format=ppm", f"-page={leaf}", "-size=1400x2100", str(scan), "-",
    ])
    with Image.open(BytesIO(pixels)) as image:
        output = BytesIO()
        image.convert("RGB").save(output, format="JPEG", quality=95)
    return output.getvalue()


def stage(scans: Path, revision_files: list[Path], output: Path):
    published = {}
    for file in revision_files:
        for page in json.loads(file.read_bytes())["query"]["pages"]:
            revision, = page["revisions"]
            revision_id = revision["revid"]
            if revision_id in published:
                raise ValueError(f"Duplicate revision in receipts: {revision_id}")
            published[revision_id] = (page["title"], revision["slots"]["main"]["content"])

    pages = []
    for volume, (name, digest, date, draw) in SCANS.items():
        scan = scans / name.replace("+", "_").replace(" ", "_")
        if sha256(scan.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected source bytes for {scan.name}")
        for leaf, revision in draw.items():
            title, raw = published[revision]
            if title != f"Page:{name}/{leaf}":
                raise ValueError(f"Wrong page for Wikisource revision {revision}")
            pages.append(ext.StagedPage(
                f"{volume}-p{leaf:03}",
                render_page(scan, leaf),
                published_body(raw),
                {
                    "document_date": date,
                    "source_page": leaf,
                    "image_url": f"https://commons.wikimedia.org/wiki/File:{quote(name.replace(' ', '_'))}#page={leaf}",
                    "reference_url": f"https://wikisource.org/wiki/Special:PermanentLink/{revision}",
                    "source_pdf_sha256": digest,
                },
            ))

    return ext.stage_stratum(output, pages, fields={
        "stratum": "N107",
        "source": SOURCE,
        "track": "breadth",
        "collection": TITLE,
        "language": "Irish",
        "script": "Latn",
        "era": "1882–1895 (Gaelic Revival)",
        "document_type": "periodical",
        "kind": "Bilingual Cló Gaelach and Roman-type periodical",
        "publication_city": "Dublin",
        "publication_country": "Ireland",
        "item_url": ITEM_URL,
        "licence": "Facsimiles public domain; Wikisource transcriptions CC BY-SA 4.0. Evaluation only.",
        "licence_permits_images": False,
        "convention": (
            "Published Wikisource page body in original Irish and English orthography, including dotted "
            "lenition and Tironian et. Keep editorially transcribed body in source order. Drop running matter, "
            "section and formatting markup, comments, and decorative rules. Collapse whitespace and apply NFC."
        ),
        "contamination": (
            "Wikisource and Royal Irish Academy publish the text openly; opaque pretraining exposure is possible. "
            "Selected leaves exclude identified canonical serializations and reprinted lesson material. "
            "The pinned CHURRO-DS cbeaba69 audit found zero image, passage, and held-out matches. "
            "Exclude the Irish Transkribus model #56262 pending its title inventory, and any model shown "
            "to have trained on these paired inputs."
        ),
    }, image_checks={"min_side": 800, "portrait": True})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scans", type=Path, help="Directory holding both pinned Wikimedia DjVus")
    parser.add_argument("output", type=Path, help="Scratch staging directory")
    parser.add_argument("revisions", type=Path, nargs="+", help="MediaWiki revision JSON receipts")
    args = parser.parse_args()
    stage(args.scans, args.revisions, args.output)


if __name__ == "__main__":
    main()
