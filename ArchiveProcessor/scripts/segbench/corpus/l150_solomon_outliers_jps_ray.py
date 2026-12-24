#!/usr/bin/env python3
"""Stage L150: S. H. Ray, Polynesian languages of the Solomon Islands, JPS 26 (1917).

Three instalments from the Journal of the Polynesian Society vol. 26:
  - No. 1: printed pp. 35, 37, 39-43 (Sikaiana / Stewart Island)
  - No. 3: printed pp. 99, 101, 103-105 (Leuaniua / Ontong Java)
  - No. 4: printed pp. 171, 173, 175, 177-179 (Mo-ngiki and Mo-ngava / Rennell and Bellona)

Total: 18 pages. Scans are rendered from Internet Archive
`journal-of-the-polynesian-society_1917_26.pdf` (PDF offset +16, +18 from p. 170).
The only scan loses line ends at the gutter on pp. 34, 36, 38, 100, 102, 170,
172, 174 and 176, so those pages are excluded.
Truth is the University of Auckland JPS manually keyed HTML edition via Wayback
Machine (Tier 2: external-human-unreviewed).

Extraction and mechanical transforms are L147's (`page_texts`).
"""
import argparse
from pathlib import Path

import common
import l147_nuguria_takuu_jps_ray as l147
from l99_rarotonga_jps_iro import (
    render_pdf_page,
    sha256_bytes,
    sha256_file,
)

STRATUM = "L150"
SOURCE = "jps-solomon-outliers-ray-1917"
IA = "journal-of-the-polynesian-society_1917_26"
PDF_SHA256 = "eeeccfde73b2077e1ef0461a5e554e162b93da9643a4336075c8a323c7aa69e5"

PARTS = [
    {
        "html": "ray-34.html",
        "html_sha256": "54351cdd9e6a312f4e461108483687ab345b3d71fb3ddce638df2aa4e013ff2e",
        "wid": 880,
        "reference_url": (
            "https://web.archive.org/web/20180203210931id_/http://www.jps.auckland.ac.nz/document/"
            "/Volume_26_1917/Volume_26%2C_No._1/Polynesian_linguistics%2C_by_Sidney_H._Ray%2C_p_34-44/p1"
        ),
        "printed": [35, 37, 39, 40, 41, 42, 43],
        "offset": 16,
        "language": "Sikaiana / English",
    },
    {
        "html": "ray-99.html",
        "html_sha256": "f6f82128c50b408dfa2add1d6472fa8f7ebc1e726dc6141f010cdf0fd7fdc928",
        "wid": 888,
        "reference_url": (
            "https://web.archive.org/web/20180210185701id_/http://www.jps.auckland.ac.nz/document/"
            "/Volume_26_1917/Volume_26%2C_No._3/Polynesian_linguistics%2C_by_Sidney_H._Ray%2C_p_99-105/p1"
        ),
        "printed": [99, 101, 103, 104, 105],
        "offset": 16,
        "language": "Leuaniua (Ontong Java) / English",
    },
    {
        "html": "ray-170.html",
        "html_sha256": "d7dbd0632d5cf0e16cd9161f205abf11cd1b560be1e8649cf73a1f7921245991",
        "wid": 898,
        "reference_url": (
            "https://web.archive.org/web/20110724193850id_/http://www.jps.auckland.ac.nz/document/"
            "/Volume_26_1917/Volume_26%2C_No._4/Polynesian_linguistics%2C__by_Sidney_H._Ray%2C_p_170-179/p1"
        ),
        "printed": [171, 173, 175, 177, 178, 179],
        "offset": 18,
        "language": "Rennellese (Mo-ngiki, Mo-ngava) / English",
    },
]

# Foot-of-page notes in printed order: the edition's document and table footnote numbers.
NOTES = {
    page: [("doc", n) for n in numbers]
    for page, numbers in {
        35: range(4, 14), 99: range(1, 4), 101: [13], 171: range(4, 12), 173: [14, 15],
    }.items()
} | {175: [("table", 1), ("table", 2)]}


def stage(reference: Path, scans: Path, out: Path) -> None:
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pdf = scans / f"{IA}.pdf"
    if sha256_file(pdf) != PDF_SHA256:
        raise ValueError("pinned PDF checksum mismatch")

    l147.NOTES = NOTES
    rows = []
    for part in PARTS:
        source_html = reference / part["html"]
        if sha256_file(source_html) != part["html_sha256"]:
            raise ValueError(f"pinned HTML checksum mismatch: {part['html']}")
        texts = l147.page_texts(source_html)
        for page in part["printed"]:
            page_id = f"v26-p{page}"
            image = pages_dir / f"{SOURCE}__{page_id}.png"
            width, height = render_pdf_page(pdf, page + part["offset"], image)
            truth = texts[page].strip() + "\n"
            image.with_suffix(".txt").write_text(truth, encoding="utf-8")
            rows.append({
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "source_page": page,
                "source_metadata_sha256": part["html_sha256"],
                "collection": (
                    "Sidney H. Ray, Polynesian linguistics III: Polynesian languages of the "
                    "Solomon Islands, Journal of the Polynesian Society vol. 26 (1917), selected pages "
                    "of pp. 34-44, 99-105 and 170-179 (University of Auckland JPS digital archive via Wayback Machine; "
                    f"Internet Archive scan {IA})"
                ),
                "language": part["language"],
                "script": "Latn",
                "era": "1917",
                "kind": "printed comparative vocabularies and grammatical notes",
                "item_url": f"https://www.jps.auckland.ac.nz/document/?wid={part['wid']}",
                "image_url": f"https://archive.org/download/{IA}/{IA}.pdf#page={page + part["offset"]}",
                "reference_url": part["reference_url"],
                "licence": (
                    "Printed 1917, public domain in the United States by age; manually keyed "
                    "edition from the University of Auckland JPS digital archive, held out and "
                    "not republished"
                ),
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "keyed edition text for the printed page, without running head or page number; "
                    "one line per vocabulary row, left column before right; column headings only "
                    "where the edition keys them; footnotes at the page foot without their "
                    "reference symbols; printed diacritics kept"
                ),
                "contamination": (
                    "Public journal scans and keyed HTML; general training exposure is unknown"
                ),
                "width": width,
                "height": height,
                "image_sha256": sha256_file(image),
                "truth_sha256": sha256_bytes(truth.encode("utf-8")),
                "truth_chars": len(truth),
                "truth_lines": truth.count("\n"),
            })
    common.write_jsonl(out / "source-pairs.jsonl", rows)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--scans", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    stage(args.reference, args.scans, args.out)


if __name__ == "__main__":
    main()
