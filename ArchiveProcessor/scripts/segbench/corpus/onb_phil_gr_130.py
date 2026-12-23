#!/usr/bin/env python3
"""Stage the annotated folios 86r–94v of ÖNB Cod. Phil. gr. 130."""

from argparse import ArgumentParser
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

from PIL import Image

from extension_manifest import StagedPage, stage_stratum
from extract_pagexml import _parse_pagexml_root

REFERENCE = "https://zenodo.org/records/22850225"
CATALOGUE = "https://viewer.onb.ac.at/13228923"
MANIFEST = "https://api.onb.ac.at/iiif/presentation/v3/manifest/13228923"
ANNOTATIONS_SHA256 = "1081bb3c6594b187154f8dd873ce11c6ee7177f608378a33627d2e176c4abef9"


def stage(annotations: Path, manifest: Path, images: Path, out: Path, stratum: str) -> None:
    archive_bytes = annotations.read_bytes()
    if sha256(archive_bytes).hexdigest() != ANNOTATIONS_SHA256:
        raise ValueError("expected the pinned Zenodo v3 dataset.zip")

    catalogue = json.loads(manifest.read_bytes())
    if catalogue["id"] != MANIFEST:
        raise ValueError("expected the ÖNB IIIF manifest for Cod. Phil. gr. 130")

    pages = []
    with ZipFile(BytesIO(archive_bytes)) as archive:
        for offset, leaf in enumerate(f"{n:04d}{side}" for n in range(86, 95) for side in ("r", "v")):
            stem = f"Phil.gr.130_{leaf}"
            member = f"dataset/pagexml/phil_gr_130/{stem}.xml"
            xml = archive.read(member)
            parsed = _parse_pagexml_root(ElementTree.fromstring(xml))
            canvas_number = 184 + offset
            canvas = catalogue["items"][canvas_number - 1]
            body = canvas["items"][0]["items"][0]["body"]

            name = f"{stem}.jpg"
            expected_size = (parsed["width"], parsed["height"])
            if parsed["image_filename"] != name or expected_size != (body["width"], body["height"]):
                raise ValueError(f"{leaf}: IIIF canvas does not match PAGE XML")
            image = (images / name).read_bytes()
            with Image.open(BytesIO(image)) as scan:
                if scan.size != expected_size:
                    raise ValueError(f"{leaf}: downloaded image size does not match PAGE XML")

            lines = parsed["lines"]
            if len(lines) < 40:
                raise ValueError(f"{leaf}: expected the full transcribed region")
            fields = {
                "source_page": canvas_number,
                "source_scan_url": body["id"],
                "source_canvas_url": canvas["id"],
                "source_xml_member": member,
                "source_xml_sha256": sha256(xml).hexdigest(),
                "truth_lines": len(lines),
            }
            pages.append(StagedPage(leaf.lstrip("0"), image, "\n".join(lines), fields))

    stage_stratum(
        out,
        pages,
        fields={
            "stratum": stratum,
            "source": "onb-phil-gr-130",
            "collection": "ÖNB Cod. Phil. gr. 130, rhetorical miscellany (ff. 86r–94v)",
            "language": "Ancient Greek",
            "script": "Grek",
            "era": "14th century (1300–1349 CE)",
            "document_date": "1300-1349",
            "kind": "Medieval Greek minuscule manuscript, rhetoric commentary",
            "item_url": CATALOGUE,
            "reference_url": REFERENCE,
            "licence": "PAGE XML CC BY-SA 4.0 (Zenodo v3). Images credited to Austrian National Library, kept for private benchmarking.",
            "licence_permits_images": False,
            "convention": (
                "Read the annotated target folio in the publisher’s PAGE reading order. "
                "Retain transcribed polytonic marks and abbreviations as recorded. "
                "Omit the adjoining leaf, the modern folio mark and text outside the annotated region."
            ),
            "contamination": (
                "Public Zenodo 22850225 HTR benchmark. Exclude models trained or tuned "
                "on the Phil. gr. 130 annotations; consult the held-out and manifest overlap audit."
            ),
            "source_archive_sha256": ANNOTATIONS_SHA256,
            "track": "breadth",
        },
        min_pages=18,
    )


def main() -> None:
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--images", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--stratum", required=True)
    args = parser.parse_args()
    stage(args.annotations, args.manifest, args.images, args.out, args.stratum)


if __name__ == "__main__":
    main()
