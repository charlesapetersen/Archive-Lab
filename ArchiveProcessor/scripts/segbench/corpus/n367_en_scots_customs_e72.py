#!/usr/bin/env python3
"""Stage N367: Scottish Port Custom Books (NRS Exchequer Series E72, 1669–1689).

Closes Tier 1.a slot ``en-hw-scots-15c-17c`` (15c–17c Older Scots chancery,
burgh-register & literary Secretary hand, period 1450–1690) with 10 real,
distinct archival manuscript ledger pages — one from each of 10 Scottish ports
and scribes across Scotland — drawn from the National Records of Scotland (NRS)
Exchequer records, custom books 2nd series (E72).

Sources:
- Zenodo record 15324159 (https://zenodo.org/records/15324159,
  DOI: 10.5281/zenodo.15324159), *HTR model: Scottish Custom Books V0.8* by
  Johannes Rom Dahl & Sophia Chapple (Trinity College Dublin, *Life in the
  Currents* project).
- File: ``Scottish customs books Training Set samples.zip``
  (107,241,701 bytes, MD5 ``5229902c952386aa3b145c760ef6396e``).
- Metadata licence: CC BY 4.0 (``cc-by-4.0``).
- Images: **Crown copyright, National Records of Scotland** — private benchmark
  evaluation only (``publish_image=false``, ``licence_permits_images=false``;
  never redistribute images publicly).

GT policy (Tier 2 reference, external-human-unreviewed):
- Extracted deterministically from PDF page 1 via ``pdftotext -bbox-layout`` and
  grouped into visual top-to-bottom, left-to-right rows so margin dates, main
  entries, and right-hand ``£ s d`` duty columns stay in natural reading order
  (raw ``pdftotext`` scrambles Transkribus text regions on several pages).
- Original 17th-century Older Scots orthography, abbreviations, punctuation,
  and ledger numerals preserved verbatim; NFC normalized.
- Published Transkribus training-set GT note: the source record reports 4.91%
  training CER (some minor transcriber typos remain in the underlying export).
  Only unambiguous, pixel-verified micro-fixes inspected directly on the page
  renders are applied in ``PAGE_FIXES``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
from PIL import Image

STRATUM = "N367"
SOURCE = "en-scots-customs-e72"
ZENODO_URL = "https://zenodo.org/records/15324159"
ZIP_URL = (
    "https://zenodo.org/records/15324159/files/"
    "Scottish%20customs%20books%20Training%20Set%20samples.zip?download=1"
)
LICENCE = (
    "Dataset metadata & transcription: CC BY 4.0 (Zenodo 15324159, "
    "Dahl & Chapple, Trinity College Dublin, DOI 10.5281/zenodo.15324159). "
    "Images: Crown copyright, National Records of Scotland (E72 series); "
    "private evaluation only (publish_image=false, licence_permits_images=false)."
)
NS = {"x": "http://www.w3.org/1999/xhtml"}

# (filename, page_id, document_date, city, source_page, desc)
PAGES = [
    (
        "Aberdeen E72_1_5 p 8.pdf",
        "aberdeen_e72_1_5_p8",
        "1690-1691",
        "Aberdeen",
        "NRS E72/1/5, p. 8",
        "Aberdeen port customs export ledger (7 May), 5 merchants & signatures",
    ),
    (
        "Ayr E72_3_10 p 6.pdf",
        "ayr_e72_3_10_p6",
        "1682-08-19",
        "Ayr",
        "NRS E72/3/10, p. 6",
        "Ayr exportations (19 August 1682), Belly of Air bound for Bourdeaux",
    ),
    (
        "Blackness and Boness E72_5_14 p 6.pdf",
        "blackness_e72_5_14_p6",
        "1682-02-10",
        "Blackness / Bo'ness",
        "NRS E72/5/14, p. 6",
        "Blackness & Bo'ness customs ledger (10 February 1682), 8 entries",
    ),
    (
        "Edinburgh E72_8_5 p 19.pdf",
        "edinburgh_e72_8_5_p19",
        "1672-11-05",
        "Edinburgh",
        "NRS E72/8/5, p. 19",
        "Edinburgh outward customs (5 November 1672), Ostend & London cargoes",
    ),
    (
        "Inverness E72_11_2 p 6.pdf",
        "inverness_e72_11_2_p6",
        "1669-05-12",
        "Inverness",
        "NRS E72/11/2, p. 6",
        "Inverness custom & bullion ledger (May 1669), Norway & London cargoes",
    ),
    (
        "Kelso E72_14_18 pg 8.pdf",
        "kelso_e72_14_18_p8",
        "1689-1690",
        "Kelso",
        "NRS E72/14/18, p. 8",
        "Kelso border customs entries (linen, sheep, nolt, corn)",
    ),
    (
        "Kirkcaldy (Fife) E72_9_15 pg 14.pdf",
        "kirkcaldy_e72_9_15_p14",
        "1683-04-24",
        "Kirkcaldy",
        "NRS E72/9/15, p. 14",
        "Kirkcaldy (Fife) coal, salt & wine entries (April–May 1683)",
    ),
    (
        "Leith E72_15_41 pg 7.pdf",
        "leith_e72_15_41_p7",
        "1689-03-01",
        "Leith",
        "NRS E72/15/41, p. 7",
        "Leith outward entries (March–April 1689), London & Rotterdam",
    ),
    (
        "Montrose E72_16_1 pg 24.pdf",
        "montrose_e72_16_1_p24",
        "1673-02-12",
        "Montrose",
        "NRS E72/16/1, p. 24",
        "Montrose customs ledger (February–March 1673), London & Norway",
    ),
    (
        "Port Glasgow E72_19_4 pg 5.pdf",
        "port_glasgow_e72_19_4_p5",
        "1681-08-07",
        "Port Glasgow",
        "NRS E72/19/4, p. 5",
        "Port Glasgow export account (August 1681), West Indies, Ireland & France",
    ),
]

# Unambiguous pixel-verified micro-fixes inspected directly on the page renders.
PAGE_FIXES: dict[str, list[tuple[str, str]]] = {
    "aberdeen_e72_1_5_p8": [
        ("1o dosen ling", "10 dosen ling"),
    ],
    "kirkcaldy_e72_9_15_p14": [
        ("to Load abound the", "to Load abourd the"),
    ],
    "leith_e72_15_41_p7": [
        ("Dewtie forwarded to me Rott Jowelay", "Dewtie forward be me Robt Dowglas"),
        ("Jomes Belfoud", "James: Balfour"),
        ("Robert Forresler", "Robert Forrester"),
    ],
    "port_glasgow_e72_19_4_p5": [
        ("Aguest ye 7th", "August ye 7th"),
        ("Fine hundr lb weyt of Candle", "Five hundr lb weyt of Candle"),
        ("tobacco pyps Cow fourty grosse", "tobacco pyps Cont fourty grosse"),
    ],
}


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_page1_rows(pdf_path: pathlib.Path, page_id: str, y_tol: float = 40.0) -> str:
    xml_s = subprocess.check_output(
        ["pdftotext", "-f", "1", "-l", "1", "-bbox-layout", str(pdf_path), "-"],
        text=True,
    )
    root = ET.fromstring(xml_s)
    words: list[tuple[float, float, str]] = []
    for w in root.findall(".//x:word", NS):
        txt = (w.text or "").strip()
        if not txt:
            continue
        x0 = float(w.attrib["xMin"])
        y0 = float(w.attrib["yMin"])
        y1 = float(w.attrib["yMax"])
        words.append((0.5 * (y0 + y1), x0, txt))
    words.sort(key=lambda t: (t[0], t[1]))

    rows: list[list] = []
    for yc, x0, txt in words:
        if rows and abs(yc - rows[-1][0]) <= y_tol:
            rows[-1][1].append((x0, txt))
        else:
            rows.append([yc, [(x0, txt)]])

    lines = []
    for _, items in rows:
        items.sort(key=lambda t: t[0])
        lines.append(" ".join(t[1] for t in items))
    text = unicodedata.normalize("NFC", "\n".join(lines).strip())

    for old, new in PAGE_FIXES.get(page_id, []):
        if old in text:
            text = text.replace(old, new)
        else:
            raise ValueError(f"{page_id}: expected fix target not found: {old!r}")
    return text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--unzip-dir",
        type=pathlib.Path,
        required=True,
        help="Directory containing extracted 'Transkribus PDFs for Publication/'",
    )
    ap.add_argument(
        "--preview-dir",
        type=pathlib.Path,
        default=None,
        help="Optional directory containing pre-rendered p01-1.png..p10-1.png (reused if present)",
    )
    ap.add_argument(
        "--out",
        type=pathlib.Path,
        required=True,
        help="Output staging directory (e.g. stage-N367)",
    )
    ap.add_argument("--scale-to", type=int, default=2000)
    args = ap.parse_args()

    pdf_dir = args.unzip_dir / "Transkribus PDFs for Publication"
    if not pdf_dir.is_dir():
        pdf_dir = args.unzip_dir

    pages_dir = args.out / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    total_chars = 0
    total_lines = 0
    for idx, (fname, page_id, doc_date, city, src_page, desc) in enumerate(PAGES, 1):
        pdf_path = pdf_dir / fname
        if not pdf_path.is_file():
            raise FileNotFoundError(f"Missing PDF: {pdf_path}")

        gt_text = extract_page1_rows(pdf_path, page_id)
        img_name = f"{SOURCE}__{page_id}.png"
        txt_name = f"{SOURCE}__{page_id}.txt"
        img_out = pages_dir / img_name
        txt_out = pages_dir / txt_name

        pre_img = args.preview_dir / f"p{idx:02d}-1.png" if args.preview_dir else None
        if pre_img and pre_img.is_file() and args.scale_to <= 1600:
            with Image.open(pre_img) as im:
                rgb = im.convert("RGB")
                rgb.save(img_out, format="PNG", optimize=True)
                width, height = rgb.size
        else:
            tmp_prefix = pages_dir / f".tmp_{page_id}"
            subprocess.check_call(
                [
                    "pdftoppm",
                    "-png",
                    "-f",
                    "1",
                    "-l",
                    "1",
                    "-scale-to",
                    str(args.scale_to),
                    str(pdf_path),
                    str(tmp_prefix),
                ]
            )
            rendered = next(pages_dir.glob(f".tmp_{page_id}-*.png"))
            with Image.open(rendered) as im:
                rgb = im.convert("RGB")
                rgb.save(img_out, format="PNG", optimize=True)
                width, height = rgb.size
            rendered.unlink()

        txt_out.write_text(gt_text + "\n", encoding="utf-8")
        chars = len(gt_text)
        nlines = len(gt_text.splitlines())
        total_chars += chars
        total_lines += nlines

        rows.append(
            {
                "collection": (
                    "National Records of Scotland (NRS), Exchequer records, custom books "
                    "2nd series (E72), 1669–1691; Transkribus Training Set samples published "
                    "on Zenodo 15324159 (Dahl & Chapple, Trinity College Dublin)."
                ),
                "contamination": (
                    "Verified via pinned CHURRO-DS cbeaba69 audit "
                    "(metadata, passage, exact image SHA-256, held-out perceptual)."
                ),
                "convention": (
                    "Diplomatic 17th-century Older Scots Exchequer customs-book transcription "
                    "extracted from published Transkribus PDF page 1 bbox-layout coordinates "
                    "(sorted top-to-bottom, left-to-right across margin dates, main entries, "
                    "and right-hand £ s d columns); NFC normalized. Original spelling, "
                    "abbreviations, punctuation, and numerals preserved. Source Zenodo record "
                    "reports 4.91% training CER; unambiguous pixel-verified micro-fixes "
                    "applied for Aberdeen (1o->10), Kirkcaldy (abound->abourd), Leith "
                    "(forwarded to me Rott Jowelay->forward be me Robt Dowglas; Jomes "
                    "Belfoud->James: Balfour; Robert Forresler->Robert Forrester), and "
                    "Port Glasgow (Aguest->August; Fine->Five; Cow->Cont)."
                ),
                "doc_type": "handwriting",
                "document_date": doc_date,
                "edition_url": ZENODO_URL,
                "era": "17c Older Scots Exchequer customs-book handwriting (NRS E72, 1669–1691)",
                "gt_origin": "external-human-unreviewed",
                "height": height,
                "image": f"pages/{img_name}",
                "image_sha256": sha256_file(img_out),
                "image_url": ZIP_URL,
                "item_url": ZENODO_URL,
                "kind": f"17c Older Scots customs-book MS (NRS E72) — {desc}",
                "language": "English",
                "licence": LICENCE,
                "licence_permits_images": False,
                "page_id": page_id,
                "publication_city": "Edinburgh (NRS; 10 Scottish ports)",
                "publication_country": "Kingdom of Scotland",
                "publish_image": False,
                "reference_url": ZENODO_URL,
                "script": "Latn",
                "source": SOURCE,
                "source_filename": img_name,
                "source_page": src_page,
                "source_work": (
                    f"Scottish Port Custom Books — {city} ({src_page}, {doc_date}; "
                    "Exchequer records, custom books 2nd series, NRS E72; Zenodo 15324159)"
                ),
                "stratum": STRATUM,
                "truth": f"pages/{txt_name}",
                "truth_chars": chars,
                "truth_lines": nlines,
                "truth_sha256": sha256_file(txt_out),
                "width": width,
            }
        )
        print(f"STAGED {page_id:24s} | {width}x{height} | {nlines:2d}L {chars:4d}c")

    pairs_path = args.out / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"DONE: {len(rows)} pages, {total_lines} lines, {total_chars} chars -> {pairs_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
