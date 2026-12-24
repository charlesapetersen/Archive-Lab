#!/usr/bin/env python3
"""Stage N232: 30 folio sides of fourteenth-century Old Georgian Nuskhuri from the
Typikon of the Georgian Monastery of the Holy Cross (Bodleian MS. Georg. d. 2).

Truth is the diplomatic text of the Wardrops' Collection Online TEI edition (2019),
extracted by the fixed rules below; nothing is authored, checked or corrected by an
LLM or against the scans.

Selection: folio sides written only by the main hand (h2), with no added, deleted,
missing, damaged, unclear or numeral markup, no Mkhedruli letter, 10 to 26 lines
and an immediately following side in the image manifest; 30 evenly spaced.

`urls` writes the fetch-job manifest for the chosen images; `stage` builds the pages.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import unicodedata

from PIL import Image

import common as corpus

STRATUM = "N232"
SOURCE = "ka-wco-typikon-nuskhuri"
PAGES = 30
XML_NAME = "MS_Georg_d_2.xml"
MANIFEST_NAME = "9a0a6781-6341-4ae8-9cb7-6fda30ceed90.json"
XML_URL = "https://manuscript.iliauni.edu.ge/xml/MS_Georg_d_2.xml"
ITEM_URL = "https://digital.bodleian.ox.ac.uk/objects/9a0a6781-6341-4ae8-9cb7-6fda30ceed90/"
XML_SHA256 = "13dee738b8b4b4f817a9ba7bc1086ad0ae8dc402c985a3336e14f826b87bbfdf"
# Folio sides the edition's handNotes give to other hands.
OTHER_HANDS = set(
    "2v 27v 39r 39v 40v 41v 42r 54r 57r 59r 95(1)v 104r 112r 118v 119v 121r 121v "
    "127r 146r 160r 168r 172r 173v 174r 221r".split()
)
EXCLUDED_MARKUP = r"<(?:add|gap|damage|unclear|del|subst|supplied|foreign|figure|num|note)\b"

LICENCE = (
    "Transcription: Wardrops' Collection Online TEI edition (Bodleian Libraries, "
    "2019), CC BY-NC-SA 3.0. Images: (c) Bodleian Libraries, University of Oxford, "
    "CC BY-NC 4.0. Sealed extension holdout (publish_image: false)."
)

CONVENTION = (
    "Old Georgian diplomatic transcription: Nuskhuri letters (U+2D00-2D2F) with "
    "Asomtavruli initials (U+10A0-10CF), red ink not marked. Abbreviations are not "
    "expanded; the titlo is U+0360. The mark U+10FB and full stops are kept. One "
    "output line per manuscript line, as the edition breaks them. Folio numbers, "
    "marginal section numerals, quire marks and later stamps are not transcribed. NFC."
)

CONTAMINATION = (
    "The TEI edition and the Bodleian images have been public since 2019. A typikon "
    "is a liturgical rule book, not scripture, though its calendar cites reading "
    "incipits, which models may know."
)


def pages(xml: str, labels: list[str]) -> list[tuple[str, int, str]]:
    """Every eligible (folio, chapter, text) in manuscript order."""
    body = xml[xml.index('<div type="original"'):xml.index('<div type="translation"')]
    breaks = list(re.finditer(r'<pb f="([^"]+)"[^>]*?xml:id="pb-orig[^>]*/>', body))
    out = []
    for this, following in zip(breaks, breaks[1:]):
        folio, segment = this.group(1), body[this.end():following.start()]
        at = labels.index(f"fol. {folio}")
        if (
            folio in OTHER_HANDS
            or labels[at + 1] != f"fol. {following.group(1)}"
            or re.search(EXCLUDED_MARKUP, segment)
            or re.search(r'hand="#h(?!2")', segment)
        ):
            continue
        marked = re.sub(r"<lb\b[^>]*/>|</p>|</head>", "\x00", segment)
        plain = re.sub(r"<[^>]+>", "", marked)
        lines = [" ".join(line.split()) for line in plain.split("\x00")]
        lines = [line for line in lines if line]
        text = unicodedata.normalize("NFC", "\n".join(lines))
        if re.search("[ა-ჺჼ-ჿ]", text) or not 10 <= len(lines) <= 26:
            continue
        chapters = re.findall(r'<div type="chapter" n="(\d+)"', body[:this.end()])
        out.append((folio, int(chapters[-1]), text))
    return out


def select(data: Path) -> list[tuple[str, int, str, str]]:
    """The chosen (folio, chapter, text, image service URL)."""
    xml_path = data / XML_NAME
    if corpus.sha256(xml_path) != XML_SHA256:
        raise ValueError(f"TEI changed: {corpus.sha256(xml_path)}")
    manifest = json.loads((data / MANIFEST_NAME).read_text(encoding="utf-8"))
    canvases = manifest["sequences"][0]["canvases"]
    services = {c["label"]: c["images"][0]["resource"]["service"]["@id"] for c in canvases}
    pool = pages(xml_path.read_text(encoding="utf-8"), [c["label"] for c in canvases])
    step = len(pool) / PAGES
    if step < 1:
        raise ValueError("not enough eligible pages")
    chosen = [pool[int((i + 0.5) * step)] for i in range(PAGES)]
    return [(f, c, t, services[f"fol. {f}"]) for f, c, t in chosen]


def page_id(folio: str) -> str:
    return "georgd2-f" + folio.replace("(", "_").replace(")", "")


def stage(data: Path, images: Path, out_dir: Path) -> None:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for folio, chapter, truth, service in select(data):
        pid = page_id(folio)
        image = pages_dir / f"{SOURCE}__{pid}.jpg"
        text = pages_dir / f"{SOURCE}__{pid}.txt"
        image.write_bytes((images / f"{pid}.jpg").read_bytes())
        text.write_bytes((truth + "\n").encode("utf-8"))
        with Image.open(image) as im:
            width, height = im.size
        rows.append({
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "page_id": pid,
            "source_page": folio,
            "source_reference": f"{XML_NAME}, fol. {folio}, chapter {chapter}",
            "source_metadata_sha256": XML_SHA256,
            "collection": "Oxford, Bodleian Libraries, MS. Georg. d. 2 (Wardrop Collection)",
            "language": "Old Georgian",
            "script": "Geor",
            "era": "14th century",
            "document_date": "1300/1399",
            "document_type": "handwriting",
            "publication_city": "Jerusalem",
            "publication_country": "",
            "kind": "Paper manuscript codex, typikon (liturgical rule book), Nuskhuri hand",
            "item_url": ITEM_URL,
            "image_url": f"{service}/full/2000,/0/default.jpg",
            "reference_url": XML_URL,
            "licence": LICENCE,
            "licence_permits_images": True,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": CONTAMINATION,
            "width": width,
            "height": height,
            "truth_lines": len(truth.splitlines()),
            "truth_chars": len(truth),
            "image_sha256": corpus.sha256(image),
            "truth_sha256": hashlib.sha256((truth + "\n").encode("utf-8")).hexdigest(),
        })
    corpus.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} pages, {sum(r['truth_chars'] for r in rows):,} chars -> {out_dir}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["urls", "stage"])
    ap.add_argument("data_dir", type=Path, help="holds the TEI file and the IIIF manifest")
    ap.add_argument("out", type=Path, help="urls: manifest file; stage: stage directory")
    ap.add_argument("--images", type=Path, help="stage: the fetched images")
    args = ap.parse_args()
    if args.step == "urls":
        files = [
            {"url": f"{service}/full/2000,/0/default.jpg", "filename": f"{page_id(folio)}.jpg"}
            for folio, _, _, service in select(args.data_dir)
        ]
        args.out.write_text(json.dumps({"files": files}, indent=1), encoding="utf-8")
    else:
        stage(args.data_dir, args.images, args.out)


if __name__ == "__main__":
    main()
