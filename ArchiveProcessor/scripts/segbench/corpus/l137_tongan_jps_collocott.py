#!/usr/bin/env python3
"""Stage L137: E. E. V. Collocott, Supplementary Tongan Vocabulary, JPS 34 (1925).

Two-column Tongan-English vocabulary pages from the Journal of the Polynesian Society:
  - Part 1 (JSTOR 20702026): pp. 151-169 (19 vocabulary pages; pp. 146-150 English intro excluded)
  - Part 2 (JSTOR 20702037): pp. 194-208 (15 vocabulary pages; p. 193 heading and pp. 209-213 notes/proverbs excluded)

Total: 34 pages.
Images are the raw embedded 600 dpi 1-bit grayscale JBIG2 page scans extracted via
`pdfimages -f 2 -l <last> -png` (PDF page 1 is JSTOR's cover sheet; extracting the
embedded image avoids JSTOR's footer download stamp).
Truth is the University of Auckland JPS manually keyed HTML edition (Wayback captures
20180210061629 and 20180214064143), Tier 2 (external-human-unreviewed).

Convention: Running headers and page numbers omitted to match the Auckland JPS HTML
edition; two-column dictionary entries read column-by-column in HTML order.
Auckland writes out definitions shared by bracketed headwords and does not preserve
printed line breaks. Glottal marks and punctuation kept as keyed in the edition.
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

STRATUM = "L137"
SOURCE = "jps-tongan-collocott-1925"

DEFAULT_INPUT_DIR = Path.home() / "Library/Caches/ArchiveSuiteRehearsal/clickthroughs/oceania-tongan-collocott-jps-1925"

PARTS = {
    "part1": {
        "pdf": "jstor-20702026.pdf",
        "pdf_sha256": "36b5ef3dfeba7b7bd5baf695cf38a1665cd0852367bcb6debd7ebdbff6fe0172",
        "html": "auckland-part1.html",
        "html_sha256": "0c5080282676d7fe7c81d34c63116da7cb7dba1759af24bd343370aed35f35d3",
        "item_url": "https://www.jstor.org/stable/20702026",
        "reference_url": (
            "https://web.archive.org/web/20180210061629/"
            "http://www.jps.auckland.ac.nz/document//Volume_34_1925/Volume_34%2C_No._134/"
            "Supplementary_Tongan_vocabulary%2C_by_E._E._V._Collocott%2C_p_146-169/p1"
        ),
        "first_printed_page": 146,
        "last_pdf_page": 25,
        "selected_pages": list(range(151, 170)),
    },
    "part2": {
        "pdf": "jstor-20702037.pdf",
        "pdf_sha256": "4f5c8439ffa5d16c9e160a92b3a44fde01f1c9c0029c0b8eb03e4068561c36ff",
        "html": "auckland-part2.html",
        "html_sha256": "db5f55794c60df909918748420aabd9f3b9f203fb138ec47ed71866825201785",
        "item_url": "https://www.jstor.org/stable/20702037",
        "reference_url": (
            "https://web.archive.org/web/20180214064143/"
            "http://www.jps.auckland.ac.nz/document//Volume_34_1925/Volume_34%2C_No._135/"
            "Supplementary_Tongan_vocabulary%3B_also_notes_on_measuring_and_counting%2C_"
            "proverbial_expressions_and_phases_of_the_moon%2C_by_E._E._V._Collocott%2C_p_193-213/p1"
        ),
        "first_printed_page": 193,
        "last_pdf_page": 22,
        "selected_pages": list(range(194, 209)),
    },
}

BLOCK_TAGS = ("p", "div", "h1", "h2", "h3", "h4", "h5", "li", "br", "tr")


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

        chunks: list[str] = []

        def walk(node: object) -> None:
            if isinstance(node, NavigableString):
                chunks.append(str(node))
                return
            if not isinstance(node, Tag):
                return
            if node.name in BLOCK_TAGS:
                chunks.append("\n")
            for ch in node.children:
                walk(ch)
            if node.name in BLOCK_TAGS:
                chunks.append("\n")

        walk(soup)
        txt = unicodedata.normalize("NFC", "".join(chunks)).replace("\u00a0", " ")
        txt = re.sub(r"[ \t\r\f\v]+", " ", txt)
        lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
        out[pnum] = "\n".join(lines)
    return out


def stage(input_dir: Path, out_dir: Path) -> list[dict]:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    for part_name, cfg in PARTS.items():
        pdf_path = input_dir / cfg["pdf"]
        html_path = input_dir / cfg["html"]
        if sha256_file(pdf_path) != cfg["pdf_sha256"]:
            raise ValueError(f"PDF SHA-256 mismatch for {part_name}: {pdf_path}")
        if sha256_file(html_path) != cfg["html_sha256"]:
            raise ValueError(f"HTML SHA-256 mismatch for {part_name}: {html_path}")

        texts = extract_part_pages(html_path)
        with tempfile.TemporaryDirectory() as tmp:
            img_prefix = Path(tmp) / "page"
            subprocess.run(
                ["pdfimages", "-f", "2", "-l", str(cfg["last_pdf_page"]), "-png", str(pdf_path), str(img_prefix)],
                check=True,
            )
            extracted = sorted(Path(tmp).glob("page-*.png"))
            expected_count = cfg["last_pdf_page"] - 1
            if len(extracted) != expected_count:
                raise ValueError(f"{part_name}: expected {expected_count} embedded images, got {len(extracted)}")

            for pnum in cfg["selected_pages"]:
                img_idx = pnum - cfg["first_printed_page"]
                src_img = extracted[img_idx]
                page_id = f"v34-p{pnum}"
                dst_img = pages_dir / f"{SOURCE}__{page_id}.png"
                dst_img.write_bytes(src_img.read_bytes())
                with Image.open(dst_img) as im:
                    width, height = im.size
                truth = texts[pnum] + "\n"
                if len(truth.strip()) < 200:
                    raise ValueError(f"{part_name} p.{pnum}: unexpectedly short text ({len(truth)} chars)")
                dst_txt = dst_img.with_suffix(".txt")
                dst_txt.write_text(truth, encoding="utf-8")

                pdf_page = img_idx + 2
                rows.append({
                    "stratum": STRATUM,
                    "source": SOURCE,
                    "page_id": page_id,
                    "source_page": pnum,
                    "source_metadata_sha256": cfg["html_sha256"],
                    "collection": (
                        "E. E. V. Collocott, Supplementary Tongan Vocabulary, "
                        "Journal of the Polynesian Society vol. 34 (1925) "
                        "(JSTOR embedded 600 dpi 1-bit scans; University of Auckland JPS "
                        "digital archive via Wayback Machine)"
                    ),
                    "language": "Tongan / English",
                    "script": "Latn",
                    "era": "1925",
                    "kind": "printed two-column Tongan-English vocabulary list",
                    "item_url": cfg["item_url"],
                    "image_url": f"{cfg['item_url']}#pdf_page={pdf_page}",
                    "reference_url": cfg["reference_url"],
                    "licence": (
                        "Published 1925, public domain in the United States by age; "
                        "scans obtained via Stanford JSTOR access and manually keyed edition "
                        "from the University of Auckland JPS digital archive (Wayback). "
                        "Private held-out evaluation only; images and reference text not republished."
                    ),
                    "licence_permits_images": False,
                    "publish_image": False,
                    "convention": (
                        "Keyed Auckland JPS edition text for the printed page, without running "
                        "head or page number; two-column entries in column reading order. "
                        "Auckland expands shared definitions for bracketed headwords and does "
                        "not preserve printed line breaks. NFC UTF-8."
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
