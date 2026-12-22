#!/usr/bin/env python3
"""Stage the reviewed 1662–1672 Dutch Prize Papers letters from INT's TEI release."""

import argparse
from hashlib import sha256
from pathlib import Path
import unicodedata
from zipfile import ZipFile
import xml.etree.ElementTree as ET

from PIL import Image

import common as C
import extension_manifest as E

RELEASE_SHA256 = "f75273f7873f1aab25e8de505e1102f98e4e7d054ace9cd8e04a74545bbb3dbc"
RELEASE_DIR = "GekaapteBrieven_1.0/Data"
TEI = "{http://www.tei-c.org/ns/1.0}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
SOURCE_CACHE = C.CACHE.parent / "W52.bench-expand-depth-gekaapte_NoBackup"
KEEP = (
    (1682, "nl-hana_hca30-226.1_2_0038"),
    (3184, "nl-hana_hca30-227.2_1_0015"),
    (1657, "nl-hana_hca30-226.1_2_0013"),
    (1941, "nl-hana_hca30-226.1_4_2_0005"),
    (2712, "nl-hana_hca30-227.1_4_0105"),
    (2478, "nl-hana_hca30-227.1_2_0083"),
    (3292, "nl-hana_hca30-227.2_2_0089"),
    (3500, "nl-hana_hca30-227.2_4_0091"),
    (285, "nl-hana_hca30-223_10_0171"),
    (2598, "nl-hana_hca30-227.1_3_0111"),
    (2748, "nl-hana_hca30-227.1_5_0027"),
    (2549, "nl-hana_hca30-227.1_3_0062"),
    (2008, "nl-hana_hca30-226.1_4_2_0073"),
    (2844, "nl-hana_hca30-227.1_5_0123"),
    (2010, "nl-hana_hca30-226.1_4_2_0075"),
    (1238, "nl-hana_hca30-223_7_2_0031"),
    (1216, "nl-hana_hca30-223_7_2_0009"),
    (2280, "nl-hana_hca30-227.1_1_0001"),
    (1806, "nl-hana_hca30-226.1_3_2_0013"),
    (383, "nl-hana_hca30-223_11_0083"),
)
FIELDS = {
    "stratum": "L75",
    "source": "gekaapte-brieven-v1",
    "collection": "Gekaapte Brieven v1.0",
    "language": "Dutch",
    "script": "Latn",
    "era": "1662–1672",
    "kind": "Handwritten Dutch letters",
    "licence": "INT TEI release for private research; no redistribution under its XML notice. "
               "High Court of Admiralty scans retained privately; publish_image=false.",
    "edition_url": "https://hdl.handle.net/10032/tm-a3-f7",
    "convention": "Original INT JPEG per TEI level-0 sourceID. Preserve published w and pc surface "
                  "text and lb line breaks. Omit layout-only space and editorial letters within expan; "
                  "retain the surrounding word text. NFC.",
    "contamination": 'CHURRO-DS cbeaba69 found no metadata, passage, exact image or confirmed perceptual overlap. Screened against both Brieven als Buit editions. Exclude Transkribus Dutch Prize Papers 1/2 and any Loghi or other model trained on the Prize Papers; scan-level training lists for those routes are unpublished. General model training exposure is unknown.',
    "gt_origin": "external-human-verified",
    "track": "depth",
}


def extract_surface(body):
    """Read the publisher's surface forms, omitting explicitly tagged editorial additions."""
    runs, line = [], []
    for element in body.iter():
        tag = element.tag.removeprefix(TEI)
        if tag == "lb":
            if line:
                runs.append("".join(line))
                line = []
        elif tag == "w":
            if any(child.tag != TEI + "expan" or len(child) for child in element):
                raise ValueError("Unexpected word markup")
            text = (element.text or "") + "".join(child.tail or "" for child in element)
            if not text.strip():
                raise ValueError("Word has no published surface text")
            if line:
                line.append(" ")
            line.append(text)
        elif tag == "pc":
            placement = element.get("type")
            if len(element) or not element.text or placement not in {"post", "floating"}:
                raise ValueError("Unexpected punctuation markup")
            if placement == "floating" and line:
                line.append(" ")
            if placement == "post" and not line:
                raise ValueError("Post-punctuation without a preceding token")
            line.append(element.text)
        elif tag not in {"body", "div", "s", "space", "expan"}:
            raise ValueError(f"Unexpected TEI element {tag}")
        if tag != "expan" and (element.tail or "").strip():
            raise ValueError("Unaccounted surface text")
        if tag not in {"w", "pc", "expan"} and (element.text or "").strip():
            raise ValueError("Unaccounted surface text")
    if line:
        runs.append("".join(line))
    text = unicodedata.normalize("NFC", "\n".join(runs))
    if not text.strip() or any(
        ch in "()[]{}<>_^⟦⟧\ufffd" or (ch != "\n" and unicodedata.category(ch).startswith("C"))
        for ch in text
    ):
        raise ValueError("Unexpected editorial, private-use or control characters")
    return text


def read_pair(archive, source, member_number, scan):
    member = f"{RELEASE_DIR}/{member_number}.xml"
    raw = archive.read(member)
    doc = ET.fromstring(raw)
    description = doc.find(f".//{TEI}sourceDesc[@{XML_ID}='metadata.level0']")
    metadata = {group.get("type"): group.findtext(f"{TEI}interp")
                for group in description.iter(f"{TEI}interpGrp")}
    year = metadata["witnessYear_from"]
    if (metadata["sourceID"], metadata["language"], metadata["genre"]) != (scan, "Nederlands", "Brief"):
        raise ValueError(f"Unexpected TEI pairing for {scan}")
    if metadata["witnessYear_to"] != year or not 1662 <= int(year) <= 1672:
        raise ValueError(f"Unexpected witness date for {scan}")
    text = extract_surface(doc.find(f".//{TEI}body"))
    image_path = next((path for folder in ("scans", "scans-strict", "scans-surface")
                       if (path := source / folder / f"{scan}.jpg").is_file()), None)
    if image_path is None:
        raise FileNotFoundError(f"Missing original scan for {scan}")
    data = image_path.read_bytes()
    with Image.open(image_path) as image:
        if image.getexif().get(274, 1) != 1:
            raise ValueError(f"Unexpected orientation flag for {scan}")
    return E.StagedPage(scan.replace(".", "-"), data, text, {
        "item_url": f"https://images.ivdnt.org/iiif/3/gekaapte-brieven%2f{scan}.jpg/full/max/0/default.jpg",
        "reference_url": "https://gekaaptebrieven.ivdnt.org/blacklab-frontend/gekaapte_brieven/docs/" + metadata["pid"],
        "work_id": metadata["level2.id"],
        "source_scan_id": scan,
        "source_image_sha256": sha256(data).hexdigest(),
        "reference_source_sha256": sha256(raw).hexdigest(),
        "source_date": int(year),
        "reference_member": member,
    })


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE_CACHE)
    parser.add_argument("--stage", type=Path, required=True)
    args = parser.parse_args()
    release = args.source / "gekaapte-brieven-download"
    if sha256(release.read_bytes()).hexdigest() != RELEASE_SHA256:
        raise ValueError("INT TEI release SHA-256 differs from the published draw")
    with ZipFile(release) as archive:
        pages = [read_pair(archive, args.source, member, scan) for member, scan in KEEP]
    if len({page.fields["work_id"] for page in pages}) != len(pages):
        raise ValueError("Duplicate letters in the draw")
    E.stage_stratum(args.stage, pages, fields=FIELDS,
                    image_checks={"fmt": "JPEG", "min_side": 960}, verify=True)


if __name__ == "__main__":
    main()
