#!/usr/bin/env python3
"""Stage N368: Maria Edgeworth Letters Project (MELP) Anglo-Irish Correspondence (1782–1846).

Closes Tier 1.a slot ``en-hw-irish-english-17c-19c`` (17c–19c Anglo-Irish
archival, estate & correspondence cursive, period 1650–1900) with 12 distinct,
visually verified, editor-approved archival manuscript letter pages (page 1 of
12 separate letters) spanning 1782–1846 across 9 international holding
libraries (Huntington, Beinecke, Princeton, Bodleian, BnF, Pierpont Morgan,
Harvard Houghton, Birmingham, and Iowa) and multiple Anglo-Irish hands (Maria
Edgeworth, joint Maria Edgeworth / R. L. Edgeworth, and Sir Francis Beaufort).

Sources:
- Transcriptions: Maria Edgeworth Letters Project (MELP) TEI XML repository
  (https://github.com/Maria-Edgeworth-Letters-Project/me-tei,
  ``Encoded Letters/``), Creative Commons Attribution 4.0 (CC BY 4.0).
- Images: Texas A&M University Libraries IIIF server
  (https://dh-iiif.library.tamu.edu/iiif/2/MELP) via the public MELP Corpora
  API (corpus ``62f554a9837071d8c49109de`` on ``corpora.library.tamu.edu``).
  Repository photographs are reproduced by courtesy of each holding library;
  private benchmark evaluation only (``publish_image=false``,
  ``licence_permits_images=false``).

GT policy (Tier 2 reference, external-human-unreviewed / editor-approved TEI):
- Extracted deterministically from each letter's TEI XML ``<body>`` between
  ``<pb n="1" .../>`` and ``<pb n="2" .../>``.
- Diplomatic choices preserved: ``<orig>`` kept over ``<reg>``, ``<abbr>`` over
  ``<expan>``, ``<sic>`` over ``<corr>``.
- Struck-through deletions (``<del>``) and modern editorial/archival stamp
  ``<note>`` elements omitted.
- Line breaks follow ``<lb/>``; intra-line whitespace collapsed; NFC normalized.
- Minor TEI-encoding typos spotted during visual inspection (e.g. ``Mrs..`` on
  BnF 1819-05-10) corrected explicitly in ``PAGE_FIXES``.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import pathlib
import re
import unicodedata
import urllib.parse
import urllib.request
from PIL import Image

STRATUM = "N368"
SOURCE = "en-melp-anglo-irish"
PROJECT_URL = "https://github.com/Maria-Edgeworth-Letters-Project/me-tei"
RAW_BASE = (
    "https://raw.githubusercontent.com/Maria-Edgeworth-Letters-Project/"
    "me-tei/main/Encoded%20Letters/"
)
IIIF_BASE = "https://dh-iiif.library.tamu.edu/iiif/2/MELP"
LICENCE = (
    "TEI XML transcriptions: CC BY 4.0 (Maria Edgeworth Letters Project, "
    "https://github.com/Maria-Edgeworth-Letters-Project/me-tei). "
    "Manuscript images served via TAMU Libraries IIIF by courtesy of each "
    "holding library (Huntington, Beinecke, Princeton, Bodleian, BnF, "
    "Pierpont Morgan, Harvard Houghton, Birmingham, Iowa); private benchmark "
    "evaluation only (publish_image=false, licence_permits_images=false)."
)

# (xml_filename, page_id, document_date, author, repository, city, desc)
PAGES = [
    (
        "Edgeworth_Huntington_HM28586_1782-10-07.xml",
        "hm28586_1782_10_07_p1",
        "1782-10-07",
        "Maria Edgeworth",
        "Henry E. Huntington Library and Art Gallery",
        "Edgeworthstown, Co. Longford",
        "Edgeworth's Town, to Fanny Robinson (1782-10-07), p. 1",
    ),
    (
        "Edgeworth_Beinecke_1811-12-14.xml",
        "beinecke_1811_12_14_p1",
        "1811-12-14",
        "Maria Edgeworth",
        "Beinecke Rare Book and Manuscript Library",
        "Edgeworthstown, Co. Longford",
        "To Mrs. Miles (1811-12-14), faint ink cursive, p. 1",
    ),
    (
        "Edgeworth_Princeton_1814-09-01.xml",
        "princeton_1814_09_01_p1",
        "1814-09-01",
        "Maria Edgeworth (signed R. L. Edgeworth)",
        "Princeton University. Library",
        "Edgeworthstown, Co. Longford",
        "Edgeworth's Town Ireland (1814-09-01), joint letter, p. 1",
    ),
    (
        "Edgeworth_Huntington_1817-06-12.xml",
        "huntington_1817_06_12_p1",
        "1817-06-12",
        "Sir Francis Beaufort",
        "Henry E. Huntington Library and Art Gallery",
        "London",
        "London (1817-06-12), Irish-born hydrographer to R. L./M. Edgeworth, p. 1",
    ),
    (
        "Edgeworth_Bodleian_696_1818-08-24.xml",
        "bodleian_696_1818_08_24_p1",
        "1818-08-24",
        "Maria Edgeworth",
        "Bodleian Library",
        "Bath / Castle Forbes",
        "2 Nelson Place Bath (1818-08-24), to Frances Edgeworth (Castle Forbes), p. 1",
    ),
    (
        "Edgeworth_BibNatdeFrance_1819-05-18.xml",
        "bnf_1819_05_10_p1",
        "1819-05-10",
        "Maria Edgeworth",
        "Bibliothèque nationale de France",
        "Edgeworthstown / Paris",
        "To Madame Récamier (dated May 10th 1819; filename 1819-05-18), p. 1",
    ),
    (
        "Edgeworth_Huntington_FB901_1825-06-28.xml",
        "huntington_fb901_1825_06_28_p1",
        "1825-06-28",
        "Sir Francis Beaufort",
        "Henry E. Huntington Library and Art Gallery",
        "London",
        "London (1825-06-28), to Maria Edgeworth, p. 1",
    ),
    (
        "Edgeworth_Harvard_604760_1826-03-13.xml",
        "harvard_604760_1826_03_13_p1",
        "1826-03-13",
        "Maria Edgeworth",
        "Harvard University, Houghton Library",
        "Edgeworthstown, Co. Longford",
        "To Professor Andrews Norton (1826-03-13), p. 1",
    ),
    (
        "Edgeworth_Morgan_1826-03-14.xml",
        "morgan_1826_03_14_p1",
        "1826-03-14",
        "Maria Edgeworth",
        "Pierpont Morgan Library",
        "Edgeworthstown, Co. Longford",
        "To Mr. W. Horton (1826-03-14), stamped Received March 20 1826, p. 1",
    ),
    (
        "Edgeworth_Birmingham_1830_04_10.xml",
        "birmingham_1830_04_10_p1",
        "1830-04-10",
        "Maria Edgeworth",
        "University of Birmingham. Libraries",
        "Edgeworthstown, Co. Longford",
        "Edgeworth's Town Ireland (1830-04-10), p. 1",
    ),
    (
        "Edgeworth_Iowa_0001_1844-12-18.xml",
        "iowa_0001_1844_12_18_p1",
        "1844-12-18",
        "Maria Edgeworth",
        "University of Iowa. Libraries. Special Collections Department",
        "Edgeworthstown, Co. Longford",
        "Edgeworths Town (1844-12-18), estate/banking letter, p. 1",
    ),
    (
        "Edgeworth_Beinecke_1846-05-10.xml",
        "beinecke_1846_05_10_p1",
        "1846-05-10",
        "Maria Edgeworth",
        "Beinecke Rare Book and Manuscript Library",
        "Trim, Co. Meath",
        "Vicarage Trim (1846-05-10), Rev. R. Butler, p. 1",
    ),
]

# Explicit pixel-verified micro-fixes for TEI encoding typos.
PAGE_FIXES: dict[str, list[tuple[str, str]]] = {
    "bnf_1819_05_10_p1": [
        ("Mrs..", "Mrs."),
    ],
}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _fetch_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "ArchiveSuiteBench/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read()


def extract_page1_text(xml_text: str, page_id: str) -> tuple[str, str]:
    """Return (page1_facs_filename, normalized_plain_text) from a MELP TEI XML."""
    body_idx = xml_text.find("<body")
    if body_idx == -1:
        raise ValueError(f"{page_id}: missing <body>")
    sub = xml_text[body_idx:]
    pbs = list(re.finditer(r"<pb\b[^>]*facs=\"([^\"]+)\"[^>]*/?>", sub))
    if not pbs:
        raise ValueError(f"{page_id}: missing <pb facs=.../>")
    facs = pbs[0].group(1)
    start = pbs[0].end()
    end = pbs[1].start() if len(pbs) > 1 else sub.find("</body>")
    if end == -1:
        raise ValueError(f"{page_id}: missing </body>")
    seg = sub[start:end]

    # Drop modern notes, editorial regularizations/expansions/corrections, and deletions.
    for tag in ("note", "reg", "expan", "corr", "del"):
        seg = re.sub(rf"<{tag}\b[^>]*>.*?</{tag}>", "", seg, flags=re.S)
        seg = re.sub(rf"<{tag}\b[^>]*/?>", "", seg)

    # Preserve visual line breaks; treat structural block closers as line breaks too.
    seg = re.sub(r"<lb\b[^>]*/>", "\n", seg)
    seg = re.sub(r"</(?:p|dateline|salute|opener|closer|signed|postscript)>", "\n", seg)
    seg = re.sub(r"<[^>]+>", "", seg)
    seg = html.unescape(seg)

    lines: list[str] = []
    for raw in seg.splitlines():
        s = re.sub(r"[ \t\r\f\v]+", " ", raw).strip()
        s = re.sub(r" +([,.;:!?])", r"\1", s)
        if s:
            lines.append(s)

    text = "\n".join(lines)
    for old, new in PAGE_FIXES.get(page_id, []):
        text = text.replace(old, new)
    text = unicodedata.normalize("NFC", text).strip()
    return facs, text


def stage(out_dir: pathlib.Path, cache_dir: pathlib.Path) -> list[dict]:
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    rows: list[dict] = []
    total_chars = 0
    total_lines = 0

    for xml_fn, page_id, doc_date, author, repo, city, desc in PAGES:
        xml_path = cache_dir / xml_fn
        xml_url = RAW_BASE + urllib.parse.quote(xml_fn)
        if not xml_path.exists():
            xml_path.write_bytes(_fetch_bytes(xml_url))
        xml_text = xml_path.read_text("utf-8", "replace")
        facs, gt_text = extract_page1_text(xml_text, page_id)

        jpg_path = cache_dir / (xml_fn.replace(".xml", "") + "_p1.jpg")
        iiif_ident = urllib.parse.quote(f"{xml_fn}/{facs}", safe="")
        info_url = f"{IIIF_BASE}%2F{iiif_ident}/info.json"
        img_url = f"{IIIF_BASE}%2F{iiif_ident}/full/full/0/default.jpg"
        if not jpg_path.exists():
            info = json.loads(_fetch_bytes(info_url).decode("utf-8"))
            w0 = info.get("width", 0)
            sz = "full" if w0 <= 1800 else "1600,"
            img_url = f"{IIIF_BASE}%2F{iiif_ident}/full/{sz}/0/default.jpg"
            jpg_path.write_bytes(_fetch_bytes(img_url))

        img_name = f"{page_id}.png"
        txt_name = f"{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        with Image.open(jpg_path) as im:
            rgb = im.convert("RGB")
            width, height = rgb.size
            rgb.save(img_out, format="PNG", optimize=True)

        txt_out.write_text(gt_text + "\n", encoding="utf-8")
        chars = len(gt_text)
        nlines = len(gt_text.splitlines())
        total_chars += chars
        total_lines += nlines

        rows.append(
            {
                "collection": (
                    "Maria Edgeworth Letters Project (MELP), TEI XML repository "
                    "(https://github.com/Maria-Edgeworth-Letters-Project/me-tei) and "
                    "Texas A&M University Libraries IIIF image server."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Diplomatic 18th–19th-century Anglo-Irish correspondence cursive "
                    "transcription extracted from editor-approved MELP TEI XML "
                    "between <pb n=\"1\"/> and <pb n=\"2\"/>; <orig>/<abbr>/<sic> "
                    "retained, <del> and modern <note> omitted, <lb/> preserved, "
                    "NFC normalized. Pixel-verified micro-fix on BnF 1819-05-10 "
                    "(Mrs.. -> Mrs.)."
                ),
                "doc_type": "handwriting",
                "document_date": doc_date,
                "edition_url": PROJECT_URL,
                "era": "18c–19c Anglo-Irish correspondence cursive (1782–1846)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": img_url,
                "item_url": f"https://github.com/Maria-Edgeworth-Letters-Project/me-tei/blob/main/Encoded%20Letters/{urllib.parse.quote(xml_fn)}",
                "kind": f"Anglo-Irish correspondence MS ({author}) — {desc}",
                "language": "English",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "Edgeworthstown, Co. Longford (MELP; 9 holding libraries)",
                "publication_country": "Ireland",
                "publish_image": False,
                "reference_url": xml_url,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": f"{repo}, {xml_fn}, p. 1 ({facs})",
                "source_work": (
                    f"{author} letter ({doc_date}; {repo}; MELP {xml_fn})"
                ),
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": nlines,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:30s} | {width:4d}x{height:<4d} | {nlines:2d}L {chars:4d}c")

    pairs_path = out_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_lines} lines, {total_chars} chars -> {pairs_path}")
    return rows


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/n368-stage",
    )
    ap.add_argument(
        "--cache",
        type=pathlib.Path,
        default=pathlib.Path.home() / "Library/Caches/ArchiveSuiteRehearsal/n368-melp-probe",
    )
    args = ap.parse_args()
    stage(args.out, args.cache)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
