#!/usr/bin/env python3
"""Stage pinned ePaveldas JPEGs with the LKI's diplomatic edition of Milkus."""
from __future__ import annotations

import argparse
from hashlib import sha256
from pathlib import Path
import re
import unicodedata
from zipfile import ZipFile

import extension_manifest as ext


REFERENCE = "https://seniejirastai.lki.lt/db.php?source=156"
ITEM = "https://www.epaveldas.lt/preview?id=C1B0003197451"
EDITION_SHA256 = "adc7914233f6d69f40eee8b4d61f9dee91c9db0ccbdc307e243037c5a0b9c4bb"
SCANS = {
    4: (
        "0018-206194C5EEC93E5DEC9456679BCC1516.jpg",
        "8cb130fff237193292b1e7d738a975194032407319812dda2a0eb90414ac02d0",
    ),
    5: (
        "0019-323F93FE8250B06D9296B240FE4172C2.jpg",
        "2fbba794688488c9a3cee5479c11d4c3b4a87985dde1fe6956fe18a314544b7e",
    ),
    6: (
        "0020-1BFEE7C4515812782C0ABBD19E20FE55.jpg",
        "5445d538e2a8c5454282fedd950d297bed4a500234cd50e010da0cb78c977137",
    ),
    11: (
        "0025-61557ED5CE96C378619167B4D8EF5257.jpg",
        "71b1f90368859cde3c6ef97f4fb4c9ac55d504ec260ac65eb1b55e41e5b40f15",
    ),
    13: (
        "0027-7A46C539084016718CFBE32CAD430EE6.jpg",
        "90d7a4f8fedd076fe7a4315b38952ac93ce1f516e1588d083b002922ad64d773",
    ),
    14: (
        "0028-FC1CA44C6C9FC33D394048B05DF62601.jpg",
        "fb255b3cd942ab590d6928145775223ab1b699e5ecc4bfe76d5bdc59c8e7c800",
    ),
    15: (
        "0029-794B3EE950A1A1134F621AEBF1178AB4.jpg",
        "462add7d0d20df1253ccbd571d0c7fc61288572f94491fd9e3922cccf05cb57b",
    ),
    16: (
        "0030-869B9B0BFE9FAC5E00218C2A5BC5B34D.jpg",
        "2a5ed9b937d2d2ba249225ed2e3ea47bed5fb72045ae12017862c77c15026463",
    ),
    17: (
        "0031-4F357194F702B43C4188AF9E2D6C8575.jpg",
        "a81c0bfac03a39752f46c0dda2bc421ddd7ebff39a4d6261a8f8506a27859a8f",
    ),
    18: (
        "0032-DB2EE677654EBBDFF2F1803661370CB3.jpg",
        "2b9176cd7ab52c291f424802bf1d9c202810d0df2367197b09e9d31bf7294727",
    ),
    31: (
        "0045-7794C49FD4970C67A7DB95800204F75F.jpg",
        "a6ada1d6a6f125f78f33c4fb33733a91556c4777976107305501490e730582e2",
    ),
    32: (
        "0046-56BFE7877883C6D661CC9369955A01C8.jpg",
        "866cc3dcfdf3fd6eb97b9660c5e17c7ac21bdce483f9922dff24c3de2efce6f1",
    ),
    33: (
        "0047-A5D568A93FF29F22BDC96044A079F4ED.jpg",
        "cedc3917a5071f3ce4f9744dd0c940376980faebb3cff98b48b83443d42598a7",
    ),
}

# Lituanistinis šriftas Palemonas (2005), published compositional Unicode codes.
PALEMONAS = str.maketrans({
    "\ue50b": "I\u0337",
    "\ue50e": "i\u0337",
    "\uea8c": "u\u0337",
    "\uee92": "\u01b7\u0301",
    "\uee93": "\u0292\u0301",
})
PAGE_BREAK = re.compile(r"^\\([^\\\r\n]+)\\[^\S\r\n]*\r?$", re.M)
LINE_NUMBERS = str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉")


def read_pages(data: bytes) -> dict[str, str]:
    _, *pairs = PAGE_BREAK.split(data.decode("utf-16"))
    pages = dict(zip(pairs[::2], pairs[1::2]))
    if len(pages) != 330 or len(pairs) != 660:
        raise ValueError("Expected 330 unique page markers in the LKI edition")
    return pages


def body_text(page: int, plain: str, numbered: str) -> str:
    lines = [line.strip() for line in plain.splitlines() if line.strip()]
    numbered_lines = [line for line in numbered.splitlines() if line.strip()]
    header = f"{page}\t―\t" if page % 2 == 0 else f"\t―\t{page}"
    if not lines or len(numbered_lines) != len(lines) + 2 or numbered_lines[0] != header:
        raise ValueError(f"p. {page}: LKI printed page header or line inventory differs")

    if not numbered_lines[-1].startswith("\t"):
        raise ValueError(f"p. {page}: expected the LKI tabbed page footer")

    for index, (line, annotated) in enumerate(zip(lines, numbered_lines[1:-1]), 1):
        prefix = f"MKP {page}{str(index).translate(LINE_NUMBERS)}"
        identifier, separator, body = annotated.partition("    ")
        if identifier != prefix or not separator or body.strip() != line:
            raise ValueError(f"p. {page}: LKI editions disagree at line {index}")

    truth = unicodedata.normalize("NFC", "\n".join(lines).translate(PALEMONAS))
    if re.search(r"[\[\]{}\ufffd]", truth) or any(unicodedata.category(c) == "Co" for c in truth):
        raise ValueError(f"p. {page}: unexpected editorial markup or unmapped glyph")
    return truth


def stage(input_dir: Path, output_dir: Path) -> list[dict]:
    edition = input_dir / "MKP.zip"
    if sha256(edition.read_bytes()).hexdigest() != EDITION_SHA256:
        raise ValueError("LKI edition archive differs from the pinned download")
    with ZipFile(edition) as source:
        plain = read_pages(source.read("MKP.txt"))
        numbered = read_pages(source.read("MKP_.txt"))

    staged = []
    for page, (filename, expected) in SCANS.items():
        scan = input_dir / "scans" / filename
        image = scan.read_bytes()
        if sha256(image).hexdigest() != expected:
            raise ValueError(f"p. {page}: ePaveldas JPEG differs from the pinned download")
        staged.append(ext.StagedPage(
            f"p{page:03d}", image, body_text(page, plain[str(page)], numbered[str(page)]),
            {"source_page": page, "scan_index": page + 14, "scan_filename": filename},
        ))

    return ext.stage_stratum(output_dir, staged, fields={
        "stratum": "N121",
        "source": "epaveldas-lki-milkus",
        "collection": "Kūdikių prietelius, Hartung, 1795, LNB A 3/806",
        "track": "breadth",
        "language": "Lithuanian",
        "script": "Latn",
        "era": "1795",
        "document_date": "1795",
        "document_type": "printed school reader",
        "kind": "Old Lithuanian blackletter print",
        "item_url": ITEM,
        "reference_url": REFERENCE,
        "reference_archive_sha256": EDITION_SHA256,
        "licence": "ePaveldas scan public domain. LKI 2023 reference rights not stated in the download. Evaluation only.",
        "licence_permits_images": False,
        "convention": (
            "LKI diplomatic body text with printed line breaks and original orthography. "
            "Excludes running page numbers, catchwords, signatures and later stamps; "
            "Palemonas characters use their published compositional Unicode sequences in NFC."
        ),
        "contamination": (
            "Public scans and scholarly text with unknown opaque pretraining exposure. "
            "Exclude any reader known to have trained on this witness."
        ),
    }, image_checks={"min_side": 750, "portrait": True})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_dir", type=Path, help="Publisher MKP.zip and ePaveldas scans/")
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args()
    stage(args.input_dir, args.output_dir)


if __name__ == "__main__":
    main()
