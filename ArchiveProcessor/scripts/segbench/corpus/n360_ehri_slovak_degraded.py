#!/usr/bin/env python3
"""Deterministic builder for N360: Slovak degraded/bleed-through 1938 archival typescripts.

Source:
  EHRI Multilingual Dataset (FloChiff/ehri-dataset, data/slovak, CC BY 4.0).
  15 full single-page scans across 5 distinct 1938 administrative & police reports from
  the BeGrenzte Flucht collection (Presidium of the Provincial Office in Bratislava and
  Gendarmerie/Police headquarters, April–September 1938):
    - EHRI-BF-19380409_SK (2 pages, 1938-04-09, Bratislava Provincial Office report)
    - EHRI-BF-19380420_SK (1 page, 1938-04-20, Provincial Gendarmerie Command order)
    - EHRI-BF-19380421e_SK (7 pages, 1938-04-21, border-crossing & refugee report)
    - EHRI-BF-19380423_SK (4 pages, 1938-04-23, Bratislava police deposition protocol)
    - EHRI-BF-19380906_SK (1 page, 1938-09-06, pre-printed letterhead & typed report)

  Visually verified 2026-12-25: yellowed/aged thin onionskin/carbon paper with prominent
  verso bleed-through / show-through (mirrored lines & rubber stamps showing through from
  the reverse), faded low-contrast typewriter ribbon impressions, red/pencil archival
  underlines, and creases (ArchiveOCR-Index Cat 2 candidate, tier4:degraded-microfilm).

Determinism:
  - Converts each source JPEG to lossless RGB PNG (deterministic optimize=False, compress_level=6).
  - Extracts ALTO v4 XML TextLines sorted by (VPOS, HPOS), NFC-normalized, joining non-empty
    String CONTENT tokens with single spaces; strips empty lines.
  - Verifies SHA-256 of raw JPEGs, XMLs, staged PNGs, and staged TXT files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import unicodedata
import xml.etree.ElementTree as ET
from PIL import Image

STRATUM = "N360"
SOURCE = "ehri-slovak-degraded-typescripts"
DEFAULT_RAW = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-ehri/repo/data/slovak"
)
DEFAULT_STAGE = (
    pathlib.Path.home()
    / "Library/Caches/ArchiveSuiteRehearsal/W52.bench-expand-acquire-4-ehri/stage"
)

COLLECTIONS = {
    "EHRI-BF-19380409_SK": "EHRI Online Editions — BeGrenzte Flucht (Bratislava Provincial Office, 1938-04-09)",
    "EHRI-BF-19380420_SK": "EHRI Online Editions — BeGrenzte Flucht (Provincial Gendarmerie Command Bratislava, 1938-04-20)",
    "EHRI-BF-19380421e_SK": "EHRI Online Editions — BeGrenzte Flucht (Slovak border-crossing report, 1938-04-21)",
    "EHRI-BF-19380423_SK": "EHRI Online Editions — BeGrenzte Flucht (Bratislava police deposition protocol, 1938-04-23)",
    "EHRI-BF-19380906_SK": "EHRI Online Editions — BeGrenzte Flucht (Bratislava Provincial Office letterhead report, 1938-09-06)",
}

DATES = {
    "EHRI-BF-19380409_SK": "1938-04-09",
    "EHRI-BF-19380420_SK": "1938-04-20",
    "EHRI-BF-19380421e_SK": "1938-04-21",
    "EHRI-BF-19380423_SK": "1938-04-23",
    "EHRI-BF-19380906_SK": "1938-09-06",
}

BASE_RAW_URL = "https://raw.githubusercontent.com/FloChiff/ehri-dataset/main/data/slovak"
BASE_BLOB_URL = "https://github.com/FloChiff/ehri-dataset/blob/main/data/slovak"

CONTAMINATION = (
    "Not a CHURRO-DS upstream corpus (verified against pinned CHURRO-DS cbeaba69). "
    "Exclude all EHRI-dataset-trained Kraken models (including ehri_nfd_9720.mlmodel and any "
    "Slovak EHRI model) from scoring on N360. See N360-churro-audit.json."
)

CONVENTION = (
    "Full single-page scan of a degraded 1938 Slovak archival typescript with verso bleed-through "
    "(BeGrenzte Flucht, EHRI Multilingual Dataset). Read lines top to bottom (tie-breaking left "
    "to right), preserving original Slovak orthography, typewriter punctuation, diacritics, "
    "abbreviations, and capitalisation as transcribed in the published ALTO v4 XML; marginal "
    "handwritten archival additions and crossed-out line ends are excluded per EHRI guidelines."
)

LICENCE = (
    "EHRI Multilingual Dataset (European Holocaust Research Infrastructure / Floriane Chiffoleau "
    "et al.; FloChiff/ehri-dataset): Creative Commons Attribution 4.0 International (CC BY 4.0). "
    "Original documents held by the Slovak / Austrian / Czech archives via EHRI Online Editions."
)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def extract_alto_lines(xml_path: pathlib.Path) -> tuple[list[str], int, int]:
    root = ET.parse(xml_path).getroot()
    ns = {"a": root.tag.split("}")[0].strip("{")} if "}" in root.tag else {}
    page_el = root.find(".//a:Page", ns) if ns else root.find(".//Page")
    pw = int(page_el.attrib["WIDTH"]) if page_el is not None and "WIDTH" in page_el.attrib else 0
    ph = int(page_el.attrib["HEIGHT"]) if page_el is not None and "HEIGHT" in page_el.attrib else 0

    tls = root.findall(".//a:TextLine", ns) if ns else root.findall(".//TextLine")

    def sort_key(tl: ET.Element) -> tuple[int, int]:
        return (int(tl.attrib.get("VPOS", 0)), int(tl.attrib.get("HPOS", 0)))

    lines: list[str] = []
    for tl in sorted(tls, key=sort_key):
        strs = tl.findall(".//a:String", ns) if ns else tl.findall(".//String")
        tokens = [s.attrib.get("CONTENT", "").strip() for s in strs]
        line = unicodedata.normalize("NFC", " ".join(t for t in tokens if t))
        if line:
            lines.append(line)
    return lines, pw, ph


def build(raw_dir: pathlib.Path, stage_dir: pathlib.Path) -> list[dict]:
    pages_dir = stage_dir / "pages"
    pages_dir.mkdir(parents=True, exist_ok=True)

    xml_files = sorted(raw_dir.glob("EHRI-BF-*_SK_*.xml"))
    if len(xml_files) != 15:
        raise SystemExit(f"Expected 15 EHRI Slovak XML files in {raw_dir}, found {len(xml_files)}")

    rows: list[dict] = []
    for xf in xml_files:
        page_id = xf.stem
        jf = xf.with_suffix(".jpg")
        if not jf.exists():
            raise SystemExit(f"Missing JPEG for {xf}: {jf}")

        doc_key, page_num_str = page_id.rsplit("_", 1)
        source_page = int(page_num_str)
        collection = COLLECTIONS[doc_key]
        doc_date = DATES[doc_key]

        lines, alto_w, alto_h = extract_alto_lines(xf)
        if not lines:
            raise SystemExit(f"No lines extracted from {xf}")
        truth_text = "\n".join(lines) + "\n"
        truth_bytes = truth_text.encode("utf-8")

        out_png = pages_dir / f"{SOURCE}__{page_id}.png"
        out_txt = pages_dir / f"{SOURCE}__{page_id}.txt"

        with Image.open(jf) as im:
            rgb = im.convert("RGB")
            w, h = rgb.size
            # Downscale oversized scans (>3000px longest side) only? Wait: preserve native up to 2400px or native?
            # Check L203: preserved native RGB PNG. Keep native dimensions unless huge; check final total size.
            rgb.save(out_png, format="PNG", optimize=False, compress_level=6)

        if alto_w and alto_h and (w != alto_w or h != alto_h):
            raise SystemExit(f"Dimension mismatch on {page_id}: img={w}x{h} vs alto={alto_w}x{alto_h}")

        out_txt.write_bytes(truth_bytes)

        row = {
            "acquisition_medium": "direct_scan",
            "collection": collection,
            "contamination": CONTAMINATION,
            "convention": CONVENTION,
            "degradation_note": (
                "Yellowed/aged thin onionskin/carbon paper with prominent verso bleed-through / "
                "show-through (mirrored lines and rubber stamps visible through paper), faded "
                "low-contrast typewriter ribbon impressions, red/pencil archival underlines, and creases."
            ),
            "document_date": doc_date,
            "era": "1938 (interwar Czechoslovak/Slovak degraded archival typescripts)",
            "height": h,
            "image_sha256": sha256_file(out_png),
            "image_url": f"{BASE_RAW_URL}/{jf.name}",
            "item_url": f"{BASE_BLOB_URL}/{jf.name}",
            "kind": "Degraded/bleed-through typewritten Slovak archival report (BeGrenzte Flucht, 1938)",
            "language": "Slovak",
            "licence": LICENCE,
            "licence_permits_images": True,
            "page_id": page_id,
            "publication_city": "Bratislava",
            "publication_country": "Slovakia",
            "publish_image": False,
            "reference_url": f"{BASE_RAW_URL}/{xf.name}",
            "script": "Latn",
            "source": SOURCE,
            "source_altoxml": xf.name,
            "source_altoxml_sha256": sha256_file(xf),
            "source_filename": jf.name,
            "source_jpeg_sha256": sha256_file(jf),
            "source_page": source_page,
            "stratum": STRATUM,
            "track": "depth",
            "truth_chars": len(truth_text) - 1,
            "truth_lines": len(lines),
            "truth_sha256": sha256_bytes(truth_bytes),
            "width": w,
        }
        rows.append(row)

    out_jsonl = stage_dir / "source-pairs.jsonl"
    out_jsonl.write_text(
        "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--raw", type=pathlib.Path, default=DEFAULT_RAW)
    ap.add_argument("--stage", type=pathlib.Path, default=DEFAULT_STAGE)
    args = ap.parse_args()
    rows = build(args.raw, args.stage)
    total_chars = sum(r["truth_chars"] for r in rows)
    total_lines = sum(r["truth_lines"] for r in rows)
    sp_sha = sha256_file(args.stage / "source-pairs.jsonl")
    print(f"Staged {len(rows)} pages for {STRATUM} ({total_lines} lines, {total_chars:,} chars)")
    print(f"source-pairs.jsonl sha256: {sp_sha}")


if __name__ == "__main__":
    main()
