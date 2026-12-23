#!/usr/bin/env python3
"""Stage Old Turkic stone photographs and catalogue readings from two pinned sources."""

from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import tempfile
import zipfile

from PIL import Image

import extension_manifest as ext


DATABASE_SHA256 = "18661c7958922ce30be783f2b94d1d66a7cdd5b8c375093f8f3109584f2206c4"
PDF_SHA256 = "5038f181172a2ba44d979af43bc0675fc937b8cbc9460e594be9ce66b240227e"
PDF = (
    "https://turkicacademy.org/storage/app/media/books/Turk%20Biitig%20Yazitlari%20Katalogu%201_1/"
    "T%C3%BCrk%20Bitig%20Yaz%C4%B1tlar%C4%B1%20Katalogu_%D0%86.Cilt_1.B%C3%B6l%C3%BCm.pdf"
)
DEPOSIT = "https://zenodo.org/records/24792709"
EDITION = "Türk Bitig Yazıtları Katalogu I/1, Bazylkhan and Useev, Turkic Academy (2025)"
# PDF physical page indexes (zero based) and embedded image object numbers.
DRAW = {
    29: (259, 863),
    32: (269, 897),
    56: (330, 1136),
    57: (333, 1150),
    60: (343, 1188),
    67: (365, 1332),
    68: (367, 1346),
    69: (370, 1356),
    74: (381, 1405),
    77: (389, 1441),
}
CONVENTION = (
    "One photograph per stone or rock face. Use the published original-script field from the "
    "scholarly catalogue, encoded by the pinned Belgü TurikBitik font-key mapping in logical "
    "reading order. Remove square-bracket supplements, lacuna marks, punctuation and spacing. "
    "Retain Old Turkic letters and catalogue line boundaries. Ignore other marks when scoring."
)


def publisher_photo(pdf: Path, page_index: int, xref: int) -> bytes:
    page = str(page_index + 1)
    options = ["-f", page, "-l", page]
    inventory = subprocess.check_output(["pdfimages", *options, "-list", str(pdf)], text=True)
    matching_images = [
        int(row[1])
        for row in (line.split() for line in inventory.splitlines()[2:])
        if row[2] == "image" and int(row[10]) == xref
    ]
    if len(matching_images) != 1:
        raise ValueError(f"expected one publisher image at PDF index {page_index}, object {xref}")
    with tempfile.TemporaryDirectory(prefix="tbyk-photo-") as temp:
        prefix = Path(temp) / "page"
        subprocess.run(["pdfimages", *options, "-all", str(pdf), str(prefix)], check=True)
        return prefix.with_name(f"page-{matching_images[0]:03d}.jpg").read_bytes()


def diplomatic_letters(raw: str) -> str:
    remaining = re.sub(r"\[[^\[\]]*\]", "", raw)
    letters = []
    for char in remaining:
        if 0x10C00 <= ord(char) <= 0x10C48:
            letters.append(char)
        elif char not in ":.…·" and not char.isspace():
            raise ValueError(f"unhandled sign or annotation U+{ord(char):04X}")
    if not letters:
        raise ValueError("empty original-script reference line")
    return "".join(letters)


def catalogue_pages(corpus: sqlite3.Connection, pdf: Path):
    for number, (photo_page, xref) in DRAW.items():
        work_id = f"turkicacademy:katalog:i-cilt-i-bolum:TB-{number}"
        [(title, start, end, metadata)] = corpus.execute(
            "SELECT title, date_from, date_to, metadata FROM works WHERE work_id = ?", (work_id,)
        )
        detail = json.loads(metadata)
        catalogue_page = detail["pdf_page_index"]
        [(next_page,)] = corpus.execute(
            """SELECT MIN(json_extract(metadata, '$.pdf_page_index')) FROM works
               WHERE work_id LIKE 'turkicacademy:katalog:i-cilt-i-bolum:%'
                 AND json_extract(metadata, '$.pdf_page_index') > ?""",
            (catalogue_page,),
        )
        if next_page is None or not catalogue_page <= photo_page < next_page:
            raise ValueError(f"{work_id}: photograph lies outside the catalogue entry")
        if not (0 < start <= end <= 1000):
            raise ValueError(f"{work_id}: physical date outside the early era")

        lines = []
        records = corpus.execute(
            """SELECT r.locator, r.extra, u.unicode, u.confidence, u.unmapped, u.method, u.extra
               FROM records r LEFT JOIN runic_unicode u USING(record_id)
               WHERE r.work_id = ? ORDER BY r.seq, r.record_id""",
            (work_id,),
        )
        for locator, record_json, raw, confidence, unmapped, method, mapping_json in records:
            if confidence != "high" or unmapped not in (None, "", "[]") or (
                method != "catalogue:turikbitik-pdf-rows>rtl-by-x>unicode"
            ):
                raise ValueError(f"{work_id}: unresolved original-font mapping")
            record = json.loads(record_json)
            mapping = json.loads(mapping_json)
            if (
                locator != f"line {len(lines) + 1}"
                or record.get("side")
                or record.get("multi_reading")
                or mapping["unlocated"]
                or mapping["non_runic_dropped"]
                or mapping["rows_not_x_monotonic"]
                or mapping["disputed_keys"]
                or not mapping["pages"]
                or not all(catalogue_page <= p <= photo_page for p in mapping["pages"])
            ):
                raise ValueError(f"{work_id}: ambiguous line order, face or source mapping")
            lines.append(diplomatic_letters(raw))
        if str(len(lines)) != detail["sheet"]["Yazıtın satır sayısı"]:
            raise ValueError(f"{work_id}: extracted lines differ from catalogue line count")

        photo = publisher_photo(pdf, photo_page, xref)
        if number == 29:
            # The publisher combined an overview and a close-up of the same stone.
            out = BytesIO()
            with Image.open(BytesIO(photo)) as composite:
                if composite.size != (1481, 1032):
                    raise ValueError("TB-29: unexpected publisher plate dimensions")
                composite.crop((792, 0, 1481, 1032)).save(out, "JPEG", quality=95)
            photo = out.getvalue()
        item = f"https://belgu.org/en/f/tb-{number}/"
        yield ext.StagedPage(
            page_id=f"tb-{number}",
            image=photo,
            truth="\n".join(lines),
            fields={
                "title": title,
                "work_url": item,
                "item_url": item,
                "image_url": f"{PDF}#page={photo_page + 1}",
                "reference_url": f"{PDF}#page={catalogue_page + 1}",
                "reference_archive_url": DEPOSIT,
                "source_pdf_sha256": PDF_SHA256,
            },
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalogue", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    with args.catalogue.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != PDF_SHA256:
            raise ValueError("publisher PDF checksum differs from the pinned edition")
    with zipfile.ZipFile(args.bundle) as bundle, sqlite3.connect(":memory:") as corpus:
        database = bundle.read("bundle/corpus/corpus.sqlite")
        if hashlib.sha256(database).hexdigest() != DATABASE_SHA256:
            raise ValueError("Belgü catalogue database checksum differs from the pinned edition")
        corpus.deserialize(database)
        ext.stage_stratum(
            args.out,
            catalogue_pages(corpus, args.catalogue),
            fields={
                "stratum": args.stratum,
                "source": "tbyk_old_turkic_stone",
                "collection": EDITION,
                "kind": "Old Turkic runiform stone inscription",
                "language": "Old Turkic",
                "era": "7th–9th centuries CE",
                "script": "Orkh",
                "publication_country": "Mongolia",
                "licence": "© International Turkic Academy, Napil Bazylkhan and Nurdin Useev (2025). "
                "Photographs carry individual credits. No redistribution licence stated.",
                "licence_permits_images": False,
                "over_cap": False,
                "convention": CONVENTION,
                "contamination": "Public scholarly edition indexed by Belgü. Model exposure is unknown.",
            },
        )


if __name__ == "__main__":
    main()
