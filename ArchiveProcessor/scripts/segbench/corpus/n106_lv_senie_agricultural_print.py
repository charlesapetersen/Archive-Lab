#!/usr/bin/env python3
"""Stage N106 from the published SENIE Unicode edition and its numbered facsimiles."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZipFile

import extension_manifest as ext

STRATUM = "N106"
SOURCE = "senie-lop1800-sdls"
MEMBER = "Lop1800_SDLS/Lop1800_SDLS_Unicode.txt"
MEMBER_SHA256 = "2c953806a7d9fc3278424d4381e172141dbfaffde2f2ebe7f6f269c4caf691cc"
ITEM_URL = "https://senie.korpuss.lv/biblio/Lop1800_SDLS"
PAGE_URL = "https://senie.korpuss.lv/books/Lop1800_SDLS?page="
RELEASE_URL = "https://repository.clarin.lv/repository/xmlui/handle/20.500.12574/141"
IMAGE_ROOT = "https://data.app.ailab.lv/senie/facsimiles/Lop1800_SDLS/Lop1800_SDLS"
PAGE_MARKER = re.compile(r"^\[(\d+)\.lpp\.\][ \t]*$", re.MULTILINE)
CATCHWORD = re.compile(r"@b\{[^{}]+\}")
EDITORIAL_MARKUP = re.compile(
    r"[\[\]{}@<>\x00-\x09\x0b-\x1f\x7f-\x9f"
    r"\ue000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd\ufffd]"
)


def published_draw(payload: bytes) -> list[tuple[int, str]]:
    if sha256(payload).hexdigest() != MEMBER_SHA256:
        raise ValueError(f"Unexpected SENIE edition bytes for {MEMBER}")
    sections = PAGE_MARKER.split(payload.decode("utf-8").replace("\r\n", "\n"))
    eligible = []
    for label, body in zip(sections[1::2], sections[2::2], strict=True):
        number = int(label)
        if not 40 <= number <= 102:
            continue
        lines = [line for line in body.split("\n") if not CATCHWORD.fullmatch(line.strip())]
        if any(EDITORIAL_MARKUP.search(line) for line in lines):
            continue
        lines = [line.strip() for line in lines if line.strip()]
        if len(lines) >= 20:
            eligible.append((number, "\n".join(lines)))
    return ext.even_sample(eligible, 40)


def stage(release: Path, scans: Path, output: Path):
    with ZipFile(release) as archive:
        draw = published_draw(archive.read(MEMBER))
    pages = [
        ext.StagedPage(
            f"p{number:03d}",
            (scans / f"{number:03d}.jpg").read_bytes(),
            text,
            {
                "source_page": number,
                "image_url": f"{IMAGE_ROOT}/{number:03d}.jpg",
                "reference_url": f"{PAGE_URL}{number}",
                "truth_lines": len(text.splitlines()),
            },
        )
        for number, text in draw
    ]
    return ext.stage_stratum(
        output,
        pages,
        fields={
            "stratum": STRATUM,
            "track": "breadth",
            "source": SOURCE,
            "collection": "Sarunnaschanas, starp diweem Latwiskeem Semneekem (Riga, 1800)",
            "language": "Latvian",
            "script": "Latn",
            "era": "1800 (historical Latvian blackletter print)",
            "document_date": "1800",
            "document_type": "printed_book",
            "kind": "Latvian blackletter agricultural advice",
            "publication_city": "Riga",
            "publication_country": "Latvia",
            "item_url": ITEM_URL,
            "reference_archive_url": RELEASE_URL,
            "source_reference_sha256": MEMBER_SHA256,
            "licence": "SENIE Unicode transcription: CC BY-SA 4.0. Historical facsimiles: publicly served by SENIE for study. Evaluation only.",
            "licence_permits_images": False,
            "convention": (
                "SENIE Unicode diplomatic body text in original orthography (including long and crossed s). "
                "Numbered pages 40–102 from the agricultural section. Exclude pages with inline editorial "
                "markup or fewer than 20 body lines. Drop separately tagged catchwords and blank lines, "
                "trim edge whitespace and normalize to NFC. Preserve the published facsimile bytes."
            ),
            "contamination": (
                "SENIE publishes this named edition and page text openly; unknown opaque pretraining remains "
                "possible. Checked with the pinned CHURRO-DS audit. Exclude any model shown to have trained "
                "on this edition's image–text pairs."
            ),
        },
        image_checks={"min_side": 600, "portrait": True},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path, help="CLARIN-LV SENIE plaintext ZIP")
    parser.add_argument("scans", type=Path, help="Numbered original SENIE JPEGs")
    parser.add_argument("output", type=Path, help="Scratch staging directory")
    args = parser.parse_args()
    stage(args.release, args.scans, args.output)


if __name__ == "__main__":
    main()
