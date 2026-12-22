#!/usr/bin/env python3
"""Stage the Real Biblioteca II/2923 folios against the Colección Mutis edition."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import unicodedata
from urllib.parse import parse_qs, urlsplit

from bs4 import BeautifulSoup, NavigableString
from PIL import Image

import gt_integrity as gt

STRATUM = "L76"
SOURCE = "real-biblioteca-ii-2923"
TITLE = "Vocabulario Mosco, 1612 (Real Biblioteca II/2923, 18th-century copy)"
CATALOGUE = "https://rbdigital.realbiblioteca.es/s/realbiblioteca/item/15104"
INDEX = "https://coleccionmutis.cubun.org/Manuscrito_2923_BPRM"
SCAN_SERVICE = "https://imagenes.patrimonionacional.es/iiif/2/II-2923%2F"
CONVENTION = (
    "Split each archive spread at x=1998 without resampling. Use only the publisher's "
    "single-folio transcription stream, omitting the linked editorial note markers. "
    "Flatten styling and superscripts, retain the edition's spelling and uncertainty marks, "
    "normalize whitespace at HTML line and block breaks, and apply Unicode NFC."
)
SPREADS = tuple(range(13, 33))
BREAKS = {"br", "center", "div", "h2", "h3", "hr", "p"}


def extract_folio(payload, folio):
    soup = BeautifulSoup(payload, "html.parser")
    links = soup.select("#t-permalink a[href]")
    blocks = soup.select('.mw-parser-output div[style*="left: -9999px"]')
    if len(links) != 1 or len(blocks) != 1:
        raise ValueError(f"Unexpected publisher page structure for {folio}")
    query = parse_qs(urlsplit(links[0]["href"]).query)
    revisions = query.get("oldid", [])
    if query.get("title") != [f"Manuscrito_2923_BPRM/fol_{folio}"] or len(revisions) != 1:
        raise ValueError(f"Publisher permalink does not identify folio {folio}")

    block = blocks[0]
    for note in block.select("sup.reference"):
        note.decompose()
    lines, fragments = [], []

    def flush():
        line = " ".join("".join(fragments).split())
        if line:
            lines.append(unicodedata.normalize("NFC", line))
        fragments.clear()

    def visit(node):
        if isinstance(node, NavigableString):
            fragments.append(str(node))
            return
        if node.name in BREAKS:
            flush()
        for child in node.children:
            visit(child)
        if node.name in BREAKS:
            flush()

    visit(block)
    if len(lines) < 8 or sum(map(len, lines)) < 180:
        raise ValueError(f"Missing or unusually short publisher transcription for {folio}")
    return "\n".join(lines) + "\n", int(revisions[0])


def stage(cache, output):
    pages = output / "pages"
    pages.mkdir(parents=True)
    rows = []
    for number in SPREADS:
        raw_scan = (cache / f"scan-{number:04d}.jpg").read_bytes()
        image_url = f"{SCAN_SERVICE}{number:04d}.JPG/full/full/0/default.jpg"
        with Image.open(BytesIO(raw_scan)) as spread:
            if spread.size != (3956, 2704) or spread.format != "JPEG":
                raise ValueError(f"Unexpected archive image format for spread {number}")
            for folio, left, right in ((f"{number - 6}v", 0, 1998), (f"{number - 5}r", 1998, 3956)):
                raw_edition = (cache / f"folio-{folio}.html").read_bytes()
                text, revision = extract_folio(raw_edition, folio)
                page_id = f"ii-2923-f{folio}"
                image_path = pages / f"{page_id}.png"
                image = Image.frombytes("RGB", (right - left, 2704), spread.crop((left, 0, right, 2704)).tobytes())
                image.save(image_path, compress_level=6)
                truth = text.encode("utf-8")
                (pages / f"{page_id}.txt").write_bytes(truth)
                rows.append({
                    "collection": TITLE,
                    "contamination": "Public scholarly editions and excerpts exist. Proprietary training exposure is unknown.",
                    "convention": CONVENTION,
                    "crop_box": [left, 0, right, 2704],
                    "era": "1700s",
                    "gt_origin": "external-human-verified",
                    "height": 2704,
                    "image_sha256": sha256(image_path.read_bytes()).hexdigest(),
                    "image_url": image_url,
                    "item_url": CATALOGUE,
                    "kind": "Handwritten bilingual dictionary",
                    "language": "Muisca / Spanish",
                    "licence": "Patrimonio Nacional, Real Biblioteca Digital terms of use. Colección Mutis transcription. Sealed scholarly evaluation.",
                    "licence_permits_images": False,
                    "over_cap": False,
                    "page_id": page_id,
                    "publish_image": False,
                    "reference_revision": revision,
                    "reference_source_sha256": sha256(raw_edition).hexdigest(),
                    "reference_url": f"{INDEX}/fol_{folio}",
                    "script": "Latn",
                    "source": SOURCE,
                    "source_image_sha256": sha256(raw_scan).hexdigest(),
                    "source_page": folio,
                    "source_place": "New Kingdom of Granada (Muisca language area)",
                    "source_spread": number,
                    "stratum": STRATUM,
                    "truth_chars": len(text),
                    "truth_sha256": sha256(truth).hexdigest(),
                    "width": right - left,
                })
    return rows


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path, help="Downloaded archive spreads and publisher folio HTML")
    parser.add_argument("output", type=Path)
    parser.add_argument("--draft", action="store_true", help="Stage an unpublished draw for admission checks")
    args = parser.parse_args()
    rows = stage(args.cache, args.output)
    if not args.draft:
        gt.verify_draws(rows)
    (args.output / "source-pairs.jsonl").write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )
    print(f"{len(rows)} folios. Draw SHA-256 {gt.draw_digest(rows)}")


if __name__ == "__main__":
    main()
