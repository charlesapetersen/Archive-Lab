#!/usr/bin/env python3
"""Stage L147: S. H. Ray, Polynesian languages of the Solomon Islands, JPS 25 (1916).

Two instalments from the Journal of the Polynesian Society vol. 25:
  - No. 98: printed pp. 45-52 (vocabulary of Nuguria; p. 44, the English
    introduction with right-edge clipping, is excluded)
  - No. 99: printed pp. 101-103 (Friederici's Tauu and Nukumanu notes and vocabulary)

Total: 11 pages. Scans are rendered from Internet Archive
`journal-of-the-polynesian-society_1916_25.pdf` (constant PDF offset +16); the only
available scan clips the last few characters of some right-column lines on
pp. 46, 50 and 52. Truth is the University of Auckland JPS manually keyed HTML
edition via Wayback Machine (Tier 2: external-human-unreviewed).

Mechanical transforms on the keyed HTML: one line per table row; footnote
reference numbers and footnote labels dropped (the edition renumbers the printed
symbols); each footnote placed at the foot of the page that cites it.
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

STRATUM = "L147"
SOURCE = "jps-nuguria-takuu-ray-1916"
IA = "journal-of-the-polynesian-society_1916_25"
PDF_SHA256 = "84de7ec5a7f381bad392f4e7af4ac5f56c0e1932feb7916084e9f858c0307161"
PDF_OFFSET = 16

PARTS = [
    {
        "html": "ray-44.html",
        "html_sha256": "b051e2f2c83c51ef24e7dfac42409e3e66cbdbbcaa22bacec05c135afd37e0ab",
        "wid": 1031,
        "reference_url": (
            "https://web.archive.org/web/20081015155652id_/http://www.jps.auckland.ac.nz/"
            "document/Volume_25_1916/Volume_25%2C_No._98/Polynesian_linguistics._Polynesian_"
            "languages_of_the_Solomon_Islands%2C_by_Sidney_H._Ray%2C_p_44-52/p1?action=null"
        ),
        "printed": list(range(45, 53)),
    },
    {
        "html": "ray-99.html",
        "html_sha256": "7996d3589bdd5da70d691e626a9d0159af7b06eec728364719b46c72465ee368",
        "wid": 1040,
        "reference_url": (
            "https://web.archive.org/web/20081016050616id_/http://www.jps.auckland.ac.nz/"
            "document/Volume_25_1916/Volume_25%2C_No._99/Polynesian_linguistics._Polynesian_"
            "languages_of_the_Solomon_Islands%2C_Sidney_H._Ray%2C_p_99-103/p1?action=null"
        ),
        "printed": [101, 102, 103],
    },
]

# Foot-of-page notes in printed order: the edition's document and table footnote numbers.
NOTES = {
    101: [("doc", 7), ("table", 1), ("table", 2), ("table", 3)],
    102: [("table", 4), ("table", 5), ("table", 6), ("table", 7), ("doc", 8)],
}

NOTE_DIV = re.compile(r'<div id="note(\d+)" class="footnote">(.*?)</div>', re.S)
NOTE_ROW = re.compile(r'<tr class="footnote">.*?</tr>', re.S)
REF = r'<a id="note_ref\d+"[^>]*>\s*<font[^>]*>\d+</font>\s*</a>'


def _note_text(markup: str) -> str:
    markup = re.sub(r'<a href="#note_ref\d+">.*?</a>', "", markup, flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", "", markup))
    return unicodedata.normalize("NFC", " ".join(text.split())).replace("ǒ", "ŏ")


def page_texts(path: Path) -> dict[int, str]:
    body, rule, tail = path.read_text(encoding="utf-8").partition('<div class="rule"></div>')
    notes = {("doc", int(n)): _note_text(m) for n, m in NOTE_DIV.findall(tail)}
    for row in NOTE_ROW.findall(body):
        notes.update({("table", int(n)): _note_text(m) for n, m in NOTE_DIV.findall(row)})
    body = NOTE_ROW.sub("", body)
    body = re.sub(rf"\s*\(\s*{REF}\s*\)", "", body)
    body = re.sub(rf"\s*{REF}", "", body)
    body = re.sub(r'<tr class="inline">.*?</tr>', lambda m: " ".join(m[0].split()), body, flags=re.S)
    with tempfile.TemporaryDirectory() as tmp:
        joined = Path(tmp) / "joined.html"
        joined.write_text(body, encoding="utf-8")
        texts = extract_part_pages(joined)
    for page, keys in NOTES.items():
        if page in texts:
            texts[page] = "\n".join([texts[page].strip(), *(notes[k] for k in keys)])
    return texts


def stage(reference: Path, scans: Path, out: Path) -> None:
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pdf = scans / f"{IA}.pdf"
    if sha256_file(pdf) != PDF_SHA256:
        raise ValueError("pinned PDF checksum mismatch")

    rows = []
    for part in PARTS:
        source_html = reference / part["html"]
        if sha256_file(source_html) != part["html_sha256"]:
            raise ValueError(f"pinned HTML checksum mismatch: {part['html']}")
        texts = page_texts(source_html)
        for page in part["printed"]:
            page_id = f"v25-p{page}"
            image = pages_dir / f"{SOURCE}__{page_id}.png"
            width, height = render_pdf_page(pdf, page + PDF_OFFSET, image)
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
                    "Solomon Islands, Journal of the Polynesian Society vol. 25 (1916), pp. 45-52 "
                    "and 101-103 (University of Auckland JPS digital archive via Wayback Machine; "
                    f"Internet Archive scan {IA})"
                ),
                "language": "Nuguria / Takuu / Nukumanu / English",
                "script": "Latn",
                "era": "1916",
                "kind": "printed comparative vocabularies and grammatical notes",
                "item_url": f"https://www.jps.auckland.ac.nz/document/?wid={part['wid']}",
                "image_url": f"https://archive.org/download/{IA}/{IA}.pdf#page={page + PDF_OFFSET}",
                "reference_url": part["reference_url"],
                "licence": (
                    "Printed 1916, public domain in the United States by age; manually keyed "
                    "edition from the University of Auckland JPS digital archive, held out and "
                    "not republished"
                ),
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "keyed edition text for the printed page, without running head or page number; "
                    "one line per vocabulary row, left column before right; column headings only "
                    "where the edition keys them; footnotes at the page foot without their "
                    "reference symbols; printed diacritics kept. The scan clips the last few "
                    "characters of some right-column lines on pp. 46, 50 and 52; the reference "
                    "keeps the edition's full text"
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
