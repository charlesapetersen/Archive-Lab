#!/usr/bin/env python3
"""Stage L195: Jamaican Song and Story — Annancy Stories (Jekyll, 1907).

Source:
  Walter Jekyll (compiler & ed.), *Jamaican Song and Story: Annancy Stories,
  Digging Sings, Ring Tunes, and Dancing Tunes* (London: Published for the
  Folk-Lore Society by David Nutt, 1907; Internet Archive
  `jamaicansongstor00jeky_0`, Princeton Theological Seminary Library scan,
  public domain), printed pp. 11, 20, 23–24, 31–35, 60, 63, 78 (PDF pp. 55,
  64, 67–68, 75–79, 104, 107, 122).

Language:
  Jamaican Patois / Jamaican Creole (ISO 639-3 `jam`, Glottolog `jama1262`),
  early 20th-century literary/ethnographic phonetic representation of spoken
  Jamaican Annancy trickster tales (plus brief English glossary notes on pp.
  24, 34, 78). First Jamaican Patois / Caribbean English-lexifier Creole
  stratum in ArchiveOCRBench. Preserves authentic 1907 orthography and
  diacritics (`é` in `dé`/`whé`/`somewhé`, dropped-consonant apostrophes such
  as `t'ree`, `Deat'`, `'peak`, `an'`, `fe`, `b'ute`).

Truth:
  Project Gutenberg eBook #35410 (`pg35410-images.html`, SHA-256 pinned),
  human-proofread from the 1907 printed edition with explicit
  `<span class="pagenum"><a id="Page_N">-N-</a></span>` page boundaries.
  Kept conservatively at Tier 2 (`external-human-unreviewed`). Excludes pages
  with musical staves/notation, footnote markers, or image plates.

Mechanical transforms & visually verified diplomatic fixes:
  - Split HTML deterministically on `<span class="pagenum"><a id="Page_N">`.
  - Fix two visually verified print mismatches:
    * printed p. 11 (PDF p. 55): PG #35410 prints `Margaret-Powell-Alone!`
      in the second sister's line, whereas the 1907 print has
      `Marg'ret-Powell-Alone!` in both lines.
    * printed p. 31 (PDF p. 75): PG #35410 closes the final paragraph
      (`...but no mo so me no yerry."`), whereas the 1907 print omits the
      closing quotation mark.
  - Strip HTML tags, decode entities, replace NBSP with ASCII space, collapse
    horizontal whitespace, and NFC-normalize.
  - Assert zero leftover `<`, `>`, `{`, or `}` tokens.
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

STRATUM = "L195"
SOURCE = "gutenberg-35410-jamaican-jekyll-1907"
IA_ID = "jamaicansongstor00jeky_0"
IA_URL = f"https://archive.org/details/{IA_ID}"
PDF_URL = f"https://archive.org/download/{IA_ID}/{IA_ID}.pdf"
EXPECTED_PDF_SHA256 = "56cfa5c934be7cd8bee8d266be507f1bed326951b02839a174dd446c885a25d5"
PG_ID = 35410
PG_URL = f"https://www.gutenberg.org/ebooks/{PG_ID}"
PG_HTML_URL = f"https://www.gutenberg.org/cache/epub/{PG_ID}/pg{PG_ID}-images.html"
EXPECTED_PG_HTML_SHA256 = "ff2108fd94e02126bdd93f189315f45699f27be30939b319c8e906b5cf5e7ea8"

# (pdf_page, printed_page): exact offset is PDF page = printed page + 44.
PRINTED_PAGES: tuple[int, ...] = (11, 20, 23, 24, 31, 32, 33, 34, 35, 60, 63, 78)
PDF_OFFSET = 44
PAGES: list[tuple[int, int]] = [(printed + PDF_OFFSET, printed) for printed in PRINTED_PAGES]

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
    s = re.sub(r"</(p|div|h[1-6]|li|blockquote)>", "\n\n", s, flags=re.I)
    s = re.sub(r"<(p|div|h[1-6]|li|blockquote)[^>]*>", "\n", s, flags=re.I)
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
        r'<span\s+class="pagenum">\s*<a[^>]*id="Page_(\d+)"[^>]*>.*?</span>',
        html_text,
        flags=re.S,
    )
    if len(parts) < 3:
        raise RuntimeError("Could not split PG HTML on Page_N anchors")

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

    # Visually verified against 1907 print (PDF p. 55): both lines print Marg'ret-Powell-Alone!
    p11_target = "Margaret-Powell-Alone!"
    assert p11_target in pages[11], f"Expected {p11_target!r} on p. 11"
    pages[11] = pages[11].replace(p11_target, "Marg'ret-Powell-Alone!", 1)

    # Visually verified against 1907 print (PDF p. 75): final quote is unclosed in print.
    target = 'but no mo so me no yerry."'
    assert pages[31].endswith(target), f"Expected tail {target!r} on p. 31, got {pages[31][-60:]!r}"
    pages[31] = pages[31][:-1]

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
        "Walter Jekyll (comp. & ed.), Jamaican Song and Story: Annancy Stories, "
        "Digging Sings, Ring Tunes, and Dancing Tunes (London: Folk-Lore Society / "
        "David Nutt, 1907; Internet Archive jamaicansongstor00jeky_0)"
    )
    convention = (
        "Project Gutenberg eBook #35410 HTML transcription split on Page_N "
        "anchors with two visually verified diplomatic fixes: printed p. 11 "
        "(PDF p. 55) `Margaret-Powell-Alone!` -> `Marg'ret-Powell-Alone!`, and "
        "printed p. 31 (PDF p. 75) stripped trailing closing quote added by PG "
        "where the 1907 print omits it. Mechanical layout stripping only (HTML "
        "tags stripped, entities decoded, NBSP normalized, NFC-normalized). "
        "Preserves authentic 1907 Jamaican Patois orthography and diacritics."
    )
    licence = (
        "1907 London imprint (public domain; Internet Archive, Princeton "
        "Theological Seminary Library scan) and Project Gutenberg eBook #35410 "
        "(public domain in the USA)"
    )
    contamination = (
        "Public Internet Archive 1907 imprint scan and Project Gutenberg "
        "eBook #35410 transcription. See L195-churro-audit.json."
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
            "era": "1907",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": "Early 20th-century printed Jamaican Patois folklore (Annancy stories with brief English glossary notes)",
            "language": "Jamaican Patois",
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
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/tmp-jekyll-35410",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
