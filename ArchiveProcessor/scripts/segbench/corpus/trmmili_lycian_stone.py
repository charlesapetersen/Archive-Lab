#!/usr/bin/env python3
"""Stage Lycian stone inscriptions using the pinned Trmmilli diplomatic edition."""

from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
from pathlib import Path
import re
from zipfile import ZipFile

from PIL import Image

import extension_manifest as ext

REVISION = "afdd83831149d136b100e2101c2916b843b21e46"
GITHUB = "https://github.com/Descot21/Lycian"
ARCHIVE = f"https://codeload.github.com/Descot21/Lycian/zip/{REVISION}"
ARCHIVE_SHA = "8c2c28110cc66c184f05e433a7e1f7c7cbfe801e4c34b84a72eb745bb343201f"
PHOTO_SITE = "https://www.lycianmonuments.com/"
DATE_SOURCE = "https://descot21.github.io/Lycian/intro/"
LYCIAN = re.compile(r"[\U00010280-\U0001029C]")
LINE = re.compile(r"\|\s*`(\d+)`\s*\|[^|]*\|([^|]*)\|.*\|")
CONVENTION = (
    "Extract the publisher's original-script Lycian column from the diplomatic edition in line order. "
    "Use the diplomatic rendering's published omission of supplied and unclear readings. "
    "Score Lycian letters only, without Latin numeral stand-ins, dividers or editorial spaces."
)
# Artifact number, photo path below uploads/, photo SHA-256, catalogue locality, and panel bounds.
DRAW = (
    (4, "2024/05/TL04_BB2024.jpg", "2f86a6740569e3b7de51ca503c4404658607a74188f70b79f6af53ae498fd678", "telmessos", None),
    (37, "2024/05/TL37b_TB2022.jpg", "58791e14583f4c7a8ae35e9ec60b4fb0c3095ae1bce73aa5cec07abadbe2682d", "xanthos", (450, 130, 1280, 850)),
    (56, "2024/08/TL56b_BB2023.jpg", "b62ebd561ef65b2f4809ddf2b26cc05ee4788a3182254dfb140e49042234f11d", "antiphellos", (0, 412, 1430, 646)),
    (70, "2024/08/TL70b_BB2024.jpg", "05f5054a6f1a22851545403f21fdb6b32438ffc311e4f51ededbb72b3582a1a6", "kyaneai", (0, 195, 1600, 420)),
    (78, "2024/08/TL78_TB2025.jpg", "32924d70a3cbc6c85c4508a9748511fd24ebecbe80f252f7dec26961d1c5f6d7", "tuse", (75, 285, 1410, 570)),
    (88, "2024/09/TL88c_BB2024.jpg", "967ef729fe9c6f5d533c932bcf2db4fa7d8746aa76d4fd080f78a89c5e048d19", "myra", (0, 130, 1600, 356)),
    (94, "2026/05/TL94_BB2024.jpg", "9a28ee2286412f7a76a35a4fe6d932dd7aaff07e118f66ae73b22822147cf564", "myra", (0, 261, 1601, 557)),
    (106, "2024/09/TL106b_TB2023.jpg", "870635d19392b2c5ae5669fb21a8935885e04048f753cbcfe7baaabc2ed88834", "limyra", (0, 409, 1600, 586)),
    (120, "2024/09/TL120b_TB2024.jpg", "0b65ee14f3ee7b1e354cc30c830d16ddaa19b5ceabdcab894b064ab8d6712e48", "limyra", (0, 270, 1600, 405)),
    (150, "2024/09/TL150b_BB2023.jpg", "7b3f38d1e449c0f8d338119f77bfd510799466ed157ebc8c7428068aab0d4bf9", "rhodiapolis", (275, 219, 1220, 723)),
)


def diplomatic_text(markdown: str) -> str:
    _, diplomatic_title, rest = markdown.partition("\n## Diplomatic edition\n")
    diplomatic, normalized_title, _ = rest.partition("\n## Normalized edition\n")
    if not diplomatic_title or not normalized_title:
        raise ValueError("missing publisher edition headings")
    rows = [row.strip() for row in diplomatic.splitlines() if row.strip()]
    if rows[:2] != ["|  | Transcription | Lycian | Image link |", "| :---: | :------ | :------ | --- |"]:
        raise ValueError("unexpected diplomatic table header")
    lines = []
    for row in rows[2:]:
        match = LINE.fullmatch(row)
        if not match or int(match[1]) != len(lines) + 1:
            raise ValueError("expected consecutive diplomatic line IDs")
        field = match[2].strip()
        letters = "".join(LYCIAN.findall(field))
        if not letters or not re.fullmatch(r"[\U00010280-\U0001029C :I]+", field):
            raise ValueError("empty diplomatic line or unhandled sign outside the Lycian range")
        lines.append(letters)
    if not lines:
        raise ValueError("no native-script diplomatic lines")
    return "\n".join(lines)


def inscription_panel(raw: bytes, crop: tuple[int, int, int, int] | None) -> bytes:
    with Image.open(BytesIO(raw)) as image:
        if image.format != "JPEG" or image.getexif().get(274, 1) != 1:
            raise ValueError("expected an upright source JPEG")
        if crop is None:
            return raw
        left, top, right, bottom = crop
        if not (0 <= left < right <= image.width and 0 <= top < bottom <= image.height):
            raise ValueError("inscription panel lies outside its source photograph")
        out = BytesIO()
        image.crop(crop).save(out, "JPEG", quality=95, subsampling=0)
        return out.getvalue()


def pages(archive: ZipFile, photos: Path):
    for artifact, photo_path, photo_sha, town, crop in DRAW:
        page_id = f"tl_{artifact}"
        photo_name = Path(photo_path).name
        raw = (photos / f"{page_id}--{photo_name}").read_bytes()
        if hashlib.sha256(raw).hexdigest() != photo_sha:
            raise ValueError(f"{page_id}: photograph differs from the pinned bytes")
        edition_path = f"docs/Texts/{page_id}/index.md"
        edition = archive.read(f"Lycian-{REVISION}/{edition_path}")
        item_url = f"{PHOTO_SITE}{town}-inscriptions/"
        yield ext.StagedPage(
            page_id=page_id,
            image=inscription_panel(raw, crop),
            truth=diplomatic_text(edition.decode("utf-8")),
            fields={
                "work_url": f"https://descot21.github.io/Lycian/Texts/{page_id}/",
                "item_url": item_url,
                "image_url": f"{PHOTO_SITE}wp-content/uploads/{photo_path}",
                "image_source_sha256": photo_sha,
                "image_credit": "T. Bilgin" if "_TB" in photo_name else "B. Bilgin",
                "reference_url": f"{GITHUB}/blob/{REVISION}/{edition_path}",
                "reference_archive_url": ARCHIVE,
                "reference_archive_sha256": ARCHIVE_SHA,
                "reference_file_sha256": hashlib.sha256(edition).hexdigest(),
                "witness_date": "5th–4th centuries BCE (edition's epichoric period)",
                "date_source": DATE_SOURCE,
            },
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", type=Path, required=True)
    parser.add_argument("--photos", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()

    raw = args.edition.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA:
        raise ValueError("ZIP differs from the pinned edition")
    with ZipFile(BytesIO(raw)) as archive:
        staged = list(pages(archive, args.photos))
    ext.stage_stratum(
        args.out,
        staged,
        min_pages=10,
        fields={
            "stratum": args.stratum,
            "source": "trmmili_lycian_stone",
            "collection": "Trmmilli Texts, Dane Scott and Neel Smith; Lycian Monuments, Bora Bilgin",
            "kind": "Carved Lycian funerary inscription",
            "language": "Lycian",
            "era": "5th–4th centuries BCE",
            "script": "Lyci",
            "publication_country": "Türkiye",
            "licence": "Edition CC BY-SA 4.0. Credited Bilgin photographs may be used for non-commercial academic purposes with site attribution. Private benchmark copies only.",
            "licence_permits_images": False,
            "over_cap": False,
            "convention": CONVENTION,
            "contamination": "Published scholarly editions and field photographs. Exclude Bayraklı's 2026 Lycian-script classifier, whose real-image split is not published and whose output is script class rather than text. General model exposure is unknown.",
        },
    )


if __name__ == "__main__":
    main()
