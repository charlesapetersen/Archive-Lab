#!/usr/bin/env python3
"""Stage L170: Sidney H. Ray, A Vocabulary of the Pileni Language (JPS 30, 1921).

Twelve uncropped two-column vocabulary pages from the Journal of the Polynesian
Society vol. 30, no. 2 (1921), "Polynesian Linguistics IV: Polynesian Languages
of the Santa Cruz Archipelago. V.—A Vocabulary of the Pileni Language":
  - kept printed pp. 104, 106, 109-118 (PDF pages = printed + 20)
  - excluded printed p. 103, 105, 107 (left-edge clipping) and p. 108
    (right-edge hairline clipping on several entries)

Scans are rendered from Internet Archive PDF:
  - `journal-of-the-polynesian-society_1921_30.pdf` (constant PDF offset +20)

Truth is the University of Auckland JPS manually keyed HTML edition via Wayback
Machine (`wid=1120`, Tier 2: external-human-unreviewed).

Mechanical transforms on the keyed HTML: NFC normalization, collapsed whitespace
within cells, one line per vocabulary row (left column before right), no running
head or page number, and no footnotes (none occur on pp. 104, 106, 109-118).
"""
import argparse
import re
import tempfile
import unicodedata
from pathlib import Path

import common
from l99_rarotonga_jps_iro import (
    extract_part_pages,
    render_pdf_page,
    sha256_bytes,
    sha256_file,
)

STRATUM = "L170"
SOURCE = "jps-pileni-ray-1921"

PART = {
    "vol": 30,
    "year": "1921",
    "ia": "journal-of-the-polynesian-society_1921_30",
    "pdf_sha256": "391808678bd6e5c60a4ff0a041d8faf7a0823045157f9ee788cae31f06f75411",
    "pdf_offset": 20,
    "html": "ray-pileni-wid1120.html",
    "html_sha256": "b5db285454eac17981520e5d5b63a5386aa1813234ba0ef2a4ff20288a069c47",
    "wid": 1120,
    "reference_url": (
        "https://web.archive.org/web/20180212080413id_/http://www.jps.auckland.ac.nz/"
        "document/?wid=1120"
    ),
    "printed": [104, 106, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118],
    "language": "Pileni (Vaeakau-Taumako) / English",
    "collection": (
        "Sidney H. Ray, Polynesian linguistics IV: Polynesian languages of the "
        "Santa Cruz Archipelago. V. A vocabulary of the Pileni language, "
        "Journal of the Polynesian Society vol. 30, no. 2 (1921), pp. 104, 106, 109-118 "
        "(University of Auckland JPS digital archive via Wayback Machine; "
        "Internet Archive scan journal-of-the-polynesian-society_1921_30)"
    ),
}

NOTE_REF = re.compile(r'<a id="note_ref\d+"[^>]*>\s*<font[^>]*>\d+</font>\s*</a>')


def page_texts(path: Path) -> dict[int, str]:
    body, _rule, _tail = path.read_text(encoding="utf-8").partition('<div class="rule"></div>')
    body = re.sub(r"\s*\(\s*" + NOTE_REF.pattern + r"\s*\)", "", body)
    body = re.sub(r"\s*" + NOTE_REF.pattern, "", body)
    with tempfile.TemporaryDirectory() as tmp:
        joined = Path(tmp) / "joined.html"
        joined.write_text(body, encoding="utf-8")
        return extract_part_pages(joined)


def stage(reference: Path, scans: Path, out: Path) -> None:
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pdf = scans / f"{PART['ia']}.pdf"
    if sha256_file(pdf) != PART["pdf_sha256"]:
        raise ValueError(f"pinned PDF checksum mismatch: {pdf.name}")
    source_html = reference / PART["html"]
    if sha256_file(source_html) != PART["html_sha256"]:
        raise ValueError(f"pinned HTML checksum mismatch: {PART['html']}")
    texts = page_texts(source_html)
    rows = []
    for page in PART["printed"]:
        page_id = f"v{PART['vol']}-p{page}"
        image = pages_dir / f"{SOURCE}__{page_id}.png"
        pdf_page = page + PART["pdf_offset"]
        width, height = render_pdf_page(pdf, pdf_page, image)
        truth = unicodedata.normalize("NFC", texts[page].strip()) + "\n"
        image.with_suffix(".txt").write_text(truth, encoding="utf-8")
        rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "source_page": page,
            "source_metadata_sha256": PART["html_sha256"],
            "collection": PART["collection"],
            "language": PART["language"],
            "script": "Latn",
            "era": PART["year"],
            "kind": "printed two-column comparative vocabulary",
            "item_url": f"https://www.jps.auckland.ac.nz/document/?wid={PART['wid']}",
            "image_url": f"https://archive.org/download/{PART['ia']}/{PART['ia']}.pdf#page={pdf_page}",
            "reference_url": PART["reference_url"],
            "licence": (
                f"Printed {PART['year']}, public domain in the United States by age; "
                "manually keyed edition from the University of Auckland JPS digital archive, "
                "held out and not republished"
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "convention": (
                "keyed edition text for the printed page, without running head or page number; "
                "one line per vocabulary row, left column before right; column headings only "
                "where the edition keys them; printed diacritics kept"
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
