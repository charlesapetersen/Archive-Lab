#!/usr/bin/env python3
"""Stage N194: Old Czech Pulkava chronicle, BJ Rkp. 441 IV (1531), Zenodo 17910066.

Takes every transcribed page with no `unclear` or strikethrough tag, lines in PAGE reading order.
Diplomatic spelling and abbreviations kept; NFC, non-breaking space to space,
line-end U+00AC to '-'. No text is authored or corrected here.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

import extension_manifest as E
from extract_pagexml import parse_xml_file

RECORD = "https://zenodo.org/records/17910066"
FIELDS = {
    "stratum": "N194",
    "track": "depth",
    "source": "bj-rkp441-pulkava",
    "collection": "Kraków, Biblioteka Jagiellońska, BJ Rkp. 441 IV: Přibík Pulkava, Kronika česká do roku 1330",
    "language": "Czech",
    "script": "Latn",
    "era": "1531 (Early Modern Czech manuscript, Gothic bastarda)",
    "document_date": "1531",
    "document_type": "manuscript chronicle",
    "kind": "Handwritten chronicle in Old Czech",
    "publication_city": "not applicable (manuscript)",
    "publication_country": "not established",
    "image_url": f"{RECORD}/files/Biblioteka%20Jagiellonska%20BJ%20Rkp%20441%20IV.zip",
    "reference_url": RECORD,
    "item_url": RECORD,
    "licence": (
        "Zenodo deposit 17910066: record text says CC BY 4.0, htr-united.yml says CC BY-SA 4.0; "
        "images are of a Jagiellonian Library manuscript, image rights not established."
    ),
    "licence_permits_images": False,
    "convention": (
        "Semi-diplomatic transcription by HTR Winter School 2025 participants with correcting editors; "
        "manuscript spelling, long s and abbreviated forms kept; NFC; non-breaking spaces as spaces; "
        "line-end '¬' mapped to '-'."
    ),
    "contamination": (
        "Listed in the ENC-PSL Medusa0.1Line-4B training data: exclude Medusa and any model trained "
        "on Zenodo 17910066. Other transcriptions of this Old Czech chronicle are online."
    ),
}


def build(xml_dir: Path, images_dir: Path, out: Path) -> list[dict]:
    pages = []
    for xml in sorted(xml_dir.glob("*.xml")):
        raw = xml.read_bytes()
        if b"unclear {" in raw or b"strikethrough" in raw:
            continue
        parsed = parse_xml_file(xml)
        text = "\n".join(parsed["lines"]).replace(" ", " ").replace("¬", "-")
        image = images_dir / Path(parsed["image_filename"]).name
        number = int(xml.stem[:4])
        pages.append(E.StagedPage(
            f"p{number:04d}",
            image.read_bytes(),
            text,
            fields={
                "source_page": number,
                "source_reference": f"page/{xml.name}",
                "source_metadata_sha256": hashlib.sha256(raw).hexdigest(),
                "truth_lines": len(parsed["lines"]),
            },
            suffix=image.suffix.lower(),
        ))
    return E.stage_stratum(out, pages, fields=FIELDS, normalize="NFC")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset-dir", type=Path, required=True, help="Extracted folder holding page/ and images/.")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    build(args.dataset_dir / "page", args.dataset_dir / "images", args.out)
