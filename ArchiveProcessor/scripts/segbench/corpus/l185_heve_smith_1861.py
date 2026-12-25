#!/usr/bin/env python3
"""Stage L185: A Grammatical Sketch of the Heve Language (Smith, 1861).

Source:
  Buckingham Smith (ed. and trans.), *A Grammatical Sketch of the Heve
  Language, translated from an unpublished Spanish manuscript* (New York:
  Cramoisy Press, 1861; *Shea's Library of American Linguistics*, Vol. III;
  Internet Archive `grammaticalsketc00smit`, public domain), printed pp. 9–10,
  12–13, 18–23 (PDF pp. 15–16, 18–19, 24–29).

Language:
  Heve / Eudeve / Dohema (extinct Uto-Aztecan language, Taracahitic /
  Ópata–Eudeve branch, historically spoken in Sonora, Mexico; ISO 639-3
  `eud`, Glottolog `eude1234`), with 19th-century
  English linguistic prose, glosses, noun/pronoun declensions, verb
  morphology, post-positions, syntax, and numerals. First Heve/Eudeve and
  first Sonoran Uto-Aztecan stratum in ArchiveOCRBench. Preserves authentic
  1861 orthography and Latin diacritics (acute/grave/diaeresis/macron).

Truth:
  Project Gutenberg eBook #14419 (`pg14419-images.html`, SHA-256 pinned),
  human-proofread from the 1861 printed edition with explicit `<span
  class="pagenum">` page boundaries. Kept conservatively at Tier 2
  (`external-human-unreviewed`). Excludes printed p. 11 (curly-brace table),
  pp. 14–17 (curly-brace verb paradigms), p. 24 (contains a Lord's Prayer
  example), and pp. 25+ (PG #14419 stops inserting page markers after p. 25
  and splits `búte-`/`con` across pp. 25–26).

Mechanical transforms & visually verified page-break adjustments:
  - Split HTML deterministically on `<span class="pagenum"><a id="pageN">`.
  - Split `expressing` at the end of printed p. 9 (PDF p. 15) into `express-`
    on p. 9 and `ing ` at the start of p. 10 (PDF p. 16) to match the 1861 scan.
  - Trim the shifted p. 14 demonstrative table (`N. Id, At, or Ar...`) that PG
    #14419 placed at the end of `page13`, so printed p. 13 (PDF p. 19) ends at
    `No more appear to exist`, matching the 1861 scan.
  - Fix one visually verified diplomatic reading on printed p. 21 (PDF p. 27):
    `betzégnai` -> `betzéguai`.
  - Preserve table row structure (`<tr>` -> newline, `</td><td>` -> `  `),
    strip HTML tags, decode entities, replace NBSP with ASCII space, collapse
    horizontal whitespace, and NFC-normalize.
  - Assert zero leftover `<`, `>`, or unexpected markup tokens.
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

STRATUM = "L185"
SOURCE = "gutenberg-14419-heve-smith-1861"
IA_ID = "grammaticalsketc00smit"
IA_URL = f"https://archive.org/details/{IA_ID}"
PDF_URL = f"https://archive.org/download/{IA_ID}/{IA_ID}.pdf"
EXPECTED_PDF_SHA256 = "0ad1d80008a97de14c0f8e661edf47945633ee7d8e4a25e9da4f4e04dc1a1cd0"
PG_ID = 14419
PG_URL = f"https://www.gutenberg.org/ebooks/{PG_ID}"
PG_HTML_URL = f"https://www.gutenberg.org/cache/epub/{PG_ID}/pg{PG_ID}-images.html"
EXPECTED_PG_HTML_SHA256 = "d89856c33c2e95436cde22b8fdf1130dc033278448b2f6242a4bdd4aa36b780f"

# (pdf_page, printed_page): exact offset is PDF page = printed page + 6.
PAGES: list[tuple[int, int]] = [(printed + 6, printed) for printed in (9, 10, 12, 13, 18, 19, 20, 21, 22, 23)]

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
    s = re.sub(r"<hr[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</t[hd]>\s*<t[hd][^>]*>", "  ", s, flags=re.I)
    s = re.sub(r"</tr>", "\n", s, flags=re.I)
    s = re.sub(r"</(p|div|h[1-6]|li|tr|table|tbody|thead|blockquote)>", "\n\n", s, flags=re.I)
    s = re.sub(r"<(p|div|h[1-6]|li|tr|table|tbody|thead|blockquote)[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = s.replace("\u00a0", " ")
    lines: list[str] = []
    for raw_line in s.split("\n"):
        cleaned = re.sub(r"[ \t]+", " ", raw_line).strip()
        if cleaned:
            lines.append(cleaned)
    text = "\n".join(lines)
    text = unicodedata.normalize("NFC", text)
    for bad in ("<", ">", "{", "}"):
        if bad in text:
            raise AssertionError(f"Unexpected token {bad!r} in cleaned text: {text[:200]!r}")
    return text


def parse_pg_pages(html_text: str) -> dict[int, str]:
    parts = re.split(
        r'<span[^>]*class="pagenum"[^>]*><a\s+id="page(\d+)"[^>]*></a>\[pg\s+\d+\]</span>',
        html_text,
    )
    if len(parts) < 3:
        raise RuntimeError("Could not split PG HTML on pageN anchors")

    wanted = {printed for _, printed in PAGES}
    pages: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        pg = int(parts[i])
        if pg not in wanted:
            continue
        pages[pg] = clean_html_fragment(parts[i + 1])

    missing = sorted(wanted - set(pages))
    if missing:
        raise RuntimeError(f"Missing PG pages: {missing}")

    # 1) Visually verified hyphenated break across printed p. 9 -> p. 10 (PDF pp. 15–16).
    assert pages[9].endswith("expressing"), f"Unexpected end of p. 9: {pages[9][-40:]!r}"
    pages[9] = pages[9][:-len("expressing")] + "express-"
    assert pages[10].startswith("the picture I form now"), f"Unexpected start of p. 10: {pages[10][:40]!r}"
    pages[10] = "ing " + pages[10]

    # 2) Visually verified page break on printed p. 13 (PDF p. 19): PG appends the
    #    p. 14 demonstrative table ("N. Id, At, or Ar...") inside page13.
    marker = "No more appear to exist"
    idx = pages[13].find(marker)
    assert idx != -1, "Expected end marker not found on p. 13"
    pages[13] = pages[13][: idx + len(marker)].rstrip()

    # 3) Visually verified diplomatic reading fix on printed p. 21 (PDF p. 27):
    assert "betzégnai" in pages[21], "Expected 'betzégnai' not found on p. 21"
    pages[21] = pages[21].replace("betzégnai", "betzéguai", 1)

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
        "Buckingham Smith (ed. and trans.), A Grammatical Sketch of the Heve "
        "Language (New York: Cramoisy Press, 1861; Shea's Library of American "
        "Linguistics, Vol. III; Internet Archive grammaticalsketc00smit)"
    )
    convention = (
        "Project Gutenberg eBook #14419 HTML transcription split on pageN "
        "anchors with visually verified page-break adjustments (split "
        "'expressing' across p. 9 'express-' / p. 10 'ing'; trimmed shifted "
        "p. 14 demonstrative table after 'No more appear to exist' on p. 13) "
        "and one visually verified diplomatic reading fix on p. 21 "
        "('betzégnai' -> 'betzéguai'); mechanical layout stripping only "
        "(table row/column formatting, HTML entities decoded, NBSP normalized, "
        "NFC-normalized). Preserves authentic 1861 Latin diacritics."
    )
    licence = (
        "1861 New York imprint (public domain; Internet Archive) and "
        "Project Gutenberg eBook #14419 (public domain in the USA)"
    )
    contamination = (
        "Public Internet Archive 1861 imprint scan and Project Gutenberg "
        "eBook #14419 transcription. See L185-churro-audit.json."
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
            "era": "1861",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": "19th-century printed indigenous grammar, declensions, pronouns, verb morphology, syntax, and numerals (Heve/Eudeve with English glosses)",
            "language": "Heve (Eudeve)",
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
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-heve-1861",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
