#!/usr/bin/env python3
"""Stage photographed Ogham stones from the pinned Ogham in 3D v2.0 edition."""

from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image

import extension_manifest as ext


SITE = "https://ogham.celt.dias.ie/"
ARCHIVE = SITE + "downloads/ogham-epidoc-xml.zip"
ARCHIVE_SHA = "9f53e46ca008d4f540750d7c1eba6498c605ab685ef2dede564986818abb41c5"
NS = {"t": "http://www.tei-c.org/ns/1.0"}
XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"
# The photographs are the edition's own facsimiles. The crops remove museum captions
# and neighbouring artifacts while retaining the target's inscribed edge.
DRAW = {
    "I-COR-003": ("Greenhill1", "b906308dd5a8e97fc6a876126d46afd39d0dcd4e75b405d343cd5ca5be283e49", None),
    "I-COR-004": ("Greenhill2", "82d46e14b06a57aa6e848727e274f1f8ab81697868d16e57711df5977cef06f3", None),
    "I-COR-014": ("Faunkill_inscription", "787d3fe439574d192e5ce2e597d6e9c05c7df072cc9022dd72bee3cc5b0fd287", None),
    "I-COR-018": ("Ahalisky_2", "93f93b0679bf8eaa521a9406b73c4a3ac07fd1e4b6dc71e1463d84bdbcb7fa28", None),
    "I-COR-039": ("Ballyknock", "1352b987eb5de0383022eba06127e30b223302a280bd670d2c63774ab995df85", (480, 0, 1090, 2322)),
    "I-COR-041": ("Ballyknock", "5f4c2a2668f95127f6a66a19f59be249fa7c1609c16b439a9428cbd7e1ad4dec", (500, 0, 950, 2322)),
    "I-COR-044": ("Ballyknock", "1f93cd2c23ee9fed4ae8b56898f98a33476b8933aa0dc4cf1c4604f3c68adca0", (390, 0, 1000, 2322)),
    "I-COR-052": ("Barrahaurin", "859dcfc9c193134b92b64762bb2c7c05eadf4c03f7ac5fae42187bf353357c0d", (245, 0, 785, 3382)),
    "I-COR-069": ("Monataggart_I", "fb6c07fe3b7ae13c55a53b48721f93aacec8b7f7878ea8fd97677cb829e7b1d6", None),
    "I-KER-048": ("Emlagh_East", "87b2fadc74fcb614ff26bbda2f15d279b84baf2b1a820bec8a1368c765de3665", None),
}
UNCERTAIN = {"supplied", "gap", "unclear", "space"}
TEXT_WRAPPERS = {"ab", "persName", "name", "w", "sic"}
CONVENTION = (
    "Read the publisher's Ogham-script edition in its line order. "
    "Keep the carved reading (sic), omit supplied and uncertain letters and lacuna markers, "
    "and score Ogham letters only, without editorial word spacing. One photograph per stone."
)
GROUP_DATE = "5th–7th centuries CE (University College Cork Stone Corridor collection)"
GROUP_DATED = {"I-COR-039", "I-COR-041", "I-COR-044", "I-COR-052"}
GROUP_URL = "https://www.ucc.ie/en/heritage/places-and-spaces/ogham-stones-ucc/"


def edition_text(node: ET.Element) -> str:
    tag = node.tag.removeprefix("{" + NS["t"] + "}")
    if tag in UNCERTAIN:
        return ""
    if tag == "lb":
        return "\n"
    if tag == "choice":
        if [child.tag.removeprefix("{" + NS["t"] + "}") for child in node] != ["sic", "corr"]:
            raise ValueError("expected a carved reading and editorial correction")
        return edition_text(node[0])
    if tag not in TEXT_WRAPPERS:
        raise ValueError(f"unhandled edition element: {tag}")
    text = "".join((node.text or "").split())
    return text + "".join(edition_text(child) + "".join((child.tail or "").split()) for child in node)


def reference(root: ET.Element) -> str:
    [edition] = root.findall('.//t:div[@type="edition"][@subtype="ogham"]', NS)
    [body] = edition.findall(".//t:ab", NS)
    if edition.get(XML_LANG) != "pgl":
        raise ValueError("expected a Primitive Irish Ogham edition")
    lines = []
    for line in edition_text(body).splitlines():
        letters = "".join(line.split()).replace("\u1680", "")
        if not letters:
            continue
        if any(not "\u1681" <= ch <= "\u169a" for ch in letters):
            raise ValueError("edition contains a sign outside the Ogham letter range")
        lines.append(letters)
    if len(lines) != len(body.findall(".//t:lb", NS)):
        raise ValueError("extracted lines differ from the edition's line-break count")
    return "\n".join(lines)


def date_fields(root: ET.Element, item: str) -> dict[str, str]:
    [date] = root.findall(".//t:origDate", NS)
    label = " ".join("".join(date.itertext()).split())
    if not label and item in GROUP_DATED:
        return {"witness_date": GROUP_DATE, "date_source": GROUP_URL}
    if not label or not (0 < int(date.get("notBefore", "0")) <= int(date.get("notAfter", "0")) <= 1000):
        raise ValueError("expected an early catalogue date for the artifact")
    return {"witness_date": label}


def photo_bytes(raw: bytes, crop: tuple[int, int, int, int] | None) -> bytes:
    if crop is None:
        return raw
    out = BytesIO()
    with Image.open(BytesIO(raw)) as image:
        if image.height != crop[3] or image.width < crop[2] or image.getexif().get(274, 1) != 1:
            raise ValueError("unexpected source image frame")
        image.crop(crop).save(out, "JPEG", quality=95, subsampling=0)
    return out.getvalue()


def pages(archive: ZipFile, images: Path):
    for item, (name, expected_sha, crop) in DRAW.items():
        filename = f"{item}_{name}.jpg"
        raw = (images / filename).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected_sha:
            raise ValueError(f"{item}: photograph differs from the pinned source")

        xml = archive.read(f"ogham-xml/{item}.xml")
        root = ET.fromstring(xml)
        [graphic] = [
            el for el in root.findall(".//t:graphic", NS)
            if (el.get("url") or "").endswith("/" + filename)
        ]
        item_url = SITE + item + "/"
        yield ext.StagedPage(
            page_id=item.lower(),
            image=photo_bytes(raw, crop),
            truth=reference(root),
            fields={
                "work_url": item_url,
                "item_url": item_url,
                "image_url": SITE + "images/" + graphic.get("url"),
                "image_source_sha256": expected_sha,
                "image_credit": " ".join("".join(graphic.itertext()).split()),
                "reference_url": SITE + "xml/" + item + ".xml",
                "reference_archive_url": ARCHIVE,
                "reference_archive_sha256": ARCHIVE_SHA,
                "reference_xml_sha256": hashlib.sha256(xml).hexdigest(),
                **date_fields(root, item),
            },
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edition", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()

    raw = args.edition.read_bytes()
    if hashlib.sha256(raw).hexdigest() != ARCHIVE_SHA:
        raise ValueError("ZIP differs from the pinned Ogham in 3D edition")
    with ZipFile(BytesIO(raw)) as archive:
        staged = list(pages(archive, args.images))
    ext.stage_stratum(
        args.out,
        staged,
        fields={
            "stratum": args.stratum,
            "source": "o3d_ogham_stone",
            "collection": "Ogham in 3D v2.0 (2025), Dublin Institute for Advanced Studies",
            "kind": "Carved Ogham inscription",
            "language": "Primitive Irish",
            "era": "5th–7th centuries CE",
            "script": "Ogam",
            "publication_country": "Ireland",
            "licence": "Site CC BY-NC-SA 4.0, XML CC BY 4.0, individual photograph credits apply.",
            "licence_permits_images": False,
            "over_cap": False,
            "convention": CONVENTION,
            "contamination": "Public scholarly corpus with separate online editions. Model exposure is unknown.",
        },
    )


if __name__ == "__main__":
    main()
