#!/usr/bin/env python3
"""Stage L152: Edward Tregear, A Paumotuan Dictionary (letter T), JPS 4 (1895).

Sixteen pages from the Journal of the Polynesian Society vol. 4, No. 2 (1895),
printed pp. 73-88 (Tuamotuan / Paumotuan entries under letter T, with English
glosses and Polynesian comparatives).

Scans are rendered from the uncropped 1895 standalone offprint on Internet Archive:
`paumotuandiction00tregrich.pdf` (PDF offset -6: printed p. 73 = PDF p. 67 ...
printed p. 88 = PDF p. 82). The bound JPS vol. 4 scan
(`journal-of-the-polynesian-society_1895_4`) crops the headword column, whereas
`paumotuandiction00tregrich.pdf` preserves the full margins on all four sides and
identical typesetting.

Truth is the University of Auckland JPS manually keyed HTML edition via Wayback
Machine (Tier 2: external-human-unreviewed). All 16 page tables have zero blank
or truncated headwords and zero footnotes.

Mechanical transforms on the keyed HTML: NFC normalization, collapsed whitespace
within cells, one line per table row (headword, gloss, and optional comparative
column separated by single spaces, without leader dots, running head, or page
number). Printed section heading `T.` is retained on p. 73 and column heading
`COMPARE` on each page.
"""
import argparse
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup

import common
from l99_rarotonga_jps_iro import (
    render_pdf_page,
    sha256_bytes,
    sha256_file,
)

STRATUM = "L152"
SOURCE = "jps-paumotuan-tregear-1895"
IA_SCAN = "paumotuandiction00tregrich"
PDF_SHA256 = "b5bc1066feee6efb40759053f0689bd0930dc450b0bb416022dc2991f60b5b01"
HTML_FILE = "tregear-73.html"
HTML_SHA256 = "6ec8f385fa3faf2ec48b4b5b67c7917decb49808741275f525dddc3e34917b3d"
REFERENCE_URL = (
    "https://web.archive.org/web/20071115012609id_/http://www.jps.auckland.ac.nz:80/"
    "document.php/Volume_4_1895/Volume_4,_No._2/A_Paumotuan_dictionary,_p_73-88/p1?action=null"
)
PRINTED_PAGES = list(range(73, 89))
PDF_OFFSET = -6


def _clean_cell(text: str) -> str:
    return unicodedata.normalize("NFC", " ".join(text.split()))


def extract_pages(html_path: Path) -> dict[int, str]:
    soup = BeautifulSoup(html_path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
    tables = [
        t for t in soup.find_all("table")
        if not t.find("table") and len(t.find_all("tr")) >= 10
    ]
    if len(tables) != len(PRINTED_PAGES):
        raise ValueError(f"Expected {len(PRINTED_PAGES)} page tables, found {len(tables)}")

    pages: dict[int, str] = {}
    for printed, table in zip(PRINTED_PAGES, tables):
        lines: list[str] = []
        if printed == 73:
            lines.append("T.")
        for tr in table.find_all("tr"):
            tds = tr.find_all(["td", "th"])
            if len(tds) != 3:
                raise ValueError(f"Unexpected {len(tds)}-cell row on p. {printed}")
            hw = _clean_cell(tds[0].get_text(" ", strip=True))
            gloss = _clean_cell(tds[1].get_text(" ", strip=True))
            comp = _clean_cell(tds[2].get_text(" ", strip=True))
            if not hw and not gloss and comp.upper() == "COMPARE":
                lines.append("COMPARE")
                continue
            if not hw:
                raise ValueError(f"Blank headword on p. {printed}: gloss={gloss!r}")
            parts = [p for p in (hw, gloss, comp) if p]
            lines.append(" ".join(parts))
        pages[printed] = "\n".join(lines).strip() + "\n"
    return pages


def stage(reference: Path, scans: Path, out: Path) -> None:
    pages_dir = out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    pdf = scans / f"{IA_SCAN}.pdf"
    if sha256_file(pdf) != PDF_SHA256:
        raise ValueError(f"pinned PDF checksum mismatch: {pdf}")
    source_html = reference / HTML_FILE
    if sha256_file(source_html) != HTML_SHA256:
        raise ValueError(f"pinned HTML checksum mismatch: {source_html}")

    texts = extract_pages(source_html)
    rows = []
    for printed in PRINTED_PAGES:
        pdf_page = printed + PDF_OFFSET
        page_id = f"v4-p{printed}"
        image = pages_dir / f"{SOURCE}__{page_id}.png"
        width, height = render_pdf_page(pdf, pdf_page, image)
        truth = texts[printed]
        image.with_suffix(".txt").write_text(truth, encoding="utf-8")
        rows.append({
            "stratum": STRATUM,
            "source": SOURCE,
            "page_id": page_id,
            "source_page": printed,
            "source_metadata_sha256": HTML_SHA256,
            "collection": (
                "Edward Tregear, A Paumotuan Dictionary with Polynesian Comparatives, "
                "Journal of the Polynesian Society vol. 4, No. 2 (1895), pp. 73-88 "
                "(University of Auckland JPS digital archive via Wayback Machine; "
                f"uncropped 1895 offprint scan on Internet Archive: {IA_SCAN})"
            ),
            "language": "Tuamotuan (Paumotuan) / English",
            "script": "Latn",
            "era": "1895",
            "kind": "printed three-column dictionary with Polynesian comparatives",
            "item_url": f"https://archive.org/details/{IA_SCAN}",
            "image_url": f"https://archive.org/download/{IA_SCAN}/{IA_SCAN}.pdf#page={pdf_page}",
            "reference_url": REFERENCE_URL,
            "licence": (
                "Printed 1895, public domain in the United States by age; manually keyed "
                "edition from the University of Auckland JPS digital archive, held out and "
                "not republished"
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "convention": (
                "keyed edition text for the printed page, without running head, page number, "
                "or leader dots; one line per dictionary entry joining headword, English gloss, "
                "and comparative column with single spaces; section heading T. on p. 73 and "
                "COMPARE column heading on each page; printed diacritics kept"
            ),
            "contamination": (
                "Public dictionary scans and keyed HTML; general training exposure is unknown"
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
