#!/usr/bin/env python3
"""Stage L164: Pikiram (Kapingamarangi) and West Uvean (Fagauvea) in JPS 24 & 31.

Three instalments from the Journal of the Polynesian Society (1915, 1922):
  - Vol. 24 (1915), S. H. Ray, "Polynesian Linguistics II: Micronesian Border":
    printed pp. 62-64 (Pikiram / Greenwich Atoll grammar & phonology)
  - Vol. 24 (1915), S. H. Ray, "Vocabulary of the Language of Pikiram":
    printed pp. 92-97 (two-column Pikiram vocabulary & comparative notes)
  - Vol. 31 (1922), A. Leverd, "Polynesian Linguistics I: Uvea, Loyalty Islands":
    printed pp. 97-103 (Fagauvea / West Uvean phonology, grammar, and two-column
    English-Uvea vocabulary; English-only intro pp. 95-96 excluded)

Total: 16 pages. Scans are rendered from Internet Archive PDFs:
  - `journal-of-the-polynesian-society_1915_24.pdf` (constant PDF offset +20)
  - `journal-of-the-polynesian-society_1922_31.pdf` (constant PDF offset +20)

Truth is the University of Auckland JPS manually keyed HTML edition via Wayback
Machine (Tier 2: external-human-unreviewed).

Mechanical transforms on the keyed HTML: NFC normalization, collapsed whitespace
within cells, one line per vocabulary row, footnote reference numbers dropped,
and each footnote placed at the foot of the page that cites it.
"""
import argparse
import html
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

STRATUM = "L164"
SOURCE = "jps-pikiram-uvea-outliers"

PARTS = [
    {
        "vol": 24,
        "year": "1915",
        "ia": "journal-of-the-polynesian-society_1915_24",
        "pdf_sha256": "ae3ed3aa864273aa6ce2547f474309e8ce6c1c14c04c8053a68f31adae31b414",
        "pdf_offset": 20,
        "html": "ray-pikiram-62.html",
        "html_sha256": "6f4c1c01252956d6a6459d827ec93e2be0a9c7beeca225476e1af1a18d9e7786",
        "wid": 992,
        "reference_url": (
            "https://web.archive.org/web/20180207211649id_/http://www.jps.auckland.ac.nz/"
            "document/?wid=992"
        ),
        "printed": [62, 63, 64],
        "language": "Kapingamarangi (Pikiram) / English",
        "notes": {62: [1, 2]},
        "collection": (
            "Sidney H. Ray, Polynesian linguistics II: Polynesian languages of the "
            "Micronesian border, Journal of the Polynesian Society vol. 24 (1915), pp. 62-64 "
            "(University of Auckland JPS digital archive via Wayback Machine; "
            "Internet Archive scan journal-of-the-polynesian-society_1915_24)"
        ),
    },
    {
        "vol": 24,
        "year": "1915",
        "ia": "journal-of-the-polynesian-society_1915_24",
        "pdf_sha256": "ae3ed3aa864273aa6ce2547f474309e8ce6c1c14c04c8053a68f31adae31b414",
        "pdf_offset": 20,
        "html": "ray-pikiram-92.html",
        "html_sha256": "a1208c48eed27c9a5fbd601cf41595293915775e442afe201f873ffceacb8a1d",
        "wid": 1002,
        "reference_url": (
            "https://web.archive.org/web/20180212201233id_/http://www.jps.auckland.ac.nz/"
            "document/?wid=1002"
        ),
        "printed": [92, 93, 94, 95, 96, 97],
        "language": "Kapingamarangi (Pikiram) / English",
        "notes": {93: [1, 2], 94: [3, 4], 97: [5]},
        "collection": (
            "Sidney H. Ray, Polynesian linguistics: Vocabulary of the language of Pikiram, "
            "Journal of the Polynesian Society vol. 24 (1915), pp. 92-97 "
            "(University of Auckland JPS digital archive via Wayback Machine; "
            "Internet Archive scan journal-of-the-polynesian-society_1915_24)"
        ),
    },
    {
        "vol": 31,
        "year": "1922",
        "ia": "journal-of-the-polynesian-society_1922_31",
        "pdf_sha256": "5dc35f762327c5b7b6624bafba934ee0e9df15a02fdb2a979f7e478adca0809d",
        "pdf_offset": 20,
        "html": "leverd-95.html",
        "html_sha256": "db149806b2e2b82482d17055480511722de5c663af5d02d7031adbb6feb732cb",
        "wid": 1172,
        "reference_url": (
            "https://web.archive.org/web/20180214184307id_/http://www.jps.auckland.ac.nz/"
            "document/?wid=1172"
        ),
        "printed": [97, 98, 99, 100, 101, 102, 103],
        "language": "West Uvean (Fagauvea) / English",
        "notes": {},
        "collection": (
            "A. Leverd, Polynesian linguistics I: Polynesian language of Uvea, Loyalty Islands, "
            "Journal of the Polynesian Society vol. 31 (1922), pp. 97-103 "
            "(University of Auckland JPS digital archive via Wayback Machine; "
            "Internet Archive scan journal-of-the-polynesian-society_1922_31)"
        ),
    },
]

NOTE_DIV = re.compile(r'<div id="note(\d+)" class="footnote">(.*?)</div>', re.S)
REF = r'<a id="note_ref\d+"[^>]*>\s*<font[^>]*>\d+</font>\s*</a>'


def _note_text(markup: str) -> str:
    markup = re.sub(r'<a href="#note_ref\d+">.*?</a>', "", markup, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", "", markup))
    return unicodedata.normalize("NFC", " ".join(text.split()))


def page_texts(path: Path, page_notes: dict[int, list[int]]) -> dict[int, str]:
    body, _rule, tail = path.read_text(encoding="utf-8").partition('<div class="rule"></div>')
    notes = {int(n): _note_text(m) for n, m in NOTE_DIV.findall(tail)}
    body = re.sub(rf"\s*\(\s*{REF}\s*\)", "", body)
    body = re.sub(rf"\s*{REF}", "", body)
    with tempfile.TemporaryDirectory() as tmp:
        joined = Path(tmp) / "joined.html"
        joined.write_text(body, encoding="utf-8")
        texts = extract_part_pages(joined)
    for page, keys in page_notes.items():
        if page in texts:
            texts[page] = "\n".join([texts[page].strip(), *(notes[k] for k in keys if k in notes)])
    return texts


def stage(reference: Path, scans: Path, out: Path) -> None:
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for part in PARTS:
        pdf = scans / f"{part['ia']}.pdf"
        if sha256_file(pdf) != part["pdf_sha256"]:
            raise ValueError(f"pinned PDF checksum mismatch: {pdf.name}")
        source_html = reference / part["html"]
        if sha256_file(source_html) != part["html_sha256"]:
            raise ValueError(f"pinned HTML checksum mismatch: {part['html']}")
        texts = page_texts(source_html, part["notes"])
        for page in part["printed"]:
            page_id = f"v{part['vol']}-p{page}"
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
                "collection": part["collection"],
                "language": part["language"],
                "script": "Latn",
                "era": part["year"],
                "kind": "printed comparative vocabularies and grammatical notes",
                "item_url": f"https://www.jps.auckland.ac.nz/document/?wid={part['wid']}",
                "image_url": f"https://archive.org/download/{part['ia']}/{part['ia']}.pdf#page={pdf_page}",
                "reference_url": part["reference_url"],
                "licence": (
                    f"Printed {part['year']}, public domain in the United States by age; "
                    "manually keyed edition from the University of Auckland JPS digital archive, "
                    "held out and not republished"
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
