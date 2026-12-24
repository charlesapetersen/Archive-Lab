#!/usr/bin/env python3
"""Stage L131: Marquesan chants collected by T. C. Lawson, JPS 29-30 (1920-1921)."""
import argparse
from pathlib import Path

import common
from l99_rarotonga_jps_iro import (
    extract_part_pages,
    render_pdf_page,
    sha256_bytes,
    sha256_file,
)

STRATUM = "L131"
SOURCE = "jps-marquesan-lawson"
WAYBACK = "https://web.archive.org/web/"
JPS = "http://www.jps.auckland.ac.nz/document//"


def wayback(timestamp: str, volume: int, year: int, number: int, pages: str) -> str:
    return (f"{WAYBACK}{timestamp}id_/{JPS}Volume_{volume}_{year}/Volume_{volume}%2C_No._{number}/"
            f"Marquesan_legends%2C_p_{pages}/p1")


# Te Penapena and Te Tai-toko have an earlier published witness in Fornander.
# name: (HTML SHA-256, Wayback URL, volume, year, PDF offset, printed pages)
PARTS = {
    "v29_p34-36": ("f70938772ffb52eac5b82d18d6680517be7973888ce3d4be95c470c05e4e0fa7",
                   wayback("20190202164236", 29, 1920, 113, "34-36"), 29, 1920, 20, [35, 36]),
    "v29_p218-221": ("4274481b74b31fa9f4431d57d0b357b37bf52419472c2c683543187448db0494",
                     wayback("20190202164422", 29, 1920, 116, "218-221"), 29, 1920, 56, list(range(218, 222))),
    "v30_p189-198": ("335cd2b50537651360da9c0ea9d3c961eaa8d670955588307fadfe5226dd3630",
                     wayback("20190202141202", 30, 1921, 119, "189-198"), 30, 1921, 24, list(range(189, 199))),
}
PDF_SHA256 = {
    29: "aa634ea102cb1a05c405f6a8c4bd4929b1d1af3bc2d229eb6489beaec8626d65",
    30: "391808678bd6e5c60a4ff0a041d8faf7a0823045157f9ee788cae31f06f75411",
}


def stage(reference: Path, scans: Path, out: Path) -> None:
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, (html_sha, url, volume, year, offset, printed) in PARTS.items():
        html = reference / f"{name}.html"
        ia = f"journal-of-the-polynesian-society_{year}_{volume}"
        pdf = scans / f"{ia}.pdf"
        if sha256_file(html) != html_sha or sha256_file(pdf) != PDF_SHA256[volume]:
            raise ValueError(f"pinned source mismatch: {name}")
        texts = extract_part_pages(html)
        for page in printed:
            page_id = f"v{volume}-p{page}"
            image = pages_dir / f"{SOURCE}__{page_id}.png"
            width, height = render_pdf_page(pdf, page + offset, image)
            truth = texts[page] + "\n"
            if not truth.strip():
                raise ValueError(f"empty keyed page: {page_id}")
            image.with_suffix(".txt").write_text(truth, encoding="utf-8")
            rows.append({
                "stratum": STRATUM, "source": SOURCE, "page_id": page_id, "source_page": page,
                "source_metadata_sha256": html_sha,
                "collection": ("Marquesan legends (chants collected by T. C. Lawson), Journal of the Polynesian "
                               f"Society vol. {volume} ({year}) (University of Auckland JPS digital archive via "
                               f"Wayback Machine; Internet Archive scan {ia})"),
                "language": "Marquesan", "script": "Latn", "era": "1920-1921",
                "kind": "printed Marquesan chants in verse with short English headings",
                "item_url": f"https://archive.org/details/{ia}",
                "image_url": f"https://archive.org/download/{ia}/{ia}.pdf#page={page + offset}",
                "reference_url": url,
                "licence": ("Printed 1920-1921, public domain in the United States by age; manually keyed edition "
                            "from the University of Auckland JPS digital archive, held out and not republished"),
                "licence_permits_images": True, "publish_image": False,
                "convention": ("keyed edition text for the printed page, without running head; printed macrons "
                               "kept; the printed glottal mark is keyed as an ASCII apostrophe, as published"),
                "contamination": "Public journal scans, keyed text and journal reprints; general training exposure is unknown",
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
