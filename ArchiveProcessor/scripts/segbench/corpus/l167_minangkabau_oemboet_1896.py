#!/usr/bin/env python3
"""Stage 15 validated Minangkabau (min) prose & pantun pages from Kăbar si Oemboet Moedå (1896).

Source:
  Charles Adriaan van Ophuijsen (ed.), *Kăbar si Oemboet Moedå: Eene Minangkabausche
  Vertelling* (Leiden: P. W. M. Trap, 1896). Public-domain Google Books scan of the
  Koninklijk Instituut voor Taal-, Land- en Volkenkunde (KITLV 0173 2187) copy hosted on
  Wikimedia Commons (`File:Kăbar si Oemboet Moedå.pdf`,
  SHA-256 6f4e63313b82ef93c3642d52fcf1d34bfdc8592484dfdbc58a20b68d91990a41,
  SHA-1 49e8ef59c993c443a3d86c814ab00e2278cb43c7).

Transcription:
  Pinned Minangkabau Wikisource (`min.wikisource.org`) ProofreadPage revisions
  (all 15 pages validated at quality level 4 by human contributors).

Extraction is deterministic:
  - strips `<noinclude>` proofread tags and printed page numbers;
  - strips `[[Category:...]]`;
  - unwraps simple formatting templates (`{{c|...}}`, `{{block center|...}}`,
    `{{block left|...}}`, `{{Nodent|...}}`, `{{ppoem|...}}`);
  - strips HTML formatting tags (`<big>`, `<poem>`, etc.);
  - strips leading `:` verse indentation markers;
  - removes spaces inserted before `, . ; : ! ?` and inside `„...“` / apostrophes;
  - normalizes output to Unicode NFC.

Known upstream convention (documented, not silently altered):
  The printed edition marks glottal stops with a raised hamzah-like hook (`ˁ`);
  the `min.wikisource.org` proofreaders systematically omitted that glyph while
  preserving Van Ophuijsen's vowel diacritics (`ă`, `å`, `ä`, `ï`).
"""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile
import unicodedata

import extension_manifest as E

STRATUM = "L167"
SOURCE = "min-wikisource-kabar-si-oemboet-moeda-1896"
PDF_FILENAME = "Kăbar si Oemboet Moedå.pdf"
PDF_LOCAL_NAME = "Kabar_si_Oemboet_Moeda_1896.pdf"
PDF_SHA256 = "6f4e63313b82ef93c3642d52fcf1d34bfdc8592484dfdbc58a20b68d91990a41"
PDF_SHA1 = "49e8ef59c993c443a3d86c814ab00e2278cb43c7"
INDEX_URL = "https://min.wikisource.org/wiki/Buku:K%C4%83bar_si_Oemboet_Moed%C3%A5.pdf"
COMMONS_URL = "https://commons.wikimedia.org/wiki/File:K%C4%83bar_si_Oemboet_Moed%C3%A5.pdf"
RENDER_DPI = 200

# Pinned PDF page numbers -> (book page number, min.wikisource revid, quality level)
PAGES = {
    14: (7, 13813, 4),
    15: (8, 13810, 4),
    16: (9, 13803, 4),
    17: (10, 13796, 4),
    18: (11, 13792, 4),
    19: (12, 13760, 4),
    20: (13, 10966, 4),
    21: (14, 13709, 4),
    22: (15, 13716, 4),
    23: (16, 13719, 4),
    24: (17, 13740, 4),
    25: (18, 13743, 4),
    26: (19, 13746, 4),
    27: (20, 13234, 4),
    28: (21, 13225, 4),
}

FIELDS = {
    "stratum": STRATUM,
    "source": SOURCE,
    "collection": (
        "C. A. van Ophuijsen (ed.), Kăbar si Oemboet Moedå: Eene Minangkabausche Vertelling "
        "(Leiden: P. W. M. Trap, 1896), KITLV 0173 2187"
    ),
    "language": "Minangkabau",
    "script": "Latn",
    "era": "19th century (1896)",
    "publication_country": "Netherlands",
    "kind": "Printed literary epic (kaba) in prose and pantun verse, Van Ophuijsen orthography",
    "licence": (
        "Scan: public domain (1896 Netherlands print, KITLV copy digitized by Google Books, "
        "hosted on Wikimedia Commons). Transcription: Minangkabau Wikisource contributors (CC BY-SA 4.0)."
    ),
    "publish_image": False,
    "item_url": INDEX_URL,
    "edition_url": COMMONS_URL,
    "convention": (
        "Minangkabau letterpress prose and indented pantun verse (PDF pp. 14–28; book pp. 7–21). "
        "Centered printed page numbers excluded; ProofreadPage/formatting templates unwrapped; "
        "leading verse colons removed; spaces before punctuation normalized. "
        "The printed edition uses a raised glottal-stop hook (ˁ) that the min.wikisource.org "
        "proofreaders systematically omitted while keeping Van Ophuijsen vowel diacritics (ă, å, ä, ï). NFC."
    ),
    "contamination": (
        "Public-domain 1896 print digitized by Google Books (KITLV 0173 2187) and validated on "
        "min.wikisource.org (Kategori:Index Validated). No dedicated Minangkabau OCR model found on "
        "Hugging Face. No CHURRO-DS overlap (L167-churro-audit.json)."
    ),
    "gt_origin": "external-human-verified",
    "track": "breadth",
}

TEMPLATE_NAMES = (
    "c",
    "C",
    "block center",
    "block left",
    "Nodent",
    "ppoem",
    "center",
    "right",
    "left",
    "small",
    "smaller",
    "sc",
    "uc",
    "lc",
    "rule",
)
TEMPLATE_RE = re.compile(
    r"\{\{(?:" + "|".join(re.escape(n) for n in TEMPLATE_NAMES) + r")\s*\|([^{}]*)\}\}"
)


def clean_wikitext(wt: str) -> str:
    """Deterministically convert a min.wikisource.org ProofreadPage wikitext to plain text."""
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    text = re.sub(r"\[\[Category:[^\]]*\]\]", "", text, flags=re.I)
    for _ in range(8):
        updated = TEMPLATE_RE.sub(r"\1", text)
        if updated == text:
            break
        text = updated
    if "{{" in text or "}}" in text:
        raise ValueError(f"Unwrapped template residue in wikitext: {text[:200]!r}")
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:big|small|poem|center|div|span|i|b|u|sub|sup)\b[^>]*>", "", text, flags=re.I)
    if "<" in text or ">" in text:
        raise ValueError(f"Unexpected HTML tag residue: {text[:200]!r}")
    lines = []
    for raw in text.splitlines():
        line = re.sub(r"^:+", "", raw)
        line = re.sub(r"\s+", " ", line).strip()
        if line:
            lines.append(line)
    out = "\n".join(lines)
    out = re.sub(r"\s+([,.;:!?])", r"\1", out)
    out = re.sub(r"(„)\s+", r"\1", out)
    out = re.sub(r"\s+(”|\")", r"\1", out)
    out = re.sub(r"([A-Za-zăåäïéè])\s+'(?=\s|[.,;:!?]|$)", r"\1'", out)
    return unicodedata.normalize("NFC", out.strip())


def render_page_bytes(pdf_path: Path, pdf_page: int) -> bytes:
    with tempfile.TemporaryDirectory() as td:
        prefix = Path(td) / "page"
        subprocess.run(
            [
                "pdftoppm",
                "-png",
                "-r",
                str(RENDER_DPI),
                "-f",
                str(pdf_page),
                "-l",
                str(pdf_page),
                "-singlefile",
                str(pdf_path),
                str(prefix),
            ],
            check=True,
        )
        return prefix.with_suffix(".png").read_bytes()


def stage(work_dir: Path, out_dir: Path, *, verify: bool = True):
    pdf_path = work_dir / PDF_LOCAL_NAME
    if not pdf_path.exists():
        raise FileNotFoundError(pdf_path)
    actual_sha = sha256(pdf_path.read_bytes()).hexdigest()
    if actual_sha != PDF_SHA256:
        raise ValueError(f"PDF sha256 mismatch: {actual_sha} != {PDF_SHA256}")

    ws_pages = json.loads((work_dir / "wikisource_pages.json").read_text(encoding="utf-8"))
    staged = []
    for pdf_page, (book_page, revid, quality) in sorted(PAGES.items()):
        entry = ws_pages[str(pdf_page)]
        if entry["revid"] != revid:
            raise ValueError(f"p{pdf_page} revid mismatch: {entry['revid']} != {revid}")
        if entry["quality"] != quality:
            raise ValueError(f"p{pdf_page} quality mismatch: {entry['quality']} != {quality}")
        img_bytes = render_page_bytes(pdf_path, pdf_page)
        truth = clean_wikitext(entry["wikitext"])
        staged.append(
            E.StagedPage(
                f"p{pdf_page:02d}",
                img_bytes,
                truth,
                {
                    "source_page": pdf_page,
                    "reference_url": f"https://min.wikisource.org/w/index.php?oldid={revid}",
                    "source_image_sha256": sha256(img_bytes).hexdigest(),
                    "image_url": f"{COMMONS_URL}#page={pdf_page}",
                },
                suffix=".png",
            )
        )
    return E.stage_stratum(
        out_dir,
        staged,
        fields=FIELDS,
        image_checks={"fmt": "PNG", "min_side": 600},
        verify=verify,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--work-dir", type=Path, required=True, help="Directory holding PDF and wikisource_pages.json")
    ap.add_argument("--out-dir", type=Path, required=True, help="Staging output directory")
    ap.add_argument("--draft", action="store_true", help="Stage before registering the draw pin")
    args = ap.parse_args()
    stage(args.work_dir, args.out_dir, verify=not args.draft)


if __name__ == "__main__":
    main()
