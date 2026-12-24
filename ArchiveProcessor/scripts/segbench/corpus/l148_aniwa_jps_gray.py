#!/usr/bin/env python3
"""Stage L148: W. Gray's Aniwan (Futuna-Aniwa, Vanuatu) texts, JPS 3 (1894).

Three pieces from the Journal of the Polynesian Society vol. 3:
  - "A Song of Aniwa": printed pp. 42-45 (p. 41, whose musical score carries lyrics
    the keyed edition omits, is excluded)
  - "Four Aniwan Songs": printed pp. 93-97
  - "Aniwan Folk-lore": printed pp. 162-164

Total: 12 pages. Scans are rendered from the Google Books scan on Internet Archive
(`journalpolynesi05unkngoog.pdf`). Truth is the University of Auckland JPS manually
keyed HTML edition via Wayback Machine (Tier 2: external-human-unreviewed).

Mechanical transforms on the keyed HTML: one line per table row; footnote
reference numbers, footnote labels and the edition's "Illustration" placeholders
dropped; each keyed footnote placed on the printed page that carries it, before
that page's vocabulary where one follows.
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

STRATUM = "L148"
SOURCE = "jps-aniwa-gray-1894"
IA = "journalpolynesi05unkngoog"
PDF_SHA256 = "7fe28b55fc97999bd0a27a0a24402c2dc5c79d37b91ab78407d28eddca1dca04"
JPS = "http://www.jps.auckland.ac.nz/document//Volume_3_1894/Volume_3%2C_"

PARTS = [
    {
        "html": "gray-song.html",
        "html_sha256": "987a9ae5ce785d7344c636c113a658c6137b03fe48c883e8854b87e6823bc746",
        "wid": 198,
        "reference_url": (
            f"https://web.archive.org/web/20180207180939id_/{JPS}No.1%2C_March_1894/"
            "A_song_of_Aniwa_%28New_Hebrides%29_by_Maroi_Sore%2C__p_41-45/p1"
        ),
        "printed": [42, 43, 44, 45],
        "pdf_offset": 19,
    },
    {
        "html": "gray-songs.html",
        "html_sha256": "204311746e7aab77c34a08cc56066179995552ea1f79d9922001fdced6bebe16",
        "wid": 208,
        "reference_url": (
            f"https://web.archive.org/web/20180211095712id_/{JPS}No.2%2C_June_1894/"
            "Four_Aniwan_songs%2C_by_Rev_W._Gray%2C_p_93-97/p1"
        ),
        "printed": [93, 94, 95, 96, 97],
        "pdf_offset": 25,
    },
    {
        "html": "gray-folklore.html",
        "html_sha256": "bed4924697db76f8cdbf47313591d01923affd0356ca912824e07a09488c61f1",
        "wid": 226,
        "reference_url": (
            f"https://web.archive.org/web/20180214062130id_/{JPS}No.3%2C_September_1894/"
            "Aniwan_folk-lore%2C_by_Rev._W._Gray%2C_p_162-164/p1"
        ),
        "printed": [162, 163, 164],
        "pdf_offset": 29,
    },
]

# Keyed footnote numbers in printed order, per printed page.
NOTES = {
    43: [37, 38, 39, 40, 41, *range(1, 16)],
    44: [16, 17, 19, 20, 18, *range(21, 37)],
    95: [2, 3, 1, 4, 5, 6, 7, 8, 9, 10, 14, 16, 17, 18],
    96: [19, 11, 12, 13, 15, *range(20, 35)],
    163: list(range(1, 18)),
}

NOTE_DIV = re.compile(r'<div id="note(\d+)" class="footnote">(.*?)</div>', re.S)
REF = r'<a id="note_ref\d+"[^>]*>\s*<font[^>]*>\d+</font>\s*</a>'
KEYED_REF = r'<span class="hi_sup">\d+</span>'
ROW = re.compile(r'<tr class="inline">.*?</tr>', re.S)


def _one_line_rows(markup: str) -> str:
    return ROW.sub(lambda m: " ".join(m[0].split()), markup)


def _note_text(markup: str) -> str:
    markup = re.sub(r'<a href="#note_ref\d+">.*?</a>', "", markup, flags=re.S)
    markup = " ".join(markup.split()).replace("<table", "\n<table").replace("</tr>", "\n")
    text = html.unescape(re.sub(r"<[^>]+>", "", markup))
    lines = (" ".join(line.split()) for line in text.split("\n"))
    return unicodedata.normalize("NFC", "\n".join(line for line in lines if line))


def page_texts(path: Path) -> dict[int, str]:
    body, _, tail = path.read_text(encoding="utf-8").partition('<div class="rule"></div>')
    notes = {int(n): _note_text(m) for n, m in NOTE_DIV.findall(tail)}
    body = re.sub(rf"\s*\(\s*{REF}\s*\)", "", body)
    body = re.sub(rf"\s*(?:{REF}|{KEYED_REF})", "", body)
    body = _one_line_rows(body)
    with tempfile.TemporaryDirectory() as tmp:
        joined = Path(tmp) / "joined.html"
        joined.write_text(body, encoding="utf-8")
        texts = extract_part_pages(joined)
    for page, lines in texts.items():
        lines = [
            line for line in lines.split("\n")
            if line != "Illustration" and not line.startswith("Missing Image")
        ]
        placed = [notes[k] for k in NOTES.get(page, []) if notes[k]]
        at = lines.index("VOCABULARY.") if "VOCABULARY." in lines else len(lines)
        texts[page] = "\n".join([*lines[:at], *placed, *lines[at:]])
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
            page_id = f"v3-p{page}"
            pdf_page = page + part["pdf_offset"]
            image = pages_dir / f"{SOURCE}__{page_id}.png"
            width, height = render_pdf_page(pdf, pdf_page, image)
            truth = texts[page].strip() + "\n"
            image.with_suffix(".txt").write_text(truth, encoding="utf-8")
            rows.append({
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "source_page": page,
                "source_metadata_sha256": part["html_sha256"],
                "collection": (
                    "William Gray (with Natshia), Aniwan songs and folk-lore, Journal of the "
                    "Polynesian Society vol. 3 (1894), pp. 42-45, 93-97 and 162-164 (University "
                    "of Auckland JPS digital archive via Wayback Machine; Internet Archive "
                    f"scan {IA})"
                ),
                "language": "Futuna-Aniwa (Aniwan) / English",
                "script": "Latn",
                "era": "1894",
                "kind": "printed song and story texts with translations, notes and vocabularies",
                "item_url": f"https://www.jps.auckland.ac.nz/document/?wid={part['wid']}",
                "image_url": f"https://archive.org/download/{IA}/{IA}.pdf#page={pdf_page}",
                "reference_url": part["reference_url"],
                "licence": (
                    "Printed 1894, public domain in the United States by age; manually keyed "
                    "edition from the University of Auckland JPS digital archive, held out and "
                    "not republished"
                ),
                "licence_permits_images": True,
                "publish_image": False,
                "convention": (
                    "keyed edition text for the printed page, without running head, page number "
                    "or signature; one line per table row, so parallel original and translation "
                    "share a line; two-column vocabularies left column first; footnotes where "
                    "printed, without their numbers or reference marks; note headings the edition "
                    "does not key are absent; printed diacritics as keyed"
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
