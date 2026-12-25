#!/usr/bin/env python3
"""Stage 15 validated Madurese (mad) prose pages from Pangghellăr Bhoeddhi (1915/1922).

Source:
  W. Keizer (author), M. Wirjo-Wijoto (Madurese adaptation), W. K. de Bruin (illustrations),
  *Pangghellăr Bhoeddhi: Kètab bătja'an sè aghoena ḍă' para morèd è sakola'an Madhoeră*,
  Djilid I & II (Rijswijk Z.-H.: Blankwaardt & Schoonhoven; KB/Delpher MMKB31:037617000,
  Universitaire Bibliotheken Leiden Br P 97-1823/1824, accession stamp 23. 3. '22).
  Hosted on Wikimedia Commons (`File:Pangghellar_Bhoeddhi.pdf`,
  SHA-256 fed072d32200c73930c0ee7912a8273f97670813f8e8ed7273482e3a5743992e,
  SHA-1 b0b866e962a364566091379ae46072557b458e43).

Transcription:
  Pinned Madurese Wikisource (`mad.wikisource.org`) ProofreadPage revisions
  (all 15 pages validated at quality level 4 by human contributors).

Extraction is deterministic:
  - strips `<noinclude>` proofread tags, running headers, and printed page numbers;
  - strips `[[Category:...]]`;
  - strips `{{missing image}}` and `{{bar}}` divider markers;
  - unwraps `{{c|...}}` / `{{C|...}}` centering templates;
  - strips `'''`/`''` wiki emphasis markers and simple HTML formatting tags;
  - omits pure dot/dash divider lines (`.....`);
  - normalizes whitespace per line and output to Unicode NFC.

Note on publication year:
  The `mad.wikisource.org` Index lists `Year=1915`, whereas the Koninklijke Bibliotheek
  PDF metadata lists `1922` (matching the Koloniaal Instituut accession stamp `23. 3. '22`
  on both title pages). The undated title pages do not print a publication year.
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

STRATUM = "L169"
SOURCE = "mad-wikisource-pangghellar-bhoeddhi-1915"
PDF_LOCAL_NAME = "Pangghellar_Bhoeddhi.pdf"
PDF_SHA256 = "fed072d32200c73930c0ee7912a8273f97670813f8e8ed7273482e3a5743992e"
PDF_SHA1 = "b0b866e962a364566091379ae46072557b458e43"
INDEX_URL = "https://mad.wikisource.org/wiki/Index:Pangghellar_Bhoeddhi.pdf"
COMMONS_URL = "https://commons.wikimedia.org/wiki/File:Pangghellar_Bhoeddhi.pdf"
DELPHER_URL = "https://www.delpher.nl/nl/boeken/view?coll=boeken&identifier=MMKB31:037617000"
RENDER_DPI = 200

# Pinned PDF page numbers -> (volume, book page number, mad.wikisource revid, quality level)
PAGES = {
    122: (1, 114, 4145, 4),
    160: (2, 8, 2091, 4),
    161: (2, 9, 2095, 4),
    162: (2, 10, 2099, 4),
    165: (2, 13, 2111, 4),
    166: (2, 14, 2115, 4),
    167: (2, 15, 2119, 4),
    168: (2, 16, 2123, 4),
    174: (2, 20, 2152, 4),
    176: (2, 22, 2163, 4),
    180: (2, 26, 2190, 4),
    181: (2, 27, 2195, 4),
    183: (2, 29, 3763, 4),
    205: (2, 51, 4101, 4),
    256: (2, 98, 4167, 4),
}

FIELDS = {
    "stratum": STRATUM,
    "source": SOURCE,
    "collection": (
        "W. Keizer (trans. M. Wirjo-Wijoto), Pangghellăr Bhoeddhi, Djilid I–II "
        "(Rijswijk Z.-H.: Blankwaardt & Schoonhoven; Leiden UB Br P 97-1823/1824, "
        "KB/Delpher MMKB31:037617000)"
    ),
    "language": "Madurese",
    "script": "Latn",
    "era": "Early 20th century (c. 1915–1922)",
    "publication_country": "Netherlands",
    "kind": "Printed Madurese schoolbook prose reader, colonial orthography (retroflex & vowel diacritics)",
    "licence": (
        "Scan: Koninklijke Bibliotheek / Universitaire Bibliotheken Leiden via Wikimedia Commons "
        "(CC BY-SA 4.0 listed on Commons; early 20th-century Dutch East Indies textbook). "
        "Transcription: Madurese Wikisource contributors (CC BY-SA 4.0)."
    ),
    "publish_image": False,
    "item_url": INDEX_URL,
    "edition_url": COMMONS_URL,
    "convention": (
        "Madurese letterpress prose (15 quality-4 validated pages from Djilid I p. 114 and "
        "Djilid II pp. 8–98; PDF pp. 122, 160–162, 165–168, 174, 176, 180–181, 183, 205, 256). "
        "Two pages (160, 162) contain captionless inline illustrations; two (176, 180) contain "
        "illustrated drop-cap initials whose letters are retained in the prose opening. "
        "Running page numbers, {{missing image}}, {{bar}} dividers, and pure dot-rule lines "
        "are excluded; colonial-era Madurese orthography (ă, ḍ, ṭ, è, í, dj, tj, „…“) preserved "
        "verbatim in Unicode NFC."
    ),
    "contamination": (
        "Early 20th-century Dutch-printed Madurese schoolbook digitized by Koninklijke Bibliotheek "
        "(Delpher MMKB31:037617000) and validated on mad.wikisource.org (Bhângsa:Kaca sè ella èpaessa). "
        "No dedicated Madurese OCR model found on Hugging Face. No CHURRO-DS overlap "
        "(L169-churro-audit.json)."
    ),
    "gt_origin": "external-human-verified",
    "track": "breadth",
}

TEMPLATE_NAMES = ("c", "C", "center", "left", "right", "small", "smaller")
TEMPLATE_RE = re.compile(
    r"\{\{(?:" + "|".join(re.escape(n) for n in TEMPLATE_NAMES) + r")\s*\|([^{}]*)\}\}"
)


def clean_wikitext(wt: str) -> str:
    """Deterministically convert a mad.wikisource.org ProofreadPage wikitext to plain text."""
    text = re.sub(r"<noinclude>.*?</noinclude>", "", wt, flags=re.S)
    text = re.sub(r"\[\[Category:[^\]]*\]\]", "", text, flags=re.I)
    text = re.sub(r"\[\[Bhângsa:[^\]]*\]\]", "", text, flags=re.I)
    text = re.sub(r"\{\{rh\|[^{}]*\}\}", "", text, flags=re.I)
    text = re.sub(r"\{\{missing image(?:\|[^{}]*)?\}\}", "", text, flags=re.I)
    text = re.sub(r"\{\{bar(?:\|[^{}]*)?\}\}", "", text, flags=re.I)
    for _ in range(8):
        updated = TEMPLATE_RE.sub(r"\1", text)
        if updated == text:
            break
        text = updated
    if "{{" in text or "}}" in text:
        raise ValueError(f"Unwrapped template residue in wikitext: {text[:200]!r}")
    text = re.sub(r"'''([^']+)'''", r"\1", text)
    text = re.sub(r"''([^']+)''", r"\1", text)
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
    for pdf_page, (_vol, _book_page, revid, quality) in sorted(PAGES.items()):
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
                    "reference_url": f"https://mad.wikisource.org/w/index.php?oldid={revid}",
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
