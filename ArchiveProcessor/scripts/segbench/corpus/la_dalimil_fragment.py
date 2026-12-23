#!/usr/bin/env python3
"""Stage the Latin Dalimil fragment (Prague, NKP XII E 17) from the Zenodo 17911438 PAGE XML."""

import argparse
import xml.etree.ElementTree as ET
import zipfile
from hashlib import sha256
from pathlib import Path

import extension_manifest as ext

RECORD = "https://zenodo.org/records/17911438"
ZIP_URL = RECORD + "/files/Chronicle_of_Dalimil_-_NKP_XII_E_17.zip"
ZIP_SHA256 = "099baa126207b0ece14004b6c81e68a5ebc1927c151c2d8fccfb06185b625c01"
NS = {"p": "http://schema.primaresearch.org/PAGE/gts/pagecontent/2013-07-15"}


def page_text(xml):
    """Line text in the published region and line reading order."""
    page = ET.fromstring(xml).find("p:Page", NS)
    regions = {r.get("id"): r for r in page.findall("p:TextRegion", NS)}
    order = sorted(page.iterfind(".//p:RegionRefIndexed", NS), key=lambda ref: int(ref.get("index")))
    if sorted(ref.get("regionRef") for ref in order) != sorted(regions):
        raise ValueError("Reading order does not cover every region")
    return "\n".join(line.findtext("p:TextEquiv/p:Unicode", "", NS)
                     for ref in order
                     for line in regions[ref.get("regionRef")].findall("p:TextLine", NS))


def stage(archive, stage_dir, stratum):
    if sha256(archive.read_bytes()).hexdigest() != ZIP_SHA256:
        raise ValueError("Deposit differs from the pinned copy")
    pages = []
    with zipfile.ZipFile(archive) as z:
        for name in sorted(n for n in z.namelist() if n.endswith(".jpg") and not n.startswith("__MACOSX")):
            folder, _, file = name.rpartition("/")
            number = file.split("_")[1]
            xml = z.read(f"{folder}/page/{file[:-4]}.xml")
            pages.append(ext.StagedPage(f"xii-e-17-{number}", z.read(name), page_text(xml), {
                "item_url": RECORD,
                "reference_page_id": f"zenodo-17911438:{file[:-4]}",
                "source_scan_id": file[:-4],
            }, suffix=".jpg"))

    return ext.stage_stratum(stage_dir, pages, fields={
        "stratum": stratum,
        "source": "zenodo-17911438-dalimil",
        "collection": "Latin translation of the Chronicle of Dalimil, National Library of the Czech Republic",
        "work_id": "chronicle-of-dalimil-latin",
        "edition_id": "zenodo-17911438",
        "source_shelfmark": "Prague, National Library of the Czech Republic, XII E 17",
        "edition_url": RECORD,
        "reference_url": ZIP_URL,
        "reference_source_sha256": ZIP_SHA256,
        "language": "Latin",
        "script": "Latn",
        "era": "Medieval",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Fourteenth-century formal Gothic textualis verse chronicle",
        "licence": "Deposit states Creative Commons 4 for transcriptions and images; images carry library "
                   "watermarks. Inputs kept private.",
        "convention": "Published PAGE XML lines in reading order: abbreviations expanded, original spelling "
                      "and errors kept, i/j and u/v normalised, punctuation spaced, line-split words marked "
                      "with the not sign; marginalia off the baseline excluded.",
        "contamination": "Deposit published December 2025; no known OCR training match. A print study of "
                         "the translation exists, so some exposure of the text is possible.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 1000})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.zip, args.stage, args.stratum)
