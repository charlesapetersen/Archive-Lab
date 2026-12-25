#!/usr/bin/env python3
"""Stage L184: The Güegüence (Brinton, 1883) — Nahuatl-Spanish dialect of Nicaragua.

Source:
  Daniel G. Brinton, M.D., *The Güegüence; A Comedy Ballet in the
  Nahuatl-Spanish Dialect of Nicaragua* (Philadelphia: D. G. Brinton, 1883;
  Brinton's Library of Aboriginal American Literature, Number III; Internet
  Archive `gueguencecomedyb00brin`, public domain / NOT_IN_COPYRIGHT),
  printed even pages 6–28 (PDF pp. 72, 74, 76, 78, 80, 82, 84, 86, 88, 90,
  92, 94 — 12 pages of original Nahuatl-Spanish comedy-ballet dialogue).

Language:
  Nicaraguan Nahuatl-Spanish mixed dialect (Pipil/Nicarao Nahuatl substrate
  and colonial Spanish, UNESCO Intangible Cultural Heritage *El Güegüence* /
  *Macho-Ratón*; ISO 639-3 `nhn`/`ppl` + `spa`, Glottolog `pipi1250`).
  First Nicaraguan Nahuatl-Spanish dramatic/folkloric dialect stratum in
  ArchiveOCRBench (distinct from Classical Nahuatl L16/L109, 19c Nahuatl L48,
  Western Nahuatl L139, and Mangue/Chorotega L183).

Truth:
  Project Gutenberg eBook #40559 (`pg40559-images.html`, SHA-256 pinned),
  human-proofread from the 1883 printed edition with explicit `<span
  class="pagenum">` / `<span class="pagenum2">` page boundaries. Kept
  conservatively at Tier 2 (`external-human-unreviewed`).

Mechanical transforms & visually verified adjustments:
  - Split HTML deterministically on `<span class="pagenum2?"><a id="Page_N">`.
  - Strip standalone running page number line (`8`, `10`, …, `28`) from the
    top of even-page fragments (`p. 6` has no top running number in the HTML).
  - Flatten `<sup>` abbreviations (`Cap<sup>n</sup>`, `Alg<sup>l</sup>`,
    `M<sup>or</sup>`, `Gob<sup>or</sup>`, `Gob<sup>r</sup>`, including PG's
    occasional `^l`/`^n`/`^r` caret prefix) to plain letters (`Capn`, `Algl`,
    `Mor`, `Gobor`, `Gobr`).
  - Restore one visually verified hyphenated page break (PDF pp. 92 ↔ 94):
      * printed p. 26 ends `...regidores y notarios y deposi-`
      * printed p. 28 starts `tarios.`
  - Apply three visually verified diplomatic reading fixes from the 1883 scans:
      * p. 6 (PDF p. 72): `paltechua linar mo Cabildo Real.` -> `paltechùa linar mo Cabildo Real.`
      * p. 18 (PDF p. 84): `Capn Algl Mor?` -> `Capn Algl Mr ?` (printed `Mʳ`)
      * p. 20 (PDF p. 86): `tatita; se los comió` -> `tatita; sè los comió`
  - Strip remaining HTML tags, decode entities, replace NBSP with ASCII space,
    unwrap intra-paragraph hard wraps, collapse horizontal whitespace, and
    NFC-normalize.
  - Assert zero leftover `<`, `>`, or caret-prefixed superscripts.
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

STRATUM = "L184"
SOURCE = "gutenberg-40559-gueguence-brinton-1883"
IA_ID = "gueguencecomedyb00brin"
IA_URL = f"https://archive.org/details/{IA_ID}"
PDF_URL = f"https://archive.org/download/{IA_ID}/{IA_ID}.pdf"
EXPECTED_PDF_SHA256 = "07b9c167d07fb5fc1359b8dfc0800fe36d72bb682abf2bc4082f3eb50c3056ce"
PG_ID = 40559
PG_URL = f"https://www.gutenberg.org/ebooks/{PG_ID}"
PG_HTML_URL = f"https://www.gutenberg.org/cache/epub/{PG_ID}/pg{PG_ID}-images.html"
EXPECTED_PG_HTML_SHA256 = "1ed47a27e42cadca57390a1b4fb9c964b11b8348c3dddf0032e435d09000f264"

# (pdf_page, printed_page): even pages 6..28 (original Nahuatl-Spanish dialect).
PAGES: list[tuple[int, int]] = [(printed + 66, printed) for printed in range(6, 30, 2)]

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


def clean_html_fragment(fragment: str, printed_page: int) -> str:
    s = fragment.replace("\r\n", "\n").replace("\r", "\n")
    # Flatten <sup> tags and strip any caret prefix PG used inside <sup>^l</sup> etc.
    s = re.sub(
        r"<sup[^>]*>\s*\^?([^<]+?)\s*</sup>",
        lambda m: m.group(1),
        s,
        flags=re.I,
    )
    # Horizontal rules and line breaks.
    s = re.sub(r"<hr[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    # Block breaks.
    s = re.sub(r"</(p|div|h[1-6]|li|tr|table|tbody|thead|blockquote)>", "\n\n", s, flags=re.I)
    s = re.sub(r"<(p|div|h[1-6]|li|tr|table|tbody|thead|blockquote)[^>]*>", "\n", s, flags=re.I)
    # Strip remaining tags.
    s = re.sub(r"<[^>]+>", "", s)
    # Decode entities and normalize spaces.
    s = html.unescape(s).replace("\u00a0", " ")
    # Unwrap intra-paragraph soft wraps into single lines per block.
    paragraphs: list[str] = []
    for block in re.split(r"\n{2,}", s):
        flat = re.sub(r"\s+", " ", block).strip()
        if flat:
            paragraphs.append(flat)
    # Remove standalone running page number from top of even pages (e.g., "8", "10", ..., "28")
    # or bottom of p. 6 ("6").
    if paragraphs and paragraphs[0] == str(printed_page):
        paragraphs = paragraphs[1:]
    if paragraphs and paragraphs[-1] == str(printed_page):
        paragraphs = paragraphs[:-1]

    text = unicodedata.normalize("NFC", "\n".join(paragraphs))
    for bad in ("<", ">", "^l", "^n", "^r"):
        if bad in text:
            raise AssertionError(f"Unexpected markup token {bad!r} in p.{printed_page}: {text[:200]!r}")
    return text


def parse_pg_pages(html_text: str) -> dict[int, str]:
    parts = re.split(
        r'<span\s+class="pagenum2?"><a\s+id="Page_(\d+)"[^>]*>\[?\d+\]?</a></span>',
        html_text,
    )
    if len(parts) < 3:
        raise RuntimeError("Could not split PG HTML on Page_N anchors")

    pages: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        pg = int(parts[i])
        if pg in {printed for _, printed in PAGES}:
            pages[pg] = clean_html_fragment(parts[i + 1], pg)

    missing = {printed for _, printed in PAGES} - set(pages)
    if missing:
        raise RuntimeError(f"Missing PG pages: {sorted(missing)}")

    # Visually verified hyphenated page break (PDF pp. 92 <-> 94):
    # p. 26 ends "deposi-" and p. 28 starts "tarios."
    assert pages[26].endswith("regidores y notarios y depositarios."), (
        f"Unexpected p. 26 ending: {pages[26][-80:]!r}"
    )
    pages[26] = pages[26][:-len("depositarios.")] + "deposi-"
    assert pages[28].startswith("Eguan noche mo Cabildo Real"), (
        f"Unexpected p. 28 start: {pages[28][:80]!r}"
    )
    pages[28] = "tarios. " + pages[28]

    # Visually verified diplomatic reading fixes from the 1883 letterpress scans:
    assert "paltechua linar mo Cabildo Real." in pages[6], "Expected p. 6 phrase not found"
    pages[6] = pages[6].replace(
        "paltechua linar mo Cabildo Real.",
        "paltechùa linar mo Cabildo Real.",
        1,
    )

    assert "Pues, y como, amigo Capn Algl Mor?" in pages[18], "Expected p. 18 phrase not found"
    pages[18] = pages[18].replace(
        "Pues, y como, amigo Capn Algl Mor?",
        "Pues, y como, amigo Capn Algl Mr ?",
        1,
    )

    assert "No, tatita; se los comió" in pages[20], "Expected p. 20 phrase not found"
    pages[20] = pages[20].replace(
        "No, tatita; se los comió",
        "No, tatita; sè los comió",
        1,
    )

    assert "notarios (y) depositarios(.) Eguam noche" in pages[28], "Expected p. 28 'Eguam noche' not found"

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
        "Daniel G. Brinton, M.D., The Güegüence; A Comedy Ballet in the "
        "Nahuatl-Spanish Dialect of Nicaragua (Philadelphia: D. G. Brinton, "
        "1883; Library of Aboriginal American Literature No. III; Internet "
        "Archive gueguencecomedyb00brin)"
    )
    convention = (
        "Project Gutenberg eBook #40559 HTML transcription split on Page_N "
        "anchors (even printed pp. 6-28, original Nahuatl-Spanish dialect); "
        "running page numbers stripped, superscript abbreviation tags "
        "flattened (Capn, Algl, Mor, Gobor, Gobr), hyphenated p. 26->28 "
        "break ('deposi-' / 'tarios.') restored, and three visually verified "
        "diplomatic readings applied ('paltechùa' on p. 6; 'Mr ?' on p. 18; "
        "'sè los comió' on p. 20). Mechanical layout stripping and NFC normalization."
    )
    licence = (
        "1883 Philadelphia imprint (public domain; Internet Archive "
        "NOT_IN_COPYRIGHT) and Project Gutenberg eBook #40559 (public domain "
        "in the USA)"
    )
    contamination = (
        "Public Internet Archive 1883 imprint scan and Project Gutenberg "
        "eBook #40559 transcription. See L184-churro-audit.json."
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
            "era": "1883",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": "19th-century printed comedy-ballet dialogue in Nicaraguan Nahuatl-Spanish mixed dialect (El Güegüence / Macho-Ratón)",
            "language": "Nahuatl-Spanish (Nicaraguan)",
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
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/l184_gueguence",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
