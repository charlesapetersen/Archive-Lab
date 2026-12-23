#!/usr/bin/env python3
"""Stage SLUB's 1891 Jordan scans with Sorbian Institute page breaks."""
from __future__ import annotations

import argparse
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.parse import unquote
import re
import unicodedata

import extension_manifest as ext


ID = "N149"
ARCHIVE_ID = "477086802"
REFERENCE = "https://niedersorbisch.de/biblioteka/pokaz/jordan-prene-zassesch-let"
IIIF_MANIFEST = f"https://iiif.slub-dresden.de/iiif/2/{ARCHIVE_ID}/manifest.json"
ORIGINALS = (
    "https://digital.slub-dresden.de/data/kitodo/"
    f"JordPen_{ARCHIVE_ID}/JordPen_{ARCHIVE_ID}_tif/jpegs"
)
REFERENCE_SHA = "45f4beb348939cb1cf697d88320f977685bfb0482975a98c8e3c8b9f88213a7a"
MANIFEST_SHA = "a2028a5a3ef36501655f9aa617d02f14d0f66c7412e06ba0dcfb1c4c4596c14e"
SCAN_SHA = {
    3: "473948cdca1c7008ffd8300abba4e8a2d9c2794ffa064207335ae2ede503339b",
    4: "a93fb2a597719843b1ea67927a544fd38f9d5fcdf0f8a1ebc3fbbb201aecad00",
    5: "6838a168c9bd21eff758c01e996ef41da2bf5d28bbf13e43180c03836e048ea6",
    6: "3d5c00c49c818d996750251c419ba6497b001a55cbdf47413acae226c47354e8",
    7: "7e4981857975aa6b44dfe1c0e1ebe68f301739a783510ba050522859422b64b5",
    8: "bd2abce7440b7c3f11a0b35967b1d3e3917006b64705a6752f40064e8684be29",
    9: "112bb04ddc17e272e6b3bd8215f70daf695ad880418e56f73818d20f65467fde",
    10: "8e24665f31a86f2c0b24cadaa722cf746ad8bd732c9436465da23373b93d0a86",
    11: "8c55bd44b6a2d3e007f188d413163640bd07b9a03fb9f441195b2dae13e1fa9d",
    12: "2ec0be41bf8265128add9c9515553e0310494929d1cde90211d113522ced9c56",
    13: "16c361014c5e5a21347c12a02a61065d47b6ee00eac5e3a3c9fd51ff9fdc2e81",
    14: "d4bae657cd1713a5b0824897fa76147c248a5dafbc811df3cb0f872e24c52663",
    15: "cae9379a05536815a1962eb5b942241c020adf73018cf8f472c808ac1c32da51",
}
VIEWER_SHA = {
    3: "08fb888ffdec1ea0dcece7f5cf55250dd8748530473874a0ceacfec127a3a3bd",
    4: "c03eeda55b0873f438195ff1ac1a315a50811fce2fb319933b1770d0f1c3e6b9",
    5: "452cf2ad54061bd5d60969fea685db3d0ad83f269120e901d9cc680fc4b59888",
    6: "79243b12b9af993f70fe51df2320cd2bdee56b65a9755b17af820519c533209f",
    7: "13099fd415d6d06f0e7a24928cadeb20e67fda8dabb970d23107ab2c52d47f1e",
    8: "07800034c2a954020378eb54848b4a01e664aee4d7a19764dd54daa609f6c3d4",
    9: "eb8709459dd0b8171d0faed227a2ee696619779386c65af72a88ff7a5cb1d1d3",
    10: "50f7667d112f4f744cef19c4aefd20157b08ae2c222d4ca02b70fee01c00bbf8",
    11: "ae7a368812e27702669f626f098bc17c4834fd0b14f1e1395ac5b6752362270e",
    12: "1b7e3116b5bf8aeb36e5b4d2998458aa0a69bdad70d786dfa865a6b8c6072464",
    13: "b0be4cee94a7c1b45564e817866f1fcda32b1638dbe541f01433ca057e409241",
    14: "31aedb425f2a1027dc37ae475c506757b1d4ca9dbc661dd511246cbb645d18f4",
    15: "2631d5976ffce773b2e6127922973ff1d32d104605a9841fe1f6270f2bf41d61",
}
PAGE_BREAK = re.compile(r'<a class="pb">([0-9]+)</a>')
CONVENTION = (
    "The publisher's original-spelling Fraktur layer split at its numbered page breaks. "
    "Preserve Unicode text, punctuation and list labels in reading order with NFC and HTML "
    "whitespace normalization. Omit digital markup and inserted page numbers. Printed line "
    "breaks and page furniture are outside the reference."
)


def pinned(path: Path, expected: str) -> bytes:
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Digest differs from the publisher download: {path.name}")
    return data


class PageText(HTMLParser):
    """Preserve inline text while keeping neighboring block text distinct."""

    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag not in {"p", "em", "span", "hr", "br"}:
            raise ValueError(f"Unexpected publisher markup: {tag}")
        if tag in {"p", "hr", "br"}:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag == "p":
            self.parts.append(" ")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def stage(input_dir: Path, output_dir: Path) -> list[dict]:
    edition = pinned(input_dir / "jordan-edition.html", REFERENCE_SHA).decode("utf-8")
    document = edition.split('id="document-content">', 1)[1].split("</section>", 1)[0]
    _, *pairs = PAGE_BREAK.split(document)
    numbers = tuple(map(int, pairs[::2]))
    if numbers != (1, *range(3, 17)):
        raise ValueError("Original-spelling edition page markers changed")
    pages = dict(zip(numbers, pairs[1::2]))

    manifest = json.loads(pinned(input_dir / "jordan-iiif.json", MANIFEST_SHA))
    canvases = manifest["sequences"][0]["canvases"]
    staged = []
    for page, digest in SCAN_SHA.items():
        canvas = canvases[page + 1]
        if canvas["label"] != f"Seite {page}" or not canvas["@id"].endswith(f"/PHYS_{page + 2:04d}"):
            raise ValueError(f"Archive canvas does not match printed page {page}")

        service_id = unquote(canvas["images"][0]["resource"]["service"]["@id"])
        if not service_id.endswith(f"/jpegs/{page + 2:08d}.tif.medium.jpg"):
            raise ValueError(f"p. {page}: IIIF image service refers to a different scan")

        image_url = f"{ORIGINALS}/{page + 2:08d}.tif.original.jpg"
        viewer = pinned(input_dir / f"viewer-{page:02d}.html", VIEWER_SHA[page]).decode("utf-8")
        if f'href="{image_url}"' not in viewer:
            raise ValueError(f"p. {page}: archive viewer does not link to the pinned image")

        parser = PageText()
        parser.feed(pages[page])
        parser.close()
        truth = " ".join("".join(parser.parts).split())
        if len(truth) < 500 or re.search(r"[\[\]{}\ufffd]", truth) or any(
            unicodedata.category(char) in {"Co", "Cs"} for char in truth
        ):
            raise ValueError(f"p. {page}: missing text or unexpected editorial characters")

        staged.append(ext.StagedPage(
            f"p{page:02d}",
            pinned(input_dir / f"jordan-{page:02d}.jpg", digest),
            truth,
            {
                "source_page": page,
                "canvas_id": canvas["@id"],
                "iiif_manifest_url": IIIF_MANIFEST,
                "image_url": image_url,
                "item_url": f"https://digital.slub-dresden.de/id{ARCHIVE_ID}/{page + 2}",
            },
        ))

    return ext.stage_stratum(output_dir, staged, fields={
        "stratum": ID,
        "source": "slub-sorbian-institute-jordan-1891",
        "collection": 'Hendrich Jordan, Pŕene źaßesch lėt "Maschizy Sserbskeje" we Dolnej Łužicy, 1891, SLUB 04/8-48-b',
        "track": "breadth",
        "language": "Lower Sorbian",
        "script": "Latn",
        "iso_639_3": "dsb",
        "era": "1891",
        "document_date": "1891",
        "document_type": "printed association history",
        "kind": "Lower Sorbian Fraktur print",
        "reference_url": REFERENCE,
        "reference_archive_sha256": REFERENCE_SHA,
        "licence": "SLUB scans Public Domain Mark 1.0. Sorbian Institute electronic edition CC BY-SA 4.0.",
        "licence_permits_images": False,
        "convention": CONVENTION,
        "contamination": (
            "The Sorbian Institute's original-spelling edition and a modernized version are online. "
            "General pretraining exposure is unknown. Hold Sorbian Institute OCR specialists until "
            "their training inventories show disjointness, and exclude readers trained on this witness."
        ),
    }, image_checks={"min_side": 1000, "portrait": True})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    stage(args.input_dir, args.output_dir)
