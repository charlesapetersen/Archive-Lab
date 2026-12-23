#!/usr/bin/env python3
"""Stage 12 Nukuoro narrative pages from the University of Auckland JPS archive."""

import argparse
import html
from pathlib import Path
import shutil

from PIL import Image

from common import write_jsonl
from l99_rarotonga_jps_iro import extract_part_pages, sha256_bytes, sha256_file

STRATUM = "L121"
SOURCE = "jps-nukuoro-carroll-1965"
HTML_SHA256 = "7745aeebd348245141c08418d91d2494d51c7d39cc4c4789391014b6c181399b"
SCAN_PINS = {
    453: "1a0f9a20d33cacab07fc9f2d7db720364e178bf373f465659ec7639760f2681d",
    454: "ed649d59160b33ee23bf2c1d2195040cc79c5414d1d50b9bff8ef67ec8869745",
    455: "5d2b7088fbbf745d819445be474129bff492423565d766cecc51878af2babfe9",
    456: "dd60563ff26458c714ca681278505ddc230dc62e4103bbd1b6f5d9e527a30146",
    457: "09bccfaeb96dd800c228ed25c37dfc5162ffee012ae94ae66dcdadf0da26e4f6",
    458: "f418f86aeac59f76f672415c114740e5e3781902b1bff63e5b1a1c1d44190cf2",
    459: "f5afdb29428004a5926ad66538077268445092f00c0d2d7c2ffc199b904e5fe2",
    460: "3d1f0de3bebed026cb997cdc44cf76a060bdb0a56e391519aabb26813a821c80",
    461: "e353ef4cb54747bb1dfaf6417b545420cdfe41fd950b908d95f77e7daedf9a27",
    462: "5136ca3fc06087bc5f8114c04f44490a02eefdf78c76f7b41ab7cc76c354da2a",
    463: "208c4fdd419b218cd9993fc9b30d1fd1a91ab23d5d125c2a0c624dcc7f5a47b3",
    464: "cfff92dd40ce874cf455662a55601ed6c21f2bb3ae8450eed821c640eee8c4df",
}
ARTICLE = "https://www.jstor.org/stable/20704327"
REFERENCE = (
    "https://web.archive.org/web/20180210105742id_/http://www.jps.auckland.ac.nz/document//"
    "Volume_74_1965/Volume_74%2C_No._4/An_outline_of_the_structure_of_the_language_of_Nukuoro"
    "%2C_by_Vern_Carroll%2C_p_451_-_472/p1"
)
SCANS = (
    "https://web.archive.org/web/20180210105755id_/http://www.jps.auckland.ac.nz/"
    "docs/Volume074/JPS_074_000041"
)


def stage(reference: Path, scans: Path, out: Path) -> None:
    if sha256_file(reference) != HTML_SHA256:
        raise ValueError("Auckland JPS HTML differs from the pinned file")
    # The shared JPS extractor has a breve correction specific to its Rarotonga source.
    # This edition contains no such character, so the correction is inert here.
    if "\u01d2" in html.unescape(reference.read_text(encoding="ascii")):
        raise ValueError("unexpected caron in the Nukuoro edition")
    extracted = extract_part_pages(reference)
    if set(extracted) != set(range(451, 473)):
        raise ValueError("Auckland JPS page anchors differ from the journal pagination")

    pages = out / "pages"
    pages.mkdir(parents=True)
    rows = []
    for number, digest in SCAN_PINS.items():
        page_id = f"p{number}"
        filename = f"{SOURCE}__{page_id}.jpg"
        original = scans / f"{number}.jpg"
        if not original.is_file():
            original = scans / filename
        if sha256_file(original) != digest:
            raise ValueError(f"scan {number} differs from the pinned JPEG")
        with Image.open(original) as image:
            width, height = image.size
            image.verify()

        target = pages / filename
        shutil.copyfile(original, target)
        text = extracted[number]
        truth = (text + "\n").encode("utf-8")
        target.with_suffix(".txt").write_bytes(truth)
        rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "source_page": number,
            "source_metadata_sha256": HTML_SHA256,
            "collection": "Vern Carroll, An Outline of the Structure of the Language of Nukuoro, Part 2, JPS 74(4), 1965",
            "language": "Nukuoro / English",
            "script": "Latn",
            "era": "1965",
            "kind": "Printed journal narrative with inline translation and linguistic glosses",
            "item_url": ARTICLE,
            "image_url": f"{SCANS}/{number}.jpg",
            "reference_url": f"{REFERENCE}#n{number}",
            "licence": "1965 journal print and University of Auckland scans and text. No open redistribution licence verified.",
            "licence_permits_images": False,
            "publish_image": False,
            "convention": (
                "Read the narrative in print order including inline English translations, reference numbers, "
                "punctuation, and body headings. Exclude running heads and page numbers. "
                "Keep the historical Latin-script spelling as in the Auckland transcription."
            ),
            "contamination": "Public journal print and Auckland digital edition. Possible exposure in web crawls.",
            "width": width,
            "height": height,
            "image_sha256": digest,
            "truth_sha256": sha256_bytes(truth),
            "truth_chars": len(text),
            "truth_lines": len(text.splitlines()),
        })
    write_jsonl(out / "source-pairs.jsonl", rows)
    print(len(rows), "pages,", sum(row["truth_chars"] for row in rows), "characters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True, type=Path)
    parser.add_argument("--scans", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    stage(args.reference, args.scans, args.out)
