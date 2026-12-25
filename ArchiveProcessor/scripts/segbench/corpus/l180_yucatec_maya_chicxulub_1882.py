#!/usr/bin/env python3
"""Stage L180: The Chronicle of Chac Xulub Chen (Chicxulub), by Nakuk Pech (Brinton 1882).

Source:
  Daniel G. Brinton, M.D. (ed.), *The Maya Chronicles* (Philadelphia: D. G.
  Brinton, 1882; *Library of Aboriginal American Literature*, No. I; Getty
  Research Institute copy; Internet Archive `mayachronicles00briniala`,
  `NOT_IN_COPYRIGHT`), section V: *The Chronicle of Chac Xulub Chen, by Nakuk
  Pech, 1562* — Yucatec Maya text, printed pp. 193–214 (PDF pp. 201–222).

Language:
  Yucatec Maya (Mayan family; ISO 639-3 `yua`, Glottolog `yuca1254`), with
  scattered 16th-century Spanish loanwords/titles. Distinct medium and era
  from L157 (1643–1788 handwritten Xiu family papers) and L81 (1847–1857
  handwritten Caste War correspondence): first **printed** Yucatec Maya
  stratum in ArchiveOCRBench. Preserves authentic colonial Yucatec Maya
  orthographic characters `ɔ` (U+0254) / `Ɔ` (U+0186) and `ħ` (U+0127) /
  `Ħ` (U+0126).

Truth:
  Project Gutenberg eBook #20205 (`pg20205-images.html`, SHA-256 pinned),
  human-proofread from the 1882 printed edition with explicit `<span
  class="pagenum">` page boundaries. Kept conservatively at Tier 2
  (`external-human-unreviewed`).

Mechanical transforms:
  - Split HTML deterministically on `<span class="pagenum"><a id="Page_N">`.
  - Strip editorial `<span class="notes">...</span>` cross-reference buttons
    (not on the printed page), `<a class="fnanchor">...</a>` footnote callout
    links, empty anchors, `<hr>`/`div.bt` ornamental rules.
  - Preserve paragraph breaks (`</p>`, `</div>`, `</hN>`, `<br>`), unwrap
    intra-paragraph hard line wraps, decode HTML entities, replace NBSP with
    ASCII space, collapse horizontal whitespace, NFC-normalize.
  - Preserve `<ins class="correction">` diplomatic inner text (the single
    occurrence on p. 198, `yahaubiI`, matches the printed scan verbatim).
  - Assert zero leftover `<`, `>`, or Greek/Cyrillic homoglyphs.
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

STRATUM = "L180"
SOURCE = "gutenberg-20205-yucatec-maya-chicxulub-1882"
IA_ID = "mayachronicles00briniala"
IA_URL = f"https://archive.org/details/{IA_ID}"
PDF_URL = f"https://archive.org/download/{IA_ID}/{IA_ID}.pdf"
EXPECTED_PDF_SHA256 = "666a1909cb974b7792a4152209832548f9705844065cb5f10eb9384a632ddc71"
PG_ID = 20205
PG_URL = f"https://www.gutenberg.org/ebooks/{PG_ID}"
PG_HTML_URL = f"https://www.gutenberg.org/cache/epub/{PG_ID}/pg{PG_ID}-images.html"
EXPECTED_PG_HTML_SHA256 = "b9b95314af306bcb5e93c11f0b472ab6bafc4e57a1a60e41a48104fe3646e424"
USER_AGENT = "ArchiveOCRBench/1.0 (https://github.com/charlesapetersen/Archive-Lab; research)"

# Printed pp. 193–214 -> PDF pp. 201–222 (exact offset: pdf = printed + 8).
PDF_OFFSET = 8
PAGES: list[tuple[int, int]] = [(p + PDF_OFFSET, p) for p in range(193, 215)]


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def fetch_file(url: str, dest: pathlib.Path, expected_sha256: str) -> None:
    if dest.exists() and sha256_file(dest) == expected_sha256:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = resp.read()
    digest = sha256_bytes(data)
    if digest != expected_sha256:
        raise ValueError(f"SHA-256 mismatch for {dest.name}: {digest} != {expected_sha256}")
    dest.write_bytes(data)


def parse_pg_pages(raw_html: str) -> dict[int, str]:
    parts = re.split(
        r'<span\s+class="pagenum">\s*<a\s+id="Page_([^"]+)"[^>]*>.*?</a>\s*</span>',
        raw_html,
        flags=re.S,
    )
    pages: dict[int, str] = {}
    for i in range(1, len(parts), 2):
        pid = parts[i]
        if not pid.isdigit():
            continue
        pnum = int(pid)
        if pnum < 193 or pnum > 214:
            continue
        frag = parts[i + 1]
        # Drop Project Gutenberg editorial navigation/notes links & footnote callouts.
        s = re.sub(r'<span\s+class="notes">.*?</span>', "", frag, flags=re.S | re.I)
        s = re.sub(r'<a\s+id="FNanchor_[^"]*"></a>', "", s, flags=re.I)
        s = re.sub(r'<a\s+class="fnanchor[^"]*"[^>]*>.*?</a>', "", s, flags=re.S | re.I)
        s = re.sub(r'<a\s+id="[^"]*"></a>', "", s, flags=re.I)
        s = re.sub(r"<hr[^>]*>", "", s, flags=re.I)
        s = re.sub(r'<div\s+class="bt[^"]*"[^>]*>.*?</div>', "", s, flags=re.S | re.I)

        # Preserve paragraph boundaries while unwrapping intra-paragraph source wraps.
        s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
        s = re.sub(r"</p>|</div>|</h\d>", "\n\n", s, flags=re.I)
        s = re.sub(r"<[^>]+>", "", s)
        s = html.unescape(s).replace("\xa0", " ")

        paras: list[str] = []
        for block in re.split(r"\n\s*\n", s):
            collapsed = re.sub(r"\s+", " ", block).strip()
            if collapsed:
                paras.append(collapsed)

        out = unicodedata.normalize("NFC", "\n".join(paras)) + "\n"
        for bad in ("<", ">"):
            if bad in out:
                raise ValueError(f"Leftover markup {bad!r} on printed p. {pnum}:\n{out[:400]}")
        for ch in out:
            cp = ord(ch)
            if (0x0370 <= cp <= 0x03FF) or (0x0400 <= cp <= 0x04FF):
                raise ValueError(
                    f"Unexpected Greek/Cyrillic homoglyph U+{cp:04X} ({ch!r}) on p. {pnum}"
                )
        pages[pnum] = out
    return pages


def render_page_png(pdf_path: pathlib.Path, pdf_page: int, out_png: pathlib.Path) -> None:
    if out_png.exists():
        return
    out_png.parent.mkdir(parents=True, exist_ok=True)
    prefix = out_png.with_suffix("")
    subprocess.run(
        [
            "pdftoppm",
            "-png",
            "-r",
            "200",
            "-singlefile",
            "-f",
            str(pdf_page),
            "-l",
            str(pdf_page),
            str(pdf_path),
            str(prefix),
        ],
        check=True,
    )


def png_dimensions(path: pathlib.Path) -> tuple[int, int]:
    out = subprocess.check_output(
        ["sips", "-g", "pixelWidth", "-g", "pixelHeight", str(path)], text=True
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

    # Allow reusing pre-downloaded files directly in work_dir too.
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
        "Daniel G. Brinton, M.D. (ed.), The Maya Chronicles (Philadelphia: D. G. "
        "Brinton, 1882; Library of Aboriginal American Literature, No. I; section V: "
        "The Chronicle of Chac Xulub Chen, by Nakuk Pech, 1562; Getty Research "
        "Institute / Internet Archive mayachronicles00briniala)"
    )
    convention = (
        "Project Gutenberg eBook #20205 HTML transcription split on Page_N anchors "
        "with mechanical layout stripping only (editorial Notes links, footnote "
        "callout markers, and ornamental rules removed; intra-paragraph wraps "
        "unwrapped; entities decoded; NBSP normalized; NFC-normalized). Preserves "
        "colonial Yucatec Maya reversed-c (ɔ/Ɔ) and barred-h (ħ/Ħ) and diplomatic "
        "readings (incl. p. 198 yahaubiI)."
    )
    licence = (
        "1882 Philadelphia imprint (public domain; Internet Archive "
        "NOT_IN_COPYRIGHT) and Project Gutenberg eBook #20205 (public domain in the USA)"
    )
    contamination = (
        "Public Getty Research Institute / Internet Archive 1882 imprint scan and "
        "Project Gutenberg eBook #20205 transcription. See L180-churro-audit.json."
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
            "era": "1882",
            "gt_origin": "external-human-unreviewed",
            "height": h,
            "image_sha256": sha256_file(png_path),
            "image_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "item_url": f"{IA_URL}/page/n{pdf_page - 1}/mode/1up",
            "kind": "late 19th-century printed Indigenous historical chronicle (Yucatec Maya with colonial orthography)",
            "language": "Yucatec Maya",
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
        "rev_c_count": sum(
            (pg_pages[p].count("ɔ") + pg_pages[p].count("Ɔ")) for _, p in PAGES
        ),
        "bar_h_count": sum(
            (pg_pages[p].count("ħ") + pg_pages[p].count("Ħ")) for _, p in PAGES
        ),
        "source_pairs_sha256": sha256_file(sp_path),
        "draw_digest": draw_digest,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--work-dir",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/w52-mayachron",
    )
    ap.add_argument("--out-dir", type=pathlib.Path, required=True)
    args = ap.parse_args()
    summary = stage(args.work_dir, args.out_dir)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
