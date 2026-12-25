#!/usr/bin/env python3
"""Stage L176: W. G. Ivens, Grammar of the Language of Ulawa, Solomon Islands (JPS 22, 1913).

Fifteen visually verified, uncropped grammar and specimen narrative pages from
the Journal of the Polynesian Society vol. 22 (1913), "Grammar of the language
of Ulawa, Solomon Islands", by Rev. W. G. Ivens:
  - No. 85 (PDF offset +18): printed pp. 31, 33 (phonology, articles, nouns)
  - No. 86 (PDF offset +18): printed pp. 96-102 (genitive, plural, kinship,
    pronouns, paradigms, demonstratives)
  - No. 87 (PDF offset +18): printed pp. 134-136 (interrogatives, indefinites,
    possessives, adjectives)
  - No. 88 (PDF offset +24): printed pp. 219, 222, 223 (specimen narrative,
    negative verbs, passive/auxiliary/reduplication, adverbs)

Excluded: pp. 28-30 (English geographic/ethnographic intro), pp. 32, 34, 137,
138, 139, 220, 221, 224 (edge-clipping/tight-margin risk), and pp. 35, 103, 140
(short trailing stubs <500 chars).

Scans are rendered from Internet Archive PDF:
  - `journal-of-the-polynesian-society_1913_22.pdf`
    (SHA-256 050e027ab0a622012d199ed33df96a30be436d571e133f827495908bd631e111)

Truth is the University of Auckland JPS manually keyed HTML edition via Wayback
Machine (Tier 2: external-human-unreviewed; 0 footnotes across all 4 parts).

Mechanical transforms on the keyed HTML: NFC normalization, collapsed whitespace
within paragraphs/lines, no running head or page number.
"""
import argparse
import unicodedata
from pathlib import Path

import common
from l99_rarotonga_jps_iro import (
    extract_part_pages,
    render_pdf_page,
    sha256_bytes,
    sha256_file,
)

STRATUM = "L176"
SOURCE = "jps-ulawa-ivens-1913"
IA = "journal-of-the-polynesian-society_1913_22"
PDF_SHA256 = "050e027ab0a622012d199ed33df96a30be436d571e133f827495908bd631e111"

PARTS = [
    {
        "no": 85,
        "pdf_offset": 18,
        "html": "jps_v22_p28-35.html",
        "html_sha256": "200fc7d961224e8749632da0e71dc92873e85302619713b766382a301b08c0b9",
        "reference_url": (
            "https://web.archive.org/web/20180205004425id_/http://www.jps.auckland.ac.nz/"
            "document//Volume_22_1913/Volume_22%2C_No._85/"
            "Grammar_of_the_language_of_Ulawa%2C_Solomon_Islands%2C_by_W._G._Ivens%2C_p_28-35/p1"
        ),
        "printed": [31, 33],
    },
    {
        "no": 86,
        "pdf_offset": 18,
        "html": "jps_v22_p96-103.html",
        "html_sha256": "2580659439c7842575e1cf42c0b59001eb4713d22c58501a63a4d4f55b6cd19c",
        "reference_url": (
            "https://web.archive.org/web/20171013231359id_/http://www.jps.auckland.ac.nz/"
            "document//Volume_22_1913/Volume_22%2C_No._86/"
            "Grammar_of_the_language_of_Ulawa%2C_Solomon_Islands%2C_by_W._G._Ivens%2C_p_96-103/p1"
        ),
        "printed": [96, 97, 98, 99, 100, 101, 102],
    },
    {
        "no": 87,
        "pdf_offset": 18,
        "html": "jps_v22_p134-140.html",
        "html_sha256": "97e12bd10fd85db35c36054c46a19057f29237dc5b4b6d83dee86dd468398b89",
        "reference_url": (
            "https://web.archive.org/web/20180213150711id_/http://www.jps.auckland.ac.nz/"
            "document//Volume_22_1913/Volume_22%2C_No._87/"
            "Grammar_of_the_language_of_Ulawa%2C_Solomon_Islands%2C_by_W._G._Ivens%2C_p_134-140/p1"
        ),
        "printed": [134, 135, 136],
    },
    {
        "no": 88,
        "pdf_offset": 24,
        "html": "jps_v22_p219-224.html",
        "html_sha256": "14ff71ac9ea410b7623ed04839acdaec47a9a5388b257f5f09dd8fb0ae331312",
        "reference_url": (
            "https://web.archive.org/web/20180207211340id_/http://www.jps.auckland.ac.nz/"
            "document//Volume_22_1913/Volume_22%2C_No._88/"
            "Grammar_of_the_language_of_Ulawa%2C_Solomon_Islands%2C_by_W._G._Ivens%2C_p_219-224/p1"
        ),
        "printed": [219, 222, 223],
    },
]

COLLECTION = (
    "W. G. Ivens, Grammar of the language of Ulawa, Solomon Islands, "
    "Journal of the Polynesian Society vol. 22 (1913), "
    "pp. 31, 33, 96-102, 134-136, 219, 222, 223 "
    "(University of Auckland JPS digital archive via Wayback Machine; "
    "Internet Archive scan journal-of-the-polynesian-society_1913_22)"
)


def stage(reference: Path, scans: Path, out: Path) -> None:
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pdf = scans / f"{IA}.pdf"
    if sha256_file(pdf) != PDF_SHA256:
        raise ValueError(f"pinned PDF checksum mismatch: {pdf.name}")
    rows = []
    for part in PARTS:
        source_html = reference / part["html"]
        if sha256_file(source_html) != part["html_sha256"]:
            raise ValueError(f"pinned HTML checksum mismatch: {part['html']}")
        texts = extract_part_pages(source_html)
        for page in part["printed"]:
            page_id = f"v22-p{page}"
            image = pages_dir / f"{SOURCE}__{page_id}.png"
            pdf_page = page + part["pdf_offset"]
            width, height = render_pdf_page(pdf, pdf_page, image)
            truth = unicodedata.normalize("NFC", texts[page].strip()) + "\n"
            image.with_suffix(".txt").write_text(truth, encoding="utf-8")
            rows.append({
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "source_page": page,
                "source_metadata_sha256": part["html_sha256"],
                "collection": COLLECTION,
                "language": "Ulawa (Sa'a-Ulawa) / English",
                "script": "Latn",
                "era": "1913",
                "kind": "printed descriptive grammar, paradigms, and specimen narrative",
                "item_url": part["reference_url"],
                "image_url": f"https://archive.org/download/{IA}/{IA}.pdf#page={pdf_page}",
                "reference_url": part["reference_url"],
                "licence": (
                    "Printed 1913, public domain in the United States by age; "
                    "manually keyed edition from the University of Auckland JPS digital archive, "
                    "held out and not republished"
                ),
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "keyed edition text for the printed page, without running head or page number; "
                    "paragraphs and paradigm lines normalized to NFC with collapsed whitespace; "
                    "printed apostrophes and diacritics kept"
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
