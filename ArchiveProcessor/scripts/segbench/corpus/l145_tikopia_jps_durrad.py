#!/usr/bin/env python3
"""Stage L145: W. J. Durrad, A Tikopia Vocabulary, JPS 22 (1913).

Two instalments from the Journal of the Polynesian Society vol. 22 (1913):
  - No. 86: printed pp. 88-95 (8 vocabulary pages; pp. 86-87 English intro excluded)
  - No. 87: printed pp. 141-148 (8 vocabulary, numeral, and phrase pages)

Total: 16 pages.
Scans are rendered from Internet Archive `journal-of-the-polynesian-society_1913_22.pdf`
(constant PDF offset +18). Truth is the University of Auckland JPS manually keyed HTML
edition via Wayback Machine (Tier 2: external-human-unreviewed).
"""
import argparse
from pathlib import Path

import common
from l99_rarotonga_jps_iro import (
    extract_part_pages,
    render_pdf_page,
    sha256_bytes,
    sha256_file,
)

STRATUM = "L145"
SOURCE = "jps-tikopia-durrad-1913"
IA = "journal-of-the-polynesian-society_1913_22"
PDF_SHA256 = "050e027ab0a622012d199ed33df96a30be436d571e133f827495908bd631e111"
PDF_OFFSET = 18

PARTS = [
    {
        "name": "part1",
        "html": "part1.html",
        "html_sha256": "d8d08a03cc92c5ac09ee5e7d340b01c03565ff6725528836082c5c27deb29636",
        "reference_url": (
            "https://web.archive.org/web/20180211193328id_/http://www.jps.auckland.ac.nz/"
            "document//Volume_22_1913/Volume_22%2C_No._86/"
            "A_Tikopia_vocabulary%2C_by_W._J._Durrad%2C_p_86-95/p1"
        ),
        "printed": list(range(88, 96)),
    },
    {
        "name": "part2",
        "html": "part2.html",
        "html_sha256": "cff971a34972a49043a9a92676526ab40cc828339b82e3d16af0329390a58ba2",
        "reference_url": (
            "https://web.archive.org/web/20180213065221id_/http://www.jps.auckland.ac.nz/"
            "document//Volume_22_1913/Volume_22%2C_No._87/"
            "A_Tikopia_vocabulary%2C_by_W._J._Durrad%2C_p_141-148/p1"
        ),
        "printed": list(range(141, 149)),
    },
]


def stage(reference: Path, scans: Path, out: Path) -> None:
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pdf = scans / f"{IA}.pdf"
    if sha256_file(pdf) != PDF_SHA256:
        raise ValueError("pinned PDF checksum mismatch")

    rows = []
    for part in PARTS:
        html = reference / part["html"]
        if sha256_file(html) != part["html_sha256"]:
            raise ValueError(f"pinned HTML checksum mismatch: {part['html']}")
        texts = extract_part_pages(html)
        for page in part["printed"]:
            page_id = f"v22-p{page}"
            image = pages_dir / f"{SOURCE}__{page_id}.png"
            width, height = render_pdf_page(pdf, page + PDF_OFFSET, image)
            truth = texts[page] + "\n"
            if not truth.strip():
                raise ValueError(f"empty keyed page: {page_id}")
            image.with_suffix(".txt").write_text(truth, encoding="utf-8")
            rows.append({
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "source_page": page,
                "source_metadata_sha256": part["html_sha256"],
                "collection": (
                    "W. J. Durrad, A Tikopia Vocabulary, Journal of the Polynesian Society "
                    f"vol. 22 (1913), pp. 86-95 and 141-148 (University of Auckland JPS digital "
                    f"archive via Wayback Machine; Internet Archive scan {IA})"
                ),
                "language": "Tikopia / English",
                "script": "Latn",
                "era": "1913",
                "kind": "printed Tikopia-English vocabulary, numerals and phrases",
                "item_url": f"https://archive.org/details/{IA}",
                "image_url": f"https://archive.org/download/{IA}/{IA}.pdf#page={page + PDF_OFFSET}",
                "reference_url": part["reference_url"],
                "licence": (
                    "Printed 1913, public domain in the United States by age; manually keyed "
                    "edition from the University of Auckland JPS digital archive, held out and "
                    "not republished"
                ),
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "keyed edition text for the printed page, without running head or page number; "
                    "entries and glosses in reading order as keyed; printed diacritics kept"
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
