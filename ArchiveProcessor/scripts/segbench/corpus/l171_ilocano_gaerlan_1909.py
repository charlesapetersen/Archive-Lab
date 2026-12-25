#!/usr/bin/env python3
"""Stage 15 validated Ilocano (ilo) prose pages from Biag ti maysa a lakay (1909).

Source:
  Mariano Nieves Ghaerlan (Gaerlan y Foronda),
  *Biag ti maysa a lakay wen-no naka-am-ames a bales* [microform], 1909
  (American Philosophical Society Library; University of Michigan / Internet Archive
  `apt6491.0001.001.umich.edu`).
  Hosted on Wikimedia Commons (`File:Biag ti maysa a lakay wen-no naka-am-ames a bales.pdf`,
  SHA-1 ac1e319d31998fb21bc46e3216d62222e2d335d2,
  SHA-256 9df1ff967ef1fed7915a0b23e18357b0df8e1f9bc85328717e8a8c6fb1521fe7).

Transcription:
  Pinned Multilingual Wikisource (`wikisource.org`) ProofreadPage revisions
  (all 15 pages validated at quality level 4 by human contributors under
  Wikisource Loves Manuscripts Philippines in Ilokano language).

Extraction is deterministic:
  - strips `<noinclude>` proofread tags and categories;
  - strips centered running page number templates (`{{c|— 4 —}}`);
  - unwraps `{{c|...}}`, `{{center|...}}`, `{{small|...}}`, `{{smaller|...}}`;
  - strips `'''`/`''` wiki emphasis markers and simple HTML formatting tags;
  - omits pure dot/dash divider lines;
  - normalizes whitespace per line and output to Unicode NFC.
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

STRATUM = "L171"
SOURCE = "ilocano-wikisource-gaerlan-1909"
PDF_LOCAL_NAME = "Biag_ti_maysa_a_lakay_wen-no_naka-am-ames_a_bales.pdf"
PDF_SHA256 = "9df1ff967ef1fed7915a0b23e18357b0df8e1f9bc85328717e8a8c6fb1521fe7"
PDF_SHA1 = "ac1e319d31998fb21bc46e3216d62222e2d335d2"
INDEX_URL = "https://wikisource.org/wiki/Index:Biag_ti_maysa_a_lakay_wen-no_naka-am-ames_a_bales.pdf"
COMMONS_URL = "https://commons.wikimedia.org/wiki/File:Biag_ti_maysa_a_lakay_wen-no_naka-am-ames_a_bales.pdf"
IA_URL = "https://archive.org/details/apt6491.0001.001.umich.edu"
RENDER_DPI = 200

# Pinned PDF page numbers -> (book page number, wikisource.org revid, quality level)
PAGES = {
    10: (4, 1096600, 4),
    14: (8, 1085988, 4),
    17: (11, 1114430, 4),
    20: (14, 1114433, 4),
    24: (18, 1089994, 4),
    28: (22, 1092494, 4),
    32: (26, 1092501, 4),
    35: (29, 1096604, 4),
    46: (40, 1096615, 4),
    49: (43, 1096618, 4),
    52: (46, 1096621, 4),
    56: (50, 1096625, 4),
    79: (73, 1114426, 4),
    96: (90, 1099986, 4),
    97: (91, 1099985, 4),
}

FIELDS = {
    "stratum": STRATUM,
    "source": SOURCE,
    "collection": (
        "Mariano Nieves Ghaerlan (Gaerlan y Foronda), Biag ti maysa a lakay "
        "wen-no naka-am-ames a bales (1909; APS Library / UMich microfilm IA apt6491.0001.001.umich.edu)"
    ),
    "language": "Ilocano",
    "script": "Latn",
    "era": "Early 20th century (1909)",
    "publication_country": "Philippines",
    "kind": "Printed Ilocano novel on degraded microfilm, Spanish-influenced early-20c orthography",
    "licence": (
        "Scan: Public domain (PD-old-70; 1909 print, University of Michigan / APS Library "
        "via Internet Archive and Wikimedia Commons). "
        "Transcription: Multilingual Wikisource contributors (CC BY-SA 4.0)."
    ),
    "publish_image": False,
    "item_url": INDEX_URL,
    "edition_url": COMMONS_URL,
    "convention": (
        "Ilocano letterpress prose from speckled 1909 microfilm (15 quality-4 validated pages; "
        "book pp. 4, 8, 11, 14, 18, 22, 26, 29, 40, 43, 46, 50, 73, 90, 91; PDF pp. 10–97). "
        "Centered running page numbers ({{c|— N —}}) and pure dot/dash divider lines are excluded; "
        "early-20c Spanish-influenced Ilocano orthography (á, à, ñg, gui, hyphenated/apostrophized "
        "forms, ¡…!/¿…?) preserved in Unicode NFC."
    ),
    "contamination": (
        "Early 20th-century Ilocano novel (1909) digitized from microfilm by University of Michigan "
        "and validated on multilingual wikisource.org (Wikisource Loves Manuscripts Philippines). "
        "No dedicated Ilocano OCR model found on Hugging Face. No CHURRO-DS overlap "
        "(L171-churro-audit.json)."
    ),
    "gt_origin": "external-human-verified",
    "track": "breadth",
}

RUNNING_NUM_RE = re.compile(r"\{\{\s*[cC]\s*\|\s*[—–\-]\s*[\dI]+\s*[—–\-]\s*\}\}")
TEMPLATE_NAMES = ("c", "C", "center", "left", "right", "small", "smaller", "Larger", "larger", "gap")
TEMPLATE_RE = re.compile(
    r"\{\{(?:" + "|".join(re.escape(n) for n in TEMPLATE_NAMES) + r")\s*\|([^{}]*)\}\}"
)


def clean_wikitext(wt: str) -> str:
    """Deterministically convert a wikisource.org ProofreadPage wikitext to plain text."""
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    text = re.sub(r"\[\[Category:[^\]]*\]\]", "", text, flags=re.I)
    text = RUNNING_NUM_RE.sub("", text)
    text = re.sub(r"\{\{rh\|[^{}]*\}\}", "", text, flags=re.I)
    text = re.sub(r"\{\{gap\|[^{}]*\}\}", " ", text, flags=re.I)
    for _ in range(8):
        updated = TEMPLATE_RE.sub(r"\1", text)
        if updated == text:
            break
        text = updated
    if "{{" in text or "}}" in text:
        raise ValueError(f"Unwrapped template residue in wikitext: {text[:200]!r}")
    text = re.sub(r"'''([^']+)'''", r"\1", text)
    text = re.sub(r"''([^']+)''", r"\1", text)
    text = text.replace("'''", "")
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.I)
    text = re.sub(r"</?(?:big|small|poem|center|div|span|i|b|u|sub|sup)\b[^>]*>", "", text, flags=re.I)
    if "<" in text or ">" in text:
        raise ValueError(f"Unexpected HTML tag residue: {text[:200]!r}")
    lines = []
    for raw in text.splitlines():
        line = re.sub(r"\s+", " ", raw).strip()
        if not line or re.fullmatch(r"[\.\s\-–—]+", line):
            continue
        lines.append(line)
    return unicodedata.normalize("NFC", "\n".join(lines).strip())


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
    for pdf_page, (_book_page, revid, quality) in sorted(PAGES.items()):
        entry = ws_pages[str(pdf_page)]
        if entry["revid"] != revid:
            raise ValueError(f"p{pdf_page} revid mismatch: {entry['revid']} != {revid}")
        if entry["quality"] != quality:
            raise ValueError(f"p{pdf_page} quality mismatch: {entry['quality']} != {quality}")
        img_bytes = render_page_bytes(pdf_path, pdf_page)
        truth = clean_wikitext(entry["wikitext"])
        staged.append(
            E.StagedPage(
                f"p{pdf_page:03d}",
                img_bytes,
                truth,
                {
                    "source_page": pdf_page,
                    "reference_url": f"https://wikisource.org/w/index.php?oldid={revid}",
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
