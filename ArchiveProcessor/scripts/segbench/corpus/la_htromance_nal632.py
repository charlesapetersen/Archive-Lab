#!/usr/bin/env python3
"""Stage BnF NAL 632 ff.36r-40v (humanistic minuscule) from the HTRomance Latin graphematic ALTO."""

import argparse
import xml.etree.ElementTree as ET
from hashlib import sha256
from pathlib import Path

import extension_manifest as ext

COMMIT = "fe25eb9ffaa37a32333fe0e3f4093ff4dd8186db"
REPO = "https://github.com/HTRomance-Project/medieval-latin"
RAW = f"https://raw.githubusercontent.com/HTRomance-Project/medieval-latin/{COMMIT}/data/bnf-nal-632"
# SHA-256 of `shasum -a 256 btv1b525060135-f*` run inside the download folder.
FETCH_SHA256 = "ab05eea108980aa09c15c4418c2c6eba0c4417633fc134191fa7eb29cf6873ff"
NS = {"a": "http://www.loc.gov/standards/alto/ns-v4#"}


def page_text(xml):
    """MainZone lines in the published document order."""
    root = ET.fromstring(xml)
    labels = {t.get("ID"): t.get("LABEL") for t in root.iterfind(".//a:OtherTag", NS)}
    lines = []
    for block in root.iterfind(".//a:TextBlock", NS):
        if labels.get(block.get("TAGREFS")) != "MainZone":
            continue
        for line in block.findall("a:TextLine", NS):
            lines.append(" ".join(s.get("CONTENT", "") for s in line.findall("a:String", NS)))
    return "\n".join(lines)


def stage(source_dir, stage_dir, stratum):
    names = sorted(p.name for p in source_dir.glob("btv1b525060135-f*"))
    listing = "".join(f"{sha256((source_dir / n).read_bytes()).hexdigest()}  {n}\n" for n in names)
    if sha256(listing.encode()).hexdigest() != FETCH_SHA256:
        raise ValueError("Downloaded files differ from the pinned copy")
    pages = []
    for folio in range(75, 85):
        stem = f"btv1b525060135-f{folio}"
        xml = (source_dir / f"{stem}.xml").read_bytes()
        pages.append(ext.StagedPage(f"nal-632-f{folio}", (source_dir / f"{stem}.jpg").read_bytes(),
                                    page_text(xml), {
                                        "item_url": "https://gallica.bnf.fr/ark:/12148/btv1b525060135",
                                        "image_url": f"{RAW}/{stem}.jpg",
                                        "reference_url": f"{RAW}/{stem}.xml",
                                        "reference_source_sha256": sha256(xml).hexdigest(),
                                        "source_scan_id": stem,
                                    }))

    return ext.stage_stratum(stage_dir, pages, fields={
        "stratum": stratum,
        "source": "htromance-medieval-latin-nal632",
        "collection": "BnF NAL 632, ff. 36r-40v: pseudo-Seneca, De moribus",
        "work_id": "pseudo-seneca-de-moribus",
        "edition_id": f"htromance-medieval-latin-{COMMIT[:10]}",
        "source_shelfmark": "Paris, BnF, NAL 632",
        "edition_url": REPO,
        "language": "Latin",
        "script": "Latn",
        "era": "Renaissance (c. 1484)",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Late fifteenth-century humanistic minuscule, moral sentences",
        "licence": "HTRomance medieval Latin ground truth (concept DOI 10.5281/zenodo.8288817); the Zenodo record "
                   "lists 'Other (Open)'. Images from BnF Gallica. Inputs kept private.",
        "convention": "Published graphematic ALTO, MainZone lines in document order: abbreviation marks kept "
                      "(including private-use MUFI signs such as U+F1AC), original u/v and punctuation; "
                      "marginalia and folio numbers excluded.",
        "contamination": "CHURRO-DS (cbeaba69) holds all 10 images in its training split (medieval-lat), none in "
                         "dev or test: exclude CHURRO-3B, other CHURRO-DS-trained models and HTRomance-trained "
                         "models. The work is online in full from other sources, so general models may know it.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 1000})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.source, args.stage, args.stratum)
