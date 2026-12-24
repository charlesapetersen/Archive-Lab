#!/usr/bin/env python3
"""Stage L138: R. Raven-Hart, A Dialect of Yasawa Island (Fiji), JPS 62 no. 1 (1953).

Three-column English / Bau Fijian / Yasawa (Western Fijian) word list pages with
interleaved linguistic notes:
  - JSTOR 20703359: pp. 41-56 (all 16 word-list table pages; pp. 33-40 English grammar
    notes excluded). Each page carries ~33-50% Fijian (Bau + Yasawa) text.

Images are the raw embedded 600 dpi 1-bit grayscale JBIG2 page scans extracted via
`pdfimages -f 2 -l 25 -png` (PDF page 1 is JSTOR's cover sheet; extracting the embedded
image avoids JSTOR's footer download stamp).
Truth is the University of Auckland JPS manually keyed HTML edition (Wayback capture
20100615194406), Tier 2 (external-human-unreviewed).

Convention: Running headers and page numbers omitted to match the Auckland JPS HTML
edition; three-column table rows joined cell-by-cell with single spaces in row-major
order, interleaved with note paragraphs. CAUTION: Auckland replaces printed ditto marks
(„) in English headword cells with the repeated word; no truth was hand-edited.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup, NavigableString, Tag
from PIL import Image

import common

STRATUM = "L138"
SOURCE = "jps-yasawa-raven-hart-1953"

DEFAULT_INPUT_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/oceania-yasawa-raven-hart-jps-1953"

PDF_NAME = "jstor-20703359.pdf"
PDF_SHA256 = "f101b99d28f01a3c04fab3161680a18cf1a9a8769e6f326c3fb648608b329f82"
HTML_NAME = "auckland.html"
HTML_SHA256 = "6723fe2c5201124cd0b492dfa366caa4ba4d2cecc76c149cadc4a9c0792d53d6"
ITEM_URL = "https://www.jstor.org/stable/20703359"
REFERENCE_URL = (
    "https://web.archive.org/web/20100615194406/"
    "http://www.jps.auckland.ac.nz/document//Volume_62_1953/Volume_62%2C_No._1/"
    "A_dialect_of_Yasawa_island_%28Fiji%29%2C_by_R._Raven-Hart%2C_p_33-56/p1"
)
FIRST_PRINTED_PAGE = 33
LAST_PDF_PAGE = 25
SELECTED_PAGES = list(range(41, 57))

BLOCK_TAGS = ("p", "div", "h1", "h2", "h3", "h4", "h5", "li", "br", "tr")
CELL_TAGS = ("td", "th")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_part_pages(html_path: Path) -> dict[int, str]:
    """Split Auckland JPS HTML on <span class='pagebreak' id='nN'> markers."""
    raw = html_path.read_text(encoding="utf-8", errors="replace")
    parts = re.split(r'<span class="pagebreak" id="([^"]+)">.*?</span>', raw, flags=re.S)
    out: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        pid = parts[i]
        m = re.fullmatch(r"n(\d+)", pid)
        if not m:
            continue
        pnum = int(m.group(1))
        frag = parts[i + 1]
        if i + 2 >= len(parts):
            frag = re.split(
                r'<!--\s*footer|<div id="footer|</body>|<table[^>]*class="[^"]*footer',
                frag,
                flags=re.I,
            )[0]
        soup = BeautifulSoup(frag, "html.parser")
        for bad in soup.select("script, style"):
            bad.decompose()

        lines: list[str] = []
        for child in soup.children:
            if not isinstance(child, Tag):
                s = re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(child)).replace("\u00a0", " ")).strip()
                if s:
                    lines.append(s)
                continue
            if child.name == "table":
                for tr in child.find_all("tr"):
                    cells = []
                    for td in tr.find_all(("td", "th"), recursive=False):
                        cell = re.sub(
                            r"\s+",
                            " ",
                            unicodedata.normalize("NFC", td.get_text(" ", strip=True)).replace("\u00a0", " "),
                        ).strip()
                        if cell:
                            cells.append(cell)
                    if cells:
                        lines.append(" ".join(cells))
            else:
                text = re.sub(
                    r"\s+",
                    " ",
                    unicodedata.normalize("NFC", child.get_text(" ", strip=True)).replace("\u00a0", " "),
                ).strip()
                if text:
                    lines.append(text)
        out[pnum] = "\n".join(lines)
    return out


def stage(input_dir: Path, out_dir: Path) -> list[dict]:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    pdf_path = input_dir / PDF_NAME
    html_path = input_dir / HTML_NAME
    if sha256_file(pdf_path) != PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: {pdf_path}")
    if sha256_file(html_path) != HTML_SHA256:
        raise ValueError(f"HTML SHA-256 mismatch: {html_path}")

    texts = extract_part_pages(html_path)
    with tempfile.TemporaryDirectory() as tmp:
        img_prefix = Path(tmp) / "page"
        subprocess.run(
            ["pdfimages", "-f", "2", "-l", str(LAST_PDF_PAGE), "-png", str(pdf_path), str(img_prefix)],
            check=True,
        )
        extracted = sorted(Path(tmp).glob("page-*.png"))
        expected_count = LAST_PDF_PAGE - 1
        if len(extracted) != expected_count:
            raise ValueError(f"Expected {expected_count} embedded images, got {len(extracted)}")

        for pnum in SELECTED_PAGES:
            img_idx = pnum - FIRST_PRINTED_PAGE
            src_img = extracted[img_idx]
            page_id = f"v62-p{pnum}"
            dst_img = pages_dir / f"{SOURCE}__{page_id}.png"
            dst_img.write_bytes(src_img.read_bytes())
            with Image.open(dst_img) as im:
                width, height = im.size
            truth = texts[pnum] + "\n"
            if len(truth.strip()) < 200:
                raise ValueError(f"p.{pnum}: unexpectedly short text ({len(truth)} chars)")
            dst_txt = dst_img.with_suffix(".txt")
            dst_txt.write_text(truth, encoding="utf-8")

            pdf_page = img_idx + 2
            rows.append({
                "stratum": STRATUM,
                "source": SOURCE,
                "page_id": page_id,
                "source_page": pnum,
                "source_metadata_sha256": HTML_SHA256,
                "collection": (
                    "R. Raven-Hart, A Dialect of Yasawa Island (Fiji), "
                    "Journal of the Polynesian Society vol. 62 no. 1 (1953) "
                    "(JSTOR embedded 600 dpi 1-bit scans; University of Auckland JPS "
                    "digital archive via Wayback Machine)"
                ),
                "language": "Yasawa (Western Fijian) / Bau Fijian / English",
                "script": "Latn",
                "era": "1953",
                "kind": "printed three-column word-list table (English, Bau Fijian, Yasawa) with notes",
                "item_url": ITEM_URL,
                "image_url": f"{ITEM_URL}#pdf_page={pdf_page}",
                "reference_url": REFERENCE_URL,
                "licence": (
                    "Published 1953 (copyright status not individually cleared for republication); "
                    "scans obtained via Stanford JSTOR access and manually keyed edition from "
                    "the University of Auckland JPS digital archive (Wayback). "
                    "Private held-out evaluation only; images and reference text not republished."
                ),
                "licence_permits_images": False,
                "publish_image": False,
                "convention": (
                    "Keyed Auckland JPS edition text for the printed page, without running "
                    "head or page number; three-column table rows (English, Bau, Yasawa) "
                    "space-joined in row-major order, interleaved with linguistic note paragraphs. "
                    "CAUTION: Auckland expands printed ditto marks (\u201e) in English headwords "
                    "to the repeated word. NFC UTF-8 preserving macrons."
                ),
                "contamination": "Public web text and library scans; training exposure cannot be excluded",
                "width": width,
                "height": height,
                "image_sha256": sha256_file(dst_img),
                "truth_sha256": sha256_bytes(truth.encode("utf-8")),
                "truth_chars": len(truth),
                "truth_lines": truth.count("\n"),
            })

    common.write_jsonl(out_dir / "source-pairs.jsonl", rows)
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    rows = stage(args.input_dir, args.out)
    print(f"Staged {len(rows)} pages for {STRATUM} -> {args.out}")


if __name__ == "__main__":
    main()
