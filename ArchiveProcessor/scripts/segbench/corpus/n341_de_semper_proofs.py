#!/usr/bin/env python3
"""Stage N341 (semper-print-proofs-1855-1863): 12 Gottfried Semper print proof pages.

Source:
  Elena Chestnova & Dieter Weidmann (2026-07-03), "Print Proofs Gottfried Semper
  HTR Dataset", Zenodo 21168640 (DOI 10.5281/zenodo.21168640), CC BY 4.0.
  Created for the Swiss National Science Foundation critical edition
  "Gottfried Semper. Style. Critical and commented edition" (USI / ETH Zürich,
  gta Archives). Images fetched from ETH Zürich gta Archives IIIF server
  (https://iiif.gta.arch.ethz.ch/iiif/2/cms-<id>/full/<scale>/0/default.jpg).

12 unique proof pages/spreads across 10 archival folders (1855–1863), combining
printed German Fraktur/Antiqua book proofs (plus multilingual bibliography)
with handwritten German Kurrent and Latin-script editorial annotations and
corrections in lead and ink by Gottfried Semper. Zero weird editorial glyphs
(‡/ɭ/ɐ/ə/ɖ/¿/†) and zero duplicate printed page numbers.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from PIL import Image

STRATUM = "N341"
SOURCE = "semper-print-proofs-1855-1863"
EDITION_URL = "https://zenodo.org/records/21168640"
DOI_URL = "https://doi.org/10.5281/zenodo.21168640"
LICENCE = "CC BY 4.0 (transcriptions, Zenodo 21168640); ETH Zürich gta Archives IIIF scans (private eval)"
MAX_LONG_EDGE = 2048
JPEG_QUALITY = 88

# (page_id, xml_path_in_zip, cms_id, printed_pages_desc)
SELECTED_PAGES: list[tuple[str, str, str, str]] = [
    ("252_4_4",  "Proofs_Semper_kurrent_and_print/PAGE/27489/252_4/page/0004_20_Ms_252_4_4.xml",   "cms-105987", "pp. 22–23 spread (2 engravings, captions, Kurrent marginalia)"),
    ("252_6_2",  "Proofs_Semper_kurrent_and_print/PAGE/27491/252_6/page/0002_20_Ms_252_6_2.xml",   "cms-106095", "pp. 34–35 spread (printed text + marginalia)"),
    ("252_7_1",  "Proofs_Semper_kurrent_and_print/PAGE/27492/252_7/page/0001_20_Ms_252_7_1.xml",   "cms-106150", "p. 41 single page (Assyrian carpet engraving + 5-line Kurrent note)"),
    ("252_9_1",  "Proofs_Semper_kurrent_and_print/PAGE/27494/252_9/page/0001_20_Ms_252_9_1.xml",   "cms-106190", "p. 49 single page (printed proof + pencil marginalia)"),
    ("252_9_2",  "Proofs_Semper_kurrent_and_print/PAGE/27494/252_9/page/0002_20_Ms_252_9_2.xml",   "cms-106191", "pp. 50–51 spread (printed proof + marginalia)"),
    ("252_11_5", "Proofs_Semper_kurrent_and_print/PAGE/27536/252_11/page/0005_20_Ms_252_11_5.xml", "cms-102452", "p. 64 single page (printed proof + marginalia)"),
    ("252_13_1", "Proofs_Semper_kurrent_and_print/PAGE/28201/252_13/page/0001_20_Ms_252_13_1.xml", "cms-102661", "p. 89 single page (printed proof + 5 marginalia lines)"),
    ("252_14_5", "Proofs_Semper_kurrent_and_print/PAGE/28202/252_14/page/0005_20_Ms_252_14_5.xml", "cms-102932", "p. 96 single page (printed proof + 4 marginalia lines)"),
    ("252_15_3", "Proofs_Semper_kurrent_and_print/PAGE/28203/252_15/page/0003_20_Ms_252_15_3.xml", "cms-103008", "pp. 92–93 spread (multilingual bibliography + 12 marginalia lines)"),
    ("252_16_3", "Proofs_Semper_kurrent_and_print/PAGE/30022/252_16/page/0003_20_Ms_252_16_3.xml", "cms-103133", "pp. 100–101 spread (printed proof + 8 marginalia lines)"),
    ("252_16_5", "Proofs_Semper_kurrent_and_print/PAGE/30022/252_16/page/0005_20_Ms_252_16_5.xml", "cms-103183", "p. 104 single page (printed proof + marginalia)"),
    ("252_17_5", "Proofs_Semper_kurrent_and_print/PAGE/30023/252_17/page/0005_20_Ms_252_17_5.xml", "cms-103308", "p. 112 single page (printed proof + marginalia)"),
]

CONVENTION = (
    "12 unique 1855–1863 printed book proof pages and 2-page spreads from Gottfried Semper's "
    "Der Stil (ETH Zürich gta Archives, fonds 20-Ms-252) combining printed Antiqua/German book text "
    "(with multilingual bibliography/citations) and handwritten German Kurrent & Latin-script editorial "
    "annotations/corrections in lead and ink. Gold-standard human-corrected PAGE-XML transcriptions "
    "(Transkribus ABBYY printed text manually corrected + handwritten annotations manually transcribed "
    "by a human transcriber for the USI/ETH Semper Edition, 2017–2023). Regions and lines ordered by "
    "PAGE-XML readingOrder index. Swiss/Semper-Edition convention preserved: German 'ß' is transcribed "
    "as 'ss'. Normalizations applied: U+00AC ('¬' line-end soft hyphen) -> '-', U+FF62 ('｢' proofreader "
    "insertion mark, 3 occurrences) removed, Transkribus editor suffix ' S. <N>' stripped from "
    "type=page-number lines, and damaged lead-type 'siɔh' on 252_9_1 normalized to intended 'sich'. "
    "NFC normalized; zero PUA/U+FFFD/weird editorial glyphs."
)

CONTAMINATION = (
    "Published 2026-07-03 on Zenodo (DOI 10.5281/zenodo.21168640), after CHURRO-DS. "
    "Audited against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py. "
    "Exclude any model trained or fine-tuned on the Semper Edition Print Proofs dataset "
    "(Zenodo 21168640) from scoring on N341."
)

WEIRD_CHARS = set("‡ɭɐəɖ¿¤¶†□■●○")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _ro_index(elem: ET.Element) -> int:
    cust = elem.attrib.get("custom", "")
    m = re.search(r"readingOrder\s*\{\s*index:(\d+);", cust)
    return int(m.group(1)) if m else 999999


def _region_type(elem: ET.Element) -> str:
    cust = elem.attrib.get("custom", "")
    m = re.search(r"type:([^;}\s]+)", cust)
    return m.group(1) if m else "none"


def clean_line(text: str, region_type: str, page_id: str) -> str:
    s = unicodedata.normalize("NFC", text).strip()
    if region_type == "page-number":
        s = re.sub(r"\s+S\.\s*\d+$", "", s).strip()
    s = s.replace("\u00ac", "-")   # ¬ line-break hyphen -> -
    s = s.replace("\uff62", "")    # ｢ proofreader insertion mark removed
    if page_id == "252_9_1":
        s = s.replace("si\u0254h", "sich")
    s = re.sub(r" {2,}", " ", s).strip()
    for ch in s:
        if ch in WEIRD_CHARS:
            raise ValueError(f"{page_id}: unexpected editorial glyph U+{ord(ch):04X} ({ch!r}) in {s!r}")
    return s


def extract_page_text(xml_bytes: bytes, page_id: str) -> tuple[str, int, int]:
    root = ET.fromstring(xml_bytes)
    regions = sorted(root.findall(".//{*}TextRegion"), key=_ro_index)
    out_lines: list[str] = []
    marg_lines = 0
    for tr in regions:
        rt = _region_type(tr)
        lines = sorted(tr.findall("{*}TextLine"), key=_ro_index)
        for tl in lines:
            te = tl.find("{*}TextEquiv/{*}Unicode")
            raw = (te.text or "") if te is not None else ""
            if not raw.strip():
                continue
            c = clean_line(raw, rt, page_id)
            if c:
                out_lines.append(c)
                if rt == "marginalia":
                    marg_lines += 1
    text = "\n".join(out_lines)
    if "\ufffd" in text or "\u0254" in text or "\uff62" in text:
        raise ValueError(f"{page_id}: residual unwanted glyph in extracted text")
    return text, len(out_lines), marg_lines


def stage(cache_dir: Path, out_dir: Path, stratum: str = STRATUM) -> list[dict]:
    zip_path = cache_dir / "Proofs_Semper_kurrent_and_print.zip"
    img_dir = cache_dir / "images"
    pages_dir = out_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict] = []

    with zipfile.ZipFile(zip_path) as zf:
        for page_id, xml_path, cms_id, desc in SELECTED_PAGES:
            xml_bytes = zf.read(xml_path)
            text, n_lines, marg_lines = extract_page_text(xml_bytes, page_id)
            truth_bytes = (text + "\n").encode("utf-8")

            src_img = img_dir / f"{page_id}.jpg"
            raw_img = src_img.read_bytes()
            with Image.open(io.BytesIO(raw_img)) as im:
                im = im.convert("RGB")
                im.thumbnail((MAX_LONG_EDGE, MAX_LONG_EDGE), Image.Resampling.LANCZOS)
                w, h = im.size
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=JPEG_QUALITY, optimize=True)
                jpg_bytes = buf.getvalue()

            img_name = f"{SOURCE}__{page_id}.jpg"
            txt_name = f"{SOURCE}__{page_id}.txt"
            (pages_dir / img_name).write_bytes(jpg_bytes)
            (pages_dir / txt_name).write_bytes(truth_bytes)

            scale = f"{MAX_LONG_EDGE}," if w >= h else f",{MAX_LONG_EDGE}"
            iiif_url = f"https://iiif.gta.arch.ethz.ch/iiif/2/{cms_id}/full/{scale}/0/default.jpg"
            rows.append({
                "stratum": stratum,
                "source": SOURCE,
                "page_id": page_id,
                "language": "German",
                "script": "Latn",
                "doc_type": "mixed",
                "kind": f"19c printed book proof with handwritten Kurrent/Latin marginalia ({desc})",
                "document_date": "1855–1863",
                "era": "Mid-19th century (1855–1863 German printed book proofs with author's Kurrent corrections)",
                "collection": "ETH Zürich gta Archives, fonds 20-Ms-252 (Gottfried Semper Print Proofs; Zenodo 21168640).",
                "source_work": f"Gottfried Semper, Der Stil — print proof {page_id} ({desc})",
                "source_filename": f"{page_id}.jpg",
                "source_page": f"{xml_path} ({cms_id})",
                "publication_city": "Zurich / Frankfurt",
                "publication_country": "Switzerland",
                "image_url": iiif_url,
                "item_url": f"https://iiif.gta.arch.ethz.ch/iiif/2/{cms_id}/info.json",
                "reference_url": f"{EDITION_URL}/files/Proofs_Semper_kurrent_and_print.zip/content#{xml_path}",
                "edition_url": EDITION_URL,
                "doi_url": DOI_URL,
                "licence": LICENCE,
                "licence_permits_images": False,
                "publish_image": False,
                "gt_origin": "external-human-verified",
                "convention": CONVENTION,
                "contamination": CONTAMINATION,
                "width": w,
                "height": h,
                "image_sha256": sha256_bytes(jpg_bytes),
                "source_image_sha256": sha256_bytes(raw_img),
                "truth_sha256": sha256_bytes(truth_bytes),
                "truth_chars": len(text),
                "truth_lines": n_lines,
                "marginalia_lines": marg_lines,
                "tier4_track": "forms-mixed-ephemera",
            })

    pairs_path = out_dir / "source-pairs.jsonl"
    with pairs_path.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cache-dir", type=Path, required=True)
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--stratum", default=STRATUM)
    args = ap.parse_args()
    rows = stage(args.cache_dir, args.out_dir, stratum=args.stratum)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    total_marg = sum(r["marginalia_lines"] for r in rows)
    print(f"Staged {len(rows)} pages ({total_lines} lines, {total_marg} marginalia lines, {total_chars} chars) -> {args.out_dir}")
    for r in rows:
        print(f"  {r['page_id']:10s} {r['width']}x{r['height']} lines={r['truth_lines']:2d} marg={r['marginalia_lines']:2d} chars={r['truth_chars']:4d}")


if __name__ == "__main__":
    main()
