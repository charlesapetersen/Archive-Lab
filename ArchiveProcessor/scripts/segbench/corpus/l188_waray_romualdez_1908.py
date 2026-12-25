#!/usr/bin/env python3
"""Stage L188: Notes on Bisayan Rhetoric, Poetics, Prose & Songs (Romuáldez, 1908).

Source:
  Norberto Romuáldez y López, *A Bisayan Grammar and Notes on Bisayan Rhetoric
  and Poetics and Filipino Dialectology* (Tacloban: "Pag Pahayag" Co., 1908;
  Internet Archive `bisayangrammarno00romurich`, University of California
  Libraries, public domain), printed pp. 117–127 (PDF pp. 135–145).

Language:
  Waray-Waray / Samar-Leyte Bisayan (ISO 639-3 `war`, Glottolog `wara1300`),
  authentic 1908 provincial Philippine printing with English rhetorical/poetic
  commentary (pp. 117–124) and three full two-column pages of pure Waray-Waray
  moral, philosophic, love, and sundry songs/poetry (pp. 125–127). First
  Waray-Waray stratum in ArchiveOCRBench. Preserves authentic 1908 orthography
  (including combining tilde `g̃` / `ñ` encoding the printer's improvised
  overbar/macron for the velar nasal `ng`).

Truth:
  Project Gutenberg eBook #69603 (`pg69603-images.html`, SHA-256 pinned),
  human-proofread by the Online Distributed Proofreading Team (PGDP) directly
  from Internet Archive `bisayangrammarno00romurich` with explicit `<span
  class="pageNum" id="pbN">` page boundaries. Kept conservatively at Tier 2
  (`external-human-unreviewed`).

Mechanical transforms & visually verified adjustments:
  - Split HTML deterministically on `<span class="pageNum" id="pbN">`.
  - Restore `<span class="corr">` tags to their original printed source
    readings (`hastned`, `Hyberbole`, `some other`, `verses`, `SONG`, `song`,
    and drop the editorial period added on p. 125).
  - Strip `[ Contents ]` navigation spans added by Project Gutenberg.
  - Normalize superscript footnote reference links on p. 127 to `(*)` and
    append the matching printed footnote line extracted deterministically from
    the top of the `pb128` fragment.
  - Fix seven visually verified Project Gutenberg typos on printed p. 124
    (PDF p. 142) against the 1908 scan: `sy11ab1es` -> `syllables`,
    `paglacát nime` -> `paglacát nimo`, `babayuán` -> `babayaán`,
    `pag-ilsipon` -> `pag-tisipon`, `siyam ka botan.` -> `siyam ka bolan`,
    `nanay riyán.` -> `nanay tiyán.`, `katokao,` -> `katokso,`.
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

STRATUM = "L188"
SOURCE = "gutenberg-69603-waray-romualdez-1908"
IA_ID = "bisayangrammarno00romurich"
IA_URL = f"https://archive.org/details/{IA_ID}"
PDF_URL = f"https://archive.org/download/{IA_ID}/{IA_ID}.pdf"
EXPECTED_PDF_SHA256 = "e36638c9691b526957eded4b047f35b77fdb15ce0a56b8c854e0bd317bbd8959"
PG_ID = 69603
PG_URL = f"https://www.gutenberg.org/ebooks/{PG_ID}"
PG_HTML_URL = f"https://www.gutenberg.org/cache/epub/{PG_ID}/pg{PG_ID}-images.html"
EXPECTED_PG_HTML_SHA256 = "29d16eab67282fdbbfa7e8a4dcd57c64404e2c9f7bef27c4b8dd10b41cda9f42"

# (pdf_page, printed_page): exact offset is PDF page = printed page + 18.
PAGES: list[tuple[int, int]] = [(printed + 18, printed) for printed in range(117, 128)]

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


def restore_corr_spans(fragment: str) -> str:
    def repl(m: re.Match[str]) -> str:
        attrs = m.group(1)
        inner = m.group(2)
        tm = re.search(r'title="([^"]+)"', attrs)
        if not tm:
            return inner
        t = tm.group(1)
        if t == "Not in source":
            return ""
        fm = re.search(r"(?:from|Source):\s*(.+)$", t)
        if fm:
            return fm.group(1)
        return inner

    return re.sub(r'<span class="corr"([^>]*)>(.*?)</span>', repl, fragment, flags=re.S)


def clean_html_fragment(fragment: str) -> str:
    s = fragment.replace("\r\n", "\n").replace("\r", "\n")
    s = restore_corr_spans(s)
    s = re.sub(r'<span class="pageNum">.*?</span>', "", s, flags=re.S)
    s = re.sub(r'<a[^>]*class="noteref"[^>]*>.*?</a>', " (*)", s, flags=re.S)
    s = re.sub(r"<hr[^>]*>", "\n", s, flags=re.I)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"</t[hd]>\s*<t[hd][^>]*>", "  ", s, flags=re.I)
    s = re.sub(r"</tr>", "\n", s, flags=re.I)
    s = re.sub(r"</(p|div|h[1-6]|li|tr|table|tbody|thead|blockquote)>", "\n", s, flags=re.I)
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
        r'<span class="pageNum" id="pb(\d+)"[^>]*>.*?</span>',
        html_text,
        flags=re.S,
    )
    if len(parts) < 3:
        raise RuntimeError("Could not split PG HTML on pbN anchors")

    wanted = {printed for _, printed in PAGES}
    raw_pages: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        pg = int(parts[i])
        if pg in wanted or pg == 128:
            raw_pages[pg] = parts[i + 1]

    missing = sorted(wanted - set(raw_pages))
    if missing:
        raise RuntimeError(f"Missing PG pages: {missing}")

    pages = {pg: clean_html_fragment(raw_pages[pg]) for pg in wanted}

    # Visually verified PG typo fixes on printed p. 124 (PDF p. 142).
    p124_fixes = [
        ("sy11ab1es:", "syllables:"),
        ("an paglacát nime—", "an paglacát nimo—"),
        ("babayuán", "babayaán"),
        ("pag-ilsipon", "pag-tisipon"),
        ("an siyam ka botan.", "an siyam ka bolan"),
        ("nanay riyán.", "nanay tiyán."),
        ("katokao,", "katokso,"),
    ]
    for old, new in p124_fixes:
        assert old in pages[124], f"Expected {old!r} on p. 124"
        pages[124] = pages[124].replace(old, new, 1)

    # Extract the p. 127 footnote placed by PG at the start of pb128.
    p128_lines = clean_html_fragment(raw_pages[128]).splitlines()
    fn_match = [ln for ln in p128_lines if "Derived from the Spanish" in ln and "cantar" in ln]
    assert len(fn_match) == 1, f"Expected p. 127 footnote in pb128, got {fn_match!r}"
    fn_text = re.sub(r"^1\s*", "(*) ", fn_match[0]).replace(" ↑", "").replace(" a b", "").strip()
    pages[127] = pages[127].rstrip() + "\n" + fn_text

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
        "Norberto Romuáldez y López, A Bisayan Grammar and Notes on Bisayan "
        "Rhetoric and Poetics and Filipino Dialectology (Tacloban: \"Pag Pahayag\" "
        "Co., 1908; Internet Archive bisayangrammarno00romurich)"
    )
    convention = (
        "Project Gutenberg eBook #69603 HTML transcription split on pbN anchors "
        "with span.corr tags restored to original 1908 printed readings, "
        "p. 127 footnote extracted from pb128, seven visually verified PG typos "
        "fixed on p. 124 (sy11ab1es/nime/babayuán/pag-ilsipon/botan/riyán/"
        "katokao), navigation links stripped, and NFC-normalized. PG encodes "
        "the printer's improvised overbar/macron on g/n (velar nasal ng) as "
        "combining tilde (U+0303)."
    )
    licence = (
        "1908 Tacloban imprint (public domain; Internet Archive) and "
        "Project Gutenberg eBook #69603 (public domain in the USA)"
    )
    contamination = (
        "Public Internet Archive 1908 imprint scan and Project Gutenberg "
        "eBook #69603 transcription. See L188-churro-audit.json."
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
            "era": "1908",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": (
                "Early 20th-century provincial printed rhetoric, poetics, "
                "epistolary prose, and two-column moral/philosophic/love/sundry "
                "songs (Waray-Waray / Samar-Leyte Bisayan with English commentary)"
            ),
            "language": "Waray-Waray (Bisayan)",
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
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-waray-1908",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
