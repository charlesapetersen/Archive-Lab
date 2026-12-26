#!/usr/bin/env python3
"""Stage N383 (semper-fair-copies-1856-1863): 12 Gottfried Semper fair-copy manuscript pages.

Source:
  Elena Chestnova & Dieter Weidmann (2026-07-08), "Fair copies Gottfried Semper
  HTR dataset", Zenodo 21260827 (DOI 10.5281/zenodo.21260827), CC BY-SA 4.0.
  Created for the Swiss National Science Foundation critical edition
  "Gottfried Semper. Style. Critical and commented edition" (USI / ETH Zürich,
  gta Archives). Images fetched from ETH Zürich gta Archives IIIF server
  (https://iiif.gta.arch.ethz.ch/iiif/2/cms-<id>/full/<scale>/0/default.jpg).

12 unique `status="GT"` handwritten German Kurrent fair-copy scholarly draft pages
across 5 archival folders (20-Ms-231 through 20-Ms-235, ca. 1856–1863), with
Gottfried Semper's own lead-pencil and ink marginalia, corrections, and footnotes
(56 marginalia lines across all 12 pages; zero unclear/gap tags, zero PUA/U+FFFD/
editorial-placeholder glyphs).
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

STRATUM = "N383"
SOURCE = "semper-fair-copies-1856-1863"
EDITION_URL = "https://zenodo.org/records/21260827"
DOI_URL = "https://doi.org/10.5281/zenodo.21260827"
LICENCE = (
    "CC BY-SA 4.0 (transcriptions, Zenodo 21260827); "
    "ETH Zürich gta Archives IIIF scans (private eval)"
)
MAX_LONG_EDGE = 2048
JPEG_QUALITY = 88

# (page_id, xml_path_in_zip, cms_id, desc)
SELECTED_PAGES: list[tuple[str, str, str, str]] = [
    ("231_69",  "Semper Fair Copies/29844/231/page/0072_20_Ms_231_69.xml",  "cms-123784", "20-Ms-231 p. 269 (crossed-out passages + 10-line marginalia)"),
    ("231_102", "Semper Fair Copies/29844/231/page/0105_20_Ms_231_102.xml", "cms-123685", "20-Ms-231 p. 302 (Kurrent draft, footnote + marginalia)"),
    ("232_26",  "Semper Fair Copies/30560/232/page/0020_20_Ms_232_26.xml",  "cms-123863", "20-Ms-232 p. b.b. (Kurrent draft, 18-line footnote + margin mark)"),
    ("232_37",  "Semper Fair Copies/30560/232/page/0031_20_Ms_232_37.xml",  "cms-123879", "20-Ms-232 p. n.n. (continued footnote + marginalia note)"),
    ("233_103", "Semper Fair Copies/30713/233/page/0103_20_Ms_233_103.xml", "cms-123947", "20-Ms-233 p. 103 (Kurrent draft, footnote + 10-line pencil marginalia)"),
    ("233_26",  "Semper Fair Copies/30713/233/page/0026_20_Ms_233_26.xml",  "cms-124106", "20-Ms-233 p. 26 (Kurrent draft + 8-line pencil marginalia)"),
    ("233_120", "Semper Fair Copies/30713/233/page/0120_20_Ms_233_120.xml", "cms-123974", "20-Ms-233 p. 120 (Kurrent draft, footnote + 7-line Latin marginalia)"),
    ("234_61",  "Semper Fair Copies/30718/234/page/0061_20_Ms_234_61.xml",  "cms-124304", "20-Ms-234 p. 261 (Kurrent draft, 20-line footnote + pencil marginalia)"),
    ("234_95",  "Semper Fair Copies/30718/234/page/0095_20_Ms_234_95.xml",  "cms-124357", "20-Ms-234 p. 295 (Kurrent draft, footnote + marginalia)"),
    ("235_15",  "Semper Fair Copies/34907/235/page/0015_20_Ms_235_15.xml",  "cms-124442", "20-Ms-235 p. 15 (Kurrent draft, footnote + 5 marginalia lines)"),
    ("235_232", "Semper Fair Copies/34907/235/page/0232_20_Ms_235_232.xml", "cms-124571", "20-Ms-235 p. 232 (Kurrent draft, revisions + Goethe quote marginalia)"),
    ("235_1",   "Semper Fair Copies/34907/235/page/0001_20_Ms_235_1.xml",   "cms-124366", "20-Ms-235 p. 1 (single-page Kurrent heading + 3 marginalia notes)"),
]

CONVENTION = (
    "12 unique ca. 1856–1863 handwritten German Kurrent fair-copy scholarly draft "
    "pages from Gottfried Semper's Der Stil (ETH Zürich gta Archives, fonds "
    "20-Ms-231 through 20-Ms-235), with handwritten marginalia, footnotes, and "
    "authorial revisions/additions in ink and lead pencil. Multiple identifiable "
    "hands (incl. Gottlieb Baumann, Hans Semper, Elisabeth Semper, and Gottfried "
    "Semper himself). Distinct from N341 (printed book proofs, fonds 20-Ms-252, "
    "Zenodo 21168640). Gold-standard human-corrected PAGE-XML transcriptions "
    "(status=\"GT\", USI/ETH Semper Edition 2017–2023; initial HTR corrected by "
    "an expert human transcriber). Regions and lines ordered by PAGE-XML "
    "readingOrder index. Swiss/Semper-Edition convention preserved: German 'ß' is "
    "transcribed as 'ss', and original 19c orthographic/punctuation variants "
    "plus footnote reference symbols (⚹, ✕, ⸀) are preserved verbatim. "
    "NFC normalized; zero unclear/gap tags, zero PUA/U+FFFD/weird editorial glyphs."
)

CONTAMINATION = (
    "Published 2026-07-08 on Zenodo (DOI 10.5281/zenodo.21260827), after CHURRO-DS. "
    "Audited against pinned CHURRO-DS cbeaba69 via churro_audit_stream.py. "
    "Exclude any model trained or fine-tuned on the Semper Edition Fair Copies "
    "HTR dataset (Zenodo 21260827) from scoring on N383."
)

WEIRD_CHARS = set("‡ɭɐəɖ¿¤¶†□■●○\ufffd\uff62")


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


def clean_line(text: str, page_id: str) -> str:
    s = unicodedata.normalize("NFC", text).strip()
    s = re.sub(r" {2,}", " ", s).strip()
    for ch in s:
        if ch in WEIRD_CHARS or (0xE000 <= ord(ch) <= 0xF8FF):
            raise ValueError(
                f"{page_id}: unexpected glyph U+{ord(ch):04X} ({ch!r}) in {s!r}"
            )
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
            cust = tl.attrib.get("custom", "")
            if "unclear" in cust or "gap" in cust:
                raise ValueError(f"{page_id}: unclear/gap tag in line {cust!r}")
            te = tl.find("{*}TextEquiv/{*}Unicode")
            raw = (te.text or "") if te is not None else ""
            if not raw.strip():
                continue
            c = clean_line(raw, page_id)
            if c:
                out_lines.append(c)
                if rt == "marginalia":
                    marg_lines += 1
    text = "\n".join(out_lines)
    if "\ufffd" in text:
        raise ValueError(f"{page_id}: residual U+FFFD in extracted text")
    return text, len(out_lines), marg_lines


def stage(cache_dir: Path, out_dir: Path, stratum: str = STRATUM) -> list[dict]:
    zip_path = cache_dir / "Semper Fair Copies.zip"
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
                "doc_type": "handwriting",
                "kind": f"19c German Kurrent scholarly draft manuscript with marginalia ({desc})",
                "document_date": "1856–1863",
                "era": "Mid-19th century (ca. 1856–1863 German Kurrent scholarly fair-copy drafts with author's marginalia)",
                "collection": "ETH Zürich gta Archives, fonds 20-Ms-231–235 (Gottfried Semper Fair Copies; Zenodo 21260827).",
                "source_work": f"Gottfried Semper, Der Stil — fair-copy MS {page_id} ({desc})",
                "source_filename": f"{page_id}.jpg",
                "source_page": f"{xml_path} ({cms_id})",
                "publication_city": "Zurich",
                "publication_country": "Switzerland",
                "image_url": iiif_url,
                "item_url": f"https://iiif.gta.arch.ethz.ch/iiif/2/{cms_id}/info.json",
                "reference_url": f"{EDITION_URL}/files/Semper%20Fair%20Copies.zip/content#{xml_path}",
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
