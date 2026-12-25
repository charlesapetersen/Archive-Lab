#!/usr/bin/env python3
"""Stage L182: The Arawack Language of Guiana (Brinton, 1871).

Source:
  Daniel G. Brinton, M.D., *The Arawack Language of Guiana in its Linguistic
  and Ethnological Relations* (Philadelphia: McCalla & Stavely, 1871;
  Transactions of the American Philosophical Society; University of California
  Libraries copy; Internet Archive `arawacklanguageo00brinrich`,
  `NOT_IN_COPYRIGHT`), printed pp. 1–8 and 12–14 (PDF pp. 9–16, 20–22).

Language:
  Arawak / Lokono (Arawakan family; indigenous language of Guyana, Suriname,
  and Venezuela; ISO 639-3 `arw`, Glottolog `araw1276`), with 19th-century
  English linguistic prose, glosses, and Taíno/Arawak comparative vocabulary.
  First Arawakan-family stratum in ArchiveOCRBench. Preserves authentic 1871
  orthography and diacritics (`á`, `é`, `í`, `ú`, `ü`, `ū`, `ê`, `ä`, `ö`,
  `æ`, `œ`, `ç`, and Greek `ποιηται` on p. 8).

Truth:
  Project Gutenberg eBook #31273 (`pg31273-images.html`, SHA-256 pinned),
  human-proofread from the 1871 printed edition with explicit `<span
  class="pagenum">` page boundaries and footnotes linked by `#Footnote_N_N`.
  Kept conservatively at Tier 2 (`external-human-unreviewed`).

Mechanical transforms:
  - Split HTML deterministically on `<span class="pagenum"><a id="Page_N">`.
  - Extract each `<a id="Footnote_N_N">` note paragraph from the end-of-book
    `Notes:` block and reattach it deterministically to the bottom of the
    printed page containing its `href="#Footnote_N_N"` anchor (matching the
    original 1871 printed page layout).
  - Preserve `<ins class="correction">` diplomatic inner text (`Shultz`,
    `dipthongs`, `preterite`, `Lact’s`), matching the 1871 print verbatim.
  - Convert PG's `[Greek: poiêtai]` placeholder on printed p. 8 to `ποιηται`,
    visually verified against PDF p. 16.
  - Preserve table row structure (`<tr>` → newline, `</td><td>` → `  `),
    paragraph breaks, unwrap intra-paragraph hard line wraps, decode HTML
    entities, replace NBSP with ASCII space, collapse horizontal whitespace,
    and NFC-normalize.
  - Assert zero leftover `<`, `>`, `[Greek:`, or Cyrillic homoglyphs.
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

STRATUM = "L182"
SOURCE = "gutenberg-31273-arawack-brinton-1871"
IA_ID = "arawacklanguageo00brinrich"
IA_URL = f"https://archive.org/details/{IA_ID}"
PDF_URL = f"https://archive.org/download/{IA_ID}/{IA_ID}.pdf"
EXPECTED_PDF_SHA256 = "3495b3174fd100a7442354c2f4de6f87e6e707d402e13d636f5877ed0026d4df"
PG_ID = 31273
PG_URL = f"https://www.gutenberg.org/ebooks/{PG_ID}"
PG_HTML_URL = f"https://www.gutenberg.org/cache/epub/{PG_ID}/pg{PG_ID}-images.html"
EXPECTED_PG_HTML_SHA256 = "1308f7ae53bb26233afec170511d1fc2485c68b051008e9aa9e192da60fe6f30"

# (pdf_page, printed_page): pp. 1-8 (language overview, phonetics, nouns,
# genders, pronouns, adjectives, numerals, verbs, conjugations, negation,
# composition, syntax) + pp. 12-14 (Arawak/Taíno comparative vocabulary).
PAGES: list[tuple[int, int]] = [
    (9, 1),
    (10, 2),
    (11, 3),
    (12, 4),
    (13, 5),
    (14, 6),
    (15, 7),
    (16, 8),
    (20, 12),
    (21, 13),
    (22, 14),
]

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
    # Convert visually verified Greek placeholder on printed p. 8.
    s = s.replace("[Greek: poiêtai]", "ποιηται")
    # Drop editorial correction anchors while keeping diplomatic inner text.
    s = re.sub(r'<a[^>]*id="corr\d+"[^>]*></a>', "", s, flags=re.I)
    s = re.sub(r'<ins\s+class="correction"[^>]*>(.*?)</ins>', r"\1", s, flags=re.S | re.I)
    # Remove horizontal rules and ornamental spans.
    s = re.sub(r"<hr[^>]*>", "\n", s, flags=re.I)
    # Preserve table rows and column separation.
    s = re.sub(r"</td>\s*<td[^>]*>", "\t", s, flags=re.I)
    s = re.sub(r"</tr>", "\n", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    # Block breaks.
    s = re.sub(r"</(?:p|div|h[1-6]|li|blockquote|table)>", "\n", s, flags=re.I)
    # Remove remaining HTML tags.
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = s.replace("\u00a0", " ")
    # Clean per-line whitespace and collapse blank lines.
    lines: list[str] = []
    for raw_line in s.split("\n"):
        # Collapse spaces around tabs inside paradigm rows.
        if "\t" in raw_line:
            cols = [re.sub(r"\s+", " ", c).strip() for c in raw_line.split("\t")]
            line = "  ".join(c for c in cols if c)
        else:
            line = re.sub(r"\s+", " ", raw_line).strip()
        if line:
            lines.append(line)
    text = "\n".join(lines)
    text = unicodedata.normalize("NFC", text)
    assert "<" not in text and ">" not in text, f"Leftover angle bracket: {text[:200]}"
    assert "[Greek:" not in text, f"Leftover Greek placeholder: {text[:200]}"
    for ch in text:
        name = unicodedata.name(ch, "")
        if "CYRILLIC" in name:
            raise AssertionError(f"Unexpected Cyrillic char U+{ord(ch):04X} ({name})")
    return text


def parse_footnotes(raw_html: str) -> dict[int, str]:
    notes: dict[int, str] = {}
    for m in re.finditer(
        r'<p>\s*<a[^>]*id="Footnote_(\d+)_\1"[^>]*>.*?</a>(.*?)</p>',
        raw_html,
        flags=re.S | re.I,
    ):
        num = int(m.group(1))
        body_html = m.group(2)
        notes[num] = f"{num} " + clean_html_fragment(body_html)
    return notes


def parse_pg_pages(raw_html: str) -> dict[int, str]:
    footnotes = parse_footnotes(raw_html)
    parts = re.split(
        r'<span class="pagenum"[^>]*>\s*<a id="Page_(\d+)"[^>]*>.*?</span>',
        raw_html,
        flags=re.S,
    )
    pages: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        pg = int(parts[i])
        body = parts[i + 1]
        if pg == 18:
            body = re.split(r"<(?:p|h\d)[^>]*>\s*Notes:\s*</(?:p|h\d)>", body, maxsplit=1, flags=re.I)[0]
        # Find footnote anchors referenced on this printed page (in order).
        fn_nums = [int(x) for x in re.findall(r'href="#Footnote_(\d+)_\1"', body)]
        # Deduplicate preserving order.
        seen: set[int] = set()
        ordered_fns: list[int] = []
        for n in fn_nums:
            if n not in seen:
                seen.add(n)
                ordered_fns.append(n)
        page_text = clean_html_fragment(body)
        if ordered_fns:
            fn_lines = [footnotes[n] for n in ordered_fns if n in footnotes]
            if fn_lines:
                page_text = page_text + "\n" + "\n".join(fn_lines)
        pages[pg] = page_text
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
        "Daniel G. Brinton, M.D., The Arawack Language of Guiana in its "
        "Linguistic and Ethnological Relations (Philadelphia: McCalla & Stavely, "
        "1871; Transactions of the American Philosophical Society; University of "
        "California Libraries / Internet Archive arawacklanguageo00brinrich)"
    )
    convention = (
        "Project Gutenberg eBook #31273 HTML transcription split on Page_N anchors "
        "with footnotes reattached deterministically to their original printed "
        "pages; mechanical layout stripping only (table row/column formatting, "
        "HTML entities decoded, NBSP normalized, NFC-normalized). Preserves "
        "diplomatic readings inside <ins class='correction'> and converts PG's "
        "[Greek: poiêtai] placeholder on p. 8 to Greek ποιηται (visually "
        "verified against PDF p. 16)."
    )
    licence = (
        "1871 Philadelphia imprint (public domain; Internet Archive "
        "NOT_IN_COPYRIGHT) and Project Gutenberg eBook #31273 (public domain in the USA)"
    )
    contamination = (
        "Public University of California / Internet Archive 1871 imprint scan and "
        "Project Gutenberg eBook #31273 transcription. See L182-churro-audit.json."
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
            "era": "1871",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": "19th-century printed linguistic grammar, paradigms, and comparative vocabulary (Arawak/Lokono and Taíno with English glosses)",
            "language": "Arawak (Lokono)",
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
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-arawak-brinton-1871",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
