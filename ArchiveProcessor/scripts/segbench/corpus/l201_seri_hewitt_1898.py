#!/usr/bin/env python3
"""Build L201: Seri (with Yuman comparative vocabulary), Hewitt (1898).

Source:
  J. N. B. Hewitt, "Comparative Lexicology" [of the Serian and Yuman languages],
  pp. 299*-344*, in W J McGee, *The Seri Indians*, *Seventeenth Annual Report
  of the Bureau of American Ethnology to the Secretary of the Smithsonian
  Institution, 1895-96*, Part 1, Washington: Government Printing Office, 1898.
  - Public-domain scan PDF (Internet Archive, Smithsonian Libraries, non-Google):
      https://archive.org/download/annualreportofbu17smit/annualreportofbu17smit.pdf
      SHA-256: 247d75eaae34325532c130910f9774503f04882fe702ba29a20ee256fdb59f02
  - Human-transcribed starting text (Tier 2 external-human-unreviewed):
      https://www.gutenberg.org/cache/epub/49403/pg49403-images.html
      (Project Gutenberg eBook #49403; SHA-256:
       91039a95ff8bd98682778c7ea6ebe4d325b8129f0c3887b312d452213e1b3748.)

Pages kept (12 prose-first pages, constant PDF offset +220):
  300* (PDF 520), 301* (PDF 521), 312* (PDF 532), 313* (PDF 533),
  315* (PDF 535), 318* (PDF 538), 323* (PDF 543), 324* (PDF 544),
  326* (PDF 546), 327* (PDF 547), 341* (PDF 561), 344* (PDF 564).

Diplomatic reconciliation against the 1898 Smithsonian page scans:
  - Omits running headers ('MCGEE] COMPARATIVE LEXICOLOGY 315*',
    '324* THE SERI INDIANS [ETH. ANN. 17').
  - Restores page-local footnote marker '1' (PG #49403 renumbers footnotes
    sequentially as 332, 335, 336, 343) and places each footnote at the bottom
    of its printed page.
  - Preserves authentic phonetic diacritics (χ, χ´, ŭ, ě, ā, ī, ō, ū, ç, ñ,
    r̃, ẖ, combining marks) in NFC-normalized Unicode.
  - Fixes verified PG #49403 artifacts:
      * 301*: '194-195.' -> '194–195.' (en-dash in footnote 1).
      * 313*: 'ẖooak;, “two”' -> 'ẖooak, “two”' (spurious semicolon in PG).
      * 344*: strips trailing Index anchor letters ('L', 'M', ...).
      * All pages: strips PG bracketed/empty anchor artifacts and normalizes
        whitespace cleanly per paragraph/row.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import struct
import subprocess
import unicodedata
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup, NavigableString, Tag

STRATUM = "L201"
SOURCE = "seri-hewitt-1898"
PDF_NAME = "annualreportofbu17smit.pdf"
PDF_SHA256 = "247d75eaae34325532c130910f9774503f04882fe702ba29a20ee256fdb59f02"
HTML_NAME = "pg49403-images.html"
HTML_SHA256 = "91039a95ff8bd98682778c7ea6ebe4d325b8129f0c3887b312d452213e1b3748"
IA_URL = "https://archive.org/details/annualreportofbu17smit"
PDF_URL = "https://archive.org/download/annualreportofbu17smit/annualreportofbu17smit.pdf"
PG_URL = "https://www.gutenberg.org/ebooks/49403"
REF_URL = "https://www.gutenberg.org/cache/epub/49403/pg49403-images.html"

PDF_OFFSET = 220

# (printed_page_num, pg_page_id, fn_ids_in_order)
PAGES: list[tuple[int, str, list[str]]] = [
    (300, "Page_300a", []),
    (301, "Page_301a", ["Footnote_332"]),
    (312, "Page_312a", []),
    (313, "Page_313a", []),
    (315, "Page_315a", []),
    (318, "Page_318a", []),
    (323, "Page_323a", ["Footnote_335"]),
    (324, "Page_324a", []),
    (326, "Page_326a", []),
    (327, "Page_327a", ["Footnote_336"]),
    (341, "Page_341a", []),
    (344, "Page_344a", ["Footnote_343"]),
]

# Visually verified diplomatic fixes per printed page: list of (old, new).
DIPLOMATIC_FIXES: dict[int, list[tuple[str, str]]] = {
    301: [
        ("pp. 194-195.", "pp. 194–195."),
        ("” 332", "”1"),
        ("332 Language", "1 Language"),
    ],
    313: [
        ("ẖooak;, “two”", "ẖooak, “two”"),
    ],
    323: [
        ("meχale 335 )", "meχale1)"),
        ("335 In Dr Gabb’s", "1 In Dr Gabb’s"),
    ],
    327: [
        ("i-údo 336", "i-údo1"),
        ("336 This signifies", "1 This signifies"),
        ("“they face”", "“thy face”"),
        ("{hidho {meet´dho=", "hidho; meet´dho="),
        ("{hidho {meethoownya=", "hidho; meethoownya="),
        ("{hissâmk (far), héyūk (near) {ekwuo", "hissâmk (far), héyūk (near); ekwuo"),
    ],
    341: [
        ("{ashamt=“clay, adobe” {hamt=“the earth”", "ashamt=“clay, adobe”; hamt=“the earth”"),
    ],
    344: [
        ("says: 343", "says:1"),
        ("343 Loc. cit.", "1 Loc. cit."),
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"Not a PNG file: {path}")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def clean_inline(text: str) -> str:
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t\r\n]+", " ", text)
    text = re.sub(r"\s+([,.;:?!])", r"\1", text)
    return text.strip()


def extract_footnote_text(soup_doc: BeautifulSoup, fn_id: str) -> str:
    anchor = soup_doc.find(id=fn_id)
    if anchor is None:
        raise ValueError(f"Footnote {fn_id} not found in HTML")
    p = anchor.find_parent("p") or anchor.find_parent("div", class_="footnote")
    if p is None:
        raise ValueError(f"Footnote container for {fn_id} not found")
    txt = clean_inline(p.get_text(" ", strip=False))
    return unicodedata.normalize("NFC", txt)


def html_fragment_to_lines(fragment: str) -> list[str]:
    """Convert a page-scoped PG HTML fragment into clean reading-order lines."""
    soup = BeautifulSoup(fragment, "html.parser")
    for sp in soup.select("span.pagenum"):
        sp.decompose()

    lines: list[str] = []
    inline_buf: list[str] = []

    def flush_inline() -> None:
        if inline_buf:
            joined = clean_inline(" ".join(inline_buf))
            if joined:
                lines.append(unicodedata.normalize("NFC", joined))
            inline_buf.clear()

    def walk(node: Any) -> None:
        if isinstance(node, NavigableString):
            s = str(node)
            if s.strip():
                inline_buf.append(s)
            return
        if not isinstance(node, Tag):
            return
        name = node.name.lower()
        if name in ("hr", "script", "style"):
            flush_inline()
            return
        if name == "table":
            flush_inline()
            for tr in node.find_all("tr", recursive=True):
                cells = [clean_inline(c.get_text(" ", strip=False)) for c in tr.find_all(["th", "td"], recursive=False)]
                cells = [c for c in cells if c]
                if cells:
                    lines.append(unicodedata.normalize("NFC", " | ".join(cells)))
            return
        if name == "tr":
            flush_inline()
            cells = [clean_inline(c.get_text(" ", strip=False)) for c in node.find_all(["th", "td"], recursive=False)]
            cells = [c for c in cells if c]
            if cells:
                lines.append(unicodedata.normalize("NFC", " | ".join(cells)))
            return
        if name in ("p", "h1", "h2", "h3", "h4", "li"):
            flush_inline()
            txt = clean_inline(node.get_text(" ", strip=False))
            if txt:
                lines.append(unicodedata.normalize("NFC", txt))
            return
        if name in ("i", "em", "b", "strong", "span", "small", "a", "sup", "sub"):
            txt = node.get_text("", strip=False)
            if txt.strip():
                inline_buf.append(txt)
            return
        for child in node.children:
            walk(child)

    for c in soup.children:
        walk(c)
    flush_inline()

    return [ln for ln in lines if ln.strip()]


def extract_page_slice(
    html_text: str,
    soup_doc: BeautifulSoup,
    page_id: str,
    printed_page: int,
    fn_ids: list[str],
) -> str:
    marker = f'id="{page_id}"'
    pos = html_text.find(marker)
    if pos == -1:
        raise ValueError(f"Page marker {marker} not found")
    # Advance past closing </span> of this marker
    span_end = html_text.find("</span>", pos)
    if span_end == -1:
        raise ValueError(f"Closing </span> for {marker} not found")
    start = span_end + len("</span>")

    # Find next pagenum or INDEX/CHAPTER divider
    m_next = re.search(r'<span class="pagenum"[^>]*id="Page_\d+a?"', html_text[start:])
    end = start + m_next.start() if m_next else len(html_text)

    if printed_page == 344:
        idx_pos = html_text.find('id="INDEX"', start)
        if idx_pos != -1 and idx_pos < end:
            # Cut before the enclosing <hr class="chap"> or <p class="ph1"
            hr_pos = html_text.rfind("<hr", start, idx_pos)
            end = hr_pos if hr_pos != -1 else idx_pos

    fragment = html_text[start:end]
    # Remove any partial leading closing tags from prior block
    lines = html_fragment_to_lines(fragment)

    # Special case: 344* ends before the Index letter heading
    if printed_page == 344:
        cleaned = []
        for ln in lines:
            if ln in ("INDEX", "L", "M"):
                break
            cleaned.append(ln)
        lines = cleaned

    # Append page-local footnotes at bottom
    for fn_id in fn_ids:
        lines.append(extract_footnote_text(soup_doc, fn_id))

    text = "\n".join(lines)

    # Apply visually verified diplomatic fixes
    for old, new in DIPLOMATIC_FIXES.get(printed_page, []):
        if old in text:
            text = text.replace(old, new)

    # Normalize NFC and trailing newline
    text = unicodedata.normalize("NFC", text).strip() + "\n"
    return text


def render_page_png(pdf_path: Path, pdf_page: int, out_png: Path, dpi: int = 200) -> None:
    stem = out_png.with_suffix("")
    cmd = [
        "pdftoppm",
        "-png",
        "-r",
        str(dpi),
        "-f",
        str(pdf_page),
        "-l",
        str(pdf_page),
        "-singlefile",
        str(pdf_path),
        str(stem),
    ]
    subprocess.run(cmd, check=True)


def build_stage(source_dir: Path, out_dir: Path, dpi: int = 200) -> str:
    pdf_path = source_dir / PDF_NAME
    html_path = source_dir / HTML_NAME

    got_pdf_sha = sha256_file(pdf_path)
    if got_pdf_sha != PDF_SHA256:
        raise ValueError(f"PDF SHA-256 mismatch: expected {PDF_SHA256}, got {got_pdf_sha}")

    got_html_sha = sha256_file(html_path)
    if got_html_sha != HTML_SHA256:
        raise ValueError(f"HTML SHA-256 mismatch: expected {HTML_SHA256}, got {got_html_sha}")

    html_text = html_path.read_text(encoding="utf-8", errors="replace")
    soup_doc = BeautifulSoup(html_text, "html.parser")

    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "source-pairs.jsonl"

    records: list[dict[str, Any]] = []
    for printed_page, page_id, fn_ids in PAGES:
        pdf_page = printed_page + PDF_OFFSET
        stem = f"{SOURCE}__p{printed_page}"
        png_path = pages_dir / f"{stem}.png"
        txt_path = pages_dir / f"{stem}.txt"

        if not png_path.exists():
            render_page_png(pdf_path, pdf_page, png_path, dpi=dpi)
        truth = extract_page_slice(html_text, soup_doc, page_id, printed_page, fn_ids)
        txt_path.write_text(truth, encoding="utf-8")

        width, height = png_dimensions(png_path)
        truth_lines = [ln for ln in truth.splitlines() if ln.strip()]
        img_sha = sha256_file(png_path)
        truth_sha = sha256_text(truth)

        rec: dict[str, Any] = {
            "stratum": STRATUM,
            "source": SOURCE,
            "track": "breadth",
            "page_id": f"p{printed_page}",
            "source_page": printed_page,
            "pdf_page": pdf_page,
            "image_file": f"pages/{stem}.png",
            "truth_file": f"pages/{stem}.txt",
            "image_sha256": img_sha,
            "truth_sha256": truth_sha,
            "width": width,
            "height": height,
            "truth_chars": len(truth.strip()),
            "truth_lines": len(truth_lines),
            "language": "Seri (with Yuman comparative vocabulary; English analytical prose)",
            "script": "Latn",
            "era": "1898 (late 19th-century linguistic/ethnological letterpress)",
            "era_bucket": "1750_1900",
            "document_type": "scholarly linguistic monograph / comparative lexicology",
            "kind": "19th-century single-column Smithsonian BAE linguistic prose and comparative word lists with phonetic diacritics",
            "collection": "Smithsonian Institution, Bureau of American Ethnology, 17th Annual Report (1895-96), Part 1",
            "publication_city": "Washington, D.C.",
            "publication_country": "United States",
            "document_date": "1898",
            "item_url": IA_URL,
            "image_url": PDF_URL,
            "reference_url": REF_URL,
            "source_pdf_sha256": PDF_SHA256,
            "source_html_sha256": HTML_SHA256,
            "licence": (
                "Public domain (1898 U.S. government publication, Smithsonian Libraries scan "
                "annualreportofbu17smit; Project Gutenberg #49403 PGDP transcription)."
            ),
            "licence_permits_images": True,
            "publish_image": False,
            "convention": (
                "Diplomatic NFC Unicode extracted deterministically from Project Gutenberg #49403 "
                "and reconciled against the 1898 Smithsonian printed page scans. Omits running headers, "
                "restores page-local footnote marker '1', keeps phonetic diacritics (χ, χ´, ŭ, ě, ā, ī, "
                "ō, ū, ç, ñ, r̃, ẖ), and preserves paragraph/list reading order."
            ),
            "contamination": "Pending pinned CHURRO-DS audit.",
        }
        records.append(rec)

    payload = "\n".join(json.dumps(r, ensure_ascii=False, sort_keys=True) for r in records) + "\n"
    jsonl_path.write_text(payload, encoding="utf-8")
    return sha256_file(jsonl_path)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--dpi", type=int, default=200)
    args = parser.parse_args()
    digest = build_stage(args.source_dir, args.out_dir, dpi=args.dpi)
    print(f"source-pairs.jsonl sha256: {digest}")


if __name__ == "__main__":
    main()
