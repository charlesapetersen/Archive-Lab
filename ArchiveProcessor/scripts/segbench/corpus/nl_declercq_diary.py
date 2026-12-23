#!/usr/bin/env python3
"""Stage the pinned Huygens 1831 diary scans and publisher XML for L134."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import unicodedata
import xml.etree.ElementTree as ET

from PIL import Image

import common as corpus


STRATUM = "L134"
SOURCE = "nl-huygens-declercq-1831"
BASE = "https://resources.huygens.knaw.nl"
ITEM = f"{BASE}/retroboeken/declercq/18/1"
INDEX_SHA = "77894c4794c9fcd49bd1cb7d18b14845766dab9face363725267a27495242e7c"
BUNDLE_SHA = "82d9e56d0c4c5fc4765b1d49771e7addd925f645fd2a00b23064c4e3a2ed885a"
SCAN_NUMBERS = (*range(50, 59), *range(61, 64))
BRACKETS = re.compile(r"\[[^\[\]]*\]")
CONVENTION = (
    "One complete photographed spread per OCR input, with the two published page bodies in order. "
    "Drop square-bracketed editorial supplies and labels; no inferred readings added. "
    "Keep the edition's capitalization, punctuation, apostrophes, y/ij decisions, and inferred final n. "
    "Paragraph breaks retained; whitespace collapsed within paragraphs and Unicode NFC."
)


def extract_spread(xml: Path, label: str) -> str:
    root = ET.parse(xml).getroot()
    sides = root.findall("pagina")
    if root.tag != "declercq" or len(root) != 2 or len(sides) != 2:
        raise ValueError(f"{xml.name}: expected two publisher page bodies")
    bodies = []
    for side in sides:
        body = side.find("content")
        if side.findtext("meta/scannummer") != label or body is None:
            raise ValueError(f"{xml.name}: publisher scan identifier mismatch")
        if any(node.tag not in {"content", "p", "u"} for node in body.iter()):
            raise ValueError(f"{xml.name}: unsupported publisher markup")
        raw = "\n".join("".join(paragraph.itertext()) for paragraph in body)
        if re.search(r"\[[^\]]*\bonl\.", raw, re.IGNORECASE) or "\ufffd" in raw:
            raise ValueError(f"{xml.name}: publisher flags unreadable text")
        published = BRACKETS.sub("", raw)
        if "[" in published or "]" in published:
            raise ValueError(f"{xml.name}: ambiguous editorial brackets")
        paragraphs = [" ".join(line.split()) for line in published.splitlines()]
        text = "\n".join(paragraph for paragraph in paragraphs if paragraph)
        if len(text) < 200:
            raise ValueError(f"{xml.name}: incomplete page body")
        bodies.append(text)
    return unicodedata.normalize("NFC", "\n\n".join(bodies) + "\n")


def stage(pairs: Path, index: Path, output: Path) -> None:
    if corpus.sha256(index) != INDEX_SHA:
        raise ValueError("Unexpected Huygens index revision")
    upstream = {int(page["page_index"]): page for page in json.loads(index.read_text())["18"]}
    names = sorted(f"{number:03d}.{ext}" for number in SCAN_NUMBERS for ext in ("jpg", "xml"))
    digests = {name: corpus.sha256(pairs / name) for name in names}
    listing = "".join(f"{digest}  {name}\n" for name, digest in digests.items())
    if hashlib.sha256(listing.encode()).hexdigest() != BUNDLE_SHA:
        raise ValueError("Unexpected Huygens scan/XML revision")

    pages = output / "pages"
    pages.mkdir(parents=True, exist_ok=True)
    rows = []
    for number in SCAN_NUMBERS:
        label = f"DECLERCQ018_UBARAFXVIII_{number:03d}"
        page = upstream[number]
        source_image = pairs / f"{number:03d}.jpg"
        source_xml = pairs / f"{number:03d}.xml"
        image_url = f"{BASE}/retrofiles/declercq/werkbestanden/18/images/{source_image.name}"
        xml_url = f"{BASE}/retroapp/service_declercq/18/xml/{source_xml.name}"
        if (page["source"], page["image_url"], page["html_url"].replace("http:", "https:", 1)) != (
            "18", image_url, xml_url
        ):
            raise ValueError(f"{label}: unexpected upstream pair")
        truth = extract_spread(source_xml, label)
        with Image.open(source_image) as image:
            width, height = image.size
            if image.format != "JPEG" or width <= height:
                raise ValueError(f"{label}: expected a photographed spread")
            image.verify()
        filename = f"{SOURCE}__{label}"
        shutil.copyfile(source_image, pages / f"{filename}.jpg")
        text = pages / f"{filename}.txt"
        text.write_bytes(truth.encode("utf-8"))
        rows.append({
            "stratum": STRATUM,
            "track": "depth",
            "source": SOURCE,
            "page_id": label,
            "source_page": number,
            "source_reference": label,
            "source_metadata_sha256": INDEX_SHA,
            "reference_bytes_sha256": digests[source_xml.name],
            "collection": "Willem de Clercq, Dagboekjaar 1831, Deel XVIII",
            "language": "Dutch",
            "script": "Latn",
            "era": "1831 (19c Dutch manuscript)",
            "document_date": "1831",
            "document_type": "handwritten diary",
            "kind": "19c Dutch cursive diary",
            "item_url": ITEM,
            "image_url": image_url,
            "reference_url": xml_url,
            "licence": "1831 source manuscript, Réveil-Archief. No open reuse licence established for the Huygens scans or scholarly XML.",
            "licence_permits_images": False,
            "publish_image": False,
            "convention": CONVENTION,
            "contamination": "Public scholarly edition. Training exposure of closed models is unknown. Hold Dutch Dean and Dutch Handwriting M1 pending witness-level training clearance.",
            "width": width,
            "height": height,
            "truth_lines": len(truth.splitlines()),
            "truth_chars": len(truth.strip()),
            "image_sha256": digests[source_image.name],
            "truth_sha256": corpus.sha256(text),
        })
    corpus.write_jsonl(output / "source-pairs.jsonl", rows)
    print(f"Staged {len(rows)} complete scans ({sum(row['truth_chars'] for row in rows)} characters).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path)
    parser.add_argument("index", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    stage(args.pairs, args.index, args.output)
