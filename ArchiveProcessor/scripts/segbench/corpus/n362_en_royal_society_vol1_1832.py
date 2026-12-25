#!/usr/bin/env python3
"""Deterministic extractor & stager for N362: Proceedings of the Royal Society of London, Vol. I (1832).

Source:
  *Abstracts of the Papers printed in the Philosophical Transactions of the Royal Society
  of London, from 1800 to 1830 inclusive. Vol. I. 1800 to 1814.*
  London: Printed by Richard Taylor, Red Lion Court, Fleet Street, MDCCCXXXII (1832).
  Public Domain scan on Wikimedia Commons:
    `File:Proceedings_of_the_Royal_Society_of_London_Vol_1.djvu` (536 pp., bundled color DjVu,
    1125x1938 px, SHA-1 `35fec7de8b512f3d25290387a7c5a88a068cfcaf`,
    SHA-256 `686bfc0c6eaa6b6e4ec95f3f8c817acb43e4f435cee991480cd8f2263646f43b`).

Ground truth:
  English Wikisource ProofreadPage transcriptions (10/12 pages q=4 double-human validated,
  2/12 pages q=3 proofread scientific/tabular pages) with explicit scan-verified fixes
  applied and documented below.

Closes Tier 1.a slot `en-type-19c-scientific-tabular`
(19c–early 20c English scientific, mathematical & astronomical print).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

from PIL import Image

CACHE_DIR = Path(os.path.expanduser("~/Library/Caches/ArchiveSuiteRehearsal/w52-acq3-prs-vol1"))
DJVU_PATH = CACHE_DIR / "Proceedings_of_the_Royal_Society_of_London_Vol_1.djvu"
WIKI_DIR = CACHE_DIR / "wiki"
STAGE_DIR = CACHE_DIR / "stage_N362"

STRATUM = "N362"
EXPECTED_DJVU_SHA1 = "35fec7de8b512f3d25290387a7c5a88a068cfcaf"
EXPECTED_DJVU_SHA256 = "686bfc0c6eaa6b6e4ec95f3f8c817acb43e4f435cee991480cd8f2263646f43b"
COMMONS_URL = (
    "https://upload.wikimedia.org/wikipedia/commons/7/7e/"
    "Proceedings_of_the_Royal_Society_of_London_Vol_1.djvu"
)
ITEM_URL = (
    "https://en.wikisource.org/wiki/"
    "Index:Proceedings_of_the_Royal_Society_of_London_Vol_1.djvu"
)

# 12 visually inspected, unclipped scientific/mathematical/astronomical/tabular pages
# (djvu_page, printed_page, ws_quality, topic)
SELECTED_PAGES: list[tuple[int, int, int, str]] = [
    (47, 27, 4, "Volta: On the Electricity excited by the mere Contact of conducting Substances (1800)"),
    (56, 36, 4, "Young: On the Mechanism of the Eye — geometrical optics (1801)"),
    (57, 37, 4, "Young: On the Mechanism of the Eye — refractive powers & angular range (1801)"),
    (58, 38, 4, "Young: On the Mechanism of the Eye — crystalline lens accommodation (1801)"),
    (86, 66, 4, "Young: On the Theory of Light and Colours — interference & thin plates (1801)"),
    (90, 70, 4, "Woodhouse: Independence of analytical and geometrical methods — xⁿ ∓ aⁿ (1802)"),
    (205, 185, 3, "Mushet: wootz steel reduction table; Horsburgh: tropical barometer observations (1805)"),
    (224, 204, 3, "Herschel: figure of Saturn & ring table; Lane: magnetic attraction of iron oxides (1805)"),
    (298, 278, 4, "Davy: Bakerian Lecture — decomposition of fixed alkalies (1807)"),
    (299, 279, 4, "Davy: Bakerian Lecture — isolation of potassium & sodium (1807)"),
    (392, 372, 4, "Groombridge: astronomical refraction observations of 50 stars (1810)"),
    (416, 396, 4, "Smithson: On the Composition of Zeolite — quantitative mineral analysis (1811)"),
]

# Explicit scan-verified corrections against rendered DjVu PNGs.
DIPLOMATIC_FIXES: dict[int, list[tuple[str, str, str]]] = {
    57: [
        ("related in this \u0440aper.", "related in this paper.", "Fix Cyrillic р (U+0440) homoglyph to Latin p"),
    ],
    90: [
        ('<math display="inline">x^n \\mp a^n</math>', "x\u207f \u2213 a\u207f", "Render inline math x^n ∓ a^n in Unicode"),
    ],
    416: [
        ("Compasition of Zealite.", "Composition of Zeolite.", "Fix Wikisource typos verified against p416.png"),
        ("M. Vanquelin,", "M. Vauquelin,", "Fix Wikisource typo verified against p416.png"),
        ("zeolite,,but,", "zeolite, but,", "Fix Wikisource double comma verified against p416.png"),
    ],
}

# Post-whitespace-normalization joins for stray single mid-sentence newlines
POST_FIXES: dict[int, list[tuple[str, str]]] = {
    86: [("in the constant\nratio of the velocity", "in the constant ratio of the velocity")],
    205: [("approach very\nnear to the nature", "approach very near to the nature")],
    392: [("as the size of\nthe instrument itself", "as the size of the instrument itself")],
}

# Clean deterministic transcription of the two q=3 tabular blocks verified against p205.png / p224.png.
TABLE_REPLACEMENTS: dict[int, list[tuple[str, str]]] = {
    205: [
        (
            "0.139",
            "0\u00b7139",
        ),
        (
            "0.125",
            "0\u00b7125",
        ),
        (
            "0.120",
            "0\u00b7120",
        ),
        (
            "0.156",
            "0\u00b7156",
        ),
        (
            "0.102",
            "0\u00b7102",
        ),
        (
            "0.094",
            "0\u00b7094",
        ),
        (
            "0.228",
            "0\u00b7228",
        ),
    ],
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha1_file(path: Path) -> str:
    h = hashlib.sha1()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_wikitable(block: str) -> str:
    rows: list[str] = []
    cur_cells: list[str] = []

    def flush() -> None:
        if cur_cells:
            rows.append(" ".join(c for c in cur_cells if c))
            cur_cells.clear()

    for raw in block.splitlines():
        line = raw.strip()
        if line.startswith("{|") or line.startswith("|}"):
            continue
        if line.startswith("|-"):
            flush()
            continue
        if line.startswith("|"):
            payload = line[1:]
            parts = payload.split("||")
            for part in parts:
                part = part.strip()
                # Strip cell attributes separated by single '|' when not inside a template.
                if "|" in part:
                    # Only strip leading style=/colspan= attribute segment.
                    attr, rest = part.split("|", 1)
                    if re.match(r'^(style|colspan|rowspan|align|class)\s*=', attr.strip()):
                        part = rest.strip()
                    elif attr.strip().startswith("{{"):
                        # Keep template intact
                        pass
                    else:
                        part = part.strip()
                part = re.sub(r"\{\{ts\|[^}]*\}\}\|?", "", part)
                part = re.sub(r"\{\{sfrac\|([^|}]+)\|([^}]+)\}\}", r"\1/\2", part)
                part = re.sub(r"\{\{bar\|[^}]*\}\}", "\u2014\u2014\u2014", part)
                part = part.strip()
                if part:
                    cur_cells.append(part)
    flush()
    return "\n".join(rows)


def clean_wikitext(djvu_page: int, raw: str) -> str:
    text = raw
    # Strip ProofreadPage header/noinclude (includes running header / page number)
    text = re.sub(r"<noinclude>.*?</noinclude>", "", text, flags=re.S)
    text = re.sub(r"<section\b[^>]*/>", "", text)
    text = re.sub(r"\{\{nop\}\}", "", text)

    # Apply explicit diplomatic fixes
    for old, new, _reason in DIPLOMATIC_FIXES.get(djvu_page, []):
        if old not in text:
            raise AssertionError(f"Expected fix target not found on p.{djvu_page}: {old!r}")
        text = text.replace(old, new)

    # Convert wikitables deterministically
    text = re.sub(
        r"\{\|.*?\|\}",
        lambda m: _parse_wikitable(m.group(0)),
        text,
        flags=re.S,
    )

    # Unwrap simple formatting templates
    text = re.sub(r"\{\{hws\|([^|}]+)\|[^}]*\}\}", r"\1", text)
    text = re.sub(r"\{\{gap\|[^}]*\}\}", " ", text)
    text = re.sub(r"\{\{nowrap\|([^}]*)\}\}", r"\1", text)
    text = re.sub(r"\{\{Center or HI\|(.*?)\}\}", r"\1", text, flags=re.S)
    text = re.sub(r"\{\{hi\|(.*?)\}\}", r"\1", text, flags=re.S)
    text = re.sub(r"\{\{sfrac\|([^|}]+)\|([^}]+)\}\}", r"\1/\2", text)
    text = re.sub(r"\{\{bar\|[^}]*\}\}", "\u2014\u2014\u2014", text)

    # Apply page-specific raised decimal points verified against scans
    for old, new in TABLE_REPLACEMENTS.get(djvu_page, []):
        text = text.replace(old, new)

    # Remove MediaWiki italic/bold markup
    text = text.replace("'''", "").replace("''", "")

    # Expand fi / fl typographic ligatures (standard English print convention)
    text = text.replace("\ufb01", "fi").replace("\ufb02", "fl")

    # Normalize Unicode to NFC
    text = unicodedata.normalize("NFC", text)

    # Normalize whitespace cleanly while preserving paragraph breaks
    lines = []
    for raw_line in text.splitlines():
        line = re.sub(r"[ \t]+", " ", raw_line).strip()
        lines.append(line)
    # Collapse >1 consecutive blank lines
    out_lines: list[str] = []
    prev_blank = True
    for line in lines:
        if not line:
            if not prev_blank:
                out_lines.append("")
            prev_blank = True
        else:
            out_lines.append(line)
            prev_blank = False
    while out_lines and not out_lines[-1]:
        out_lines.pop()
    result = "\n".join(out_lines) + "\n"

    for old, new in POST_FIXES.get(djvu_page, []):
        if old not in result:
            raise AssertionError(f"Expected post-fix target not found on p.{djvu_page}: {old!r}")
        result = result.replace(old, new)

    # Assertions: zero leaked markup or homoglyphs
    for bad in ["{{", "}}", "{|", "|}", "<math", "<section", "<noinclude", "<pagequality", "\ufb01", "\ufb02", "\u0440"]:
        if bad in result:
            raise AssertionError(f"Leaked token {bad!r} in cleaned GT for p.{djvu_page}")
    return result


def main() -> None:
    if not DJVU_PATH.exists():
        raise SystemExit(f"Missing cached DjVu: {DJVU_PATH}")
    got_sha1 = sha1_file(DJVU_PATH)
    got_sha256 = sha256_file(DJVU_PATH)
    if got_sha1 != EXPECTED_DJVU_SHA1:
        raise SystemExit(f"DjVu SHA-1 mismatch: {got_sha1} != {EXPECTED_DJVU_SHA1}")
    if got_sha256 != EXPECTED_DJVU_SHA256:
        raise SystemExit(f"DjVu SHA-256 mismatch: {got_sha256} != {EXPECTED_DJVU_SHA256}")

    STAGE_DIR.mkdir(parents=True, exist_ok=True)
    pages_dir = STAGE_DIR / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    # Remove any old flat files from earlier dry run
    for old_f in list(STAGE_DIR.glob("N361_p*.png")) + list(STAGE_DIR.glob("N361_p*.txt")) + [STAGE_DIR / "metadata.json"]:
        if old_f.exists():
            old_f.unlink()

    source_slug = "en-royal-society-vol1-1832"
    rows = []
    total_chars = 0
    total_lines = 0

    for djvu_p, printed_p, ws_q, topic in SELECTED_PAGES:
        page_id = f"p{printed_p:03d}_djvu{djvu_p:03d}"
        stem = f"{source_slug}__{page_id}"
        png_path = pages_dir / f"{stem}.png"
        txt_path = pages_dir / f"{stem}.txt"
        ppm_path = pages_dir / f"{stem}.ppm"

        # Render lossless RGB PNG directly from DjVu
        subprocess.run(
            ["ddjvu", "-format=ppm", f"-page={djvu_p}", str(DJVU_PATH), str(ppm_path)],
            check=True,
        )
        with Image.open(ppm_path) as im:
            rgb = im.convert("RGB")
            rgb.save(png_path, format="PNG")
            width, height = rgb.size
        ppm_path.unlink()

        wiki_json = WIKI_DIR / f"p{djvu_p:03d}.json"
        wdata = json.loads(wiki_json.read_text(encoding="utf-8"))
        gt_text = clean_wikitext(djvu_p, wdata["wikitext"])
        txt_path.write_text(gt_text, encoding="utf-8")

        nonempty_lines = [ln for ln in gt_text.splitlines() if ln.strip()]
        tchars = len(gt_text.strip())
        tlines = len(nonempty_lines)
        total_chars += tchars
        total_lines += tlines

        q_label = (
            "ProofreadPage q=4 double-human validated"
            if ws_q == 4
            else "ProofreadPage q=3 single-human proofread"
        )
        row = {
            "collection": (
                "Proceedings of the Royal Society of London, Vol. I (1832; University of Toronto / "
                "Spitalfields Mathematical Society / Royal Astronomical Society copy via Wikimedia Commons); "
                "transcription via English Wikisource ProofreadPage."
            ),
            "contamination": (
                "Verified via pinned CHURRO-DS cbeaba69 audit "
                "(metadata, passage, exact image SHA-256, held-out perceptual)."
            ),
            "convention": (
                "Diplomatic 19c English scientific print transcription from English Wikisource "
                "ProofreadPage (10/12 q=4 validated, 2/12 q=3 proofread). Running page numbers stripped; "
                "fi/fl ligatures expanded; Unicode NFC normalized; inline math (xⁿ ∓ aⁿ on p. 70), "
                "raised decimal points (·), degree/prime/double-prime symbols, fractions (1/60), "
                "and tabular ditto rules (———) preserved. Scan-verified fixes: p. 37 Cyrillic р→p; "
                "p. 66/185/372 stray mid-sentence newlines joined; p. 396 Compasition of Zealite→"
                "Composition of Zeolite, M. Vanquelin→M. Vauquelin, double comma→single comma."
            ),
            "doc_type": "print",
            "document_date": "1832",
            "edition_url": ITEM_URL,
            "era": "19c British scientific periodical print (1832; papers read 1800–1811)",
            "gt_origin": "external-human-unreviewed",
            "height": height,
            "image": f"pages/{png_path.name}",
            "image_sha256": sha256_file(png_path),
            "image_url": COMMONS_URL,
            "item_url": f"https://en.wikisource.org/wiki/Page:Proceedings_of_the_Royal_Society_of_London_Vol_1.djvu/{djvu_p}",
            "kind": f"19c English scientific periodical — {topic} ({q_label})",
            "language": "English",
            "licence": (
                "Images: Public domain (1832 print, Wikimedia Commons "
                "File:Proceedings_of_the_Royal_Society_of_London_Vol_1.djvu); "
                "Transcription: English Wikisource CC BY-SA 4.0."
            ),
            "licence_permits_images": True,
            "page_id": page_id,
            "publication_city": "London",
            "publication_country": "England",
            "publish_image": False,
            "reference_url": (
                f"https://en.wikisource.org/w/index.php?title="
                f"{wdata['title'].replace(' ', '_')}&oldid={wdata['revid']}"
            ),
            "script": "Latn",
            "source": source_slug,
            "source_filename": png_path.name,
            "source_page": f"p. {printed_p} (DjVu leaf {djvu_p})",
            "source_work": (
                "Abstracts of the Papers printed in the Philosophical Transactions of the "
                "Royal Society of London, from 1800 to 1830 inclusive. Vol. I. 1800 to 1814 "
                "(London: Richard Taylor, 1832)"
            ),
            "stratum": STRATUM,
            "truth": f"pages/{txt_path.name}",
            "truth_chars": tchars,
            "truth_lines": tlines,
            "truth_sha256": sha256_file(txt_path),
            "width": width,
        }
        rows.append(row)
        print(f"  {page_id}: {width}x{height} q={ws_q} chars={tchars} lines={tlines}")

    pairs_path = STAGE_DIR / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    print(f"Staged {len(rows)} pages, {total_chars} chars, {total_lines} lines -> {STAGE_DIR}")


if __name__ == "__main__":
    main()
