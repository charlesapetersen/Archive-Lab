#!/usr/bin/env python3
"""Stage L183: Notes on the Mangue (Brinton, 1886).

Source:
  Daniel G. Brinton, M.D., *Notes on the Mangue; an extinct dialect formerly
  spoken in Nicaragua* (Philadelphia: McCalla & Stavely, Printers, 1886; read
  before the American Philosophical Society, November 20, 1885; University of
  Texas copy; Internet Archive `notesonmanguean00bringoog`,
  `NOT_IN_COPYRIGHT`), printed pp. 10–22 (PDF pp. 17–29).

Language:
  Mangue / Chorotega (extinct Oto-Manguean language, Chiapanec–Mangue branch,
  formerly spoken around Masaya, Managua, Masatepec, Niquindomo, and Namotiva
  in Nicaragua; ISO 639-3 `mom`, Glottolog `chor1273`), with 19th-century
  English linguistic prose, glosses, comparative Chiapanec (`Chap.`) forms,
  and occasional Spanish/Nahuatl notes. First Mangue/Chorotega and first
  Nicaraguan indigenous language stratum in ArchiveOCRBench. Preserves
  authentic 1886 orthography and diacritics (acute/grave/diaeresis/macron/breve,
  superscript `ᵃ`, `ᵘ`, `ⁱ`, and Greek `χ` in Chiapanec comparative forms on
  printed pp. 11 and 13, visually verified against PDF pp. 18 and 20).

Truth:
  Project Gutenberg eBook #53936 (`pg53936-images.html`, SHA-256 pinned),
  human-proofread from the 1886 printed edition with explicit `<span
  class="pagenum">` page boundaries. Kept conservatively at Tier 2
  (`external-human-unreviewed`).

Mechanical transforms & visually verified page-break adjustments:
  - Split HTML deterministically on `<span class="pagenum"><a id="Page_N">`.
  - Move two lines shifted across page markers in PG #53936 back to their
    actual 1886 printed pages (visually verified against the scans):
      * `Koi piro, He has already come.` → end of printed p. 19 (PDF p. 26).
      * `Naci ñamu, A little girl.` → end of printed p. 20 (PDF p. 27).
  - Apply two visually verified diplomatic reading fixes from the 1886 scans:
      * p. 19 (PDF p. 26): `(ya me voy a la muerte)` → `(ya me voy à la muerte)`
      * p. 20 (PDF p. 27): `Neje zuma rimah,` → `Neje zumu rimah,`
  - Preserve table row structure (`<tr>` → newline, `</td><td>` → `  `),
    drop visual-only brace spans (`<span class="bracket">`), strip HTML tags,
    decode entities, replace NBSP with ASCII space, unwrap intra-paragraph
    hard wraps, collapse horizontal whitespace, and NFC-normalize.
  - Assert zero leftover `<`, `>`, `[Greek:`, or unexpected markup.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import subprocess
import unicodedata
import urllib.request
from typing import Any

STRATUM = "L183"
SOURCE = "gutenberg-53936-mangue-brinton-1886"
IA_ID = "notesonmanguean00bringoog"
IA_URL = f"https://archive.org/details/{IA_ID}"
PDF_URL = f"https://archive.org/download/{IA_ID}/{IA_ID}.pdf"
EXPECTED_PDF_SHA256 = "7145142826d6245b85902a7b226de63ae458b652b99c2482aed10039e7cf1f41"
PG_ID = 53936
PG_URL = f"https://www.gutenberg.org/ebooks/{PG_ID}"
PG_HTML_URL = f"https://www.gutenberg.org/cache/epub/{PG_ID}/pg{PG_ID}-images.html"
EXPECTED_PG_HTML_SHA256 = "d5269adf8ea10414e0b4495ff84aa502cef85031c085d6533b8dc065df865a7f"

# (pdf_page, printed_page): printed pp. 10–22 (English–Mangue vocabulary,
# numerals, verb "to be", pronouns, phrases, observations on prefixes/generic
# names/cat, color names with Chapanec comparison, proper names and toponyms).
PAGES: list[tuple[int, int]] = [(printed + 7, printed) for printed in range(10, 23)]

USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/cpetersen; academic research)"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    return sha256_bytes(path.read_bytes())


def fetch_file(url: str, dest: pathlib.Path, expected_sha256: str) -> None:
    if dest.exists() and sha256_file(dest) == expected_sha256:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = resp.read()
    got = sha256_bytes(data)
    if got != expected_sha256:
        raise RuntimeError(f"SHA-256 mismatch for {url}: got {got}, expected {expected_sha256}")
    dest.write_bytes(data)


def clean_html_fragment(fragment: str) -> str:
    s = fragment
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    # Drop visual-only brace characters from table spanning cells.
    s = re.sub(r'<span\s+class="bracket"[^>]*>.*?</span>', "", s, flags=re.S | re.I)
    # Horizontal rules and line breaks.
    s = re.sub(r"<hr[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    # Preserve table rows and column separation.
    s = re.sub(r"</t[hd]>\s*<t[hd][^>]*>", "  ", s, flags=re.I)
    s = re.sub(r"</tr>", "\n", s, flags=re.I)
    # Block breaks.
    s = re.sub(r"</(p|div|h[1-6]|li|tr|table|tbody|thead|blockquote)>", "\n\n", s, flags=re.I)
    s = re.sub(r"<(p|div|h[1-6]|li|tr|table|tbody|thead|blockquote)[^>]*>", "\n", s, flags=re.I)
    # Drop remaining tags.
    s = re.sub(r"<[^>]+>", "", s)
    # Decode entities & normalize whitespace.
    s = html.unescape(s)
    s = s.replace("\u00a0", " ")
    # Unwrap single newlines inside paragraphs while preserving line-per-entry
    # structure separated by blank lines or single-line table rows.
    lines: list[str] = []
    for raw_line in s.split("\n"):
        cleaned = re.sub(r"[ \t]+", " ", raw_line).strip()
        if cleaned:
            lines.append(cleaned)
    text = "\n".join(lines)
    text = unicodedata.normalize("NFC", text)
    # Hard assertions against leaked markup.
    for bad in ("<", ">", "[Greek:"):
        if bad in text:
            raise AssertionError(f"Unexpected markup token {bad!r} in cleaned text: {text[:200]!r}")
    return text


def parse_pg_pages(html_text: str) -> dict[int, str]:
    parts = re.split(
        r'<span\s+class="pagenum"><a\s+id="Page_(\d+)"[^>]*>\[?\d+\]?</a></span>',
        html_text,
    )
    if len(parts) < 3:
        raise RuntimeError("Could not split PG HTML on Page_N anchors")

    pages: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        pg = int(parts[i])
        frag = parts[i + 1]
        if pg == 22:
            idx = frag.find('<div class="footnotes"')
            if idx != -1:
                frag = frag[:idx]
        if 10 <= pg <= 22:
            pages[pg] = clean_html_fragment(frag)

    # Visually verified page-break adjustments (1886 scans PDF pp. 26–28):
    # 1) "Koi piro, He has already come." is the last line of printed p. 19.
    p20_lines = pages[20].splitlines()
    if p20_lines and p20_lines[0].startswith("Koi piro"):
        pages[19] = pages[19] + "\n" + p20_lines[0]
        pages[20] = "\n".join(p20_lines[1:])
    else:
        raise RuntimeError(f"Expected 'Koi piro' at start of PG Page_20, got: {p20_lines[:2]}")

    # 2) "Naci ñamu, A little girl." is the last line of printed p. 20.
    p21_lines = pages[21].splitlines()
    if p21_lines and p21_lines[0].startswith("Naci ñamu"):
        pages[20] = pages[20] + "\n" + p21_lines[0]
        pages[21] = "\n".join(p21_lines[1:])
    else:
        raise RuntimeError(f"Expected 'Naci ñamu' at start of PG Page_21, got: {p21_lines[:2]}")

    # Visually verified diplomatic reading fixes from the 1886 scans:
    # p. 19 (PDF p. 26): grave accent on "à"
    assert "(ya me voy a la muerte)" in pages[19], "Expected p. 19 phrase not found"
    pages[19] = pages[19].replace("(ya me voy a la muerte)", "(ya me voy à la muerte)", 1)

    # p. 20 (PDF p. 27): "zumu" (not "zuma")
    assert "Neje zuma rimah," in pages[20], "Expected p. 20 phrase not found"
    pages[20] = pages[20].replace("Neje zuma rimah,", "Neje zumu rimah,", 1)

    return pages


def render_page_png(pdf_path: pathlib.Path, pdf_page: int, out_png: pathlib.Path) -> None:
    stem = out_png.with_suffix("")
    subprocess.check_call(
        [
            "pdftoppm",
            "-png",
            "-r",
            "150",
            "-singlefile",
            "-f",
            str(pdf_page),
            "-l",
            str(pdf_page),
            str(pdf_path),
            str(stem),
        ]
    )


def png_dimensions(png_path: pathlib.Path) -> tuple[int, int]:
    out = subprocess.check_output(
        ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(png_path)],
        text=True,
    )
    w = int(re.search(r"pixelWidth:\s*(\d+)", out).group(1))
    h = int(re.search(r"pixelHeight:\s*(\d+)", out).group(1))
    return w, h


def stage(work_dir: pathlib.Path, out_dir: pathlib.Path) -> dict[str, Any]:
    src_dir = work_dir / "source"
    pdf_path = src_dir / f"{IA_ID}.pdf"
    html_path = src_dir / f"pg{PG_ID}-images.html"
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    if not pdf_path.exists() and (work_dir / f"{IA_ID}.pdf").exists():
        pdf_path = work_dir / f"{IA_ID}.pdf"
    else:
        fetch_file(PDF_URL, pdf_path, EXPECTED_PDF_SHA256)

    if not html_path.exists() and (work_dir / f"pg{PG_ID}-images.html").exists():
        html_path = work_dir / f"pg{PG_ID}-images.html"
    else:
        fetch_file(PG_HTML_URL, html_path, EXPECTED_PG_HTML_SHA256)

    pdf_sha = sha256_file(pdf_path)
    html_sha = sha256_file(html_path)
    assert pdf_sha == EXPECTED_PDF_SHA256
    assert html_sha == EXPECTED_PG_HTML_SHA256

    pg_pages = parse_pg_pages(html_path.read_text(encoding="utf-8", errors="replace"))

    collection = (
        "Daniel G. Brinton, M.D., Notes on the Mangue; an extinct dialect "
        "formerly spoken in Nicaragua (Philadelphia: McCalla & Stavely, "
        "Printers, 1886; University of Texas / Internet Archive "
        "notesonmanguean00bringoog)"
    )
    convention = (
        "Project Gutenberg eBook #53936 HTML transcription split on Page_N "
        "anchors with two visually verified page-break shifts restored "
        "('Koi piro' -> p. 19; 'Naci ñamu' -> p. 20) and two visually verified "
        "diplomatic readings ('à la muerte' on p. 19; 'zumu' on p. 20); "
        "mechanical layout stripping only (visual brace spans removed, table "
        "row/column formatting, HTML entities decoded, NBSP normalized, "
        "NFC-normalized). Preserves authentic 1886 diacritics, superscripts, "
        "and Greek chi (χ) in Chiapanec comparative forms on pp. 11 and 13."
    )
    licence = (
        "1886 Philadelphia imprint (public domain; Internet Archive "
        "NOT_IN_COPYRIGHT) and Project Gutenberg eBook #53936 (public domain "
        "in the USA)"
    )
    contamination = (
        "Public University of Texas / Internet Archive 1886 imprint scan and "
        "Project Gutenberg eBook #53936 transcription. See L183-churro-audit.json."
    )

    records: list[dict[str, Any]] = []
    for pdf_page, printed_page in PAGES:
        page_id = f"p{pdf_page:03d}"
        png_path = pages_dir / f"{page_id}.png"
        txt_path = pages_dir / f"{page_id}.txt"

        render_page_png(pdf_path, pdf_page, png_path)
        w, h = png_dimensions(png_path)

        txt = pg_pages[printed_page]
        txt_bytes = txt.encode("utf-8")
        txt_path.write_bytes(txt_bytes)

        rec = {
            "collection": collection,
            "contamination": contamination,
            "convention": convention,
            "edition_url": PG_URL,
            "era": "1886",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": "19th-century printed linguistic vocabulary, verb paradigms, phrases, and toponyms (Mangue/Chorotega with English glosses and Chiapanec comparisons)",
            "language": "Mangue (Chorotega)",
            "licence": licence,
            "licence_permits_images": True,
            "page_id": page_id,
            "printed_page": printed_page,
            "publish_image": False,
            "reference_url": PG_URL,
            "script": "Latn",
            "source": SOURCE,
            "source_page": pdf_page,
            "source_pdf_sha256": pdf_sha,
            "stratum": STRATUM,
            "truth_chars": len(txt),
            "truth_lines": len(txt.splitlines()),
            "truth_sha256": sha256_bytes(txt_bytes),
            "width": w,
        }
        records.append(rec)

    sp_path = out_dir / "source-pairs.jsonl"
    sp_text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    sp_path.write_text(sp_text, encoding="utf-8")
    draw_digest = sha256_bytes(
        "".join(f"{r['page_id']}:{r['image_sha256']}:{r['truth_sha256']}\n" for r in records).encode(
            "utf-8"
        )
    )
    return {
        "stratum": STRATUM,
        "source": SOURCE,
        "pages": len(records),
        "total_chars": sum(r["truth_chars"] for r in records),
        "total_lines": sum(r["truth_lines"] for r in records),
        "source_pairs_sha256": sha256_file(sp_path),
        "draw_digest": draw_digest,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--work-dir",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/mangue-brinton-1886",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
