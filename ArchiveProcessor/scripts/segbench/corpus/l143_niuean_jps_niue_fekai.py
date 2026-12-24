#!/usr/bin/env python3
"""Stage L143: Niuean traditions of Niue-Fekai, JPS 12 (1903)."""
import argparse
from pathlib import Path

import common
from l99_rarotonga_jps_iro import (
    extract_part_pages,
    render_pdf_page,
    sha256_bytes,
    sha256_file,
)

STRATUM = "L143"
SOURCE = "jps-niuean-niue-fekai"
IA = "journal-of-the-polynesian-society_1903_12"
REFERENCE_URL = ("https://web.archive.org/web/20180206223656id_/http://www.jps.auckland.ac.nz/document//"
                 "Volume_12_1903/Volume_12%2C_No.2%2C_June_1903/"
                 "Niue_Island_and_its_people%2C_Appendix_contd.%2C_The_Birth_of_Man%2C_p_85-119/p1")
HTML_SHA256 = "4f52de91653760338c9f1905c521bb4d51c2677ff8e562e53acb8281e1e0f558"
PDF_SHA256 = "ca4ae53bdb26a8979c4736565aebdae303f43b500deaf58c2141ad48afd27a90"
PDF_OFFSET = 18
# Odd pages are Niuean, even pages the English translation. p93 has a footnote and
# p119 receives every footnote of the article in the keyed HTML.
PRINTED = [page for page in range(87, 118, 2) if page != 93]


def stage(reference: Path, scans: Path, out: Path) -> None:
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    html = reference / "birth.html"
    pdf = scans / f"{IA}.pdf"
    if sha256_file(html) != HTML_SHA256 or sha256_file(pdf) != PDF_SHA256:
        raise ValueError("pinned source mismatch")
    texts = extract_part_pages(html)
    rows = []
    for page in PRINTED:
        page_id = f"v12-p{page}"
        image = pages_dir / f"{SOURCE}__{page_id}.png"
        width, height = render_pdf_page(pdf, page + PDF_OFFSET, image)
        truth = texts[page] + "\n"
        if not truth.strip():
            raise ValueError(f"empty keyed page: {page_id}")
        image.with_suffix(".txt").write_text(truth, encoding="utf-8")
        rows.append({
            "stratum": STRATUM, "source": SOURCE, "page_id": page_id, "source_page": page,
            "source_metadata_sha256": HTML_SHA256,
            "collection": ("The Traditions of Niue-Fekai (S. Percy Smith, Niue Island and its people, appendix), "
                           "Journal of the Polynesian Society vol. 12 (1903) (University of Auckland JPS digital "
                           f"archive via Wayback Machine; Internet Archive scan {IA})"),
            "language": "Niuean", "script": "Latn", "era": "1903",
            "kind": "printed Niuean traditions in prose, verse and name lists",
            "item_url": f"https://archive.org/details/{IA}",
            "image_url": f"https://archive.org/download/{IA}/{IA}.pdf#page={page + PDF_OFFSET}",
            "reference_url": REFERENCE_URL,
            "licence": ("Printed 1903, public domain in the United States by age; manually keyed edition from "
                        "the University of Auckland JPS digital archive, held out and not republished"),
            "licence_permits_images": True, "publish_image": False,
            "convention": ("keyed edition text for the printed page, without running head or signature mark; "
                           "printed macrons kept; multi-column name lists read down each column, as keyed"),
            "contamination": "Public journal scans, keyed HTML and a digital book edition; general training exposure is unknown",
            "width": width, "height": height,
            "image_sha256": sha256_file(image),
            "truth_sha256": sha256_bytes(truth.encode("utf-8")),
            "truth_chars": len(truth), "truth_lines": truth.count("\n"),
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
