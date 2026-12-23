#!/usr/bin/env python3
"""Stage Italian cursive letters from the national edition's pinned page pairs."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import unquote

from bs4 import BeautifulSoup

import extension_manifest as ext

PORTAL = "https://www.epistolariodegasperi.it"
API = PORTAL + "/EpistolarioDeGasperi"
EDITION = "Edizione nazionale dell’Epistolario di Alcide De Gasperi"
BUNDLE_SHA256 = "2b2ad180854846cd156675a44fc30347a16dd2347fb5bbae13f3e580cd4daa44"
SIDES = {
    "2f036aae-a8cf-49ae-b97a-ac786bcbddc9": (2,),
    "3413fc3e-a0a2-441d-b1d4-1b9ba392a645": (2,),
    "4b94357b-b46d-4841-92ed-e9ba3346f8a3": (1, 2),
    "74e42a4e-23de-4be0-a3db-2a283e74dc32": (2, 3),
    "7b2bf721-02ad-442d-9912-3231cfef1ee4": (1, 2),
    "ac1427c9-d637-48db-b3c6-d9862cba17cc": (1,),
    "fab273f2-55d7-401a-9c5a-a738b5d2b07c": (2,),
}
CONVENTION = (
    "Publisher's diplomatic reading order and visible lettering, including abbreviations, "
    "editorial brackets and struck-through words. Annotation attributes and styling are omitted. "
    "Paragraphs and explicit breaks are retained, with whitespace and NFC normalization."
)
LICENCE = "The national edition reserves image rights to the respective owners. Retained privately."
TAGS = {"p", "br", "u", "b", "a", "mark", "i", "sup", "strike"}


def diplomatic_text(encoded_html):
    body = BeautifulSoup(unquote(encoded_html, errors="strict"), "html.parser")
    if {tag.name for tag in body.find_all()} - TAGS:
        raise ValueError("Unexpected element in the publisher's diplomatic text")
    for line_break in body.find_all("br"):
        line_break.replace_with("\n")
    for paragraph in body.find_all("p"):
        paragraph.insert_after("\n")
    return "\n".join(line for raw in body.get_text().splitlines() if (line := " ".join(raw.split())))


def stage(source_dir, stage_dir, stratum):
    source_hashes = {}

    def read(relative_path):
        raw = (source_dir / relative_path).read_bytes()
        source_hashes[relative_path] = sha256(raw).digest()
        return raw

    pages = []
    for record_id, sides in SIDES.items():
        record_path = f"records/{record_id}.json"
        record = json.loads(read(record_path))
        if (record["id"] != record_id or record["lingua"] != "IT" or record["edita"]
                or record["tecnica_scrittura"] != "Manoscritta" or record["esemplare"] != "Originale"):
            raise ValueError(f"Record outside the selection criteria: {record_id}")
        item_url = f"{PORTAL}/#/archivio_digitale/lettera?id={record_id}"
        for number in sides:
            entry = record["pagine"][number - 1]
            image_name = entry["image"]
            if entry["postille"] or not re.fullmatch(r"[a-f0-9-]{36}\.jpeg", image_name):
                raise ValueError(f"Unresolved annotation or facsimile for {record_id} page {number}")
            text = diplomatic_text(entry["trascription"])
            if len(text) < 180 or re.search(r"\[\s*(?:\.{2,}|…|\?)|\ufffd", text):
                raise ValueError(f"Short or incomplete reference for {record_id} page {number}")
            pages.append(ext.StagedPage(f"{record_id}-p{number:02d}", read(f"images/{image_name}"), text, {
                "collection": f"{EDITION} · {record['titolo']}",
                "work_id": f"degasperi-letter-{record_id}",
                "item_url": item_url,
                "reference_url": f"{API}/get_pub_trascription",
                "reference_source_sha256": source_hashes[record_path].hex(),
                "reference_page_id": f"{record_id}:{number}",
                "source_scan_id": image_name,
                "source_shelfmark": f"{record['deposito']} · {record['segnatura'].strip()}",
                "facsimile_url": f"{API}/archives/images/{image_name}",
                "rights_flag": record["diritti"],
            }))

    bundle = sha256()
    for path, digest in sorted(source_hashes.items()):
        bundle.update(path.encode("ascii") + b"\0" + digest)
    if bundle.hexdigest() != BUNDLE_SHA256:
        raise ValueError("The edition records or facsimiles differ from the pinned source bundle")

    return ext.stage_stratum(stage_dir, pages, fields={
        "stratum": stratum,
        "source": "degasperi-national-edition",
        "edition_id": "degasperi-national-edition-isbn-9788894438000",
        "edition_url": PORTAL + "/#/archivio_digitale/lettere",
        "language": "Italian",
        "script": "Latn",
        "era": "1920–1944",
        "acquisition_medium": "direct_scan",
        "modality": "handwriting",
        "kind": "Twentieth-century Italian personal and wartime correspondence in cursive",
        "licence": LICENCE,
        "convention": CONVENTION,
        "contamination": "Public scholarly edition. Searches found no exact witness republication or "
                         "known OCR training match. Exposure in opaque training remains unknown.",
        "gt_origin": "external-human-verified",
        "track": "depth",
    }, image_checks={"fmt": "JPEG", "min_side": 800})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.source, args.stage, args.stratum)
