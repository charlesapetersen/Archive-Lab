#!/usr/bin/env python3
"""Stage the publisher's GT-status pages of Acción Libertaria (Havana, 1924)."""

import argparse
from datetime import datetime
from hashlib import md5, sha256
import io
from pathlib import Path, PurePosixPath
import re
import unicodedata
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from PIL import Image

import extension_manifest as ext
from extract_pagexml import _parse_pagexml_root

DOI = "https://doi.org/10.5281/zenodo.21076010"
ZIP_URL = (
    "https://zenodo.org/api/records/21076010/files/"
    "accion%20libertaria_PRACTICAS_ETSII.zip/content"
)
ZIP_SHA256 = "a67dda49a270b81798c06f6dd7def2d14cdb41ba0c5c83aee81a4191550a6868"
SCAN_RECORD = "https://archive.org/details/accionlibertariacuba1924"
HREF = "{http://www.w3.org/1999/xlink}href"
CONVENTION = (
    "Transkribus GT-status PAGE XML from the pinned scholarly release. Publisher region and line "
    "reading order, TextLine TextEquiv Unicode, NFC and line-edge whitespace only. "
    "Exclude pages with an empty line annotation. Keep punctuation and orthography as deposited."
)
OVERLAP = (
    "The title is shown in PressMint 2026's GRESEL layout corpus. Exclude the paper's adapted "
    "DocLayout-YOLO and other descendants trained on this title or the GRESEL Cuba corpus. "
    "Use unmodified general readers only where their known training scope passes the source audit."
)


def indexed_lines(region):
    indexes = []
    lines = region.findall("{*}TextLine")
    if not lines:
        raise ValueError("Text region is missing its ordered lines")
    for line in lines:
        order = re.search(r"readingOrder\s*\{\s*index\s*:\s*(\d+)", line.get("custom", ""))
        if order is None:
            raise ValueError("Missing publisher line order")
        indexes.append(int(order[1]))
    if sorted(indexes) != list(range(len(lines))):
        raise ValueError("Incomplete publisher line order")
    return lines


def staged_pair(bundle, directory, number, scan, scan_md5, xml):
    raw_xml = bundle.read(str(directory / xml))
    root = ET.fromstring(raw_xml)
    metadata = root.find("./{*}Metadata/{*}TranskribusMetadata")
    if metadata is None or int(metadata.attrib["pageNr"]) != number:
        raise ValueError(f"{xml}: PAGE sequence differs from METS")
    if metadata.get("status") != "GT":
        return None

    page = root.find("{*}Page")
    if page is None or page.get("imageFilename") != scan:
        raise ValueError(f"{xml}: PAGE names a different image")
    regions = page.findall("{*}TextRegion")
    order = [
        (int(ref.attrib["index"]), ref.attrib["regionRef"])
        for ref in page.findall(".//{*}RegionRefIndexed")
    ]
    if (
        not regions
        or sorted(index for index, _ in order) != list(range(len(regions)))
        or {ref for _, ref in order} != {region.attrib["id"] for region in regions}
    ):
        raise ValueError(f"{xml}: incomplete publisher region order")

    lines = [line for region in regions for line in indexed_lines(region)]
    if any(not (line.findtext("./{*}TextEquiv/{*}Unicode") or "").strip() for line in lines):
        return None
    parsed = _parse_pagexml_root(root)
    reference = "\n".join(parsed["lines"])
    if len(parsed["lines"]) != len(lines) or any(
        char == "\ufffd" or unicodedata.category(char) == "Co" for char in reference
    ):
        raise ValueError(f"{xml}: invalid line extraction")

    image = bundle.read(str(directory / scan))
    with Image.open(io.BytesIO(image)) as jpeg:
        if jpeg.size != (parsed["width"], parsed["height"]):
            raise ValueError(f"{scan}: image dimensions differ from PAGE")
    if md5(image).hexdigest() != scan_md5:
        raise ValueError(f"{scan}: image digest differs from METS")

    issue = directory.parts[1]
    date = datetime.strptime(issue.split()[2], "%d-%m-%Y").date().isoformat()
    page_number = int(PurePosixPath(scan).stem.split("_p")[1])
    return ext.StagedPage(
        f"accion-libertaria-{date}-p{page_number}",
        image,
        reference,
        {
            "edition_url": f"{SCAN_RECORD}/{date}/",
            "item_url": f"{SCAN_RECORD}/{date}/page/n{page_number - 1}/mode/1up",
            "issue_date": date,
            "page_number": page_number,
            "facsimile_id": scan,
            "reference_member": str(directory / xml),
            "reference_source_sha256": sha256(raw_xml).hexdigest(),
            "reference_page_id": metadata.attrib["pageId"],
            "reference_status": metadata.attrib["status"],
        },
    )


def page_pairs(bundle):
    pairs = {}
    for member in bundle.namelist():
        if PurePosixPath(member).name != "mets.xml":
            continue
        root = ET.fromstring(bundle.read(member))
        directory = PurePosixPath(member).parent
        groups = {}
        for kind in ("IMG", "PAGEXML"):
            records = root.findall(f".//{{*}}fileGrp[@ID='{kind}']/{{*}}file")
            groups[kind] = {int(row.attrib["SEQ"]): row for row in records}
            if len(records) != 4 or len(groups[kind]) != 4:
                raise ValueError(f"{member}: expected four distinct {kind} pages")
        if groups["IMG"].keys() != groups["PAGEXML"].keys():
            raise ValueError(f"{member}: image and PAGE sequences differ")
        for number, image in groups["IMG"].items():
            xml = groups["PAGEXML"][number]
            if number in pairs:
                raise ValueError(f"{member}: duplicate page sequence {number}")
            pairs[number] = staged_pair(
                bundle, directory, number, image.find("{*}FLocat").attrib[HREF],
                image.attrib["CHECKSUM"], xml.find("{*}FLocat").attrib[HREF],
            )
    if set(pairs) != set(range(1, 37)):
        raise ValueError("Expected the full 36-page GRESEL release inventory")
    pages = [page for _, page in sorted(pairs.items()) if page is not None]
    if len(pages) != 15:
        raise ValueError("Expected 15 eligible GT-status pages in this release")
    return pages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release", type=Path)
    parser.add_argument("--stage", required=True, type=Path)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()

    with args.release.open("rb") as stream:
        if sha256(stream.read()).hexdigest() != ZIP_SHA256:
            raise ValueError("GRESEL release ZIP digest mismatch")
        stream.seek(0)
        with ZipFile(stream) as bundle:
            pages = page_pairs(bundle)

    ext.stage_stratum(args.stage, pages, fields={
        "stratum": args.stratum,
        "source": "gresel-accion-libertaria-cuba1924",
        "work_id": "accion-libertaria-havana-1924",
        "edition_id": "gresel-accion-libertaria-havana-1924-v1",
        "collection": "Acción Libertaria (Havana, 1924), GRESEL-UNED Gold Standard",
        "reference_url": ZIP_URL,
        "reference_release_url": DOI,
        "reference_release_sha256": ZIP_SHA256,
        "language": "Spanish",
        "script": "Latn",
        "era": "1924 (early twentieth century)",
        "modality": "newspaper",
        "kind": "Multicolumn printed labor newspaper",
        "licence": "References CC BY 4.0 per UNED. Public-domain historic scans. Sealed holdout.",
        "publication_city": "Havana",
        "publication_country": "Cuba",
        "convention": CONVENTION,
        "contamination": OVERLAP,
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 1000})


if __name__ == "__main__":
    main()
